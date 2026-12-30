//! One player's end of an online table, without any networking.
//!
//! Every player keeps a signed, numbered log of everything they say. The logs
//! are copied to everybody, through others if need be, so:
//!  * nobody can put words in someone else's mouth;
//!  * telling two players different things leaves two signed messages with the
//!    same number, which is proof of cheating by itself;
//!  * nobody can be cut off by one bad connection.
//!
//! Removing a player who vanished or cheated takes a vote by *every* other
//! player in the hand. Voters name exactly how much of the missing player's
//! log they have seen and then stop reading it, so all of them carry on from
//! the same point. If anyone has seen more, they object, pass on what the
//! others missed, and the vote starts over.

use iroh::{PublicKey, SecretKey, Signature};
use poker_core::hand::{Action, Phase};
use poker_core::table::{Event, Rules};
use serde::{Deserialize, Serialize};
use session::{Node, Packet};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;

/// Seconds a player has to act before their own game folds or checks for them.
/// The client counts down from 45; the rest covers animations still playing.
pub const TURN: f64 = 65.0;
/// Seconds the others wait beyond that before voting.
const PATIENCE: f64 = 20.0;
/// The same, once the connection to them is down.
const OFFLINE: f64 = 15.0;
/// Between hands, so that the slowest screen can finish showing the last one.
const PAUSE: f64 = 45.0;
/// Nothing at all has moved for this long: give up on the table.
const DEAD: f64 = 240.0;
/// More messages than any honest match needs.
const LOG_MAX: usize = 100_000;

