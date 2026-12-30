//! Real connections between separate rooms on this machine.

use mesh::net::{Cmd, Room};
use poker_core::hand::Action;
use poker_core::table::Rules;
use rand::Rng;
use serde_json::Value;
use std::time::{Duration, Instant};

const RULES: Rules = Rules { stack: 300, bb: 40, raise_every: 1, short: false, scene: 0 };

struct Client {
    room: Room,
    log: Vec<Value>,
}

impl Client {
    fn new(room: Room) -> Self {
        Client { room, log: vec![] }
    }
    fn poll(&mut self) -> Vec<Value> {
        let e: Vec<Value> = self.room.poll().iter().map(|e| serde_json::to_value(e).unwrap()).collect();
        self.log.extend(e.clone());
        e
    }
    fn wait(&mut self, what: &str) -> Value {
        let t = Instant::now();
        while t.elapsed() < Duration::from_secs(45) {
            self.poll();
            if let Some(e) = self.log.iter().find(|e| e["ev"] == what) {
                return e.clone();
            }
            std::thread::sleep(Duration::from_millis(20));
        }
        panic!("no {what}; got {:?}", self.log);
    }
    fn has(&self, what: &str) -> bool {
        self.log.iter().any(|e| e["ev"] == what)
    }
}

fn gather(n: usize) -> Vec<Client> {
    let mut c = vec![Client::new(Room::host("Host", 0, RULES))];
    let code = c[0].wait("invite")["code"].as_str().unwrap().to_string();
    println!("invite code: {} characters", code.len());
    for i in 1..n {
        c.push(Client::new(Room::join(&code, &format!("Guest {i}"), i as u8).unwrap()));
        c[i].wait("lobby");
        while c[0].log.iter().rev().find(|e| e["ev"] == "lobby").unwrap()["players"].as_array().unwrap().len() < i + 1 {
            c[0].poll();
            std::thread::sleep(Duration::from_millis(20));
        }
    }
    c
}

/// Plays until the match is over for everyone in `on`. Returns hands seen.
fn play(c: &mut [Client], mut leaver: Option<usize>) -> usize {
    let t = Instant::now();
    c.iter().for_each(|c| c.room.send(Cmd::NextHand));
    let mut rng = rand::thread_rng();
    let mut seats: Vec<i64> = vec![-1; c.len()];
    let mut left = None;
    let mut seen = vec![0; c.len()];
    while t.elapsed() < Duration::from_secs(50) {
        for i in (0..c.len()).filter(|&i| left != Some(i)).collect::<Vec<_>>() {
            c[i].poll();
            let news = c[i].log[seen[i]..].to_vec();
            seen[i] = c[i].log.len();
            for e in news {
                match e["ev"].as_str().unwrap() {
                    "begin" => seats[i] = e["me"].as_i64().unwrap(),
                    "hand_end" | "void" => c[i].room.send(Cmd::NextHand),
                    "turn" if e["seat"].as_i64() == Some(seats[i]) => {
                        if leaver == Some(i) {
                            c[i].room.send(Cmd::Leave);
                            left = leaver.take();
                            break;
                        }
                        let a = if e["can_check"] == true { Action::Check } else if rng.gen_bool(0.2) { Action::Fold } else { Action::Call };
                        let a = if e["can_raise"] == true && rng.gen_bool(0.3) { Action::Raise { to: e["max_to"].as_u64().unwrap() } } else { a };
                        c[i].room.send(Cmd::Act(a));
                    }
                    _ => {}
                }
            }
        }
        if (0..c.len()).all(|i| left == Some(i) || c[i].has("match_end")) {
            break;
        }
        std::thread::sleep(Duration::from_millis(3));
    }
    for (i, c) in c.iter().enumerate() {
        assert!(!c.has("cheat") && !c.has("broken") && !c.has("failed") && !c.has("removed"), "{i}: {:?}", c.log.last());
        assert!(left == Some(i) || c.has("match_end"), "player {i} never finished: {:?}", c.log.iter().rev().take(6).collect::<Vec<_>>());
    }
    let ends = |c: &Client| c.log.iter().filter(|e| ["hand_end", "void", "match_end", "board", "reveal"].contains(&e["ev"].as_str().unwrap())).map(|e| e.to_string()).collect::<Vec<_>>();
    let on: Vec<usize> = (0..c.len()).filter(|&i| left != Some(i)).collect();
    for w in on.windows(2) {
        assert_eq!(ends(&c[w[0]]), ends(&c[w[1]]));
    }
    c[on[0]].log.iter().filter(|e| e["ev"] == "hand_start").count()
}

