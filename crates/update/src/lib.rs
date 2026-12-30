//! Keeps the game up to date from the releases of a public GitHub repository.
//!
//! 1. [`Update::start`] asks for the newest release. If it is newer than this
//!    program, it downloads the zip, checks it against the SHA-256 that GitHub
//!    lists, unpacks it into the temporary folder, and lays every file as
//!    `NAME.new` beside the one it will replace.
//! 2. [`Update::install`] starts the unpacked copy with `--install` and the
//!    path of this program, and the game closes.
//! 3. That copy calls [`finish_install`] first thing. It waits until the old
//!    program is gone, puts its own files in its place and starts it.
//!
//! A program cannot replace itself on Windows; this way nothing has to.
//!
//! What was put in place is written down in `release.txt`. So a release whose
//! files still call themselves by an older number is not fetched for ever, and
//! if the files could not be put in place the game is told so instead of
//! trying again by itself.

use serde::Serialize;
use sha2::{Digest, Sha256};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering::Relaxed};
use std::sync::mpsc;
use std::time::{Duration, Instant};
use std::{fs, io, thread};

/// A release offers one zip per system, and its name ends like this.
pub const ASSET: &str = if cfg!(windows) { "windows.zip" } else { "linux.zip" };
const MOST: u64 = 2 << 30;
const PREFIX: &str = "nohouse-update-";
const NOT_PLACED: &str = "--update-not-placed";

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(tag = "ev", rename_all = "snake_case")]
pub enum News {
    /// This is the newest version, or nobody could say.
    Current,
    Found { version: String },
    Loading { done: u64, total: u64 },
    /// Everything is here and is being laid beside the old files.
    Placing,
    /// Unpacked and ready for [`Update::install`].
    Ready { version: String },
    Failed { why: String },
}

pub struct Update {
    news: mpsc::Receiver<News>,
    ready: mpsc::Receiver<(PathBuf, String)>,
    /// How many folders up the game begins.
    deep: usize,
}

type Res<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

/// "v1.2.3" as numbers. Anything after them is ignored.
pub fn version(s: &str) -> Option<[u32; 3]> {
    let mut n = s.trim().trim_start_matches(['v', 'V']).split(['.', '-', '+', ' ']);
    let a = n.next()?.parse().ok()?;
    Some([a, n.next().unwrap_or("0").parse().unwrap_or(0), n.next().unwrap_or("0").parse().unwrap_or(0)])
}

struct Release {
    tag: String,
    url: String,
    sha256: Option<String>,
}

fn agent() -> ureq::Agent {
    ureq::Agent::config_builder()
        .user_agent("NoHouse")
        .timeout_connect(Some(Duration::from_secs(5)))
        .timeout_recv_response(Some(Duration::from_secs(8)))
        .build()
        .into()
}

fn newest(web: &ureq::Agent, api: &str, repo: &str) -> Res<Release> {
    let text = web.get(format!("{api}/repos/{repo}/releases/latest")).header("Accept", "application/vnd.github+json").call()?.body_mut().read_to_string()?;
    let j: serde_json::Value = serde_json::from_str(&text)?;
    let tag = j["tag_name"].as_str().ok_or("no tag")?.to_string();
    let a = j["assets"].as_array().and_then(|a| a.iter().find(|a| a["name"].as_str().is_some_and(|n| n.to_lowercase().ends_with(ASSET)))).ok_or("the release has no zip for this system")?;
    Ok(Release {
        tag,
        url: a["browser_download_url"].as_str().ok_or("no address")?.to_string(),
        sha256: a["digest"].as_str().and_then(|d| d.strip_prefix("sha256:")).map(str::to_lowercase),
    })
}

fn download(web: &ureq::Agent, r: &Release, to: &Path, say: &dyn Fn(News)) -> Res<()> {
    let mut res = web.get(&r.url).call()?;
    let total = res.headers().get("content-length").and_then(|v| v.to_str().ok()?.parse().ok()).unwrap_or(0);
    let mut body = res.body_mut().with_config().limit(MOST).reader();
    let (mut file, mut sum) = (fs::File::create(to)?, Sha256::new());
    let (mut buf, mut done, mut told) = (vec![0; 1 << 16], 0, Instant::now());
    loop {
        let n = body.read(&mut buf)?;
        if n == 0 {
            break;
        }
        file.write_all(&buf[..n])?;
        sum.update(&buf[..n]);
        done += n as u64;
        if told.elapsed() > Duration::from_millis(100) {
            told = Instant::now();
            say(News::Loading { done, total });
        }
    }
    file.sync_all()?;
    let sum: String = sum.finalize().iter().map(|b| format!("{b:02x}")).collect();
    match &r.sha256 {
        Some(want) if *want != sum => Err("the download is damaged".into()),
        _ => Ok(()),
    }
}

