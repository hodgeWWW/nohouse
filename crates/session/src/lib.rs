//! A player's node in an encrypted match.
//!
//! Every player runs one [`Node`]. Nodes exchange [`Msg`]s and each one works
//! out the whole game for itself: rules, pots, stacks. There is no host.
//!
//! Every message goes to everybody; the tokens that must stay private are
//! sealed to the player they are for. The transport must deliver each sender's
//! messages in order and must authenticate who sent them. What a node does
//! depends only on those messages, never on how different senders interleave,
//! so all honest nodes reach the same verdict on every cheat. To keep that
//! true, a message that is not due is left waiting, never judged: its sender
//! then holds up the game and is voted out for that.
//!
//! What keeps cards secret here is *when* tokens are released:
//!  * tokens for your hole cards go to you alone, right after the shuffle;
//!  * tokens for the board are released by players still in the hand only once
//!    the betting round before it is closed;
//!  * a player who folds releases their tokens for the rest of the board
//!    straight away, so they can leave without stopping the hand. That gives
//!    nothing away: everyone still in is still holding theirs back.

pub mod practice;

use blind_deck::table::Deal;
use blind_deck::Bad;
use poker_core::cards::Card;
use poker_core::hand::{Action, Phase};
use poker_core::table::{Event, Match, Rules};
use poker_core::Chips;
use rand::rngs::OsRng;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::VecDeque;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Msg {
    /// My key for this deal, and what I give the dealer.
    Key(Vec<u8>, Chips),
    Shuffle(Vec<u8>),
    /// For each player, a sealed note with tokens for their two hole cards.
    /// The sender's own place is empty.
    Hole(Vec<Vec<u8>>),
    /// "This player's note to me was rubbish", with proof.
    Complain(usize, Vec<u8>),
    /// "I can read my cards." Betting starts when everyone has said so.
    Ready,
    /// A move. Folding also carries tokens for the unopened board cards.
    Act(Action, Vec<Vec<u8>>),
    /// Tokens for the next board cards.
    Board(Vec<Vec<u8>>),
    /// Hole cards shown: for each of the two, a token from every player.
    Show([Vec<Vec<u8>>; 2]),
    /// I am leaving. Carries tokens for the whole board where possible, so the
    /// others can finish the hand.
    Quit(Vec<Vec<u8>>),
    /// Hash of everything that happened. Must be the same for everyone.
    End([u8; 32]),
}

/// A message and the hand it belongs to.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Packet {
    pub hand: u32,
    pub msg: Msg,
}

/// Proof that a player broke the protocol.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Fault {
    pub seat: usize,
    pub why: &'static str,
}

/// A lock and two tokens.
const NOTE: usize = 32 + 2 * 128;

struct Round {
    deal: Deal,
    /// Table seats of the players dealt in, first to be dealt first.
    order: Vec<usize>,
    hole: Option<[Card; 2]>,
    /// Hole-card tokens given to me, kept so I can show my hand: [card][player]
    mine: [Vec<Option<Vec<u8>>>; 2],
    /// Everybody's hole-card notes, kept in case of a complaint.
    notes: Vec<Vec<Vec<u8>>>,
    sent_shuffle: bool,
    sent_hole: bool,
    ready: Vec<bool>,
    /// For the dealer, and whether it has been taken.
    tips: Vec<Chips>,
    tipped: bool,
    sent_board: usize,
    sent_show: bool,
    sent_end: bool,
    /// My own hash of the finished hand.
    record: [u8; 32],
    ends: Vec<Option<[u8; 32]>>,
}

pub struct Node {
    pub me: usize,
    pub game: Match,
    table: Vec<u8>,
    round: Option<Round>,
    inbox: Vec<VecDeque<Packet>>,
    outbox: Vec<Packet>,
    events: Vec<Event>,
    /// Events held back until the cards are dealt.
    held: Vec<Event>,
    /// Hash of all finished hands.
    log: [u8; 32],
    /// What happened in this hand so far.
    record: Vec<Vec<u8>>,
    /// What I give the dealer when the next hand starts.
    tip: Chips,
    pub fault: Option<Fault>,
}

