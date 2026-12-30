//! The public lobby: finding rooms opened by strangers, without a server.
//!
//! A room that wants to be found writes a short note into the public
//! BitTorrent DHT, a phone book kept by millions of computers that belong to
//! nobody in particular. The note holds no name and no address, only the key of
//! the room's *door*. Browsing players read those notes and ask each door
//! directly what is behind it, so the list shows only rooms that answered just
//! now.
//!
//! The door is a separate identity that talks through public relays only.
//! Looking around therefore shows nobody's network address to anybody. The
//! door hands out the real invite, and checks the password first if there is
//! one.
//!
//! Anyone can write to the phone book, so anyone can put rubbish in it. Rubbish
//! does not answer the door and never shows up, and a room whose note was
//! overwritten writes it again.

use crate::net::{clean, relay_mode, Face, VERSION};
use crate::password::Side;
use iroh::endpoint::{presets, Connection, QuicTransportConfig, RecvStream, SendStream, VarInt};
use iroh::{Endpoint, EndpointAddr, EndpointId, RelayUrl, SecretKey, Watcher};
use mainline::async_dht::AsyncDht;
use mainline::{Dht, MutableItem, SigningKey};
use poker_core::table::Rules;
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::sync::mpsc as std_mpsc;
use std::sync::Arc;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use tokio::sync::{mpsc, watch, Semaphore};
use tokio::time::{sleep, timeout};

const DOOR: &[u8] = b"nohouse/door/3";
/// Pages of the phone book. More pages, more rooms, slower to read.
const PAGES: u8 = 4;
/// The DHT takes no more than this in one note.
const PAGE_BYTES: usize = 1000;
const PAGE_LIFE: u64 = 3600;
const NOTE_LIFE: u64 = 30 * 60;
const NOTE_FRESH: u64 = 5 * 60;
const TITLE_MAX: usize = 24;
const MAX_FRAME: usize = 4096;
const MAX_VISITORS: usize = 128;
const MAX_ROOMS: usize = 100;
const PATIENCE: Duration = Duration::from_secs(12);

/// What a door says about its room.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Sign {
    pub version: u32,
    pub title: String,
    pub host: String,
    pub look: u8,
    pub players: u8,
    /// How many of the players are bots.
    pub bots: u8,
    pub seats: u8,
    pub locked: bool,
    pub stack: u64,
    pub bb: u64,
    pub raise_every: u32,
    pub short: bool,
    pub scene: u8,
}

#[derive(Debug, Serialize, Deserialize)]
enum Ask {
    Look,
    Knock([u8; 32]),
    Proof([u8; 32]),
}

#[derive(Debug, Serialize, Deserialize)]
enum Answer {
    Sign(Sign),
    /// There is a password. Prove that you know it.
    Prove([u8; 32]),
    Open(EndpointAddr),
    /// Full, started, or going away.
    Closed,
    Wrong,
}

async fn put(s: &mut SendStream, v: &impl Serialize) -> Option<()> {
    let b = postcard::to_stdvec(v).ok()?;
    s.write_all(&(b.len() as u32).to_le_bytes()).await.ok()?;
    s.write_all(&b).await.ok()
}

async fn get<T: DeserializeOwned>(s: &mut RecvStream) -> Option<T> {
    let mut len = [0; 4];
    s.read_exact(&mut len).await.ok()?;
    let len = u32::from_le_bytes(len) as usize;
    if len > MAX_FRAME {
        return None;
    }
    let mut b = vec![0; len];
    s.read_exact(&mut b).await.ok()?;
    postcard::from_bytes(&b).ok()
}

/// An identity that can be reached through relays only.
async fn relayed() -> Result<Endpoint, String> {
    let quic = QuicTransportConfig::builder().max_idle_timeout(Some(VarInt::from_u32(20_000).into())).build();
    Endpoint::builder(presets::Minimal)
        .secret_key(SecretKey::generate())
        .alpns(vec![DOOR.to_vec()])
        .relay_mode(relay_mode())
        .clear_ip_transports()
        .transport_config(quic)
        .bind()
        .await
        .map_err(|e| e.to_string())
}

// ---------------------------------------------------------------- phone book

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct Note {
    door: EndpointId,
    /// Seconds since 1970.
    at: u64,
    relay: String,
}

fn now() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0)
}

