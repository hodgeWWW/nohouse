//! The only door between the Rust core and the Unreal client: one function that
//! takes a JSON object and returns another, so nothing has to agree on layouts.

use mesh::lobby::Lobby;
use mesh::net::{Cmd, Public, Room};
use poker_core::cards::Card;
use poker_core::eval;
use poker_core::hand::Action;
use poker_core::table::Rules;
use serde_json::{json, Value};
use session::practice::{Practice, Table};
use std::collections::HashMap;
use std::ffi::{c_char, CStr, CString};
use std::sync::{Mutex, MutexGuard};
use std::time::Instant;

/// Something that goes on until it is closed. The client only holds its number.
enum Running {
    /// Practice against bots, dealt with the same encrypted deck as online
    /// play. The human always sits in seat 0.
    Practice(Table),
    /// A room shared with friends, connected directly to each of them.
    Online(Room),
    /// Looks for rooms that anyone can find.
    Finder(Lobby),
    /// Keeps the game itself up to date.
    Updater(update::Update),
}

#[derive(Default)]
struct Open {
    last: u64,
    all: HashMap<u64, Running>,
}

static OPEN: Mutex<Option<Open>> = Mutex::new(None);

fn open() -> MutexGuard<'static, Option<Open>> {
    let mut o = OPEN.lock().unwrap_or_else(|e| e.into_inner());
    o.get_or_insert_with(Open::default);
    o
}

fn keep(r: Running) -> Value {
    let mut o = open();
    let o = o.as_mut().unwrap();
    o.last += 1;
    o.all.insert(o.last, r);
    json!({ "id": o.last })
}

/// `ask` is a JSON object in UTF-8 with an "op". The answer must be given back
/// to [`nh_free`]. Null only if `ask` is null.
///
/// # Safety
/// `ask` must be null or a string that ends in a zero byte.
#[no_mangle]
pub unsafe extern "C" fn nh_call(ask: *const c_char) -> *mut c_char {
    if ask.is_null() {
        return std::ptr::null_mut();
    }
    let ask = CStr::from_ptr(ask).to_string_lossy();
    let out = std::panic::catch_unwind(|| answer(&ask)).unwrap_or_else(|_| json!({ "error": "the core crashed" }));
    CString::new(out.to_string()).unwrap_or_default().into_raw()
}

/// # Safety
/// `text` must be null or come from [`nh_call`], and not be used again.
#[no_mangle]
pub unsafe extern "C" fn nh_free(text: *mut c_char) {
    if !text.is_null() {
        drop(CString::from_raw(text));
    }
}

fn text(v: &Value, k: &str) -> String {
    v[k].as_str().unwrap_or_default().to_owned()
}

fn number(v: &Value, k: &str) -> i64 {
    v[k].as_i64().or_else(|| v[k].as_f64().map(|f| f as i64)).unwrap_or(0)
}

fn rules(v: &Value) -> Rules {
    let bb = number(v, "bb").clamp(2, 1_000_000) as u64;
    Rules {
        stack: (number(v, "stack").clamp(2, 1_000_000_000) as u64).max(bb),
        bb,
        raise_every: number(v, "raise_every").clamp(0, 1000) as u32,
        short: v["short"].as_bool().unwrap_or(false),
        scene: number(v, "scene").clamp(0, 255) as u8,
    }
}

fn action(v: &Value) -> Option<Action> {
    Some(match v["kind"].as_str()? {
        "fold" => Action::Fold,
        "check" => Action::Check,
        "call" => Action::Call,
        "raise" => Action::Raise { to: u64::try_from(number(v, "to")).ok()? },
        _ => return None,
    })
}

fn answer(ask: &str) -> Value {
    let v: Value = serde_json::from_str(ask).unwrap_or_default();
    let op = v["op"].as_str().unwrap_or_default();
    match op {
        "probe" => probe(),
        "best_hand" => best_hand(&v),
        "practice" => keep(Running::Practice(Table::new(number(&v, "seats").clamp(2, 6) as usize, !v["demo"].as_bool().unwrap_or(false), rules(&v)))),
        "host" => keep(Running::Online(Room::host(&text(&v, "name"), number(&v, "look") as u8, rules(&v)))),
        "join" => match Room::join(&text(&v, "code"), &text(&v, "name"), number(&v, "look") as u8) {
            Some(r) => keep(Running::Online(r)),
            None => json!({ "error": "not an invite" }),
        },
        "finder" => keep(Running::Finder(Lobby::open())),
        "updater" => keep(Running::Updater(update::Update::start(&text(&v, "api"), &text(&v, "repo"), &text(&v, "version"), &text(&v, "program"), std::env::current_exe().ok()))),
        // True if this copy was only started to replace an older one.
        "finish_install" => json!({ "done": update::finish_install() }),
        "close" => close(number(&v, "id") as u64, v["wait"].as_bool().unwrap_or(false)),
        _ => {
            let o = open();
            match o.as_ref().and_then(|o| o.all.get(&(number(&v, "id") as u64))) {
                Some(r) => tell(r, op, &v).unwrap_or_else(|| json!({ "error": "unknown op" })),
                None => json!({ "error": "unknown op or nothing open under this id" }),
            }
        }
    }
}

