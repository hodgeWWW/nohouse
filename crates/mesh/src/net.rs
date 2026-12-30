//! Finding each other and staying connected.
//!
//! One player opens a room and passes the invite code to friends. During the
//! lobby everyone is connected to that player; when the match begins, every
//! player connects to every other and the room's owner is a player like any
//! other. Connections are QUIC with keys pinned to each player, direct where
//! the routers allow it. If they do not, the traffic goes through a public
//! relay run by n0 (iroh), which sees only encrypted packets.

use crate::lobby::{self, Behind, Door, Listing};
use crate::table::{Frame, News, Table};
use data_encoding::BASE64URL_NOPAD as B64;
use iroh::endpoint::{presets, Connection, QuicTransportConfig, RecvStream, SendStream, VarInt};
use iroh::{Endpoint, EndpointAddr, EndpointId, RelayMode, SecretKey};
use poker_core::bot::{decide, Style, STYLES};
use poker_core::hand::Action;
use poker_core::table::{Event, Rules};
use rand::Rng;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::sync::atomic::{AtomicBool, Ordering::Relaxed};
use std::sync::mpsc as std_mpsc;
use std::time::{Duration, Instant};
use tokio::sync::mpsc;

const ALPN: &[u8] = b"nohouse/1";
/// Everyone in a room must run rules and messages that match exactly.
pub(crate) const VERSION: u32 = 6;
const PREFIX: &str = "NH1-";
pub const SEATS: usize = 6;
const MAX_FRAME: usize = 32 * 1024;
const NAME_MAX: usize = 16;

#[derive(Clone, Debug, Serialize, Deserialize)]
struct Player {
    addr: EndpointAddr,
    name: String,
    look: u8,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
enum Wire {
    Hello { version: u32, player: Player },
    Sorry(String),
    /// The third part names the players run by the host's computer.
    Roster(Vec<Player>, Rules, Vec<EndpointId>),
    /// The match is on. Connect to everybody.
    Begin(Vec<Player>, Rules, [u8; 32]),
    /// My share of the id of the match with this seed.
    Nonce { seed: [u8; 32], mine: [u8; 32] },
    Table(Frame),
    /// Where this player is looking: turn and tilt of the head in 1/40 radian.
    /// Only for show, so it is neither signed nor resent.
    Look(i8, i8),
}

#[derive(Debug)]
pub enum Cmd {
    Rules(Rules),
    Begin,
    /// Show the room in the public lobby, or stop showing it.
    Public(Option<Public>),
    /// Send away the player in this place of the lobby.
    Kick(usize),
    NextHand,
    Act(Action),
    Emote(u8),
    /// Something for the dealer.
    Tip,
    Look(f32, f32),
    /// Host only: seat a computer player.
    Bot { name: String, look: u8 },
    Leave,
}

#[derive(Clone, Debug)]
pub struct Public {
    pub title: String,
    /// Empty for a room open to everyone.
    pub password: String,
}

#[derive(Clone, Debug, Serialize)]
pub struct Face {
    pub name: String,
    pub look: u8,
    /// Played by the host's computer, which therefore knows its cards.
    pub bot: bool,
}

/// Everything the game client hears about a room.
#[derive(Clone, Debug, Serialize)]
#[serde(tag = "ev", rename_all = "snake_case")]
pub enum Say {
    /// Pass this on to friends. `online` is false if only the local network
    /// is reachable.
    Invite { code: String, online: bool },
    Lobby { me: usize, players: Vec<Face>, rules: Rules },
    /// `turn` moves everybody that many chairs on, the same for all, so that
    /// nobody always sits in the same place of the room.
    Begin { me: usize, players: Vec<Face>, rules: Rules, turn: u8 },
    /// The room's owner is gone; this player can start the next match.
    Host { seat: usize },
    /// Whether strangers can find the room in the public lobby.
    Listing { state: Listing },
    Look { seat: usize, yaw: f32, pitch: f32 },
    /// The room is closed.
    Failed { why: &'static str, detail: String },
    #[serde(untagged)]
    Match(News),
}

/// Handle held by the game client. Dropping it leaves the room.
pub struct Room {
    cmd: mpsc::UnboundedSender<Cmd>,
    say: std_mpsc::Receiver<Say>,
    done: std_mpsc::Receiver<()>,
}

/// Text from strangers: one line of ordinary characters. Drops the invisible
/// ones that turn text around or pile up on the lines above.
pub fn clean(s: &str, max: usize) -> String {
    let odd = |c: char| c.is_control() || matches!(c as u32, 0x300..=0x36f | 0x200b..=0x200f | 0x2028..=0x202e | 0x2060..=0x206f | 0xfeff | 0xfff0..=0xffff | 0xe0000..);
    s.chars().filter(|c| !odd(*c)).collect::<String>().trim().chars().take(max).collect()
}

pub fn clean_name(s: &str) -> String {
    let s = clean(s, NAME_MAX);
    if s.is_empty() { "Player".into() } else { s }
}

pub(crate) fn write_code(a: &EndpointAddr) -> String {
    format!("{PREFIX}{}", B64.encode(&postcard::to_stdvec(a).expect("serializable")))
}

/// The public relays, or those named in the environment for people who run
/// their own.
pub(crate) fn relay_mode() -> RelayMode {
    let own: Vec<_> = std::env::var("NOHOUSE_RELAY").unwrap_or_default().split(',').filter_map(|u| u.trim().parse().ok()).collect();
    if own.is_empty() { iroh::endpoint::default_relay_mode() } else { RelayMode::custom(own) }
}

pub fn read_code(code: &str) -> Option<EndpointAddr> {
    let code: String = code.chars().filter(|c| !c.is_whitespace()).collect();
    postcard::from_bytes(&B64.decode(code.strip_prefix(PREFIX)?.as_bytes()).ok()?).ok()
}

impl Room {
    pub fn host(name: &str, look: u8, rules: Rules) -> Self {
        Self::open(name, look, None, rules)
    }

