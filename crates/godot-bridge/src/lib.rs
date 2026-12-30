//! The only door between the Rust core and the Godot client. The client gets
//! public events plus the local player's own cards, and nothing else.

use godot::prelude::*;
use mesh::lobby::Lobby;
use mesh::net::{Cmd, Public, Room};
use poker_core::cards::Card;
use poker_core::eval;
use poker_core::hand::Action;
use poker_core::table::Rules;
use session::practice;

struct NoHouse;

#[gdextension]
unsafe impl ExtensionLibrary for NoHouse {}

fn action(kind: &str, to: i64) -> Option<Action> {
    Some(match kind {
        "fold" => Action::Fold,
        "check" => Action::Check,
        "call" => Action::Call,
        "raise" => Action::Raise { to: u64::try_from(to).ok()? },
        _ => return None,
    })
}

fn rules(stack: i64, big_blind: i64, raise_every: i64, short: bool, scene: i64) -> Rules {
    let bb = big_blind.clamp(2, 1_000_000) as u64;
    Rules { stack: (stack.clamp(2, 1_000_000_000) as u64).max(bb), bb, raise_every: raise_every.clamp(0, 1000) as u32, short, scene: scene.clamp(0, 255) as u8 }
}

fn json<T: serde::Serialize>(events: &[T]) -> GString {
    GString::from(serde_json::to_string(events).unwrap_or_else(|_| "[]".into()).as_str())
}

/// Practice against bots, dealt with the same encrypted deck as online play.
/// The human always sits in seat 0.
#[derive(GodotClass)]
#[class(init, base=RefCounted)]
pub struct PracticeGame {
    game: Option<practice::Table>,
}

#[godot_api]
impl PracticeGame {
    /// Best hand in these cards, as {"rank": name, "of": [ranks]}. Empty if
    /// they are not 1 to 7 cards.
    #[func]
    fn best_hand(cards: PackedStringArray, short: bool) -> GString {
        let c: Vec<Card> = cards.as_slice().iter().filter_map(|c| c.to_string().parse().ok()).collect();
        if c.len() != cards.len() || !(1..=7).contains(&c.len()) {
            return GString::new();
        }
        let s = eval::score(&c, short);
        GString::from(serde_json::json!({ "rank": eval::name(s), "of": eval::key_ranks(s) }).to_string().as_str())
    }

    #[func]
    fn start(&mut self, seats: i64, stack: i64, big_blind: i64, raise_every: i64, short: bool, demo: bool) {
        self.game = Some(practice::Table::new(seats.clamp(2, 6) as usize, !demo, rules(stack, big_blind, raise_every, short, 0)));
    }

    #[func]
    fn next_hand(&self) {
        self.game.iter().for_each(|g| g.next_hand());
    }

    #[func]
    fn act(&self, kind: GString, to: i64) {
        if let (Some(g), Some(a)) = (&self.game, action(&kind.to_string(), to)) {
            g.act(a);
        }
    }

    #[func]
    fn bot_act(&self) {
        self.game.iter().for_each(|g| g.bot_act());
    }

    /// New events since the last call, as a JSON array.
    #[func]
    fn poll(&self) -> GString {
        json(&self.game.as_ref().map(|g| g.poll()).unwrap_or_default())
    }
}

/// A room shared with friends, connected directly to each of them.
#[derive(GodotClass)]
#[class(init, base=RefCounted)]
pub struct OnlineGame {
    room: Option<Room>,
}

#[godot_api]
impl OnlineGame {
    #[func]
    fn host(&mut self, name: GString, look: i64, stack: i64, big_blind: i64, raise_every: i64, short: bool, scene: i64) {
        self.room = Some(Room::host(&name.to_string(), look as u8, rules(stack, big_blind, raise_every, short, scene)));
    }

    /// False if the text is not an invite code.
    #[func]
    fn join(&mut self, code: GString, name: GString, look: i64) -> bool {
        self.room = Room::join(&code.to_string(), &name.to_string(), look as u8);
        self.room.is_some()
    }

