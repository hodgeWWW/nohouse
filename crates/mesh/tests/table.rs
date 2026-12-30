//! Tables talking over a bad network: random delays, lost frames, dead links
//! and players who vanish with half of their last words delivered.

use iroh::SecretKey;
use mesh::table::{Frame, News, Table};
use poker_core::hand::Action;
use poker_core::table::{Event, Rules};
use rand::{rngs::StdRng, Rng, SeedableRng};
use std::collections::BTreeMap;

struct World {
    t: Vec<Table>,
    /// (arrival time, from, to, frame)
    air: Vec<(f64, usize, usize, Frame)>,
    dead: Vec<bool>,
    cut: Vec<(usize, usize)>,
    loss: f64,
    now: f64,
    rng: StdRng,
    ends: Vec<BTreeMap<u32, String>>,
    notes: Vec<Vec<String>>,
    hand: Vec<u32>,
}

impl World {
    fn new(n: usize, seed: u64, loss: f64) -> Self {
        let keys: Vec<SecretKey> = (0..n).map(|_| SecretKey::generate()).collect();
        let ids: Vec<_> = keys.iter().map(|k| k.public()).collect();
        let id = [seed as u8; 32];
        let rules = Rules { stack: 300, bb: 20, raise_every: 2, short: false, scene: 0 };
        World {
            t: keys.into_iter().enumerate().map(|(i, k)| Table::new(i, k, ids.clone(), id, rules, 0.0)).collect(),
            air: vec![], dead: vec![false; n], cut: vec![], loss, now: 0.0, rng: StdRng::seed_from_u64(seed),
            ends: vec![BTreeMap::new(); n], notes: vec![vec![]; n], hand: vec![0; n],
        }
    }

    fn step(&mut self) {
        let n = self.t.len();
        self.now += 0.05;
        let (due, later): (Vec<_>, Vec<_>) = std::mem::take(&mut self.air).into_iter().partition(|a| a.0 <= self.now);
        self.air = later;
        for (_, from, to, f) in due {
            if !self.dead[to] {
                self.t[to].receive(from, f, self.now);
            }
        }
        for i in 0..n {
            if self.dead[i] {
                continue;
            }
            self.t[i].tick(self.now);
            if self.t[i].node().can_start() && self.rng.gen_bool(0.2) {
                self.t[i].start_hand(self.now);
            }
            if self.t[i].node().my_turn() && self.rng.gen_bool(0.3) {
                let l = self.t[i].node().game.hand.as_ref().unwrap().legal().unwrap();
                let a = match self.rng.gen_range(0..10) {
                    0 | 1 if !l.can_check => Action::Fold,
                    2..=4 if l.can_raise => Action::Raise { to: self.rng.gen_range(l.min_to..=l.max_to) },
                    _ if l.can_check => Action::Check,
                    _ => Action::Call,
                };
                assert!(self.t[i].act(a, self.now));
            }
            for (to, f) in self.t[i].take_out() {
                for p in 0..n {
                    if p != i && to.is_none_or(|x| x == p) && !self.cut.contains(&(i.min(p), i.max(p))) && !self.rng.gen_bool(self.loss) {
                        let at = self.now + self.rng.gen_range(0.02..0.3);
                        self.air.push((at, i, p, f.clone()));
                    }
                }
            }
            for e in self.t[i].take_news() {
                match e {
                    News::Game(Event::HandStart { hand, stacks, .. }) => {
                        self.hand[i] = hand;
                        self.ends[i].insert(hand, format!("{stacks:?}"));
                    }
                    News::Cheat { .. } | News::Broken { .. } | News::Removed => self.notes[i].push(serde_json::to_string(&e).unwrap()),
                    _ => {}
                }
            }
        }
    }

    fn agree(&self, who: &[usize]) {
        let all: std::collections::BTreeSet<u32> = who.iter().flat_map(|&i| self.ends[i].keys().copied()).collect();
        for h in all {
            let v: Vec<&String> = who.iter().filter_map(|&i| self.ends[i].get(&h)).collect();
            assert!(v.windows(2).all(|w| w[0] == w[1]), "hand {h}: {v:?}");
        }
    }
}