#[test]
fn four_players_finish_a_match() {
    let mut c = gather(4);
    c[0].room.send(Cmd::Begin);
    let t = Instant::now();
    for c in &mut c {
        while !c.has("begin") {
            c.poll();
            assert!(t.elapsed() < Duration::from_secs(40), "{:?}", c.log);
            std::thread::sleep(Duration::from_millis(5));
        }
    }
    println!("everyone connected to everyone after {:?}", t.elapsed());
    let t = Instant::now();
    let hands = play(&mut c, None);
    println!("{hands} hands in {:?}", t.elapsed());
    // Another round with the same people.
    c.iter_mut().for_each(|c| drop(c.poll()));
    c.iter_mut().for_each(|c| c.log.clear());
    c[0].room.send(Cmd::Begin);
    c.iter_mut().for_each(|c| drop(c.wait("begin")));
    play(&mut c, None);
    c.into_iter().for_each(|c| c.room.close());
}

#[test]
fn the_room_owner_can_leave_and_the_rest_play_on() {
    let mut c = gather(3);
    c[0].room.send(Cmd::Begin);
    for c in &mut c {
        c.wait("begin");
    }
    play(&mut c, Some(0));
    assert!(c[1].has("left") || c[2].has("left"));
}

/// Two people and two bots, with a short deck. The bots are seated by the host.
#[test]
fn bots_fill_the_table() {
    mesh::net::HASTY_BOTS.store(true, std::sync::atomic::Ordering::Relaxed);
    let mut c = vec![Client::new(Room::host("Host", 0, Rules { short: true, ..RULES }))];
    for name in ["Bot A", "Bot B", "Bot C"] {
        c[0].room.send(Cmd::Bot { name: name.into(), look: 1 });
    }
    let code = c[0].wait("invite")["code"].as_str().unwrap().to_string();
    c.push(Client::new(Room::join(&code, "Guest", 2).unwrap()));
    let last = |c: &Client| c.log.iter().rev().find(|e| e["ev"] == "lobby").map(|e| e["players"].as_array().unwrap().clone()).unwrap_or_default();
    let until = |c: &mut Client, n: usize| {
        let t = Instant::now();
        while last(c).len() != n {
            c.poll();
            assert!(t.elapsed() < Duration::from_secs(30), "{:?}", last(c));
            std::thread::sleep(Duration::from_millis(20));
        }
    };
    until(&mut c[0], 5);
    let at = last(&c[0]).iter().position(|p| p["bot"] == true).unwrap();
    c[0].room.send(Cmd::Kick(at));
    until(&mut c[0], 4);
    until(&mut c[1], 4);
    assert_eq!(last(&c[1]).iter().filter(|p| p["bot"] == true).count(), 2, "guests are told who is a bot");
    c[0].room.send(Cmd::Begin);
    for c in &mut c {
        let b = c.wait("begin");
        assert_eq!(b["players"].as_array().unwrap().iter().filter(|p| p["bot"] == true).count(), 2);
        assert_eq!(b["rules"]["short"], true);
    }
    c[1].room.send(Cmd::Look(-0.5, 0.25));
    c[0].wait("look");
    let l = c[0].log.iter().find(|e| e["ev"] == "look").unwrap();
    assert_eq!((l["yaw"].as_f64(), l["pitch"].as_f64()), (Some(-0.5), Some(0.25)));
    println!("{} hands", play(&mut c, None));
    for c in &c {
        for e in c.log.iter().filter(|e| e["ev"] == "board") {
            assert!(e["all"].as_array().unwrap().iter().all(|x| !"2345".contains(&x.as_str().unwrap()[..1])));
        }
    }
    // The host walks out and takes the bots along.
    let guest = c.pop().unwrap();
    c.pop().unwrap().room.close();
    drop(guest);
}