/// Said together with a tip, in place of a line.
pub const TIP: u8 = 200;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Envelope {
    pub from: u8,
    pub seq: u32,
    pub body: Vec<u8>,
    pub sig: Vec<u8>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Vote {
    hand: u32,
    /// (player, how many of their messages I have acted on), sorted.
    out: Vec<(u8, u32)>,
    /// I can finish the hand without them.
    go_on: bool,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
enum Body {
    Game(Packet),
    Vote(Vote),
    /// I have read more of this player's log than your vote says.
    Object { player: u8, have: u32 },
    Bye,
    Emote(u8),
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub enum Frame {
    Say(Envelope),
    /// Length of every log I hold, with a hash of its contents.
    Have(Vec<(u32, [u8; 16])>),
    /// Two signed messages with the same number.
    TwoFaced(Envelope, Envelope),
}

struct Log {
    said: Vec<Envelope>,
    /// chain[k]: hash of the first k messages.
    chain: Vec<[u8; 16]>,
    early: BTreeMap<u32, Envelope>,
    /// Messages acted on.
    read: usize,
    /// Do not read past this: I voted on it.
    stop: Option<usize>,
    /// Who says they have read further than where I stopped, and how far.
    promised: Vec<(usize, usize)>,
    votes: Vec<Vote>,
    objected: usize,
    linked: bool,
    since_link: f64,
    late_since: Option<f64>,
    bye: bool,
}

/// What the game client is told, besides the hand's own events.
#[derive(Clone, Debug, Serialize)]
#[serde(tag = "ev", rename_all = "snake_case")]
pub enum News {
    /// The table is waiting for these players. `secs` until they are voted out.
    Late { seats: Vec<usize>, secs: f64 },
    Emote { seat: usize, id: u8 },
    /// Someone was caught.
    Cheat { seat: usize, why: String },
    /// The others voted this player out.
    Removed,
    /// The match cannot go on.
    Broken { why: String },
    #[serde(untagged)]
    Game(Event),
}

pub struct Table {
    pub me: usize,
    key: SecretKey,
    ids: Vec<PublicKey>,
    id: [u8; 32],
    logs: Vec<Log>,
    node: Node,
    out: Vec<(Option<usize>, Frame)>,
    news: Vec<News>,
    now: f64,
    moved: f64,
    idle_since: Option<f64>,
    sent_have: f64,
    told_late: Vec<usize>,
    told_fault: bool,
    eager: bool,
    pub over: bool,
}

impl Table {
    /// `id` must be the same for everyone and never used before.
    pub fn new(me: usize, key: SecretKey, ids: Vec<PublicKey>, id: [u8; 32], rules: Rules, now: f64) -> Self {
        let n = ids.len();
        let button = id[0] as usize % n;
        let log = || Log {
            said: vec![], chain: vec![[0; 16]], early: BTreeMap::new(), read: 0, stop: None, promised: vec![], votes: vec![], objected: 0,
            linked: true, since_link: now, late_since: None, bye: false,
        };
        Table {
            me, key, id, logs: (0..n).map(|_| log()).collect(), node: Node::new(me, n, button, &id, rules), ids,
            out: vec![], news: vec![], now, moved: now, idle_since: Some(now), sent_have: now, told_late: vec![],
            told_fault: false, eager: false, over: false,
        }
    }

    pub fn node(&self) -> &Node {
        &self.node
    }

    pub fn said_bye(&self, seat: usize) -> bool {
        self.logs[seat].bye
    }

    /// One line on where this table stands, for bug reports.
    pub fn status(&self) -> String {
        let l: Vec<String> = self.logs.iter().map(|l| format!("{}/{}{}{}", l.read, l.said.len(), if l.linked { "" } else { " off" }, l.stop.map_or(String::new(), |s| format!(" stop {s}")))).collect();
        format!(
            "{:.1} P{} hand {} {:?} waiting {:?} voters {:?} logs {:?} votes {:?} fault {:?}",
            self.now, self.me, self.node.game.hand_no, self.node.game.phase(), self.node.waiting_for(), self.node.voters(), l,
            self.logs.iter().map(|l| l.votes.iter().map(|v| (v.hand, &v.out)).collect::<Vec<_>>()).collect::<Vec<_>>(), self.node.fault
        )
    }

    /// Frames to send: to one player, or to all others.
    pub fn take_out(&mut self) -> Vec<(Option<usize>, Frame)> {
        std::mem::take(&mut self.out)
    }

    pub fn take_news(&mut self) -> Vec<News> {
        std::mem::take(&mut self.news)
    }

    pub fn set_link(&mut self, seat: usize, up: bool, now: f64) {
        self.logs[seat].linked = up;
        self.logs[seat].since_link = now;
        if up {
            self.out.push((Some(seat), self.have()));
        }
    }

    // ------------------------------------------------------------ my own moves

    /// Ready for the next hand. It starts as soon as everyone has signed off
    /// on the last one.
    pub fn start_hand(&mut self, now: f64) {
        self.now = now;
        self.eager = true;
        self.flush();
    }

    pub fn act(&mut self, a: Action, now: f64) -> bool {
        self.now = now;
        let ok = !self.over && self.node.act(a);
        self.flush();
        ok
    }

    pub fn emote(&mut self, id: u8) {
        self.say(Body::Emote(id));
    }

    /// A small blind for the dealer. The others hear of it right away; the
    /// chips are taken when the next hand starts.
    pub fn tip(&mut self) -> bool {
        let ok = !self.over && self.node.tip().is_some();
        if ok {
            self.say(Body::Emote(TIP));
            self.news.push(News::Emote { seat: self.node.me, id: TIP });
        }
        ok
    }

    pub fn quit(&mut self) {
        if self.over {
            return;
        }
        self.node.quit();
        for p in self.node.take_out() {
            self.say(Body::Game(p));
        }
        self.say(Body::Bye);
        self.over = true;
    }

    // ------------------------------------------------------------ messages

    fn signed(&self, from: u8, seq: u32, body: &[u8]) -> Vec<u8> {
        [b"nohouse/say/v1", &self.id[..], &[from], &seq.to_le_bytes(), body].concat()
    }

    fn genuine(&self, e: &Envelope) -> bool {
        let Some(id) = self.ids.get(e.from as usize) else { return false };
        let Ok(sig) = <[u8; 64]>::try_from(&e.sig[..]) else { return false };
        id.verify(&self.signed(e.from, e.seq, &e.body), &Signature::from_bytes(&sig)).is_ok()
    }

    fn say(&mut self, b: Body) {
        let body = postcard::to_stdvec(&b).expect("serializable");
        let (from, seq) = (self.me as u8, self.logs[self.me].said.len() as u32);
        let sig = self.key.sign(&self.signed(from, seq, &body)).to_bytes().to_vec();
        let e = Envelope { from, seq, body, sig };
        self.append(e.clone());
        self.logs[self.me].read += 1;
        self.out.push((None, Frame::Say(e)));
    }

    fn append(&mut self, e: Envelope) {
        let l = &mut self.logs[e.from as usize];
        let h = Sha256::new().chain_update(l.chain.last().unwrap()).chain_update(&e.body).finalize();
        l.chain.push(h[..16].try_into().unwrap());
        l.said.push(e);
    }

    fn have(&self) -> Frame {
        Frame::Have(self.logs.iter().map(|l| (l.said.len() as u32, *l.chain.last().unwrap())).collect())
    }

    /// A frame from the player at the other end of a link.
    pub fn receive(&mut self, peer: usize, f: Frame, now: f64) {
        self.now = now;
        if self.over {
            return;
        }
        match f {
            Frame::Say(e) => self.hear(e),
            Frame::Have(h) if h.len() == self.logs.len() => {
                for (i, (n, hash)) in h.into_iter().enumerate() {
                    let (n, l) = (n as usize, &self.logs[i]);
                    if n > l.said.len() {
                        continue; // They will see from my own list what I lack.
                    }
                    // A different history means this player told us different things.
                    // Go through mine piece by piece until the two meet.
                    let from = if l.chain[n] == hash { n } else { self.now as usize % (n / 64 + 1) * 64 };
                    let missing: Vec<Envelope> = l.said[from..].iter().take(64).cloned().collect();
                    self.out.extend(missing.into_iter().map(|e| (Some(peer), Frame::Say(e))));
                }
            }
            Frame::TwoFaced(a, b) if a.from == b.from && a.seq == b.seq && a.body != b.body && self.genuine(&a) && self.genuine(&b) => {
                self.two_faced(a, b);
            }
            _ => {}
        }
        self.pump();
    }

    fn two_faced(&mut self, a: Envelope, b: Envelope) {
        let seat = a.from as usize;
        self.out.push((None, Frame::TwoFaced(a, b)));
        let why = "told players different things".to_string();
        self.news.push(News::Cheat { seat, why: why.clone() });
        self.news.push(News::Broken { why });
        self.over = true;
    }

    fn hear(&mut self, e: Envelope) {
        let Some(l) = self.logs.get(e.from as usize) else { return };
        let seq = e.seq as usize;
        let known = l.said.get(seq).or_else(|| l.early.get(&e.seq)).cloned();
        if known.as_ref().is_some_and(|k| k.body == e.body) || seq > l.said.len() + 512 || seq > LOG_MAX || !self.genuine(&e) {
            return;
        }
        if let Some(k) = known {
            return self.two_faced(k, e);
        }
        self.moved = self.now;
        let from = e.from as usize;
        self.logs[from].early.insert(e.seq, e);
        while let Some(e) = {
            let next = self.logs[from].said.len() as u32;
            self.logs[from].early.remove(&next)
        } {
            self.append(e);
        }
    }

    /// Acts on everything that has arrived and may be read.
    fn pump(&mut self) {
        loop {
            let next = (0..self.logs.len()).find(|&i| {
                let l = &self.logs[i];
                i != self.me && l.read < l.said.len().min(l.stop.unwrap_or(usize::MAX)) && !self.node.game.gone(i)
            });
            let Some(i) = next.filter(|_| !self.over) else { break };
            let e = self.logs[i].said[self.logs[i].read].clone();
            self.logs[i].read += 1;
            self.logs[i].late_since = None;
            // Gibberish counts as silence; they will be voted out for it.
            if let Ok(b) = postcard::from_bytes::<Body>(&e.body) {
                self.heed(i, b);
            }
            self.count_votes();
        }
        self.flush();
    }

    fn heed(&mut self, from: usize, b: Body) {
        match b {
            Body::Game(p) => self.node.receive(from, p),
            Body::Emote(id) => self.news.push(News::Emote { seat: from, id }),
            Body::Bye => self.logs[from].bye = true,
            Body::Object { player, have } => self.object(from, player as usize, have as usize),
            Body::Vote(v) => {
                if v.out.len() >= self.logs.len() || v.out.iter().any(|&(t, _)| t as usize >= self.logs.len() || t as usize == from) {
                    return;
                }
                for &(t, have) in &v.out {
                    self.object(from, t as usize, have as usize);
                }
                self.logs[from].votes.push(v);
            }
        }
    }

    /// Whether `voter` ever agreed to stop reading `target` exactly there.
    fn agreed(&self, voter: usize, target: usize, at: usize) -> bool {
        self.logs[voter].votes.iter().flat_map(|v| &v.out).any(|&o| o == (target as u8, at as u32))
    }

    /// Someone has read `target`'s log up to `have`.
    fn object(&mut self, from: usize, target: usize, have: usize) {
        if target >= self.logs.len() || target == self.me || self.node.game.gone(target) || !self.node.voters().contains(&from) {
            return;
        }
        let read = self.logs[target].read;
        if have > read {
            // They never agreed to stop where I did, and no longer can, so that
            // vote cannot pass and it is safe to read on.
            if self.logs[target].stop.is_some_and(|s| have > s) && !self.agreed(from, target, read) {
                self.logs[target].stop = Some(have);
                self.logs[target].promised.push((from, have));
            }
        } else if have < read && self.logs[target].objected < read && !self.agreed(self.me, target, have) {
            self.logs[target].objected = read;
            self.say(Body::Object { player: target as u8, have: read as u32 });
        }
    }

    fn count_votes(&mut self) {
        loop {
            let hand = self.node.game.hand_no;
            let gone = |t: u8| self.node.game.gone(t as usize);
            let trim = |v: &Vote| -> Vec<(u8, u32)> { v.out.iter().copied().filter(|o| !gone(o.0)).collect() };
            let mut sets: Vec<Vec<(u8, u32)>> = self.logs.iter().flat_map(|l| &l.votes).filter(|v| v.hand == hand).map(trim).filter(|s| !s.is_empty()).collect();
            sets.sort_by(|a, b| (a.len(), a).cmp(&(b.len(), b)));
            sets.dedup();
            let voters = self.node.voters();
            let passed = sets.into_iter().find_map(|set| {
                let ayes: Option<Vec<bool>> = voters
                    .iter()
                    .filter(|&&v| !set.iter().any(|o| o.0 as usize == v))
                    .map(|&v| self.logs[v].votes.iter().find(|x| x.hand == hand && trim(x) == set).map(|x| x.go_on))
                    .collect();
                let ayes = ayes.filter(|a| !a.is_empty())?;
                let caught_up = set.iter().all(|&(t, n)| t as usize == self.me || self.logs[t as usize].read == n as usize);
                caught_up.then(|| (set, ayes.iter().all(|&g| g)))
            });
            let Some((set, go_on)) = passed else { return };
            if set.iter().any(|o| o.0 as usize == self.me) {
                self.news.push(News::Removed);
                self.over = true;
                return;
            }
            for (t, _) in set {
                self.node.leave(t as usize, go_on);
            }
            self.told_fault = false;
            self.moved = self.now;
        }
    }

    /// Sends what the node wants sent, collects events, and votes if needed.
    fn flush(&mut self) {
        if self.eager && !self.over && self.node.can_start() {
            self.eager = false;
            self.node.start_hand();
        }
        for p in self.node.take_out() {
            self.say(Body::Game(p));
        }
        let e = self.node.take_events();
        self.news.extend(e.into_iter().map(News::Game));
        if self.over {
            return;
        }
        if let (Some(f), false) = (&self.node.fault, self.told_fault) {
            self.told_fault = true;
            self.news.push(News::Cheat { seat: f.seat, why: f.why.to_string() });
        }
        self.vote();
    }

    fn patience(&self, i: usize) -> f64 {
        let l = &self.logs[i];
        let since = l.late_since.unwrap_or(self.now);
        let turn = if self.node.game.phase() == Phase::Act(i) { TURN } else { 0.0 };
        // Whoever is not in the next hand yet is probably still watching the last.
        let turn = if self.node.gathering() { PAUSE } else { turn };
        let normal = since + turn + PATIENCE - self.now;
        if l.linked { normal } else { normal.min(since.max(l.since_link) + OFFLINE - self.now) }
    }

    /// Seconds until a lost connection counts as somebody who is not coming back.
    fn patience_link(&self, i: usize) -> f64 {
        let l = &self.logs[i];
        if l.linked { f64::MAX } else { l.since_link + OFFLINE - self.now }
    }

    /// Players who have yet to join the vote I last cast. If they vanish too,
    /// the vote has to grow to include them.
    fn missing_votes(&self) -> Vec<usize> {
        let hand = self.node.game.hand_no;
        let trim = |v: &Vote| -> Vec<(u8, u32)> { v.out.iter().copied().filter(|o| !self.node.game.gone(o.0 as usize)).collect() };
        let Some(mine) = self.logs[self.me].votes.last().filter(|v| v.hand == hand).map(trim).filter(|v| !v.is_empty()) else { return vec![] };
        self.node
            .voters()
            .into_iter()
            .filter(|&v| v != self.me && !mine.iter().any(|o| o.0 as usize == v))
            .filter(|&v| !self.logs[v].votes.iter().any(|x| x.hand == hand && trim(x) == mine))
            .collect()
    }

    fn vote(&mut self) {
        let fault = self.node.fault.as_ref().map(|f| f.seat);
        let mut waiting = self.node.waiting_for();
        waiting.extend(self.missing_votes());
        for i in (0..self.logs.len()).filter(|&i| i != self.me) {
            let late = waiting.contains(&i);
            let l = &mut self.logs[i];
            l.late_since = if late { l.late_since.or(Some(self.now)) } else { None };
        }
        let mut out: Vec<(u8, u32)> = waiting
            .iter()
            .filter(|&&i| i != self.me && (self.logs[i].bye || self.patience(i) <= 0.0))
            .chain(&fault)
            .map(|&i| (i as u8, self.logs[i].read as u32))
            .collect();
        out.sort_unstable();
        out.dedup();
        if out.is_empty() || !self.node.voters().contains(&self.me) {
            return;
        }
        // Whoever I already voted against in this hand stays in the vote.
        let hand = self.node.game.hand_no;
        if let Some(last) = self.logs[self.me].votes.iter().rev().find(|v| v.hand == hand) {
            for &(t, n) in &last.out {
                // Not a word since then, so nothing has changed. Forgetting them
                // here would go round in circles when several leave at once.
                let silent = self.logs[t as usize].read == n as usize;
                let still = !self.node.game.gone(t as usize) && (silent || waiting.contains(&(t as usize)) || fault == Some(t as usize));
                if still && !out.iter().any(|o| o.0 == t) {
                    out.push((t, self.logs[t as usize].read as u32));
                }
            }
            out.sort_unstable();
        }
        // Someone promised me more of this log; wait for it, unless they are on
        // their way out as well and the rest of it went with them.
        let gone = |v: usize| self.node.game.gone(v) || self.logs[v].bye || self.patience_link(v) <= 0.0 || out.iter().any(|o| o.0 as usize == v);
        if out.iter().any(|&(t, n)| self.logs[t as usize].promised.iter().any(|&(who, have)| have > n as usize && !gone(who))) {
            return;
        }
        if self.logs[self.me].votes.iter().any(|v| v.hand == hand && v.out == out) {
            return;
        }
        let go_on = out.iter().all(|o| self.node.can_do_without(o.0 as usize));
        for &(t, n) in &out {
            self.logs[t as usize].stop = Some(n as usize);
        }
        let v = Vote { hand, out, go_on };
        self.logs[self.me].votes.push(v.clone());
        self.say(Body::Vote(v));
        self.count_votes();
        self.flush();
    }

    /// Call a few times a second.
    pub fn tick(&mut self, now: f64) {
        self.now = now;
        if self.over {
            return;
        }
        if self.node.my_turn() {
            let since = *self.logs[self.me].late_since.get_or_insert(now);
            if now - since > TURN && !self.node.act(Action::Check) {
                self.node.act(Action::Fold);
            }
        } else {
            self.logs[self.me].late_since = None;
        }
        if self.node.can_start() {
            if now - *self.idle_since.get_or_insert(now) > PAUSE {
                self.eager = true;
            }
        } else {
            self.idle_since = None;
        }
        self.pump();
        if now - self.sent_have > 1.0 {
            self.sent_have = now;
            self.out.push((None, self.have()));
            self.tell_late();
        }
        // Knocked out, and everyone who was still playing has vanished. Those
        // watching cannot decide the match for them.
        let voters = self.node.voters();
        let deserted = !voters.contains(&self.me)
            && voters.iter().all(|&v| self.logs[v].bye || !self.logs[v].linked && now - self.logs[v].since_link > 2.0 * OFFLINE);
        if (deserted || now - self.moved > DEAD) && !self.node.game.over {
            self.news.push(News::Broken { why: "nobody is answering".into() });
            self.over = true;
        }
    }

    fn tell_late(&mut self) {
        let late: Vec<usize> = (0..self.logs.len()).filter(|&i| self.logs[i].late_since.is_some() && i != self.me && self.now - self.logs[i].late_since.unwrap() > 3.0).collect();
        // Someone simply thinking is not news.
        let late: Vec<usize> = late.into_iter().filter(|&i| self.patience(i) < PATIENCE).collect();
        if late != self.told_late || !late.is_empty() {
            let secs = late.iter().map(|&i| self.patience(i)).fold(f64::MAX, f64::min).max(0.0);
            self.news.push(News::Late { seats: late.clone(), secs: if late.is_empty() { 0.0 } else { secs } });
            self.told_late = late;
        }
    }
}
