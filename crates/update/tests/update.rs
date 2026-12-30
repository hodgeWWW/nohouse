//! A pretend GitHub on this computer.
use sha2::{Digest, Sha256};
use std::io::{BufRead, BufReader, Cursor, Write};
use std::net::TcpListener;
use std::time::{Duration, Instant};
use std::{fs, thread};
use update::{put, version, News, Update, ASSET};
use zip::write::SimpleFileOptions;

fn zip(files: &[(&str, &str)]) -> Vec<u8> {
    let mut z = zip::ZipWriter::new(Cursor::new(vec![]));
    for (name, text) in files {
        z.start_file(*name, SimpleFileOptions::default()).unwrap();
        z.write_all(text.as_bytes()).unwrap();
    }
    z.finish().unwrap().into_inner()
}

/// Serves one release and returns the address.
fn github(tag: &str, body: Vec<u8>, sum: Option<&str>) -> String {
    let l = TcpListener::bind("127.0.0.1:0").unwrap();
    let at = format!("http://{}", l.local_addr().unwrap());
    let sum = sum.map(str::to_string).unwrap_or_else(|| Sha256::digest(&body).iter().map(|b| format!("{b:02x}")).collect());
    let json = format!(r#"{{"tag_name":"{tag}","assets":[{{"name":"notes.txt"}},{{"name":"NoHouse-{ASSET}","browser_download_url":"{at}/zip","digest":"sha256:{sum}"}}]}}"#);
    thread::spawn(move || {
        for s in l.incoming() {
            let mut s = s.unwrap();
            let mut r = BufReader::new(s.try_clone().unwrap()).lines();
            let line = r.next().unwrap().unwrap();
            while r.next().is_some_and(|l| l.is_ok_and(|l| !l.is_empty())) {}
            let b: &[u8] = if line.contains("/zip") { &body } else if line.contains("/repos/me/game/releases/latest") { json.as_bytes() } else { b"{}" };
            let _ = write!(s, "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", b.len());
            let _ = s.write_all(b);
        }
    });
    at
}

fn last(u: &Update) -> News {
    let t = Instant::now();
    loop {
        if let Some(n) = u.poll().into_iter().find(|n| !matches!(n, News::Found { .. } | News::Loading { .. } | News::Placing)) {
            return n;
        }
        assert!(t.elapsed() < Duration::from_secs(10));
        thread::sleep(Duration::from_millis(10));
    }
}

#[test]
fn versions() {
    assert!(version("v0.10.0") > version("0.9.9"));
    assert_eq!(version("v1.2"), Some([1, 2, 0]));
    assert_eq!(version("nightly"), None);
}

#[test]
fn finds_checks_and_refuses() {
    let good = zip(&[("NoHouse/NoHouse.exe", "new"), ("NoHouse/nohouse.dll", "lib")]);
    let run = |tag: &str, b: Vec<u8>, sum| last(&Update::start(&github(tag, b, sum), "me/game", "0.3.0", "NoHouse.exe", None));
    assert_eq!(run("v0.3.1", good.clone(), None), News::Ready { version: "0.3.1".into() });
    assert_eq!(run("v0.3.0", good.clone(), None), News::Current);
    assert_eq!(run("v0.2.9", good.clone(), None), News::Current);
    assert_eq!(run("oops", good.clone(), None), News::Current);
    assert!(matches!(run("v1", good, Some("00")), News::Failed { .. }));
    assert!(matches!(run("v1", zip(&[("../evil", "x"), ("NoHouse.exe", "new")]), None), News::Failed { .. }));
    assert!(matches!(run("v1", zip(&[("other.exe", "x")]), None), News::Failed { .. }));
    let deep = "NoHouse/Binaries/Win64/NoHouse.exe";
    let z = zip(&[("Anything/NoHouse.exe", "starter"), (&format!("Anything/{deep}"), "game")]);
    assert_eq!(last(&Update::start(&github("v9", z, None), "me/game", "0.3.0", deep, None)), News::Ready { version: "9".into() });
    assert_eq!(last(&Update::start("http://127.0.0.1:1", "me/game", "0.3.0", "x", None)), News::Current);
}

#[test]
fn replaces_the_old_files() {
    let d = std::env::temp_dir().join(format!("nohouse-put-{}", std::process::id()));
    let (a, b) = (d.join("a"), d.join("b"));
    fs::create_dir_all(a.join("sub")).unwrap();
    fs::create_dir_all(&b).unwrap();
    for (p, t) in [(a.join("NoHouse.exe"), "new"), (a.join("nohouse.dll"), "newlib"), (a.join("sub/x"), "x"), (b.join("Renamed.exe"), "old"), (b.join("nohouse.dll"), "old"), (b.join("mine.txt"), "mine")] {
        fs::write(p, t).unwrap();
    }
    put(&a.join("NoHouse.exe"), &b.join("Renamed.exe"), 1, Duration::from_secs(1)).unwrap();
    let read = |f: &str| fs::read_to_string(b.join(f)).unwrap();
    assert_eq!([read("Renamed.exe"), read("nohouse.dll"), read("sub/x"), read("mine.txt")], ["new", "newlib", "x", "mine"]);
    assert_eq!(fs::read_dir(&b).unwrap().count(), 4);
    fs::remove_dir_all(d).unwrap();
}

/// Unreal puts the program three folders down.
#[test]
fn replaces_from_deep_down() {
    let d = std::env::temp_dir().join(format!("nohouse-deep-{}", std::process::id()));
    let exe = "NoHouse/Binaries/Win64/NoHouse.exe";
    for (at, t) in [("a", "new"), ("b", "old")] {
        for f in [exe, "NoHouse.exe", "NoHouse/Content/Paks/all.pak", "Engine/x.dll"] {
            let p = d.join(at).join(f);
            fs::create_dir_all(p.parent().unwrap()).unwrap();
            fs::write(p, t).unwrap();
        }
    }
    put(&d.join("a").join(exe), &d.join("b").join(exe), 4, Duration::from_secs(1)).unwrap();
    for f in [exe, "NoHouse.exe", "NoHouse/Content/Paks/all.pak", "Engine/x.dll"] {
        assert_eq!(fs::read_to_string(d.join("b").join(f)).unwrap(), "new", "{f}");
    }
    fs::remove_dir_all(d).unwrap();
}

/// Files are laid out while the old game still shows its progress, and what was installed is remembered.
#[test]
fn lays_out_and_remembers() {
    let d = std::env::temp_dir().join(format!("nohouse-lay-{}", std::process::id()));
    fs::create_dir_all(&d).unwrap();
    let exe = d.join("NoHouse.exe");
    fs::write(&exe, "old").unwrap();
    let z = zip(&[("NoHouse/NoHouse.exe", "new"), ("NoHouse/all.pak", "data")]);
    let run = |tag: &str| last(&Update::start(&github(tag, z.clone(), None), "me/game", "0.3.0", "NoHouse.exe", Some(exe.clone())));
    assert_eq!(run("v0.3.1"), News::Ready { version: "0.3.1".into() });
    assert_eq!(fs::read_to_string(&exe).unwrap(), "old");
    assert_eq!(fs::read_to_string(d.join("NoHouse.exe.new")).unwrap(), "new");
    assert_eq!(fs::read_to_string(d.join("all.pak.new")).unwrap(), "data");
    // The files say 0.3.0 still, but this release is the one that was installed.
    let m = fs::metadata(&exe).unwrap();
    let t = m.modified().unwrap().duration_since(std::time::UNIX_EPOCH).unwrap().as_secs();
    fs::write(d.join("release.txt"), format!("0.3.1\n{} {t}\n", m.len())).unwrap();
    assert_eq!(run("v0.3.1"), News::Current);
    assert_eq!(run("v0.3.2"), News::Ready { version: "0.3.2".into() });
    fs::write(&exe, "somebody put something else here").unwrap();
    assert_eq!(run("v0.3.1"), News::Ready { version: "0.3.1".into() });
    fs::remove_dir_all(d).unwrap();
}
