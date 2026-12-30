//! Whole matches between independent nodes, with messages arriving in random
//! order, and players who cheat or quit.

use poker_core::hand::{Action, Phase};
use poker_core::table::{Event, Rules};
use rand::{rngs::StdRng, Rng, SeedableRng};
use session::{Msg, Node, Packet};
use std::collections::VecDeque;

const RULES: Rules = Rules { stack: 200, bb: 20, raise_every: 3, short: false, scene: 0 };

struct Net {
    nodes: Vec<Node>,
    /// links[from][to]: in order per link, but links race each other.
    links: Vec<Vec<VecDeque<Packet>>>,
    dead: Vec<bool>,
    events: Vec<Vec<Event>>,
    rng: StdRng,
}

impl Net {
    fn new(n: usize, seed: u64) -> Self {
        // Every third match uses a short deck.
        let rules = Rules { short: seed % 3 == 2, ..RULES };
        Net {
            nodes: (0..n).map(|i| Node::new(i, n, 0, &seed.to_le_bytes(), rules)).collect(),
            links: vec![vec![VecDeque::new(); n]; n],
            dead: vec![false; n],
            events: vec![vec![]; n],
            rng: StdRng::seed_from_u64(seed),
        }
    }
    fn out(&mut self, i: usize, tamper: &mut dyn FnMut(usize, usize, Msg) -> Msg) {
        for m in self.nodes[i].take_out() {
            for t in 0..self.nodes.len() {
                if t != i {
                    self.links[i][t].push_back(Packet { hand: m.hand, msg: tamper(i, t, m.msg.clone()) });
                }
            }
        }
        let e = self.nodes[i].take_events();
        self.events[i].extend(e);
    }
    /// Delivers one random message, or false if none are in flight.
    fn deliver(&mut self, tamper: &mut dyn FnMut(usize, usize, Msg) -> Msg) -> bool {
        let n = self.nodes.len();
        let ready: Vec<(usize, usize)> =
            (0..n).flat_map(|a| (0..n).map(move |b| (a, b))).filter(|&(a, b)| !self.dead[b] && !self.links[a][b].is_empty()).collect();
        if ready.is_empty() {
            return false;
        }
        let (a, b) = ready[self.rng.gen_range(0..ready.len())];
        let m = self.links[a][b].pop_front().unwrap();
        self.nodes[b].receive(a, m);
        self.out(b, tamper);
        true
    }
    fn random_act(&mut self, tamper: &mut dyn FnMut(usize, usize, Msg) -> Msg) -> bool {
        let Some(i) = (0..self.nodes.len()).find(|&i| !self.dead[i] && self.nodes[i].my_turn()) else { return false };
        let l = self.nodes[i].game.hand.as_ref().unwrap().legal().unwrap();
        let a = match self.rng.gen_range(0..10) {
            0 | 1 if !l.can_check => Action::Fold,
            2..=4 if l.can_raise => Action::Raise { to: self.rng.gen_range(l.min_to..=l.max_to) },
            _ if l.can_check => Action::Check,
            _ => Action::Call,
        };
        assert!(self.nodes[i].act(a));
        self.out(i, tamper);
        true
    }
    fn start(&mut self, tamper: &mut dyn FnMut(usize, usize, Msg) -> Msg) -> bool {
        let mut any = false;
        for i in 0..self.nodes.len() {
            if !self.dead[i] && self.nodes[i].can_start() && self.nodes[i].start_hand() {
                any = true;
            }
            self.out(i, tamper);
        }
        any
    }
}