/// The key to a page is public on purpose. It changes every hour, so a page
/// that somebody spoiled for good does not matter for long.
fn page_key(page: u8, hour: u64) -> SigningKey {
    let h = Sha256::new().chain_update(b"nohouse/lobby/v1").chain_update([page]).chain_update(hour.to_le_bytes());
    SigningKey::from_bytes(&h.finalize().into())
}

fn page_of(door: &EndpointId) -> u8 {
    door.as_bytes()[0] % PAGES
}

fn read_notes(b: &[u8]) -> Vec<Note> {
    let v: Vec<Note> = postcard::from_bytes(b).unwrap_or_default();
    v.into_iter().filter(|n| n.at + NOTE_LIFE > now() && n.at < now() + PAGE_LIFE).collect()
}

/// Newest first, one per door.
fn tidy(mut v: Vec<Note>) -> Vec<Note> {
    v.sort_by_key(|n| std::cmp::Reverse(n.at));
    let mut seen = std::collections::HashSet::new();
    v.retain(|n| seen.insert(n.door));
    v
}

fn write_notes(mut v: Vec<Note>) -> Vec<u8> {
    loop {
        let b = postcard::to_stdvec(&v).expect("serializable");
        if b.len() <= PAGE_BYTES || v.pop().is_none() {
            return b;
        }
    }
}

struct Book(AsyncDht);

impl Book {
    async fn open() -> Option<Self> {
        let dht = tokio::task::spawn_blocking(|| {
            let mut b = Dht::builder();
            if let Ok(s) = std::env::var("NOHOUSE_DHT") {
                b.bootstrap(&s.split(',').map(str::trim).filter(|s| !s.is_empty()).collect::<Vec<_>>());
            }
            b.build().ok()
        })
        .await
        .ok()??;
        Some(Book(dht.as_async()))
    }

    async fn ready(&self) -> bool {
        timeout(Duration::from_secs(20), self.0.bootstrapped()).await.unwrap_or(false)
    }

    /// Everything the network remembers of a page. Computers may remember
    /// different versions, and all of them count.
    async fn read(&self, page: u8, hour: u64) -> (Vec<Note>, i64) {
        use futures_lite::StreamExt;
        let key = page_key(page, hour).verifying_key().to_bytes();
        let (mut notes, mut seq) = (vec![], 0);
        let mut items = self.0.get_mutable(&key, None, None);
        let _ = timeout(Duration::from_secs(15), async {
            while let Some(i) = items.next().await {
                seq = seq.max(i.seq());
                notes.extend(read_notes(i.value()));
            }
        })
        .await;
        (tidy(notes), seq)
    }

    async fn write(&self, page: u8, hour: u64, notes: Vec<Note>, after: i64) -> bool {
        let seq = after.saturating_add(1).max(now() as i64 * 1000);
        let item = MutableItem::new(page_key(page, hour), &write_notes(notes), seq, None);
        matches!(timeout(Duration::from_secs(20), self.0.put_mutable(item, None)).await, Ok(Ok(_)))
    }
}

// ---------------------------------------------------------------- the door

/// What the room tells its door. No sign means nobody gets in.
#[derive(Clone, Debug)]
pub struct Behind {
    pub sign: Option<Sign>,
    pub password: String,
    pub addr: EndpointAddr,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Listing {
    Off,
    Working,
    On,
    /// No relay can be reached, or no DHT.
    Blocked,
}

/// Keeps a room in the lobby until dropped.
pub struct Door {
    behind: watch::Sender<Behind>,
    pub listing: watch::Receiver<Listing>,
}

impl Door {
    pub fn open(b: Behind) -> Self {
        let (behind, rx) = watch::channel(b);
        let (tx, listing) = watch::channel(Listing::Working);
        tokio::spawn(tend(rx, tx));
        Door { behind, listing }
    }