    /// `None` if the code is not an invite at all.
    pub fn join(code: &str, name: &str, look: u8) -> Option<Self> {
        Some(Self::open(name, look, Some(read_code(code)?), Rules { stack: 1000, bb: 20, raise_every: 6, short: false, scene: 0 }))
    }

    fn open(name: &str, look: u8, host: Option<EndpointAddr>, rules: Rules) -> Self {
        let (cmd, cmds) = mpsc::unbounded_channel();
        let (say_tx, say) = std_mpsc::channel();
        let (done_tx, done) = std_mpsc::channel();
        let name = clean_name(name);
        std::thread::spawn(move || {
            let _done = done_tx;
            let rt = tokio::runtime::Builder::new_multi_thread().worker_threads(3).enable_all().build();
            let out = say_tx.clone();
            let end = match rt {
                Ok(rt) => rt.block_on(run(Who { name, look, key: SecretKey::generate(), style: None }, host, rules, cmds, say_tx)),
                Err(e) => Err(("no_network", e.to_string())),
            };
            if let Err((why, detail)) = end {
                let _ = out.send(Say::Failed { why, detail });
            }
        });
        Room { cmd, say, done }
    }

    pub fn send(&self, c: Cmd) {
        let _ = self.cmd.send(c);
    }

    pub fn poll(&self) -> Vec<Say> {
        self.say.try_iter().collect()
    }