fn why(b: Bad) -> &'static str {
    match b {
        Bad::Encoding => "malformed message",
        Bad::KeyProof => "key without proof",
        Bad::ShuffleProof => "dishonest shuffle",
        Bad::TokenProof => "false card token",
        Bad::Order => "message out of order",
    }
}

impl Node {
    /// `table` must be a fresh identifier that every player agreed on.
    pub fn new(me: usize, seats: usize, button: usize, table: &[u8], rules: Rules) -> Self {
        Node {
            me, game: Match::new(seats, button, rules), table: table.to_vec(), round: None,
            inbox: vec![VecDeque::new(); seats], outbox: vec![], events: vec![], held: vec![],
            log: Sha256::digest(table).into(), record: vec![], tip: 0, fault: None,
        }
    }

    pub fn take_out(&mut self) -> Vec<Packet> {
        std::mem::take(&mut self.outbox)
    }

    pub fn take_events(&mut self) -> Vec<Event> {
        std::mem::take(&mut self.events)
    }

    pub fn hole(&self) -> Option<[Card; 2]> {
        self.round.as_ref()?.hole
    }

    /// Cards are out and it is this player's turn.
    pub fn my_turn(&self) -> bool {
        self.dealt() && self.game.phase() == Phase::Act(self.me)
    }

    /// Whom the table is waiting for right now, this player included.
    pub fn waiting_for(&self) -> Vec<usize> {
        let Some(r) = &self.round else { return vec![] };
        let who = |late: &dyn Fn(usize) -> bool| -> Vec<usize> {
            (0..r.order.len()).filter(|&i| !self.game.gone(r.order[i]) && late(i)).map(|i| r.order[i]).collect()
        };
        if (0..r.order.len()).any(|i| !r.deal.has_key(i)) {
            return who(&|i| !r.deal.has_key(i));
        }
        if let Some(k) = r.deal.shuffler() {
            return vec![r.order[k]];
        }
        if !self.dealt() {
            return who(&|i| !r.ready[i]);
        }
        let h = self.game.hand.as_ref().unwrap();
        match self.game.phase() {
            Phase::Act(i) => vec![i],
            Phase::Board(_) => who(&|i| h.seats[r.order[i]].live() && !r.deal.has_token(i, r.deal.board(h.board.len()))),
            Phase::Reveal => Self::next_to_show(&self.game, r).into_iter().collect(),
            Phase::Done => who(&|i| r.ends[i].is_none()),
        }
    }

    /// The hand has been called but not everyone has joined it.
    pub fn gathering(&self) -> bool {
        self.round.as_ref().is_some_and(|r| (0..r.order.len()).any(|i| !r.deal.has_key(i)))
    }

    /// Players with a say at the table: everyone in the hand, or between hands
    /// everyone who still has chips.
    pub fn voters(&self) -> Vec<usize> {
        let all = match &self.round {
            Some(r) => r.order.clone(),
            None => (0..self.game.stacks.len()).filter(|&i| self.game.stacks[i] > 0).collect(),
        };
        let mut all: Vec<usize> = all.into_iter().filter(|&i| !self.game.gone(i)).collect();
        all.sort_unstable();
        all
    }

    /// Everyone has their cards and the betting is on.
    fn dealt(&self) -> bool {
        self.round.as_ref().is_some_and(|r| r.ready.iter().all(|&x| x))
    }

    fn send(&mut self, msg: Msg) {
        let hand = self.game.hand_no;
        self.outbox.push(Packet { hand, msg });
    }

    /// The previous hand is settled and everyone signed off on it.
    pub fn can_start(&self) -> bool {
        self.fault.is_none() && !self.game.over && self.round.is_none()
    }