    pub fn set(&self, b: Behind) {
        let _ = self.behind.send(b);
    }
}

async fn tend(behind: watch::Receiver<Behind>, tell: watch::Sender<Listing>) {
    let Ok(ep) = relayed().await else {
        let _ = tell.send(Listing::Blocked);
        return;
    };
    let mut gone = behind.clone();
    tokio::select! {
        _ = async { while gone.changed().await.is_ok() {} } => {}
        _ = async { tokio::join!(answer(ep.clone(), behind), advertise(ep.clone(), tell)) } => {}
    }
    ep.close().await; // tells everyone who is looking
}

async fn answer(ep: Endpoint, behind: watch::Receiver<Behind>) {
    let room = Arc::new(Semaphore::new(MAX_VISITORS));
    // One guess at a time, and a wrong one takes a while.
    let guess = Arc::new(Semaphore::new(1));
    while let Some(c) = ep.accept().await {
        let Ok(place) = room.clone().try_acquire_owned() else {
            c.refuse();
            continue;
        };
        let (me, behind, guess) = (ep.id(), behind.clone(), guess.clone());
        tokio::spawn(async move {
            let _place = place;
            let Ok(Ok(c)) = timeout(PATIENCE, c).await else { return };
            while let Ok((mut s, mut r)) = c.accept_bi().await {
                let b = behind.borrow().clone();
                if timeout(PATIENCE * 3, greet(&c, &mut s, &mut r, me, b, &guess)).await.ok().flatten().is_none() {
                    break;
                }
                let _ = s.finish();
            }
            c.close(VarInt::from_u32(0), b"");
        });
    }
}

async fn greet(c: &Connection, s: &mut SendStream, r: &mut RecvStream, me: EndpointId, b: Behind, guess: &Semaphore) -> Option<()> {
    let ask: Ask = get(r).await?;
    let Some(sign) = b.sign else { return put(s, &Answer::Closed).await };
    match ask {
        Ask::Look => put(s, &Answer::Sign(sign)).await,
        Ask::Knock(_) if sign.players >= sign.seats => put(s, &Answer::Closed).await,
        Ask::Knock(_) if !sign.locked => put(s, &Answer::Open(b.addr)).await,
        Ask::Knock(share) => {
            let side = Side::new(&b.password, me.as_bytes(), c.remote_id().as_bytes());
            put(s, &Answer::Prove(side.share)).await?;
            let Ask::Proof(tag) = get(r).await? else { return None };
            let _one = guess.acquire().await.ok()?;
            if side.tag(&share, &side.share)? == tag {
                return put(s, &Answer::Open(b.addr)).await;
            }
            sleep(Duration::from_secs(1)).await;
            put(s, &Answer::Wrong).await
        }
        Ask::Proof(_) => None,
    }
}

/// Keeps the note in the phone book fresh.
async fn advertise(ep: Endpoint, tell: watch::Sender<Listing>) {
    let say = |l: Listing| tell.send_if_modified(|x| std::mem::replace(x, l) != l);
    let mut book = None;
    let mut failed = 0;
    loop {
        if timeout(PATIENCE, ep.online()).await.is_err() {
            say(Listing::Blocked);
            continue;
        }
        if book.is_none() {
            book = Book::open().await;
        }
        let relay = ep.watch_addr().get().relay_urls().next().map(|u| u.to_string());
        let (Some(b), Some(relay)) = (&book, relay) else {
            say(Listing::Blocked);
            sleep(Duration::from_secs(5)).await;
            continue;
        };
        let ok = b.ready().await && {
            let (page, hour) = (page_of(&ep.id()), now() / PAGE_LIFE);
            let (mut notes, seq) = b.read(page, hour).await;
            let there = notes.iter().any(|n| n.door == ep.id() && n.relay == relay && n.at + NOTE_FRESH > now());
            there || {
                notes.push(Note { door: ep.id(), at: now(), relay });
                b.write(page, hour, tidy(notes), seq).await
            }
        };
        if ok {
            failed = 0;
            say(Listing::On);
            // Soon look whether someone else wrote over it.
            sleep(Duration::from_millis(15_000 + rand::random::<u64>() % 10_000)).await;
        } else {
            failed += 1;
            book = None;
            if failed > 1 {
                say(Listing::Blocked);
            }
            sleep(Duration::from_secs(3)).await;
        }
    }
}

// ---------------------------------------------------------------- browsing

#[derive(Clone, Debug, Serialize)]
pub struct Found {
    /// Names the room in `Lobby::knock`.
    pub id: String,
    /// The room runs a version of the game that this one cannot join.
    pub other_version: bool,
    #[serde(flatten)]
    pub sign: Sign,
}

#[derive(Clone, Debug, Serialize)]
#[serde(tag = "ev", rename_all = "snake_case")]
pub enum Seen {
    /// The whole list, whenever it changes. `searched` turns true after the
    /// first look through the phone book.
    Rooms { rooms: Vec<Found>, searched: bool },
    /// The phone book or the relays cannot be reached from here.
    Blocked,
    /// The door opened. `code` is an ordinary invite.
    Open { code: String },
    /// "password", "closed" or "unreachable".
    Shut { why: &'static str },
}

/// Handle held by the game client. Dropping it stops looking.
pub struct Lobby {
    knock: mpsc::UnboundedSender<(String, String)>,
    seen: std_mpsc::Receiver<Seen>,
}

impl Lobby {
    pub fn open() -> Self {
        let (knock, knocks) = mpsc::unbounded_channel();
        let (tx, seen) = std_mpsc::channel();
        std::thread::spawn(move || {
            if let Ok(rt) = tokio::runtime::Builder::new_multi_thread().worker_threads(2).enable_all().build() {
                rt.block_on(browse(knocks, tx));
                rt.shutdown_background();
            }
        });
        Lobby { knock, seen }
    }