fn tell(r: &Running, op: &str, v: &Value) -> Option<Value> {
    let done = json!({});
    if op == "poll" {
        // New events since the last time.
        let events = match r {
            Running::Practice(t) => json!(t.poll()),
            Running::Online(r) => json!(r.poll()),
            Running::Finder(l) => json!(l.poll()),
            Running::Updater(u) => json!(u.poll()),
        };
        return Some(json!({ "events": events }));
    }
    match r {
        Running::Practice(t) => match op {
            "next_hand" => t.next_hand(),
            "act" => t.act(action(v)?),
            "bot_act" => t.bot_act(),
            "tip" => t.tip(),
            _ => return None,
        },
        Running::Online(r) => r.send(match op {
            "next_hand" => Cmd::NextHand,
            "act" => Cmd::Act(action(v)?),
            "emote" => Cmd::Emote(number(v, "what") as u8),
            "tip" => Cmd::Tip,
            // Radians left and up.
            "look" => Cmd::Look(v["yaw"].as_f64()? as f32, v["pitch"].as_f64()? as f32),
            "rules" => Cmd::Rules(rules(v)),
            // An empty password lets anyone in.
            "public" => Cmd::Public(Some(Public { title: text(v, "title"), password: text(v, "password").trim().into() })),
            "private" => Cmd::Public(None),
            "bot" => Cmd::Bot { name: text(v, "name"), look: number(v, "look") as u8 },
            "kick" => Cmd::Kick(number(v, "place") as usize),
            "begin" => Cmd::Begin,
            _ => return None,
        }),
        Running::Finder(l) => match op {
            "knock" => l.knock(&text(v, "room"), &text(v, "password")),
            _ => return None,
        },
        Running::Updater(u) => match op {
            "install" => return Some(json!({ "done": u.install() })),
            _ => return None,
        },
    }
    Some(done)
}

/// Saying goodbye to a room takes a moment and is done in the background.
/// `wait` holds the program open for it, for up to three seconds.
fn close(id: u64, wait: bool) -> Value {
    let gone = open().as_mut().and_then(|o| o.all.remove(&id));
    if let Some(r) = gone {
        let t = std::thread::spawn(move || match r {
            Running::Online(r) => r.close(),
            other => drop(other),
        });
        if wait {
            let _ = t.join();
        }
    }
    json!({})
}

/// The best hand in 1 to 7 cards.
fn best_hand(v: &Value) -> Value {
    let names = v["cards"].as_array().cloned().unwrap_or_default();
    let c: Vec<Card> = names.iter().filter_map(|c| c.as_str()?.parse().ok()).collect();
    if c.len() != names.len() || !(1..=7).contains(&c.len()) {
        return json!({ "error": "not a hand" });
    }
    let s = eval::score(&c, v["short"].as_bool().unwrap_or(false));
    json!({ "rank": eval::name(s), "of": eval::key_ranks(s) })
}

/// Six computer players play one hand with the encrypted deck. Shows that the
/// core works inside whatever program has loaded it.
fn probe() -> Value {
    let t = Instant::now();
    let mut g = Practice::new(6, false, Rules { stack: 1000, bb: 20, raise_every: 0, short: false, scene: 0 });
    g.next_hand();
    let mut events = vec![];
    // A hand is over long before this; the limit only stops a broken one.
    for _ in 0..100_000 {
        if g.busy() {
            g.tick();
        } else if !g.bot_act() {
            break;
        }
        events.extend(g.take_events());
    }
    json!({ "version": env!("CARGO_PKG_VERSION"), "ms": t.elapsed().as_millis() as u64, "events": events.len(), "last": events.last() })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_hand_is_played_to_its_end() {
        let ask = CString::new(r#"{"op":"probe"}"#).unwrap();
        let v: Value = unsafe {
            let p = nh_call(ask.as_ptr());
            let v = serde_json::from_slice(CStr::from_ptr(p).to_bytes()).unwrap();
            nh_free(p);
            v
        };
        assert!(v["events"].as_u64().unwrap() > 10, "{v}");
        assert_eq!(v["last"]["ev"], "hand_end", "{v}");
    }

    #[test]
    fn nonsense_is_refused() {
        assert!(answer("{")["error"].is_string());
        assert!(answer(r#"{"op":"act","id":999}"#)["error"].is_string());
    }

    #[test]
    fn a_practice_table_deals_and_closes() {
        let id = answer(r#"{"op":"practice","seats":3,"stack":1000,"bb":10,"demo":true}"#)["id"].clone();
        answer(&json!({ "op": "next_hand", "id": id }).to_string());
        let mut seen = vec![];
        for _ in 0..24_000 {
            let v = answer(&json!({ "op": "poll", "id": id }).to_string());
            for e in v["events"].as_array().unwrap() {
                if e["ev"] == "turn" {
                    answer(&json!({ "op": "bot_act", "id": id }).to_string());
                }
                seen.push(text(e, "ev"));
            }
            if seen.iter().any(|e| e == "hand_end") {
                break;
            }
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        assert!(seen.iter().any(|e| e == "hand_end"), "{seen:?}");
        answer(&json!({ "op": "close", "id": id, "wait": true }).to_string());
        assert!(answer(&json!({ "op": "poll", "id": id }).to_string())["error"].is_string());
    }

    #[test]
    fn hands_are_named() {
        assert_eq!(answer(r#"{"op":"best_hand","cards":["Ah","Ad","Kc"]}"#)["rank"], "pair");
    }
}
