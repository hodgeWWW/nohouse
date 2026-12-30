//! Practice table: you and some bots, each running a complete [`Node`], with
//! messages passed around in memory. Exactly the code that online play uses.

use crate::Node;
use poker_core::bot::{decide, Style, STYLES};
use poker_core::hand::Action;
use poker_core::table::{Event, Rules};
use rand::{rngs::OsRng, seq::SliceRandom, Rng};
use std::collections::VecDeque;
use std::sync::mpsc;

pub struct Practice {
    nodes: Vec<Node>,
    wire: VecDeque<(usize, usize, crate::Packet)>,
    styles: Vec<Style>,
    human: bool,
    started: usize,
    /// What seat 0 sees. Seat 0 keeps watching when out of chips.
    events: Vec<Event>,
}

impl Practice {
    pub fn new(seats: usize, human: bool, rules: Rules) -> Self {
        let button = OsRng.gen_range(0..seats);
        let id: [u8; 32] = OsRng.gen();
        let mut styles = STYLES.to_vec();
        styles.shuffle(&mut OsRng);
        Practice {
            nodes: (0..seats).map(|i| Node::new(i, seats, button, &id, rules)).collect(),
            wire: VecDeque::new(), styles, human, started: seats, events: vec![],
        }
    }

    pub fn next_hand(&mut self) -> bool {
        if self.busy() || !self.nodes[0].can_start() {
            return false;
        }
        self.started = 0;
        true
    }

    /// Messages are still travelling or decks are being shuffled.
    pub fn busy(&self) -> bool {
        self.started < self.nodes.len() || !self.wire.is_empty()
    }

    /// Does a few milliseconds of work: one player starts, or one message lands.
    pub fn tick(&mut self) {
        if self.started < self.nodes.len() {
            let i = self.started;
            self.started += 1;
            if self.sits(i) {
                self.nodes[i].start_hand();
            }
            self.post(i);
        } else if let Some((from, to, m)) = self.wire.pop_front() {
            self.nodes[to].receive(from, m);
            self.post(to);
        }
        for (i, n) in self.nodes.iter().enumerate() {
            if let Some(f) = &n.fault {
                panic!("practice seat {i} rejected seat {}: {}", f.seat, f.why);
            }
        }
    }

    /// Still in the match, or the one seat that stays to watch.
    fn sits(&self, i: usize) -> bool {
        let g = &self.nodes[i].game;
        i == 0 || g.stacks[i] > 0 || !g.idle()
    }

    fn post(&mut self, i: usize) {
        for m in self.nodes[i].take_out() {
            for t in 0..self.nodes.len() {
                if t != i && self.sits(t) {
                    self.wire.push_back((i, t, m.clone()));
                }
            }
        }
        let e = self.nodes[i].take_events();
        if i == 0 {
            self.events.extend(e);
        }
    }

    pub fn act(&mut self, a: Action) -> bool {
        let ok = self.human && self.nodes[0].act(a);
        self.post(0);
        ok
    }

    pub fn bot_act(&mut self) -> bool {
        let Some(i) = (usize::from(self.human)..self.nodes.len()).find(|&i| self.nodes[i].my_turn()) else { return false };
        let n = &mut self.nodes[i];
        let bb = n.game.rules.blinds(n.game.hand_no).1;
        let a = decide(n.game.hand.as_ref().unwrap(), n.hole().unwrap(), self.styles[i % self.styles.len()], bb, &mut OsRng);
        let ok = n.act(a);
        self.post(i);
        ok
    }

    pub fn take_events(&mut self) -> Vec<Event> {
        std::mem::take(&mut self.events)
    }
}

// ------------------------------------------------------------- in the background

enum Ask {
    NextHand,
    Act(Action),
    BotAct,
}

/// A practice table on its own thread, so that proofs never cost a frame.
pub struct Table {
    ask: mpsc::Sender<Ask>,
    events: mpsc::Receiver<Vec<Event>>,
}

impl Table {
    pub fn new(seats: usize, human: bool, rules: Rules) -> Self {
        let (ask, asks) = mpsc::channel();
        let (tx, events) = mpsc::channel();
        std::thread::spawn(move || {
            let mut p = Practice::new(seats, human, rules);
            while let Ok(a) = asks.recv() {
                match a {
                    Ask::NextHand => drop(p.next_hand()),
                    Ask::Act(a) => drop(p.act(a)),
                    Ask::BotAct => drop(p.bot_act()),
                }
                loop {
                    let e = p.take_events();
                    if !e.is_empty() && tx.send(e).is_err() {
                        return;
                    }
                    if !p.busy() {
                        break;
                    }
                    p.tick();
                }
            }
        });
        Table { ask, events }
    }

    pub fn next_hand(&self) {
        let _ = self.ask.send(Ask::NextHand);
    }

    pub fn act(&self, a: Action) {
        let _ = self.ask.send(Ask::Act(a));
    }

    /// Lets the bot whose turn it is move.
    pub fn bot_act(&self) {
        let _ = self.ask.send(Ask::BotAct);
    }

    pub fn poll(&self) -> Vec<Event> {
        self.events.try_iter().flatten().collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn practice_matches_finish() {
        for seats in [2, 3, 6] {
            let mut p = Practice::new(seats, false, Rules { stack: 300, bb: 20, raise_every: 2, short: seats == 3, scene: 0 });
            let mut hands = 0;
            'game: while p.next_hand() {
                hands += 1;
                loop {
                    while p.busy() {
                        p.tick();
                    }
                    if !p.bot_act() {
                        break;
                    }
                }
                for e in p.take_events() {
                    if let Event::MatchEnd { .. } = e {
                        break 'game;
                    }
                }
            }
            assert!(hands > 0);
        }
    }
}