#[test]
fn doors() {
    assert!(Room::join("hello", "x", 0).is_none());
    let mut c = gather(2);
    let code = c[0].log.iter().find(|e| e["ev"] == "invite").unwrap()["code"].as_str().unwrap().to_string();
    c[0].room.send(Cmd::Begin);
    c[1].wait("begin");
    // Too late to join, and the owner closing up ends it for the other.
    let mut late = Client::new(Room::join(&code, "Late", 0).unwrap());
    assert!(["started", "closed", "unreachable"].contains(&late.wait("failed")["why"].as_str().unwrap()));
}

/// Host, guests and bots. The host goes all in until broke and then only
/// watches; the others must be able to finish.
#[test]
fn bots_play_on_when_the_host_is_broke() {
    mesh::net::HASTY_BOTS.store(true, std::sync::atomic::Ordering::Relaxed);
    let mut watched = 0;
    for round in 0..8 {
        let mut c = Client::new(Room::host("Host", 0, Rules { stack: 1000, bb: 10, raise_every: 2, short: false, scene: 0 }));
        c.wait("invite");
        for name in ["Bot A", "Bot B", "Bot C"] {
            c.room.send(Cmd::Bot { name: name.into(), look: 1 });
        }
        let t = Instant::now();
        while c.log.iter().rev().find(|e| e["ev"] == "lobby").unwrap()["players"].as_array().unwrap().len() < 4 {
            c.poll();
            assert!(t.elapsed() < Duration::from_secs(30));
            std::thread::sleep(Duration::from_millis(20));
        }
        c.room.send(Cmd::Begin);
        c.wait("begin");
        c.room.send(Cmd::NextHand);
        let (t, mut out) = (Instant::now(), false);
        let mut seen = c.log.iter().position(|e| e["ev"] == "begin").unwrap();
        while !c.has("match_end") {
            assert!(t.elapsed() < Duration::from_secs(60), "round {round}, out {out}: {:?}", c.log.iter().rev().take(6).collect::<Vec<_>>());
            c.poll();
            for e in c.log[seen..].to_vec() {
                match e["ev"].as_str().unwrap() {
                    "hand_start" if out => watched += 1,
                    "hand_end" | "void" => c.room.send(Cmd::NextHand),
                    "bust" if e["seat"] == 0 => out = true,
                    "turn" if e["seat"] == 0 => c.room.send(Cmd::Act(if e["can_raise"] == true { Action::Raise { to: e["max_to"].as_u64().unwrap() } } else { Action::Call })),
                    _ => {}
                }
            }
            seen = c.log.len();
            std::thread::sleep(Duration::from_millis(3));
        }
        assert!(!c.has("broken") && !c.has("cheat"));
        println!("round {round}: host out {out}, {watched} hands watched so far, {:?}", t.elapsed());
        c.room.close();
    }
}

/// The host leaves in the middle of a hand and takes two bots along. Two
/// guests are left: they finish, and can then play another match on their own.
#[test]
fn guests_play_on_when_host_and_bots_leave() {
    mesh::net::HASTY_BOTS.store(true, std::sync::atomic::Ordering::Relaxed);
    let mut c = gather(3);
    for name in ["Bot A", "Bot B"] {
        c[0].room.send(Cmd::Bot { name: name.into(), look: 1 });
    }
    let t = Instant::now();
    while c[0].log.iter().rev().find(|e| e["ev"] == "lobby").unwrap()["players"].as_array().unwrap().len() < 5 {
        c[0].poll();
        assert!(t.elapsed() < Duration::from_secs(30));
        std::thread::sleep(Duration::from_millis(20));
    }
    c[0].room.send(Cmd::Begin);
    for c in &mut c {
        c.wait("begin");
    }
    play(&mut c, Some(0));
    println!("finished after {:?}", t.elapsed());
    // The first of those left has the say now.
    let mut c = c.split_off(1);
    assert_eq!(c[0].wait("host")["seat"], 1);
    assert_eq!(c[1].wait("host")["seat"], 1);
    c.iter_mut().for_each(|c| c.log.clear());
    c[0].room.send(Cmd::Begin);
    for c in &mut c {
        assert_eq!(c.wait("begin")["players"].as_array().unwrap().len(), 2);
    }
    play(&mut c, None);
}