    /// Leaves and waits a moment, so the goodbye gets out.
    pub fn close(self) {
        self.send(Cmd::Leave);
        let _ = self.done.recv_timeout(Duration::from_secs(3));
    }
}

/// Who is sitting at this end.
struct Who {
    name: String,
    look: u8,
    key: SecretKey,
    /// Set for a computer player.
    style: Option<Style>,
}

/// A computer player in the host's room. To everybody else it is a player like
/// any other, with its own keys and its own copy of the game.
struct Bot {
    id: EndpointId,
    /// Dropping it makes the bot leave.
    _cmd: mpsc::UnboundedSender<Cmd>,
    task: tokio::task::JoinHandle<()>,
}

fn run_bot(who: Who, host: EndpointAddr, rules: Rules, cmds: mpsc::UnboundedReceiver<Cmd>) -> std::pin::Pin<Box<dyn std::future::Future<Output = ()> + Send>> {
    let (say, _) = std_mpsc::channel(); // nobody listens
    Box::pin(async move { drop(run(who, Some(host), rules, cmds, say).await) })
}

type End = Result<(), (&'static str, String)>;

enum Net {
    Up(EndpointId, Connection, mpsc::Sender<Wire>),
    Msg(EndpointId, usize, Wire),
    /// The connection with this number is gone.
    Down(EndpointId, usize),
    Unreachable(EndpointId),
}

struct Link {
    id: EndpointId,
    conn: Connection,
    tx: mpsc::Sender<Wire>,
}

async fn write(mut s: SendStream, mut rx: mpsc::Receiver<Wire>) {
    while let Some(w) = rx.recv().await {
        let b = postcard::to_stdvec(&w).expect("serializable");
        if s.write_all(&(b.len() as u32).to_le_bytes()).await.is_err() || s.write_all(&b).await.is_err() {
            return;
        }
    }
    let _ = s.finish();
    let _ = s.stopped().await;
}

async fn read(mut s: RecvStream, id: EndpointId, no: usize, tx: &mpsc::Sender<Net>) -> Option<()> {
    loop {
        let mut len = [0; 4];
        s.read_exact(&mut len).await.ok()?;
        let len = u32::from_le_bytes(len) as usize;
        if len > MAX_FRAME {
            return None;
        }
        let mut b = vec![0; len];
        s.read_exact(&mut b).await.ok()?;
        tx.send(Net::Msg(id, no, postcard::from_bytes(&b).ok()?)).await.ok()?;
    }
}

/// Runs one connection until it breaks.
async fn tend(conn: Connection, tx: mpsc::Sender<Net>) -> Option<()> {
    let (id, no) = (conn.remote_id(), conn.stable_id());
    let (out, rx) = mpsc::channel(1024);
    let s = conn.open_uni().await.ok()?;
    tokio::spawn(write(s, rx));
    tx.send(Net::Up(id, conn.clone(), out)).await.ok()?;
    if let Ok(s) = conn.accept_uni().await {
        read(s, id, no, &tx).await;
    }
    conn.close(VarInt::from_u32(0), b"");
    tx.send(Net::Down(id, no)).await.ok()
}

/// Keeps a connection to one player up for as long as the room exists.
async fn dial(ep: Endpoint, to: EndpointAddr, tx: mpsc::Sender<Net>, keep: bool) {
    let mut wait = 1;
    for tries in 0.. {
        let up = tokio::time::timeout(Duration::from_secs(12), ep.connect(to.clone(), ALPN)).await;
        if let Ok(Ok(c)) = up {
            wait = 1;
            if tend(c, tx.clone()).await.is_none() || !keep {
                return;
            }
        } else if !keep && tries >= 1 {
            let _ = tx.send(Net::Unreachable(to.id)).await;
            return;
        }
        if ep.is_closed() || tx.is_closed() {
            return;
        }
        tokio::time::sleep(Duration::from_secs(wait)).await;
        wait = (wait * 2).min(8);
    }
}

struct Match {
    me: usize,
    players: Vec<Player>,
    rules: Rules,
    seed: [u8; 32],
    nonces: Vec<Option<[u8; 32]>>,
    table: Option<Table>,
    since: Instant,
}

struct Hall {
    ep: Endpoint,
    me: Player,
    hosting: bool,
    host: Option<EndpointAddr>,
    rules: Rules,
    /// Lobby order; the host is first. Only the host's copy counts.
    players: Vec<Player>,
    links: Vec<Link>,
    game: Option<Match>,
    say: std_mpsc::Sender<Say>,
    net: mpsc::Sender<Net>,
    start: Instant,
    code: String,
    /// Shares that got here before the host's signal to begin.
    early: Vec<(EndpointId, [u8; 32], [u8; 32])>,
    /// The host's call for another round, if it came before my match was done.
    /// Not acted on sooner, or a losing host could wipe a match away.
    queued: Option<(Vec<Player>, Rules, [u8; 32])>,
    /// Players this side keeps calling.
    calling: Vec<EndpointId>,
    /// Whose connection broke, and when.
    lost: Vec<(EndpointId, Instant)>,
    /// The place of whoever may start the next match: the owner, or if gone the
    /// first person after.
    boss: usize,
    /// Sent away by the host.
    kicked: Vec<EndpointId>,
    bots: Vec<Bot>,
    /// Known bots, by the host's word.
    bot_ids: Vec<EndpointId>,
    /// Set if this end is a bot itself.
    brain: Option<Brain>,
    public: Option<Public>,
    door: Option<Door>,
    listing: Listing,
}

/// Where others can reach this player. Some systems will not list their network
/// addresses; then ask which one would be used to go out. Nothing is sent.
fn address(ep: &Endpoint) -> EndpointAddr {
    let mut a = ep.addr();
    if a.ip_addrs().next().is_none() {
        let port = ep.bound_sockets().iter().find(|s| s.is_ipv4()).map(|s| s.port());
        let ip = std::net::UdpSocket::bind("0.0.0.0:0").and_then(|s| s.connect("192.0.2.1:9").and_then(|_| s.local_addr())).map(|s| s.ip());
        if let (Some(port), Ok(ip)) = (port, ip) {
            a = a.with_ip_addr((ip, port).into());
        }
    }
    a
}

fn sane(r: &Rules) -> bool {
    (2..=1_000_000).contains(&r.bb) && (r.bb..=1_000_000_000).contains(&r.stack)
}

fn faces(p: &[Player], bots: &[EndpointId]) -> Vec<Face> {
    p.iter().map(|p| Face { name: p.name.clone(), look: p.look, bot: bots.contains(&p.addr.id) }).collect()
}

/// Makes bots answer at once. For tests.
pub static HASTY_BOTS: AtomicBool = AtomicBool::new(false);

/// Plays for a bot.
struct Brain {
    style: Style,
    /// When to act, once it is this bot's turn.
    act_at: Option<Instant>,
    /// Something to say, and when.
    say: Option<(Instant, u8)>,
    /// Won a good pot and remembers the dealer, and when.
    tip: Option<Instant>,
}

impl Brain {
    fn after(lo: f32, hi: f32) -> Instant {
        let s = if HASTY_BOTS.load(Relaxed) { 0.0 } else { rand::thread_rng().gen_range(lo..hi) };
        Instant::now() + Duration::from_secs_f32(s)
    }

    fn hear(&mut self, me: usize, n: &News) {
        let mut rng = rand::thread_rng();
        if matches!(n, News::Game(Event::Pot { winners, .. }) if winners.iter().any(|w| w.0 == me)) && rng.gen_bool(0.2) {
            self.tip = Some(Self::after(1.0, 2.0));
        }
        // The numbers are places on the wheel of things to say; each has
        // three wordings, eight apart.
        let (chance, lines): (f64, &[u8]) = match n {
            News::Game(Event::Pot { winners, .. }) if winners.iter().any(|w| w.0 == me) => (0.25, &[4, 8, 7]),
            News::Game(Event::Bet { all_in: true, seat, .. }) if *seat != me => (0.3, &[1, 6, 5]),
            News::Game(Event::Bet { kind: "raise", seat, .. }) if *seat != me => (0.08, &[1, 5]),
            News::Emote { id, .. } if *id != crate::table::TIP => (0.2, &[4, 6, 7, 5]),
            _ => return,
        };
        if self.say.is_none() && rng.gen_bool(chance) {
            self.say = Some((Self::after(1.5, 4.0), lines[rng.gen_range(0..lines.len())] + 8 * rng.gen_range(0..3)));
        }
    }

    fn think(&mut self, t: &mut Table, now: f64) {
        if t.over {
            return;
        }
        if self.tip.take_if(|t| *t <= Instant::now()).is_some() {
            t.tip();
        }
        if t.node().can_start() {
            t.start_hand(now);
        }
        if !t.node().my_turn() {
            self.act_at = None;
        } else {
            let g = &t.node().game;
            let h = g.hand.as_ref().expect("a hand is on");
            // The first move of a hand waits for the cards to be dealt on screen.
            let deal = if h.board.is_empty() { 1.5 } else { 0.0 };
            if *self.act_at.get_or_insert_with(|| Self::after(1.6 + deal, 4.5 + deal)) <= Instant::now() {
                self.act_at = None;
                if let Some(hole) = t.node().hole() {
                    let a = decide(h, hole, self.style, g.rules.blinds(g.hand_no).1, &mut rand::thread_rng());
                    t.act(a, now);
                }
            }
        }
        if let Some((_, id)) = self.say.take_if(|s| s.0 <= Instant::now()) {
            t.emote(id);
        }
    }
}

async fn run(who: Who, host: Option<EndpointAddr>, rules: Rules, mut cmds: mpsc::UnboundedReceiver<Cmd>, say: std_mpsc::Sender<Say>) -> End {
    let Who { name, look, key, style } = who;
    let quic = QuicTransportConfig::builder().max_idle_timeout(Some(VarInt::from_u32(12_000).into())).build();
    let ep = Endpoint::builder(presets::N0)
        .secret_key(key) // a new identity for every room
        .alpns(vec![ALPN.to_vec()])
        .relay_mode(relay_mode())
        .transport_config(quic)
        .bind()
        .await
        .map_err(|e| ("no_network", e.to_string()))?;
    let (net, mut heard) = mpsc::channel(256);
    let me = Player { addr: address(&ep), name, look };
    let mut h = Hall {
        ep: ep.clone(), hosting: host.is_none(), players: vec![me.clone()], me, host, rules, links: vec![], game: None,
        say, net: net.clone(), start: Instant::now(), code: String::new(), early: vec![], queued: None, calling: vec![], lost: vec![], boss: 0,
        kicked: vec![], bots: vec![], bot_ids: vec![], brain: style.map(|style| Brain { style, act_at: None, say: None, tip: None }), public: None, door: None, listing: Listing::Off,
    };
    let door = tokio::spawn({
        let (ep, net) = (ep.clone(), net.clone());
        async move {
            while let Some(c) = ep.accept().await {
                let net = net.clone();
                tokio::spawn(async move {
                    if let Ok(Ok(c)) = tokio::time::timeout(Duration::from_secs(12), c).await {
                        tend(c, net).await;
                    }
                });
            }
        }
    });
    if let Some(host) = h.host.clone() {
        // Friends elsewhere need to know how to reach us once the match begins.
        let _ = tokio::time::timeout(Duration::from_secs(5), ep.online()).await;
        h.me.addr = address(&ep);
        tokio::spawn(dial(ep.clone(), host, net.clone(), false));
    } else {
        h.lobby();
    }
    let mut beat = tokio::time::interval(Duration::from_millis(200));
    let end = loop {
        let r = tokio::select! {
            c = cmds.recv() => match c {
                None | Some(Cmd::Leave) => {
                    if let Some(t) = h.game.as_mut().and_then(|g| g.table.as_mut()) {
                        t.quit();
                    }
                    h.pass_on();
                    break Ok(());
                }
                Some(c) => h.command(c),
            },
            Some(n) = heard.recv() => h.hear(n),
            _ = beat.tick() => h.beat(),
        };
        if r.is_err() {
            break r;
        }
        h.pass_on();
    };
    h.door = None;
    let bots: Vec<_> = h.bots.drain(..).map(|b| b.task).collect(); // they say goodbye too
    // Let the last words out before hanging up.
    let waits: Vec<_> = h.links.drain(..).map(|l| l.conn).collect();
    let _ = tokio::time::timeout(Duration::from_millis(1500), async {
        for c in waits {
            c.closed().await;
        }
    })
    .await;
    let _ = tokio::time::timeout(Duration::from_millis(1200), async {
        for b in bots {
            let _ = b.await;
        }
    })
    .await;
    door.abort();
    let _ = tokio::time::timeout(Duration::from_secs(1), ep.close()).await;
    end
}

impl Hall {
    fn now(&self) -> f64 {
        self.start.elapsed().as_secs_f64()
    }

    fn tell(&self, s: Say) {
        let _ = self.say.send(s);
    }

    fn send(&self, id: EndpointId, w: Wire) {
        if let Some(l) = self.links.iter().find(|l| l.id == id) {
            // A full queue means a dying link. The table resends what is lost.
            let _ = l.tx.try_send(w);
        }
    }

    fn lobby(&self) {
        let me = self.players.iter().position(|p| p.addr.id == self.ep.id()).unwrap_or(0);
        self.tell(Say::Lobby { me, players: faces(&self.players, &self.bot_ids), rules: self.rules });
        if self.hosting {
            for p in &self.players[1..] {
                self.send(p.addr.id, Wire::Roster(self.players.clone(), self.rules, self.bot_ids.clone()));
            }
        }
    }

    /// Keeps the sign on the door to the public lobby up to date.
    fn show(&mut self) {
        match &self.public {
            Some(p) if self.game.is_none() => {
                let sign = lobby::sign(&p.title, &faces(&self.players[..1], &[])[0], self.players.len(), self.players.iter().filter(|p| self.bot_ids.contains(&p.addr.id)).count(), !p.password.is_empty(), &self.rules);
                let b = Behind { sign: Some(sign), password: p.password.clone(), addr: address(&self.ep) };
                match &self.door {
                    Some(d) => d.set(b),
                    None => self.door = Some(Door::open(b)),
                }
            }
            _ => self.door = None,
        }
        let state = self.door.as_ref().map_or(Listing::Off, |d| *d.listing.borrow());
        if state != self.listing {
            self.listing = state;
            self.tell(Say::Listing { state });
        }
    }

    fn command(&mut self, c: Cmd) -> End {
        let now = self.now();
        if let (Cmd::Look(yaw, pitch), Some(g)) = (&c, &self.game) {
            let w = |x: &f32| (x * 40.0).clamp(-127.0, 127.0) as i8;
            for p in g.players.iter().filter(|p| !self.bot_ids.contains(&p.addr.id)) {
                self.send(p.addr.id, Wire::Look(w(yaw), w(pitch)));
            }
            return Ok(());
        }
        if let Some(t) = self.game.as_mut().and_then(|g| g.table.as_mut()) {
            match c {
                Cmd::NextHand => t.start_hand(now),
                Cmd::Act(a) => drop(t.act(a, now)),
                Cmd::Emote(e) => t.emote(e),
                Cmd::Tip => drop(t.tip()),
                _ => {}
            }
        }
        if self.hosting && self.open() {
            match c {
                Cmd::Rules(r) => {
                    self.rules = r;
                    self.lobby();
                }
                Cmd::Public(p) => {
                    self.public = p.filter(|_| self.game.is_none());
                    self.show();
                }
                Cmd::Bot { name, look } if self.game.is_none() && self.players.len() + self.arriving() < SEATS => {
                    let (key, (cmd, cmds)) = (SecretKey::generate(), mpsc::unbounded_channel());
                    let id = key.public();
                    let style = STYLES[rand::thread_rng().gen_range(0..STYLES.len())];
                    let who = Who { name: clean_name(&name), look, key, style: Some(style) };
                    let task = tokio::spawn(run_bot(who, address(&self.ep), self.rules, cmds));
                    self.bot_ids.push(id);
                    self.bots.push(Bot { id, _cmd: cmd, task });
                }
                Cmd::Kick(i) if i > 0 && i < self.players.len() && self.game.is_none() => {
                    let id = self.players.remove(i).addr.id;
                    self.bots.retain(|b| b.id != id);
                    self.kicked.push(id);
                    self.send(id, Wire::Sorry("kicked".into()));
                    self.lobby();
                }
                Cmd::Begin => {
                    // For another round, only those still here.
                    let (links, me) = (&self.links, self.ep.id());
                    self.players.retain(|p| p.addr.id == me || links.iter().any(|l| l.id == p.addr.id));
                    if self.players.len() < 2 {
                        self.lobby();
                        return Ok(());
                    }
                    self.players[0].addr = address(&self.ep);
                    let seed = rand::random();
                    for p in &self.players[1..] {
                        self.send(p.addr.id, Wire::Begin(self.players.clone(), self.rules, seed));
                    }
                    return self.begin(self.players.clone(), self.rules, seed);
                }
                _ => {}
            }
        }
        Ok(())
    }

    /// Bots that have not sat down yet.
    fn arriving(&self) -> usize {
        self.bots.iter().filter(|b| !self.players.iter().any(|p| p.addr.id == b.id)).count()
    }

    /// No match is running.
    fn open(&self) -> bool {
        self.game.as_ref().is_none_or(|g| g.table.as_ref().is_some_and(|t| t.over || t.node().game.over))
    }

    fn begin_queued(&mut self) -> End {
        match self.queued.take_if(|_| self.game.as_ref().is_none_or(|g| g.table.as_ref().is_some_and(|t| t.over || t.node().game.over))) {
            Some((p, rules, seed)) => self.begin(p, rules, seed),
            None => Ok(()),
        }
    }

    fn begin(&mut self, players: Vec<Player>, rules: Rules, seed: [u8; 32]) -> End {
        let Some(me) = players.iter().position(|p| p.addr.id == self.ep.id()) else {
            return Err(("closed", "not on the list".into()));
        };
        let n = players.len();
        let mut nonces = vec![None; n];
        let mine = rand::random();
        nonces[me] = Some(mine);
        for (id, _, n) in self.early.drain(..).filter(|e| e.1 == seed) {
            if let Some(i) = players.iter().position(|p| p.addr.id == id) {
                nonces[i].get_or_insert(n);
            }
        }
        // Everyone calls those seated before them. The link to the host is up.
        for p in players.iter().filter(|p| p.addr.id != self.ep.id()) {
            self.send(p.addr.id, Wire::Nonce { seed, mine });
        }
        for p in &players[..me] {
            if self.calling.contains(&p.addr.id) {
                continue;
            }
            self.calling.push(p.addr.id);
            let (ep, net, addr) = (self.ep.clone(), self.net.clone(), p.addr.clone());
            let up = self.links.iter().find(|l| l.id == p.addr.id).map(|l| l.conn.clone());
            tokio::spawn(async move {
                if let Some(c) = up {
                    c.closed().await;
                }
                dial(ep, addr, net, true).await;
            });
        }
        self.links.retain(|l| players.iter().any(|p| p.addr.id == l.id));
        self.players = players.clone();
        self.door = None;
        self.boss = 0;
        self.game = Some(Match { me, players, rules, seed, nonces, table: None, since: Instant::now() });
        self.seat();
        Ok(())
    }

    /// Opens the table once everyone's share of its id is in.
    fn seat(&mut self) {
        let now = self.now();
        let Some(g) = &mut self.game else { return };
        let (None, Some(nonces)) = (&g.table, g.nonces.iter().copied().collect::<Option<Vec<_>>>()) else { return };
        let mut h = Sha256::new().chain_update(b"nohouse/table/v1").chain_update(g.seed);
        h.update(postcard::to_stdvec(&g.rules).unwrap());
        for (p, n) in g.players.iter().zip(&nonces) {
            h.update(p.addr.id.as_bytes());
            h.update(n);
        }
        let ids = g.players.iter().map(|p| p.addr.id).collect();
        g.table = Some(Table::new(g.me, self.ep.secret_key().clone(), ids, h.finalize().into(), g.rules, now));
        let _ = self.say.send(Say::Begin { me: g.me, players: faces(&g.players, &self.bot_ids), rules: g.rules, turn: g.seed[1] % g.players.len() as u8 });
    }

    /// Who may start the next match. An owner who only lost the connection for a
    /// moment stays in charge.
    fn boss(&self, patient: bool) -> Option<usize> {
        let g = self.game.as_ref()?;
        let away = |i: usize| {
            let id = g.players[i].addr.id;
            let lost = self.lost.iter().find(|l| l.0 == id).map(|l| l.1.elapsed());
            let bye = g.table.as_ref().is_some_and(|t| t.said_bye(i));
            i != g.me && !self.links.iter().any(|l| l.id == id) && (bye || !patient || lost.is_some_and(|l| l > Duration::from_secs(15)))
        };
        (0..g.players.len()).find(|&i| !self.bot_ids.contains(&g.players[i].addr.id) && !away(i))
    }

    fn seat_of(&self, id: EndpointId) -> Option<usize> {
        self.game.as_ref()?.players.iter().position(|p| p.addr.id == id)
    }

    fn hear(&mut self, n: Net) -> End {
        let now = self.now();
        match n {
            Net::Up(id, conn, tx) => {
                self.links.retain(|l| l.id != id);
                let seat = self.seat_of(id);
                let welcome = match (&self.game, &self.host) {
                    (Some(_), _) => seat.is_some(),
                    (None, Some(host)) => host.id == id,
                    (None, None) => self.links.len() < 32,
                };
                if !welcome {
                    // Someone knocking on a match in progress.
                    let _ = tx.try_send(Wire::Sorry("started".into()));
                    return Ok(());
                }
                self.links.push(Link { id, conn, tx });
                self.lost.retain(|l| l.0 != id);
                if let Some(g) = &mut self.game {
                    let mine = g.nonces[g.me].unwrap();
                    if let Some(t) = &mut g.table {
                        t.set_link(seat.unwrap(), true, now);
                    }
                    let seed = g.seed;
                    self.send(id, Wire::Nonce { seed, mine });
                } else if self.host.is_some() {
                    self.send(id, Wire::Hello { version: VERSION, player: self.me.clone() });
                }
            }
            Net::Down(id, no) => {
                if !self.links.iter().any(|l| l.id == id && l.conn.stable_id() == no) {
                    return Ok(());
                }
                self.links.retain(|l| l.id != id);
                self.lost.push((id, Instant::now()));
                let seat = self.seat_of(id);
                if let Some(g) = &mut self.game {
                    if let (Some(t), Some(s)) = (&mut g.table, seat) {
                        t.set_link(s, false, now);
                    }
                }
                if self.hosting && self.open() {
                    let before = self.players.len();
                    self.players.retain(|p| p.addr.id != id);
                    if self.players.len() != before {
                        self.lobby();
                    }
                } else if self.game.is_none() {
                    return Err(("closed", String::new()));
                }
            }
            Net::Unreachable(id) => {
                if self.game.is_none() && self.host.as_ref().is_some_and(|h| h.id == id) {
                    return Err(("unreachable", String::new()));
                }
            }
            Net::Msg(id, no, w) => {
                if self.links.iter().any(|l| l.id == id && l.conn.stable_id() == no) {
                    return self.read(id, w);
                }
            }
        }
        Ok(())
    }

    fn read(&mut self, id: EndpointId, w: Wire) -> End {
        let now = self.now();
        let seat = self.seat_of(id);
        let from_host = self.host.as_ref().is_some_and(|h| h.id == id);
        match w {
            Wire::Hello { version, mut player } if self.hosting && self.game.is_none() => {
                let no = if self.kicked.contains(&id) { "kicked" } else if version != VERSION { "version" } else if self.players.len() + self.arriving() - usize::from(self.arriving() > 0 && self.bot_ids.contains(&id)) >= SEATS { "full" } else { "" };
                if !no.is_empty() {
                    self.send(id, Wire::Sorry(no.into()));
                    return Ok(());
                }
                player.name = clean_name(&player.name);
                player.addr.id = id; // the connection proves this, not the message
                self.players.retain(|p| p.addr.id != id);
                self.players.push(player);
                self.lobby();
            }
            Wire::Sorry(why) if from_host && self.game.is_none() => {
                let why = ["version", "full", "started", "kicked"].into_iter().find(|w| *w == why).unwrap_or("closed");
                return Err((why, String::new()));
            }
            Wire::Roster(p, rules, bots) if from_host && self.game.is_none() && p.len() <= SEATS => {
                self.players = p;
                self.bot_ids = bots;
                self.rules = rules;
                self.lobby();
            }
            Wire::Begin(p, rules, seed) if (from_host || seat.is_some() && self.boss(false) == seat) && (2..=SEATS).contains(&p.len()) && sane(&rules) => {
                self.queued = Some((p, rules, seed));
                return self.begin_queued();
            }
            Wire::Nonce { seed, mine } => match (&mut self.game, seat) {
                (Some(g), Some(s)) if g.seed == seed => {
                    g.nonces[s].get_or_insert(mine);
                    self.seat();
                }
                _ if self.early.len() < 64 => self.early.push((id, seed, mine)),
                _ => {}
            },
            Wire::Table(f) => {
                if let (Some(Match { table: Some(t), .. }), Some(s)) = (&mut self.game, seat) {
                    t.receive(s, f, now);
                }
            }
            Wire::Look(yaw, pitch) => {
                if let Some(seat) = seat {
                    self.tell(Say::Look { seat, yaw: yaw as f32 / 40.0, pitch: pitch as f32 / 40.0 });
                }
            }
            _ => {}
        }
        Ok(())
    }

    fn beat(&mut self) -> End {
        self.begin_queued()?;
        let now = self.now();
        if let Some(b) = self.boss(true).filter(|&b| b != self.boss) {
            self.boss = b;
            self.hosting = self.game.as_ref().is_some_and(|g| g.me == b);
            self.tell(Say::Host { seat: b });
        }
        if let Some(g) = &mut self.game {
            if let Some(t) = &mut g.table {
                t.tick(now);
                if let Some(b) = &mut self.brain {
                    b.think(t, now);
                }
            } else if g.since.elapsed() > Duration::from_secs(40) {
                let who: Vec<&str> = g.players.iter().zip(&g.nonces).filter(|(_, n)| n.is_none()).map(|(p, _)| &p.name[..]).collect();
                return Err(("no_mesh", who.join(", ")));
            }
        } else if self.hosting {
            self.bots.retain(|b| !b.task.is_finished());
            self.show();
            let addr = address(&self.ep);
            let online = addr.relay_urls().next().is_some();
            if online || now > 6.0 {
                let code = write_code(&addr);
                if code != self.code {
                    self.code = code.clone();
                    self.tell(Say::Invite { code, online });
                }
            }
        }
        Ok(())
    }

    /// Moves frames and news out of the table.
    fn pass_on(&mut self) {
        let Some(Match { table: Some(t), players, me, .. }) = &mut self.game else { return };
        let (out, news) = (t.take_out(), t.take_news());
        let ids: Vec<EndpointId> = players.iter().map(|p| p.addr.id).collect();
        let me = *me;
        for (to, f) in out {
            for (i, id) in ids.iter().enumerate() {
                if i != me && to.is_none_or(|t| t == i) {
                    self.send(*id, Wire::Table(f.clone()));
                }
            }
        }
        for n in news {
            if let Some(b) = &mut self.brain {
                b.hear(me, &n);
            }
            self.tell(Say::Match(n));
        }
    }
}
