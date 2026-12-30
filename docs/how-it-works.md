# How the encrypted game works

Nobody runs a server, and no player is the dealer. Every copy of the game works
out the whole match for itself and checks everything the others send.

## Dealing

1. **Keys.** For every hand each player makes a new secret key and proves they know it.
2. **Shuffling.** The deck is locked with everybody's keys at once. Each player in turn
   shuffles it and scrambles every card, with a mathematical proof that no card was added,
   removed or changed (a Bayer-Groth shuffle proof). If even one player shuffled honestly,
   the order is random and unknown to everyone. You shuffle too, so you only have to trust
   yourself.
3. **Your cards.** To open a card you need a piece from every player. The others send you
   theirs for your two cards, sealed so that only you can read them. Your own piece never
   leaves your computer unless you show your hand.
4. **The board.** Pieces for the flop, turn and river are only sent when the betting before
   them is over. Until then nobody can see them, including the people who wrote the game.
5. **Showdown.** You show a hand by publishing all the pieces. Everyone can check that these
   are the cards you were dealt.

Every piece carries a proof that it is genuine, so a false one is noticed at once.

## Staying honest

* Everything a player says is signed and numbered. Telling two people different things
  leaves two signed messages with the same number, which proves the cheat.
* Every copy of the game checks every bet against the rules.
* After each hand all players compare a fingerprint of what happened before the next begins.
* A player whose game breaks the rules is removed, and loses what they had bet.

## When somebody leaves

* If you fold, your game hands over your pieces of the board right away, so you can go.
* A player who quits or vanishes is removed once **all** remaining players agree. That takes
  about 15 seconds after a lost connection, or 85 if they are connected but do not act.
* If the hand can be finished without them it goes on. If it cannot, it is called off:
  everyone gets their bets back and the quitter's bets are split. Quitting never pays.

## Connecting

The players connect directly to each other with [iroh](https://github.com/n0-computer/iroh)
(QUIC, encrypted, with a new identity for every room). The invite code holds that identity
and the network addresses of whoever opened the room.

Two outside services run by the makers of iroh help with this. Neither can read the game:

* **Relays.** They help two players behind home routers find each other. If a direct
  connection is impossible, they pass the encrypted packets along.
* **Address lookup.** It maps the room's random identity to its relay.

On one local network the game needs neither. Anybody can run their own.

## The public lobby

A room can be listed for strangers, with or without a password. There is still no server
of ours. The list lives in the public BitTorrent DHT, a phone book shared by millions of
computers.

* A listed room writes only the identity of its *door* there, and which relay it uses. The
  door is separate from the room and speaks through relays only.
* Browsing players ask every door what is behind it. A room that does not answer is not
  shown, and neither is one that is full or has started.
* Looking around shows your network address to no room. Entering one does, to everybody in it.
* The password is never sent. Both sides prove that they know it, and somebody who does not
  gets to try one guess at a time (a password-authenticated key exchange in the style of CPace).
* The invite code still works without the password.

The phone book is open to all, so anyone can scribble in it. Rooms check their entry about
every 20 seconds and write it again if it is gone, but a determined vandal could keep the
lobby empty. Invite codes do not depend on it. Computers in the DHT can see that you use
it, as with any BitTorrent program, though the game shares no files. Some school and
office networks block or flag that. The game touches the DHT only while you look at the lobby
or have a room listed there.

`NOHOUSE_DHT` (host:port, comma separated) and `NOHOUSE_RELAY` (addresses) make the game use
your own DHT and relays. `cargo run --release -p mesh --example lab` starts both on one
machine, for testing.

## What this does not protect against

* **Friends who tell each other their cards** by phone. No poker software can stop that,
  and at a table of strangers you cannot know who is friends with whom.
* **A bot playing for somebody.** It would see only that player's own cards.
* **The host knowing the bots' cards.** Bots that the host adds are full players with their
  own keys, but they run on the host's computer. A host with a modified game could read
  their cards, though never those of a person. Bots are marked in the room and in the lobby.
* **Everyone else ganging up on you.** They cannot read your cards or rig the deck, but
  together they can vote you out of the match.
* **Two players losing contact with each other.** With nobody else to ask, each side
  believes the other one left.
* **Your network address.** People you play with can see it, as in any direct connection.
* **Mistakes in the code.** The cryptography follows published designs and is tested against
  many kinds of cheating, but **no independent expert has reviewed it. Do not play for money.**

## In the code

| Crate | Job |
|---|---|
| `blind-deck` | Keys, shuffles, proofs, opening cards. No networking, no poker. |
| `session` | One player's view of a match: when to send which piece, and what counts as cheating. |
| `mesh::table` | Signed logs, resending what got lost, voting. No networking, so it can be tested on a simulated bad connection. |
| `mesh::lobby` | The public lobby and the password check. |
| `mesh::net` | Rooms, invite codes and the real connections. |