/// Chips given to the dealer are gone for everybody alike, and never the last ones.
#[test]
fn tips_leave_the_match() {
    let (mut given, mut taken) = (0, 0);
    for seed in 0..8 {
        let n = 2 + seed as usize % 5;
        let mut net = Net::new(n, 100 + seed);
        let mut hands = 0;
        while net.start(&mut honest) {
            hands += 1;
            assert!(hands < 200);
            while net.deliver(&mut honest) || net.random_act(&mut honest) {
                let i = net.rng.gen_range(0..n);
                given += net.nodes[i].tip().unwrap_or(0);
            }
            assert!(net.nodes.iter().all(|x| x.fault.is_none()));
            let at = net.nodes.iter().position(|x| x.game.hand_no == hands).unwrap();
            assert!(net.nodes.iter().filter(|x| x.game.hand_no == hands).all(|x| x.game.stacks == net.nodes[at].game.stacks));
            let tips: u64 = net.events[at].iter().map(|e| if let Event::Tip { amount, stack, .. } = e { assert!(*stack >= 20); *amount } else { 0 }).sum();
            assert_eq!(net.nodes[at].game.stacks.iter().sum::<u64>() + tips, 200 * n as u64);
            for e in net.events[at].windows(2) {
                assert!(!matches!((&e[0], &e[1]), (Event::Turn { .. }, Event::Turn { .. })), "asked twice");
            }
            taken = taken.max(tips);
        }
    }
    assert!(given > 0 && taken > 0);
}

fn honest(_: usize, _: usize, m: Msg) -> Msg {
    m
}

#[test]
fn honest_matches_agree_everywhere() {
    for seed in 0..12 {
        let n = 2 + seed as usize % 5;
        let mut net = Net::new(n, seed);
        let mut hands = 0;
        while net.start(&mut honest) {
            hands += 1;
            assert!(hands < 200);
            while net.deliver(&mut honest) || net.random_act(&mut honest) {}
            for x in &net.nodes {
                assert_eq!(x.fault, None);
            }
            let playing: Vec<_> = net.nodes.iter().filter(|x| x.game.hand_no == hands).collect();
            assert!(playing.iter().all(|x| x.game.stacks == playing[0].game.stacks));
            assert_eq!(playing[0].game.stacks.iter().sum::<u64>(), 200 * n as u64);
        }
        // Everyone's own cards were seen only by them.
        for (i, ev) in net.events.iter().enumerate() {
            assert!(ev.iter().all(|e| !matches!(e, Event::Hole { seat, .. } if *seat != i)));
        }
    }
}

/// Seat 0 misbehaves in one message of each kind; every victim must notice and
/// name seat 0, and no honest player may be blamed.
#[test]
fn cheaters_are_named() {
    type Trick = fn(&Msg) -> Option<Msg>;
    let tricks: [(&str, Trick); 9] = [
        ("key", |m| if let Msg::Key(k, tip) = m { let mut k = k.clone(); k[40] ^= 1; Some(Msg::Key(k, *tip)) } else { None }),
        ("shuffle", |m| if let Msg::Shuffle(k) = m { let mut k = k.clone(); k.swap(64 * 3, 64 * 9); for i in 0..64 { k.swap(64 * 3 + i, 64 * 9 + i) } Some(Msg::Shuffle(k)) } else { None }),
        ("hole", |m| if let Msg::Hole(n) = m { let mut n = n.clone(); n[1][77] ^= 1; Some(Msg::Hole(n)) } else { None }),
        ("false accusation", |m| if let Msg::Ready = m { Some(Msg::Complain(1, vec![9; 128])) } else { None }),
        ("board", |m| if let Msg::Board(t) = m { let mut t = t.clone(); t.reverse(); t[0][100] ^= 1; Some(Msg::Board(t)) } else { None }),
        ("show", |m| if let Msg::Show([a, b]) = m { Some(Msg::Show([b.clone(), a.clone()])) } else { None }),
        ("raise too much", |m| if let Msg::Act(..) = m { Some(Msg::Act(Action::Raise { to: 99_999 }, vec![])) } else { None }),
        ("fold without tokens", |m| if let Msg::Act(Action::Fold, t) = m { if t.is_empty() { None } else { Some(Msg::Act(Action::Fold, vec![])) } } else { None }),
        ("false record", |m| if let Msg::End(_) = m { Some(Msg::End([7; 32])) } else { None }),
    ];
    for (name, trick) in tricks {
        let mut caught = 0;
        for seed in 0..40 {
            let mut net = Net::new(3, 1000 + seed);
            let mut done = false;
            let mut t = |from: usize, _to: usize, m: Msg| {
                if from != 0 { return m; }
                match trick(&m) { Some(x) => { done = true; x } None => m }
            };
            for _ in 0..6 {
                if !net.start(&mut t) { break; }
                while net.nodes[1].fault.is_none() && net.nodes[2].fault.is_none() && (net.deliver(&mut t) || net.random_act(&mut t)) {}
                if net.nodes.iter().any(|x| x.fault.is_some()) { break; }
            }
            for v in 1..3 {
                if let Some(f) = &net.nodes[v].fault {
                    assert_eq!(f.seat, 0, "{name}: blamed an honest player: {f:?}");
                    caught += 1;
                }
            }
            if done { assert!(net.nodes[1].fault.is_some() || net.nodes[2].fault.is_some(), "{name} went unnoticed (seed {seed})"); }
            if caught > 8 { break; }
        }
        assert!(caught > 0, "{name} never came up");
        println!("{name}: caught");
    }
}