    pub fn knock(&self, id: &str, password: &str) {
        let _ = self.knock.send((id.into(), password.into()));
    }

    pub fn poll(&self) -> Vec<Seen> {
        self.seen.try_iter().collect()
    }
}

enum Word {
    Notes(Vec<Note>),
    Searched,
    Blocked,
    Sign(EndpointId, Sign),
    /// Nobody there, or not letting anybody in.
    Gone(EndpointId),
}

async fn browse(mut knocks: mpsc::UnboundedReceiver<(String, String)>, tell: std_mpsc::Sender<Seen>) {
    let Ok(ep) = relayed().await else {
        let _ = tell.send(Seen::Blocked);
        return;
    };
    let (tx, mut words) = mpsc::channel(256);
    tokio::spawn(search(ep.clone(), tx.clone()));
    let mut doors: HashMap<EndpointId, EndpointAddr> = HashMap::new();
    // When a door that did not answer may be tried again.
    let mut quiet: HashMap<EndpointId, Instant> = HashMap::new();
    let mut signs: HashMap<EndpointId, Sign> = HashMap::new();
    let mut searched = false;
    loop {
        tokio::select! {
            k = knocks.recv() => {
                // The game has stopped looking.
                let Some((id, password)) = k else { break };
                let at = doors.iter().find(|d| d.0.to_string() == id).map(|d| d.1.clone());
                let (ep, tell) = (ep.clone(), tell.clone());
                tokio::spawn(async move {
                    let r = match at {
                        Some(at) => timeout(PATIENCE * 2, knock(&ep, at, &password)).await.ok().flatten().unwrap_or(Err("unreachable")),
                        None => Err("closed"),
                    };
                    let _ = tell.send(match r {
                        Ok(a) => Seen::Open { code: crate::net::write_code(&a) },
                        Err(why) => Seen::Shut { why },
                    });
                });
            }
            Some(w) = words.recv() => {
                let before = (signs.clone(), searched);
                match w {
                    Word::Notes(v) => for n in v {
                        let Ok(relay) = n.relay.parse::<RelayUrl>() else { continue };
                        let wait = quiet.get(&n.door).is_some_and(|t| *t > Instant::now());
                        if wait || doors.contains_key(&n.door) || doors.len() >= MAX_ROOMS {
                            continue;
                        }
                        let at = EndpointAddr::new(n.door).with_relay_url(relay);
                        doors.insert(n.door, at.clone());
                        tokio::spawn(watch_door(ep.clone(), at, tx.clone()));
                    },
                    Word::Sign(id, s) => drop(signs.insert(id, s)),
                    Word::Gone(id) => {
                        signs.remove(&id);
                        doors.remove(&id);
                        quiet.retain(|_, t| *t > Instant::now());
                        quiet.insert(id, Instant::now() + Duration::from_secs(20));
                    }
                    Word::Searched => searched = true,
                    Word::Blocked => drop(tell.send(Seen::Blocked)),
                }
                if before == (signs.clone(), searched) {
                    continue;
                }
                let mut rooms: Vec<Found> = signs
                    .iter()
                    .filter(|(_, s)| s.players < s.seats)
                    .map(|(id, s)| Found { id: id.to_string(), other_version: s.version != VERSION, sign: s.clone() })
                    .collect();
                rooms.sort_by(|a, b| (a.other_version, a.sign.locked, b.sign.players, &a.id).cmp(&(b.other_version, b.sign.locked, a.sign.players, &b.id)));
                let _ = tell.send(Seen::Rooms { rooms, searched });
            }
        }
    }
    let _ = timeout(Duration::from_secs(1), ep.close()).await;
}

async fn search(ep: Endpoint, tx: mpsc::Sender<Word>) {
    loop {
        let online = timeout(PATIENCE, ep.online()).await.is_ok();
        let book = Book::open().await;
        match book {
            Some(b) if online && b.ready().await => {
                while !tx.is_closed() {
                    // Clocks differ, and so may the idea of which hour it is.
                    let (hour, past) = (now() / PAGE_LIFE, now() % PAGE_LIFE);
                    let near = if past < PAGE_LIFE / 2 { hour - 1 } else { hour + 1 };
                    let look = |p, h| {
                        let (b, tx) = (&b, &tx);
                        async move { drop(tx.send(Word::Notes(b.read(p, h).await.0)).await) }
                    };
                    for h in [hour, near] {
                        tokio::join!(look(0, h), look(1, h), look(2, h), look(3, h));
                    }
                    let _ = tx.send(Word::Searched).await;
                    sleep(Duration::from_secs(8)).await;
                }
                return;
            }
            _ => {
                if tx.send(Word::Blocked).await.is_err() {
                    return;
                }
            }
        }
        sleep(Duration::from_secs(5)).await;
    }
}
const _: () = assert!(PAGES == 4);

fn wash(mut s: Sign) -> Sign {
    s.title = clean(&s.title, TITLE_MAX);
    s.host = crate::net::clean_name(&s.host);
    s.seats = s.seats.min(crate::net::SEATS as u8);
    s
}

async fn look(c: &Connection) -> Option<Sign> {
    let (mut s, mut r) = c.open_bi().await.ok()?;
    put(&mut s, &Ask::Look).await?;
    match get(&mut r).await? {
        Answer::Sign(s) => Some(wash(s)),
        _ => None,
    }
}

/// Asks a door again and again for as long as it answers.
async fn watch_door(ep: Endpoint, at: EndpointAddr, tx: mpsc::Sender<Word>) {
    let id = at.id;
    if let Ok(Ok(c)) = timeout(PATIENCE, ep.connect(at, DOOR)).await {
        while let Ok(Some(s)) = timeout(PATIENCE, look(&c)).await {
            if tx.send(Word::Sign(id, s)).await.is_err() {
                break;
            }
            sleep(Duration::from_secs(4)).await;
        }
        c.close(VarInt::from_u32(0), b"");
    }
    let _ = tx.send(Word::Gone(id)).await;
}

async fn knock(ep: &Endpoint, at: EndpointAddr, password: &str) -> Option<Result<EndpointAddr, &'static str>> {
    let door = at.id;
    let c = ep.connect(at, DOOR).await.ok()?;
    let side = Side::new(password, door.as_bytes(), ep.id().as_bytes());
    let (mut s, mut r) = c.open_bi().await.ok()?;
    put(&mut s, &Ask::Knock(side.share)).await?;
    let mut a = get(&mut r).await?;
    if let Answer::Prove(share) = a {
        put(&mut s, &Ask::Proof(side.tag(&side.share, &share)?)).await?;
        a = get(&mut r).await?;
    }
    c.close(VarInt::from_u32(0), b"");
    Some(match a {
        Answer::Open(a) => Ok(a),
        Answer::Wrong => Err("password"),
        _ => Err("closed"),
    })
}

/// The sign for a room.
pub fn sign(title: &str, host: &Face, players: usize, bots: usize, locked: bool, r: &Rules) -> Sign {
    wash(Sign {
        version: VERSION,
        title: title.into(),
        host: host.name.clone(),
        look: host.look,
        players: players as u8,
        bots: bots as u8,
        seats: crate::net::SEATS as u8,
        locked,
        stack: r.stack,
        bb: r.bb,
        raise_every: r.raise_every,
        short: r.short,
        scene: r.scene,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_page_holds_the_newest_notes() {
        let t = now();
        let v: Vec<Note> = (0..30).map(|i| Note { door: SecretKey::generate().public(), at: t - i, relay: "https://use1-1.relay.n0.iroh.link./".into() }).collect();
        let b = write_notes(tidy(v.iter().rev().cloned().chain(v[..3].to_vec()).collect()));
        let back = read_notes(&b);
        println!("{} notes in {} bytes", back.len(), b.len());
        assert!(b.len() <= PAGE_BYTES && back.len() >= 12);
        assert_eq!(back, v[..back.len()]);
        assert!(read_notes(b"rubbish that is not a page").is_empty());
        let old = write_notes(vec![Note { at: t - NOTE_LIFE - 5, ..v[0].clone() }, Note { at: t * 3, ..v[1].clone() }]);
        assert!(read_notes(&old).is_empty());
    }
}
