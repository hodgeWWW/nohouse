//! The public lobby against a small DHT and a relay on this machine.

use iroh_relay::server::{RelayConfig, Server, ServerConfig};
use mainline::Testnet;
use mesh::lobby::{Lobby, Seen};
use mesh::net::{Cmd, Public, Room};
use poker_core::table::Rules;
use serde_json::Value;
use std::net::Ipv4Addr;
use std::time::{Duration, Instant};

const RULES: Rules = Rules { stack: 300, bb: 40, raise_every: 1, short: false, scene: 0 };

fn until<T>(what: &str, mut f: impl FnMut() -> Option<T>) -> T {
    let t = Instant::now();
    while t.elapsed() < Duration::from_secs(60) {
        if let Some(x) = f() {
            println!("{what}: {:?}", t.elapsed());
            return x;
        }
        std::thread::sleep(Duration::from_millis(20));
    }
    panic!("no {what}");
}

fn hear(r: &Room, want: impl Fn(&Value) -> bool) -> Option<Value> {
    r.poll().iter().map(|e| serde_json::to_value(e).unwrap()).inspect(|e| println!("  {}", e.to_string().chars().take(160).collect::<String>())).filter(want).last()
}

fn listed(l: &Lobby, n: usize) -> Option<Vec<mesh::lobby::Found>> {
    l.poll().into_iter().filter_map(|s| match s {
        Seen::Rooms { rooms, .. } if rooms.len() == n => Some(rooms),
        _ => None,
    }).last()
}

fn knock(l: &Lobby, id: &str, password: &str) -> Result<String, &'static str> {
    l.knock(id, password);
    until("answer to a knock", || {
        l.poll().into_iter().find_map(|s| match s {
            Seen::Open { code } => Some(Ok(code)),
            Seen::Shut { why } => Some(Err(why)),
            _ => None,
        })
    })
}

#[test]
fn strangers_find_rooms() {
    let rt = tokio::runtime::Runtime::new().unwrap();
    let net = Testnet::builder(12).build().unwrap();
    let mut c = ServerConfig::default();
    c.relay = Some(RelayConfig::new((Ipv4Addr::LOCALHOST, 0)));
    let relay = rt.block_on(Server::spawn(c)).unwrap();
    std::env::set_var("NOHOUSE_DHT", net.bootstrap[..3].join(","));
    std::env::set_var("NOHOUSE_RELAY", format!("http://{}", relay.http_addr().unwrap()));

    let host = |name: &str, title: &str, password: &str| {
        let r = Room::host(name, 1, RULES);
        r.send(Cmd::Public(Some(Public { title: title.into(), password: password.into() })));
        r
    };
    let open = host("Ann", "Come\u{202e} in\n", "");
    let locked = host("Bob", "Members", "fish");
    let private = Room::host("Eve", 0, RULES);
    for r in [&open, &locked] {
        until("listed", || hear(r, |e| e["ev"] == "listing" && e["state"] == "on"));
    }
    let lobby = Lobby::open();
    let rooms = until("both rooms", || listed(&lobby, 2));
    println!("{}", serde_json::to_string(&rooms).unwrap());
    assert_eq!((&rooms[0].sign.title[..], rooms[0].sign.locked, rooms[0].sign.players), ("Come in", false, 1));
    assert_eq!((&rooms[1].sign.title[..], rooms[1].sign.locked), ("Members", true));

    assert_eq!(knock(&lobby, &rooms[1].id, "bird"), Err("password"));
    assert_eq!(knock(&lobby, &rooms[1].id, ""), Err("password"));
    let code = knock(&lobby, &rooms[1].id, "fish").unwrap();
    let full = |n: usize| move |e: &Value| e["ev"] == "lobby" && e["players"].as_array().unwrap().len() == n;
    let guest = Room::join(&code, "Cat", 2).unwrap();
    until("guest in the locked room", || hear(&guest, full(2)));

    let code = knock(&lobby, &rooms[0].id, "").unwrap();
    let guest = Room::join(&code, "Dan", 2).unwrap();
    until("guest in the open room", || hear(&guest, full(2)));
    let two = until("the list to show the guest", || listed(&lobby, 2).filter(|r| r.iter().all(|r| r.sign.players == 2)));
    assert_eq!(two.len(), 2);

    // Not welcome after all, and then the room goes private.
    open.send(Cmd::Kick(1));
    until("goodbye", || hear(&guest, |e| e["why"] == "kicked"));
    open.send(Cmd::Public(None));
    until("one room", || listed(&lobby, 1));
    assert_eq!(knock(&lobby, &rooms[0].id, ""), Err("closed"));
    // A match begins: nobody can walk in on it.
    locked.send(Cmd::Begin);
    until("no rooms", || listed(&lobby, 0));
    drop(private);
}
