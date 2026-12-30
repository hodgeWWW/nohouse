//! A tiny internet on this machine, for trying the public lobby offline: a DHT
//! and a relay. Start copies of the game with the two variables it prints.
//!
//!     cargo run --release -p mesh --example lab

use iroh_relay::server::{RelayConfig, Server, ServerConfig};
use std::net::Ipv4Addr;

#[tokio::main]
async fn main() {
    let net = mainline::Testnet::builder(12).build().unwrap();
    let mut c = ServerConfig::default();
    c.relay = Some(RelayConfig::new((Ipv4Addr::LOCALHOST, 0)));
    let relay = Server::spawn(c).await.unwrap();
    println!("export NOHOUSE_DHT={}", net.bootstrap[..3].join(","));
    println!("export NOHOUSE_RELAY=http://{}", relay.http_addr().unwrap());
    std::future::pending::<()>().await
}