    pub fn start_hand(&mut self) -> bool {
        if !self.can_start() || self.game.start_hand().is_err() {
            return false;
        }
        let order = self.game.hand.as_ref().unwrap().deal_order();
        // The running log ties this deal to every hand played before it.
        let ctx = [&self.table[..], &self.game.hand_no.to_le_bytes(), &self.log].concat();
        let n = order.len();
        // Out of chips: keep watching, and keep checking, from the bar.
        let at = order.iter().position(|&s| s == self.me).unwrap_or(n);
        let deal = Deal::new(at, n, Card::count(self.game.rules.short), &ctx, &mut OsRng);
        self.round = Some(Round {
            deal, order, hole: None, mine: [vec![None; n], vec![None; n]], notes: vec![vec![]; n], sent_shuffle: false, sent_hole: false,
            ready: vec![false; n], tips: vec![0; n], tipped: false, sent_board: 0, sent_show: false, sent_end: false, record: [0; 32], ends: vec![None; n],
        });
        if at < n {
            let deal = &mut self.round.as_mut().unwrap().deal;
            let key = deal.my_key(&mut OsRng);
            deal.add_key(at, &key).expect("own key");
            let tip = std::mem::take(&mut self.tip);
            self.round.as_mut().unwrap().tips[at] = tip;
            self.send(Msg::Key(key, tip));
        }
        self.collect();
        self.run();
        true
    }

    pub fn receive(&mut self, from: usize, m: Packet) {
        if from != self.me && !self.game.gone(from) {
            self.inbox[from].push_back(m);
            self.run();
        }
    }

    pub fn act(&mut self, action: Action) -> bool {
        if !self.my_turn() {
            return false;
        }
        // Validate on a copy first; a sent message cannot be taken back.
        let mut trial = self.game.hand.clone().unwrap();
        if trial.act(self.me, action).is_err() {
            return false;
        }
        let tokens = if action == Action::Fold && trial.phase != Phase::Done { self.board_tokens(5) } else { vec![] };
        self.send(Msg::Act(action, tokens));
        self.game.act(self.me, action).expect("checked above");
        self.collect();
        self.run();
        true
    }

    /// A small blind for the dealer, between hands or after folding. It is
    /// taken when the next hand starts, at the same moment for everybody.
    pub fn tip(&mut self) -> Option<Chips> {
        let playing = !self.game.idle() && self.game.hand.as_ref().is_some_and(|h| h.seats[self.me].live());
        let one = self.game.rules.blinds(self.game.hand_no.max(1)).0.max(1);
        if self.game.over || playing || self.tip + one > self.game.can_tip(self.me) {
            return None;
        }
        self.tip += one;
        Some(one)
    }

    /// Walks out. Leaves the others what they need to finish the hand.
    pub fn quit(&mut self) {
        let mut tokens = vec![];
        if let Some(r) = &self.round {
            if r.deal.ready() && r.deal.me < r.order.len() {
                tokens = (0..5).map(|k| r.deal.my_token(r.deal.board(k), &mut OsRng).expect("deck is ready")).collect();
            }
        }
        self.send(Msg::Quit(tokens));
        self.round = None;
        self.game.over = true;
    }

    /// Whether this node has all it needs to finish the hand without `seat`.
    pub fn can_do_without(&self, seat: usize) -> bool {
        let Some(r) = &self.round else { return true };
        let Some(at) = r.order.iter().position(|&s| s == seat) else { return true };
        let opened = self.game.hand.as_ref().map_or(0, |h| h.board.len());
        self.dealt() && (opened..5).all(|k| r.deal.has_token(at, r.deal.board(k)))
    }

    /// Everyone else agreed that `seat` is gone. All of them must make this
    /// call at the same point of the hand and with the same `go_on`, which is
    /// true only if [`Node::can_do_without`] held for every one of them.
    pub fn leave(&mut self, seat: usize, go_on: bool) {
        if self.game.gone(seat) {
            return;
        }
        self.inbox[seat].clear();
        if self.fault.as_ref().is_some_and(|f| f.seat == seat) {
            self.fault = None;
        }
        let dealt = self.dealt();
        self.game.leave(seat, go_on);
        self.collect();
        if self.game.idle() && !go_on {
            let e = std::mem::take(&mut self.held);
            // A hand called off during the shuffle shows nothing but its end.
            self.events.extend(e.into_iter().filter(|e| dealt || matches!(e, Event::Left { .. } | Event::Void { .. } | Event::MatchEnd { .. })));
            self.seal_record();
            self.round = None;
        }
        self.run();
    }

    // ------------------------------------------------------------ internals