    #[func]
    fn set_rules(&self, stack: i64, big_blind: i64, raise_every: i64, short: bool, scene: i64) {
        self.send(Cmd::Rules(rules(stack, big_blind, raise_every, short, scene)));
    }

    /// Shows the room in the public lobby. An empty password lets anyone in.
    #[func]
    fn set_public(&self, title: GString, password: GString) {
        self.send(Cmd::Public(Some(Public { title: title.to_string(), password: password.to_string().trim().into() })));
    }

    /// Only people with the invite can come.
    #[func]
    fn set_private(&self) {
        self.send(Cmd::Public(None));
    }

    /// Seats a computer player. Only the host, and only before the match.
    #[func]
    fn add_bot(&self, name: GString, look: i64) {
        self.send(Cmd::Bot { name: name.to_string(), look: look as u8 });
    }

    /// Lets the others see where I look, in radians left and up.
    #[func]
    fn look(&self, yaw: f64, pitch: f64) {
        self.send(Cmd::Look(yaw as f32, pitch as f32));
    }

    /// Only the host, and only before the match.
    #[func]
    fn kick(&self, place: i64) {
        self.send(Cmd::Kick(place as usize));
    }

    /// Only the player who opened the room can start a match.
    #[func]
    fn begin(&self) {
        self.send(Cmd::Begin);
    }

    #[func]
    fn next_hand(&self) {
        self.send(Cmd::NextHand);
    }

    #[func]
    fn act(&self, kind: GString, to: i64) {
        if let Some(a) = action(&kind.to_string(), to) {
            self.send(Cmd::Act(a));
        }
    }

    #[func]
    fn emote(&self, id: i64) {
        self.send(Cmd::Emote(id as u8));
    }

    #[func]
    fn poll(&self) -> GString {
        json(&self.room.as_ref().map(|r| r.poll()).unwrap_or_default())
    }

    /// Says goodbye in the background. `wait` holds the program open for it,
    /// for up to three seconds.
    #[func]
    fn leave(&mut self, wait: bool) {
        if let Some(r) = self.room.take() {
            let t = std::thread::spawn(move || r.close());
            if wait {
                let _ = t.join();
            }
        }
    }
}

/// Keeps the game itself up to date.
#[derive(GodotClass)]
#[class(init, base=RefCounted)]
pub struct Updater {
    run: Option<update::Update>,
}

#[godot_api]
impl Updater {
    /// True if this copy was only started to replace an older one. It has
    /// done so and must close.
    #[func]
    fn finish_install() -> bool {
        update::finish_install()
    }

    #[func]
    fn start(&mut self, api: GString, repo: GString, version: GString, program: GString) {
        self.run = Some(update::Update::start(&api.to_string(), &repo.to_string(), &version.to_string(), &program.to_string(), None));
    }

    #[func]
    fn poll(&self) -> GString {
        json(&self.run.as_ref().map(|r| r.poll()).unwrap_or_default())
    }

    /// Starts the new version, which replaces this one once it has closed.
    #[func]
    fn install(&self) -> bool {
        self.run.as_ref().is_some_and(|r| r.install())
    }
}

/// Looks for rooms that anyone can find, for as long as it exists.
#[derive(GodotClass)]
#[class(init, base=RefCounted)]
pub struct RoomFinder {
    #[init(val = Lobby::open())]
    lobby: Lobby,
}

#[godot_api]
impl RoomFinder {
    #[func]
    fn poll(&self) -> GString {
        json(&self.lobby.poll())
    }

    /// Asks for the invite to a room in the list.
    #[func]
    fn knock(&self, id: GString, password: GString) {
        self.lobby.knock(&id.to_string(), &password.to_string());
    }
}

impl OnlineGame {
    fn send(&self, c: Cmd) {
        if let Some(r) = &self.room {
            r.send(c);
        }
    }
}
