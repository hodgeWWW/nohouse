# NO HOUSE

A Texas hold'em game in Unreal Engine 5. Six animals, one table, four places to lose: a cellar
bar, a lodge at a mountain lake, a station round a black hole and a saloon at the bottom of the
sea. No server, no secrets, no mercy.

* No-limit hold'em for 2 to 6: side pots, rising blinds, eliminations through the floor.
* Play with friends over the internet or a local network. One opens a room and sends an
  invite code; players connect straight to each other.
* A public lobby lists open rooms, with or without a password, so strangers can join. That
  needs no server either.
* The deck is encrypted and shuffled by every player, so nobody can peek at it or stack it.
  [How that works, and what it does not protect against](docs/how-it-works.md).
* Practice against 1 to 5 bots, dealt with the same encrypted deck. The host of a room can
  seat bots among the players too.
* Short deck as an option: 36 cards, a flush beats a full house, A-6-7-8-9 is a straight.
  Ordinary hold'em is the default.
* Hold T for the wheel of things to say. Every character has their own voice, lines and
  manners, and people see where you are looking.
* Your cigarette is the clock: online you have 45 seconds, and the last ten burn like a fuse.
* The game looks for a newer release on GitHub when it starts, checks it and offers to install it.
* English and Chinese.

The cryptography has not been independently reviewed. Do not play for money.

## Layout

| Path | What it is |
|---|---|
| `crates/poker-core` | Rules, hand ranking, bots, match flow. Never sees a deck: cards are fed in as they become public. |
| `crates/blind-deck`, `crates/session`, `crates/mesh` | The encrypted deck, the match between players who do not trust each other, and the connections. |
| `crates/update` | Finds, checks and installs new releases. |
| `crates/unreal-bridge` | All of the above as one library that takes and gives JSON. It passes on public events and your own cards, nothing else. |
| `unreal` | The game. `Source` is the code, `Shaders` one file per material, `Art` the models, textures and sounds as they are imported. |
| `tools/scenes`, `tools/music.py`, `tools/sounds.py`, `tools/voices.py`, `tools/lang.py` | Python that makes every scene, sound, spoken line and text. |
| `client`, `crates/godot-bridge` | The first version, in Godot 4.8. The people are still sculpted there (`tools/art`). |

## Build

On Windows with Unreal Engine 5.9 installed, double-click `unreal/Start.bat`. It checks the
compiler, builds the code, imports the art, takes pictures of everything into `unreal/Reports`
and tells what went wrong if something did. Then:

* `unreal/Play.bat` starts the game.
* `unreal/Pack.bat` makes `unreal/Release/NoHouse-<version>-windows.zip`. Published as a release
  with the tag `v<version>`, it reaches everybody who has the game. The version is in
  `unreal/Config/DefaultGame.ini`. Step by step in Chinese: [docs/release.zh.md](docs/release.zh.md).

`unreal/ThirdParty/nohouse_core.dll` is the Rust part, built from this repository:

```
cargo test --release
cargo build --release -p unreal-bridge --target x86_64-pc-windows-gnu   # then copy the DLL
```

The scenes come from `python tools/scenes/bar.py TEXTURES OUT export` (needs `pip install bpy`),
likewise `lake`, `ship`, `sub`, `props` and `parts`; the people from `tools/art/characters.py` and
`tools/scenes/people.py`. `python tools/shaders.py DXC LIBDIR` compiles every material without Unreal.

## Licence

MIT, see [LICENSE](LICENSE). What others made is listed in [NOTICES.txt](NOTICES.txt)
(`python tools/notices.py`). Unreal Engine itself is not part of this repository and has its own
licence. All art, music and sound is original; the voices are synthetic, made with
[Supertonic](https://github.com/supertone-inc/supertonic).