    /// Moves new events out of the rules engine, hashing the public record.
    fn collect(&mut self) {
        let new = self.game.take_events();
        for e in &new {
            // Departures are agreed on separately and can fall between hands.
            if !matches!(e, Event::Left { .. } | Event::MatchEnd { .. }) {
                self.record.push(serde_json::to_vec(e).unwrap());
            }
        }
        if self.dealt() || self.round.is_none() && self.game.idle() {
            self.events.extend(new);
        } else {
            self.held.extend(new);
        }
    }

    /// Closes the hand's record. Sorted, because someone leaving can land
    /// before or after an unrelated message.
    fn seal_record(&mut self) {
        let mut lines = std::mem::take(&mut self.record);
        lines.sort();
        let mut h = Sha256::new().chain_update(self.log);
        for l in &lines {
            h.update((l.len() as u64).to_le_bytes());
            h.update(l);
        }
        self.log = h.finalize().into();
    }

    /// My tokens for board cards from the next unopened one up to `upto`.
    fn board_tokens(&mut self, upto: usize) -> Vec<Vec<u8>> {
        let r = self.round.as_mut().unwrap();
        let from = r.sent_board;
        r.sent_board = upto.max(from);
        let me = r.deal.me;
        (from..upto)
            .map(|k| {
                let pos = r.deal.board(k);
                let t = r.deal.my_token(pos, &mut OsRng).expect("deck is ready");
                r.deal.add_token(me, pos, &t).expect("own token");
                t
            })
            .collect()
    }

    fn run(&mut self) {
        while self.fault.is_none() && self.round.is_some() && self.step() {}
    }

    /// Does one thing. Returns false when there is nothing to do but wait.
    fn step(&mut self) -> bool {
        self.my_part() || self.their_part()
    }

    fn my_part(&mut self) -> bool {
        let r = self.round.as_mut().unwrap();
        if !r.tipped && (0..r.order.len()).all(|i| r.deal.has_key(i)) {
            r.tipped = true;
            let mut tips: Vec<_> = r.order.iter().copied().zip(r.tips.iter().copied()).collect();
            tips.sort_unstable();
            self.game.tips(&tips);
            self.collect();
            // A tip repeats whose turn it is; only the last word counts.
            let last = self.held.iter().rposition(|e| matches!(e, Event::Turn { .. }));
            let mut i = 0;
            self.held.retain(|e| {
                i += 1;
                !matches!(e, Event::Turn { .. }) || Some(i - 1) == last
            });
            return true;
        }
        let me = r.deal.me;
        if r.deal.shuffler() == Some(me) && !r.sent_shuffle {
            r.sent_shuffle = true;
            let s = r.deal.my_shuffle(&mut OsRng).expect("my turn");
            r.deal.add_shuffle(me, &s).expect("own shuffle");
            self.events.push(Event::Shuffling { seat: self.me });
            self.send(Msg::Shuffle(s));
            return true;
        }
        if r.deal.ready() && !r.sent_hole {
            r.sent_hole = true;
            if me == r.order.len() {
                return true;
            }
            let mut notes = vec![vec![]; r.order.len()];
            for (at, note) in notes.iter_mut().enumerate() {
                if at != me {
                    *note = r.deal.my_hole_note(at, &mut OsRng).expect("deck is ready");
                }
            }
            // My own two are kept back. Nobody else ever sees them unless I show.
            for k in 0..2 {
                let pos = r.deal.hole(me, k);
                let t = r.deal.my_token(pos, &mut OsRng).expect("deck is ready");
                r.deal.add_token(me, pos, &t).expect("own token");
                r.mine[k][me] = Some(t);
            }
            self.send(Msg::Hole(notes));
            return true;
        }
        if r.deal.ready() && r.hole.is_none() && me < r.order.len() {
            let c: Vec<Card> = (0..2).filter_map(|k| Card::nth(r.deal.card(r.deal.hole(me, k))?, self.game.rules.short)).collect();
            if let [a, b] = c[..] {
                r.hole = Some([a, b]);
                r.ready[me] = true;
                self.send(Msg::Ready);
                return true;
            }
        }
        if !self.dealt() {
            return false;
        }
        if !self.held.is_empty() {
            let mut held = std::mem::take(&mut self.held);
            if let Some([a, b]) = self.hole() {
                // After the start of the hand and the two blinds.
                held.insert(held.len().min(3), Event::Hole { seat: self.me, cards: [a.to_string(), b.to_string()] });
            }
            self.events.extend(held);
        }
        let live = self.game.hand.as_ref().unwrap().seats[self.me].live();
        let opened = self.game.hand.as_ref().unwrap().board.len();
        let r = self.round.as_mut().unwrap();
        match self.game.phase() {
            Phase::Board(k) => {
                if live && r.sent_board < opened + k {
                    let t = self.board_tokens(opened + k);
                    self.send(Msg::Board(t));
                    return true;
                }
                let cards: Option<Vec<Card>> = (opened..opened + k).map(|i| Card::nth(r.deal.card(r.deal.board(i))?, self.game.rules.short)).collect();
                if let Some(c) = cards {
                    self.game.board(&c).expect("distinct cards from a proven deck");
                    self.collect();
                    return true;
                }
                false
            }
            Phase::Reveal if live && !r.sent_show => {
                r.sent_show = true;
                let show = [0, 1].map(|k| r.mine[k].iter().map(|t| t.clone().expect("dealt")).collect());
                self.send(Msg::Show(show));
                true
            }
            Phase::Reveal if Self::next_to_show(&self.game, r) == Some(self.me) => {
                let hole = r.hole.unwrap();
                self.game.reveal(self.me, hole).expect("my own cards");
                self.collect();
                true
            }
            Phase::Done if !r.sent_end => {
                r.sent_end = true;
                self.seal_record();
                let r = self.round.as_mut().unwrap();
                r.record = self.log;
                if let Some(e) = r.ends.get_mut(me) {
                    *e = Some(self.log);
                    let log = self.log;
                    self.send(Msg::End(log));
                }
                true
            }
            Phase::Done => {
                let r = self.round.as_ref().unwrap();
                if (0..r.order.len()).all(|i| r.ends[i].is_some() || self.game.gone(r.order[i])) {
                    self.round = None;
                    return true;
                }
                false
            }
            _ => false,
        }
    }