/// Unpacks everything and returns where `program` went.
fn unpack(zip: &Path, to: &Path, program: &str) -> Res<PathBuf> {
    let mut z = zip::ZipArchive::new(fs::File::open(zip)?)?;
    let mut found = None;
    let mut size = 0;
    for i in 0..z.len() {
        let mut f = z.by_index(i)?;
        let path = to.join(f.enclosed_name().ok_or("a file in the zip points outside of it")?);
        if f.is_dir() {
            fs::create_dir_all(&path)?;
            continue;
        }
        size += f.size();
        if size > MOST {
            return Err("the zip is too big".into());
        }
        let dir = path.parent().ok_or("no folder")?;
        fs::create_dir_all(dir)?;
        io::copy(&mut f, &mut fs::File::create(&path)?)?;
        #[cfg(unix)]
        if let Some(m) = f.unix_mode() {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&path, fs::Permissions::from_mode(m & 0o777))?;
        }
        if path.ends_with(program) {
            found = Some(path);
        }
    }
    found.ok_or_else(|| "the game is not in the zip".into())
}

impl Update {
    /// `program` is the running file as seen from the folder of the game, such
    /// as "NoHouse.exe" or "NoHouse/Binaries/Win64/NoHouse.exe"; whatever is
    /// around that folder in the zip does not matter. `api` is normally
    /// "https://api.github.com".
    /// `home` is the file that will be replaced, or nothing to only fetch.
    pub fn start(api: &str, repo: &str, mine: &str, program: &str, home: Option<PathBuf>) -> Self {
        let (tx, news) = mpsc::channel();
        let (done, ready) = mpsc::channel();
        let deep = Path::new(program).components().count().max(1);
        let (api, repo, mine, program) = (api.to_string(), repo.to_string(), mine.to_string(), program.to_string());
        thread::spawn(move || {
            tidy();
            let mine = version(&mine).max(home.as_deref().and_then(|h| installed(h, deep)));
            let say = |n| drop(tx.send(n));
            let web = agent();
            // No internet or no release yet is nothing to bother anybody with.
            let r = match newest(&web, &api, &repo) {
                Ok(r) if version(&r.tag) > mine => r,
                _ => return say(News::Current),
            };
            let v = r.tag.trim_start_matches(['v', 'V']).to_string();
            say(News::Found { version: v.clone() });
            // The last try came back empty-handed. Whoever sits there decides whether to try again.
            static TOLD: AtomicBool = AtomicBool::new(false);
            if std::env::args_os().any(|a| a == NOT_PLACED) && !TOLD.swap(true, Relaxed) {
                return say(News::Failed { why: "the files of the game could not be replaced".into() });
            }
            let go = || -> Res<PathBuf> {
                static TRY: AtomicU32 = AtomicU32::new(0);
                let dir = std::env::temp_dir().join(format!("{PREFIX}{}-{}", std::process::id(), TRY.fetch_add(1, Relaxed)));
                fs::create_dir_all(&dir)?;
                let zip = dir.join("new.zip");
                download(&web, &r, &zip, &say)?;
                let at = unpack(&zip, &dir, &program)?;
                let _ = fs::remove_file(zip);
                if let Some(h) = &home {
                    say(News::Placing);
                    lay(&at, h, deep, false)?;
                }
                Ok(at)
            };
            match go() {
                Ok(p) => {
                    let _ = done.send((p, v.clone()));
                    say(News::Ready { version: v });
                }
                Err(e) => say(News::Failed { why: e.to_string() }),
            }
        });
        Self { news, ready, deep }
    }

    pub fn poll(&self) -> Vec<News> {
        self.news.try_iter().collect()
    }

    /// Hands over to the new version. The game must close right after.
    pub fn install(&self) -> bool {
        let (Ok((new, v)), Ok(me)) = (self.ready.try_recv(), std::env::current_exe()) else { return false };
        Command::new(&new).current_dir(new.parent().unwrap_or(Path::new("."))).arg("--install").arg(me).arg(self.deep.to_string()).arg(v).spawn().is_ok()
    }
}