fn vanish(seeds: std::ops::Range<u64>) {
    for seed in seeds {
        let n = 3 + seed as usize % 3;
        let mut w = World::new(n, seed, if seed % 3 == 0 { 0.1 } else { 0.0 });
        if seed % 4 == 1 {
            w.cut.push((0, 1)); // these two only hear each other through the rest
        }
        // One or two players go, at random moments.
        let mut leavers: Vec<(usize, f64)> = vec![(seed as usize % n, w.rng.gen_range(1.0..40.0))];
        if n > 3 && seed % 2 == 0 {
            let near = leavers[0].1 + w.rng.gen_range(0.0..30.0);
            leavers.push(((seed as usize + 1) % n, near));
        }
        let mut steps = 0;
        while steps < 12_000 {
            steps += 1;
            w.step();
            for &(who, at) in &leavers {
                if !w.dead[who] && w.now > at {
                    if seed % 5 == 0 {
                        w.t[who].quit();
                        for (_, f) in w.t[who].take_out() {
                            for p in (0..n).filter(|&p| p != who) {
                                w.air.push((w.now + 0.1, who, p, f.clone()));
                            }
                        }
                    } else {
                        let rng = &mut w.rng;
                        w.air.retain(|a| a.1 != who || rng.gen_bool(0.5));
                    }
                    w.dead[who] = true;
                    let now = w.now;
                    (0..n).filter(|&i| i != who).for_each(|i| w.t[i].set_link(who, false, now));
                }
            }
            if (0..n).filter(|&i| !w.dead[i]).all(|i| w.t[i].over || w.t[i].node().game.over) {
                break;
            }
        }
        let alive: Vec<usize> = (0..n).filter(|&i| !w.dead[i]).collect();
        // If only knocked-out players are left, there is nobody to win. They
        // should all be told, and soon.
        if alive.iter().all(|&i| !w.t[i].node().voters().contains(&i) && w.t[i].node().voters().iter().all(|&v| w.dead[v])) && !w.t[alive[0]].node().game.over {
            println!("seed {seed}: everyone still in the match vanished");
            let last = leavers.iter().map(|l| l.1).fold(0.0, f64::max);
            for &i in &alive {
                assert!(w.t[i].over && w.now < last + 60.0, "seed {seed}, player {i}");
                assert_eq!(w.notes[i], [r#"{"ev":"broken","why":"nobody is answering"}"#], "seed {seed}, player {i}");
            }
            w.agree(&alive);
            continue;
        }
        if alive.iter().any(|&i| !w.notes[i].is_empty() || !w.t[i].node().game.over) {
            println!("leavers {leavers:?}");
            alive.iter().for_each(|&i| println!("{}", w.t[i].status()));
        }
        for &i in &alive {
            assert!(w.notes[i].is_empty(), "seed {seed}, player {i}: {:?}", w.notes[i]);
            assert!(w.t[i].node().game.over, "seed {seed}: never finished, waiting for {:?}, hands {:?}", w.t[i].node().waiting_for(), w.hand);
        }
        w.agree(&alive);
        let end: Vec<_> = alive.iter().map(|&i| w.t[i].node().game.stacks.clone()).collect();
        assert!(end.windows(2).all(|p| p[0] == p[1]), "seed {seed}: {end:?}");
    }
}

#[test]
fn vanishing_players_1() {
    vanish(0..16);
}
#[test]
fn vanishing_players_2() {
    vanish(16..32);
}
#[test]
fn vanishing_players_3() {
    vanish(32..48);
}

#[test]
fn a_short_blackout_removes_nobody() {
    let mut w = World::new(3, 7, 0.0);
    for k in 0..12_000 {
        if k == 200 {
            w.cut = vec![(0, 1), (0, 2)];
            for i in 1..3 { w.t[i].set_link(0, false, 10.0); w.t[0].set_link(i, false, 10.0); }
        }
        if k == 380 { // nine seconds later
            w.cut.clear();
            for i in 1..3 { w.t[i].set_link(0, true, 19.0); w.t[0].set_link(i, true, 19.0); }
        }
        w.step();
        if (0..3).all(|i| w.t[i].node().game.over) { break; }
    }
    assert!(w.notes.iter().all(|n| n.is_empty()), "{:?}", w.notes);
    assert!((0..3).all(|i| (0..3).all(|j| !w.t[i].node().game.gone(j))));
    assert_eq!(w.t[0].node().game.stacks, w.t[1].node().game.stacks);
    w.agree(&[0, 1, 2]);
}

#[test]
fn a_two_faced_player_is_exposed() {
    // Player 0 runs two copies of the game with the same key and shows one to
    // each opponent.
    let keys: Vec<SecretKey> = (0..3).map(|_| SecretKey::generate()).collect();
    let ids: Vec<_> = keys.iter().map(|k| k.public()).collect();
    let rules = Rules { stack: 300, bb: 20, raise_every: 2, short: false, scene: 0 };
    let mk = |i: usize| Table::new(i, keys[i].clone(), ids.clone(), [3; 32], rules, 0.0);
    let (mut a, mut b, mut x, mut y) = (mk(0), mk(0), mk(1), mk(2));
    for t in [&mut a, &mut b, &mut x, &mut y] { t.start_hand(0.0); }
    for (_, f) in a.take_out() { x.receive(0, f, 0.1); }
    for (_, f) in b.take_out() { y.receive(0, f, 0.1); }
    let mut now = 0.1;
    for _ in 0..60 {
        now += 0.1;
        x.tick(now);
        y.tick(now);
        for (_, f) in x.take_out() { y.receive(1, f, now); }
        for (_, f) in y.take_out() { x.receive(2, f, now); }
    }
    for t in [&mut x, &mut y] {
        assert!(t.take_news().iter().any(|n| matches!(n, News::Cheat { seat: 0, .. })));
        assert!(t.over);
    }
}

/// The host's computer goes dark and takes its bots with it. Whoever is left
/// must get on with the match, and soon.
#[test]
fn a_whole_computer_goes_dark() {
    for seed in 0..24 {
        let n = 4 + seed as usize % 3;
        let stay = 1 + seed as usize % 2;
        let mut w = World::new(n, 500 + seed, 0.0);
        let at = w.rng.gen_range(1.0..40.0);
        while w.now < at && !w.t[n - 1].node().game.over {
            w.step();
        }
        if (n - stay..n).any(|i| w.t[i].node().game.over || w.t[i].node().game.stacks[i] == 0) {
            continue;
        }
        for i in 0..n - stay {
            w.dead[i] = true;
        }
        let gone = w.now;
        // A connection counts as lost after twelve seconds of silence.
        while w.now < gone + 12.0 {
            w.step();
        }
        for i in n - stay..n {
            for d in 0..n - stay {
                w.t[i].set_link(d, false, w.now);
            }
        }
        let free = |w: &World| (n - stay..n).all(|i| (0..n - stay).all(|d| w.t[i].node().game.gone(d) || w.t[i].node().game.stacks[d] == 0) || w.t[i].node().game.over);
        while !free(&w) {
            w.step();
            assert!(w.now < gone + 200.0, "seed {seed}: {}", w.t[n - 1].status());
        }
        println!("seed {seed}: {} of {n} gone, on again after {:.0} s", n - stay, w.now - gone);
        while !(n - stay..n).all(|i| w.t[i].node().game.over) {
            w.step();
            assert!(w.now < gone + 900.0, "seed {seed}: {}", w.t[n - 1].status());
        }
        assert!((n - stay..n).all(|i| w.notes[i].is_empty()), "{:?}", w.notes);
    }
}

/// The host leaves and the bots on the same computer say goodbye with it. Their
/// last words reach only some of the others, and some only each other.
#[test]
fn several_leave_at_once() {
    for seed in 0..60 {
        let n = 4 + seed as usize % 3;
        let stay = 2;
        let mut w = World::new(n, 900 + seed, 0.0);
        let at = w.rng.gen_range(1.0..30.0);
        while w.now < at {
            w.step();
        }
        if (n - stay..n).any(|i| w.t[i].node().game.over || w.t[i].node().game.stacks[i] == 0) {
            continue;
        }
        // They go one after another, still hearing each other for a while.
        let mut leaving: Vec<(usize, f64)> = (0..n - stay).map(|i| (i, w.now + w.rng.gen_range(0.0..0.6))).collect();
        let gone = w.now;
        while !(n - stay..n).all(|i| w.t[i].node().game.over) {
            for (i, at) in std::mem::take(&mut leaving) {
                if w.now < at {
                    leaving.push((i, at));
                    continue;
                }
                w.t[i].quit();
                for (_, f) in w.t[i].take_out() {
                    for p in (0..n).filter(|&p| p != i) {
                        if w.rng.gen_bool(0.6) {
                            w.air.push((w.now + 0.1, i, p, f.clone()));
                        }
                    }
                }
                let rng = &mut w.rng;
                w.air.retain(|a| a.1 != i || rng.gen_bool(0.6));
                w.dead[i] = true;
                for k in n - stay..n {
                    w.t[k].set_link(i, false, w.now);
                }
            }
            w.step();
            assert!(w.now < gone + 600.0, "seed {seed}: {}\n{}", w.t[n - 2].status(), w.t[n - 1].status());
        }
        assert!((n - stay..n).all(|i| w.notes[i].is_empty()), "seed {seed}: {:?}", w.notes);
        w.agree(&[n - 2, n - 1]);
    }
}