    fn their_part(&mut self) -> bool {
        let order = self.round.as_ref().unwrap().order.clone();
        for (at, &seat) in order.iter().enumerate() {
            // Leftovers of a hand that was called off.
            while self.inbox[seat].front().is_some_and(|p| p.hand < self.game.hand_no) {
                self.inbox[seat].pop_front();
            }
            if self.inbox[seat].front().map(|p| p.hand) != Some(self.game.hand_no) {
                continue;
            }
            match self.take(at, seat) {
                Ok(true) => {
                    if let Some(q) = self.inbox.get_mut(seat) {
                        q.pop_front();
                    }
                    return true;
                }
                Ok(false) => {}
                Err(why) => {
                    self.fault = Some(Fault { seat, why });
                    return false;
                }
            }
        }
        false
    }

    /// Tries the next message from a player. `Ok(false)` means "not yet".
    fn take(&mut self, at: usize, seat: usize) -> Result<bool, &'static str> {
        let m = self.inbox[seat][0].msg.clone();
        let dealt = self.dealt();
        let phase = self.game.phase();
        let r = self.round.as_mut().unwrap();
        match m {
            // The hand ended early; whatever was still on its way is moot.
            Msg::Act(..) | Msg::Board(_) | Msg::Show(_) if phase == Phase::Done && r.sent_end => {}
            Msg::Key(k, tip) => {
                if r.deal.has_key(at) {
                    return Ok(false);
                }
                r.deal.add_key(at, &k).map_err(why)?;
                r.tips[at] = tip;
            }
            Msg::Shuffle(s) => {
                if r.deal.shuffler() != Some(at) {
                    return Ok(false);
                }
                r.deal.add_shuffle(at, &s).map_err(why)?;
                self.events.push(Event::Shuffling { seat });
            }
            Msg::Hole(notes) => {
                if !r.deal.ready() || !r.notes[at].is_empty() {
                    return Ok(false);
                }
                let me = r.deal.me;
                if notes.len() != r.order.len() || notes.iter().enumerate().any(|(i, n)| n.len() != if i == at { 0 } else { NOTE }) {
                    return Err("malformed message");
                }
                r.notes[at] = notes;
                if me < r.order.len() {
                    match r.deal.add_hole_note(at, &r.notes[at][me]) {
                        Ok([a, b]) => {
                            r.mine[0][at] = Some(a);
                            r.mine[1][at] = Some(b);
                        }
                        Err(_) => {
                            let proof = r.deal.complain(at, &r.notes[at][me], &mut OsRng).unwrap_or_default();
                            self.send(Msg::Complain(at, proof));
                            return Err("false card token");
                        }
                    }
                }
            }
            Msg::Complain(about, proof) => {
                if r.ready[at] || !r.deal.ready() {
                    return Ok(false);
                }
                if about >= r.order.len() || about == at {
                    return Err("malformed message");
                }
                if r.notes[about].is_empty() {
                    return Ok(false);
                }
                if !r.deal.judge(about, at, &r.notes[about][at], &proof) {
                    return Err("false accusation");
                }
                self.fault = Some(Fault { seat: r.order[about], why: "false card token" });
            }
            Msg::Ready => {
                if !r.deal.ready() || r.ready[at] {
                    return Ok(false);
                }
                r.ready[at] = true;
            }
            Msg::Quit(tokens) => {
                if !tokens.is_empty() && !r.deal.ready() {
                    return Ok(false);
                }
                // Never judged: they are going anyway.
                for (k, t) in tokens.iter().enumerate().take(5) {
                    let _ = r.deal.add_token(at, r.deal.board(k), t);
                }
            }
            Msg::Act(a, tokens) => {
                if !dealt || phase != Phase::Act(seat) {
                    // Someone acting before their turn waits until it comes.
                    return Ok(false);
                }
                let opened = self.game.hand.as_ref().unwrap().board.len();
                self.game.act(seat, a).map_err(|_| "illegal move")?;
                let owed = if a == Action::Fold && self.game.phase() != Phase::Done { 5 - opened } else { 0 };
                Self::board_in(r, at, opened, &tokens, owed)?;
                self.collect();
            }
            Msg::Board(t) => {
                let Phase::Board(k) = phase else { return Ok(false) };
                if !dealt {
                    return Ok(false);
                }
                let h = self.game.hand.as_ref().unwrap();
                if !h.seats[seat].live() {
                    return Ok(false);
                }
                let opened = h.board.len();
                if r.deal.has_token(at, r.deal.board(opened)) {
                    // Everyone is all in and this is already the next street.
                    return Ok(false);
                }
                Self::board_in(r, at, opened, &t, k)?;
            }
            Msg::Show(show) => {
                if !dealt || phase != Phase::Reveal {
                    return Ok(false);
                }
                // One at a time, so every player's record reads the same.
                if Self::next_to_show(&self.game, r) != Some(seat) {
                    return Ok(false);
                }
                let mut cards = vec![];
                for (k, toks) in show.iter().enumerate() {
                    if toks.len() != r.order.len() {
                        return Err("malformed message");
                    }
                    let pos = r.deal.hole(at, k);
                    for (i, t) in toks.iter().enumerate() {
                        r.deal.add_token(i, pos, t).map_err(why)?;
                    }
                    cards.push(r.deal.card(pos).and_then(|i| Card::nth(i, self.game.rules.short)).ok_or("false card token")?);
                }
                self.game.reveal(seat, [cards[0], cards[1]]).map_err(|_| "false card token")?;
                self.collect();
            }
            Msg::End(h) => {
                if phase != Phase::Done || !r.sent_end || r.ends[at].is_some() {
                    return Ok(false);
                }
                if h != r.record {
                    return Err("different record of the hand");
                }
                r.ends[at] = Some(h);
            }
        }
        Ok(true)
    }

    fn next_to_show(game: &Match, r: &Round) -> Option<usize> {
        r.order.iter().copied().find(|&s| game.hand.as_ref().unwrap().must_reveal(s))
    }

    fn board_in(r: &mut Round, at: usize, opened: usize, t: &[Vec<u8>], want: usize) -> Result<(), &'static str> {
        if t.len() != want {
            return Err("missing card tokens");
        }
        for (i, t) in t.iter().enumerate() {
            r.deal.add_token(at, r.deal.board(opened + i), t).map_err(why)?;
        }
        Ok(())
    }
}