/// Clears away what earlier updates left in the temporary folder.
fn tidy() {
    let me = std::env::current_exe().unwrap_or_default();
    for f in fs::read_dir(std::env::temp_dir()).into_iter().flatten().flatten() {
        if f.file_name().to_string_lossy().starts_with(PREFIX) && !me.starts_with(f.path()) {
            let _ = fs::remove_dir_all(f.path());
        }
    }
}

/// True if this program was only started to put a new version in place. It
/// has done so, or given up, and must close now.
pub fn finish_install() -> bool {
    let mut args = std::env::args_os().skip_while(|a| a != "--install").skip(1);
    let Some(target) = args.next().map(PathBuf::from) else { return false };
    let deep = args.next().and_then(|n| n.to_str()?.parse().ok()).unwrap_or(1);
    if let Ok(me) = std::env::current_exe() {
        let ok = put(&me, &target, deep, Duration::from_secs(40)).is_ok();
        if let (true, Some(v)) = (ok, args.next()) {
            let _ = note(&target, deep, &v.to_string_lossy());
        }
        // Whatever happened, the player gets a game back.
        let mut game = Command::new(&target);
        if !ok {
            game.arg(NOT_PLACED);
        }
        let _ = game.current_dir(target.parent().unwrap_or(Path::new("."))).spawn();
    }
    true
}

/// What tells this very file from another one of the same name.
fn print(exe: &Path) -> Option<String> {
    let m = fs::metadata(exe).ok()?;
    let t = m.modified().ok()?.duration_since(std::time::UNIX_EPOCH).ok()?;
    Some(format!("{} {}", m.len(), t.as_secs()))
}

fn note(exe: &Path, deep: usize, v: &str) -> Option<()> {
    fs::write(exe.ancestors().nth(deep)?.join("release.txt"), format!("{v}\n{}\n", print(exe)?)).ok()
}

/// The release that the last update put in place, unless somebody has changed the files since.
fn installed(exe: &Path, deep: usize) -> Option<[u32; 3]> {
    let text = fs::read_to_string(exe.ancestors().nth(deep)?.join("release.txt")).ok()?;
    let mut l = text.lines();
    let v = version(l.next()?)?;
    (l.next()? == print(exe)?).then_some(v)
}

/// Copies the game that `new` belongs to over the one of `target`. Both lie
/// `deep` folders down in theirs.
pub fn put(new: &Path, target: &Path, deep: usize, patience: Duration) -> io::Result<()> {
    let mut moves = lay(new, target, deep, true)?;
    // The program itself goes first: it can only be replaced once the old one has closed.
    moves.sort_by_key(|m| m.1 != target);
    let until = Instant::now() + patience;
    for (i, (tmp, end)) in moves.iter().enumerate() {
        while let Err(e) = fs::rename(tmp, end) {
            if Instant::now() > until {
                if i == 0 {
                    for (t, _) in &moves {
                        let _ = fs::remove_file(t);
                    }
                }
                return Err(e);
            }
            thread::sleep(Duration::from_millis(200));
        }
    }
    Ok(())
}

/// Copies every file beside the one it will replace, so that a full disk does
/// no harm, and returns what is to be renamed to what. With `again`, those
/// that are already there are left alone.
fn lay(new: &Path, target: &Path, deep: usize, again: bool) -> io::Result<Vec<(PathBuf, PathBuf)>> {
    let (from, to) = (new.ancestors().nth(deep).ok_or(io::ErrorKind::NotFound)?, target.ancestors().nth(deep).ok_or(io::ErrorKind::NotFound)?);
    let mut files = vec![];
    let mut dirs = vec![from.to_path_buf()];
    while let Some(d) = dirs.pop() {
        for f in fs::read_dir(d)? {
            let f = f?;
            if f.file_type()?.is_dir() { dirs.push(f.path()) } else { files.push(f.path()) }
        }
    }
    let mut moves = vec![];
    for f in files {
        let end = if f == new { target.to_path_buf() } else { to.join(f.strip_prefix(from).map_err(io::Error::other)?) };
        let mut tmp = end.clone().into_os_string();
        tmp.push(".new");
        let tmp = PathBuf::from(tmp);
        fs::create_dir_all(end.parent().unwrap_or(to))?;
        let there = again && matches!((fs::metadata(&f), fs::metadata(&tmp)), (Ok(a), Ok(b)) if a.len() == b.len());
        if let Err(e) = if there { Ok(0) } else { fs::copy(&f, &tmp) } {
            for (t, _) in &moves {
                let _ = fs::remove_file(t);
            }
            let _ = fs::remove_file(&tmp);
            return Err(e);
        }
        moves.push((tmp, end));
    }
    Ok(moves)
}