/// A player vanishes at a random moment. The rest agree on what follows, no
/// chips appear from nowhere, and the quitter never comes out ahead.
fn quitting(seeds: std::ops::Range<u64>) {
    let (mut voids, mut played_on) = (0, 0);
    for seed in seeds {
        let n = 3 + seed as usize % 3;
        let mut net = Net::new(n, 5000 + seed);
        let quitter = seed as usize % n;
        let after = net.rng.gen_range(1..260);
        let mut steps = 0;
        let mut quit = false;
        for _ in 0..12 {
            let live = net.nodes.iter().enumerate().filter(|(i, _)| !net.dead[*i]).any(|(_, x)| x.can_start());
            if !live || !net.start(&mut honest) { break; }
            loop {
                steps += 1;
                if steps == after && net.nodes[quitter].game.stacks[quitter] > 0 {
                    if seed % 2 == 0 {
                        net.nodes[quitter].quit();
                        net.out(quitter, &mut honest);
                    }
                    net.dead[quitter] = true;
                    // What they already sent still arrives; then the others vote them out.
                    while net.deliver(&mut honest) {}
                    // Leaving after winning it all changes nothing.
                    quit = !net.nodes[(quitter + 1) % n].game.over;
                    let agreed: Vec<usize> = (0..n).filter(|&i| i != quitter).collect();
                    let phases: Vec<Phase> = agreed.iter().map(|&i| net.nodes[i].game.phase()).collect();
                    assert!(phases.windows(2).all(|w| w[0] == w[1]));
                    let before = net.events[agreed[0]].len();
                    let go_on = agreed.iter().all(|&i| net.nodes[i].can_do_without(quitter));
                    for &i in &agreed {
                        net.nodes[i].leave(quitter, go_on);
                        net.out(i, &mut honest);
                    }
                    if net.events[agreed[0]][before..].iter().any(|e| matches!(e, Event::Void { .. })) { voids += 1 } else { played_on += 1 }
                }
                if !(net.deliver(&mut honest) || net.random_act(&mut honest)) && steps > 0 { break; }
            }
            let alive: Vec<usize> = (0..n).filter(|&i| !net.dead[i]).collect();
            assert!(alive.iter().all(|&i| net.nodes[i].fault.is_none()), "{:?}", alive.iter().map(|&i| net.nodes[i].fault.clone()).collect::<Vec<_>>());
            let top = alive.iter().map(|&i| net.nodes[i].game.hand_no).max().unwrap();
            let sync: Vec<_> = alive.iter().filter(|&&i| net.nodes[i].game.hand_no == top).collect();
            for &&i in &sync {
                assert_eq!(net.nodes[i].game.stacks, net.nodes[*sync[0]].game.stacks);
                assert!(net.nodes[i].game.stacks.iter().sum::<u64>() <= 200 * n as u64);
                assert!(net.nodes[i].game.idle(), "seed {seed}: hand stuck in {:?}", net.nodes[i].game.phase());
                if quit { assert_eq!(net.nodes[i].game.stacks[quitter], 0); }
            }
        }
    }
    println!("{voids} hands voided, {played_on} carried on without the quitter");
    assert!(voids > 0 && played_on > 0);
}

#[test]
fn quitting_never_pays_1() {
    quitting(0..50);
}

#[test]
fn quitting_never_pays_2() {
    quitting(50..100);
}

#[test]
fn quitting_never_pays_3() {
    quitting(100..150);
}
