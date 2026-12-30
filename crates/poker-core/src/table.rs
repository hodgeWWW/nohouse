//! A match: many hands, one winner. Turns the state machine in [`crate::hand`]
//! into a stream of public events that a client can animate.
//!
//! `Match` does not know where cards come from. [`LocalGame`] feeds it from an
//! ordinary shuffled deck for practice against bots. Online play feeds it from
//! the encrypted deck instead, through exactly the same calls.

use crate::bot::{self, Style, STYLES};
use crate::cards::Card;
use crate::hand::{Action, Error, Hand, Legal, Phase};
use crate::{eval, Chips};
use rand::{rngs::OsRng, seq::SliceRandom};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Serialize)]
#[serde(tag = "ev", rename_all = "snake_case")]
pub enum Event {
    HandStart { hand: u32, button: usize, sb: Chips, bb: Chips, stacks: Vec<Chips>, order: Vec<usize>, hands_to_raise: u32 },
    /// Your own cards. Never emitted for anyone else.
    Hole { seat: usize, cards: [String; 2] },
    Bet { seat: usize, kind: &'static str, paid: Chips, bet: Chips, stack: Chips, pot: Chips, all_in: bool },
    Turn { seat: usize, #[serde(flatten)] legal: Legal, pot: Chips },
    Board { cards: Vec<String>, all: Vec<String> },
    Reveal { seat: usize, cards: [String; 2] },
    /// Made hands so far, for everyone whose cards are face up.
    Ranks { ranks: Vec<(usize, &'static str)>, leaders: Vec<usize> },
    Refund { seat: usize, amount: Chips, stack: Chips },
    Pot { index: usize, amount: Chips, winners: Vec<(usize, Chips)>, rank: Option<&'static str>, best: Vec<Vec<String>> },
    HandEnd { stacks: Vec<Chips> },
    Bust { seat: usize, place: usize },
    MatchEnd { winner: usize },
    /// Encrypted games: this player is shuffling the deck.
    Shuffling { seat: usize },
    /// Encrypted games: someone left while their cards were still needed. The
    /// quitter forfeits what they bet; everybody else is made whole.
    Void { quitter: usize, stacks: Vec<Chips> },
    /// Something for the dealer. Those chips leave the match for good.
    Tip { seat: usize, amount: Chips, stack: Chips },
    /// Practice games: that tip leaves the hand now. It is counted later, as a `Tip`.
    Toss { seat: usize },
    /// A player left the match.
    Left { seat: usize },
}

#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
pub struct Rules {
    pub stack: Chips,
    pub bb: Chips,
    /// Blinds go up after this many hands. 0 keeps them fixed.
    pub raise_every: u32,
    /// Played without the 2s to 5s.
    pub short: bool,
    /// Where the table stands. Only for show.
    pub scene: u8,
}

const STEPS: [Chips; 10] = [10, 15, 20, 30, 40, 60, 80, 120, 160, 240];

impl Rules {
    pub fn blinds(&self, hand: u32) -> (Chips, Chips) {
        let level = if self.raise_every == 0 { 0 } else { (hand.max(1) - 1) / self.raise_every } as usize;
        let i = level.min(STEPS.len() - 1);
        let bb = self.bb * STEPS[i] / 10 * (1 << (level - i).min(20));
        (bb / 2, bb)
    }
}

pub struct Match {
    pub rules: Rules,
    pub stacks: Vec<Chips>,
    pub hand_no: u32,
    pub button: usize,
    pub hand: Option<Hand>,
    pub over: bool,
    events: Vec<Event>,
    pots_seen: usize,
    ended: bool,
    gone: Vec<usize>,
}

impl Match {
    pub fn new(seats: usize, button: usize, rules: Rules) -> Self {
        Match {
            stacks: vec![rules.stack; seats], rules, hand_no: 0, button, hand: None, over: false,
            events: vec![], pots_seen: 0, ended: true, gone: vec![],
        }
    }

    pub fn take_events(&mut self) -> Vec<Event> {
        std::mem::take(&mut self.events)
    }

    pub fn push(&mut self, e: Event) {
        self.events.push(e);
    }

    pub fn phase(&self) -> Phase {
        self.hand.as_ref().map_or(Phase::Done, |h| h.phase)
    }

    pub fn start_hand(&mut self) -> Result<(), Error> {
        if self.over || !self.ended {
            return Err(Error::Illegal);
        }
        let n = self.stacks.len();
        if self.hand_no > 0 {
            self.button += 1;
        }
        self.button = (0..n).map(|k| (self.button + k) % n).find(|&i| self.stacks[i] > 0).ok_or(Error::BadTable)?;
        self.hand_no += 1;
        let (sb, bb) = self.rules.blinds(self.hand_no);
        let mut h = Hand::new(&self.stacks, self.button, sb, bb)?;
        h.short = self.rules.short;
        let left = if self.rules.raise_every == 0 { 0 } else {
            self.rules.raise_every - (self.hand_no - 1) % self.rules.raise_every
        };
        self.push(Event::HandStart {
            hand: self.hand_no, button: self.button, sb, bb, stacks: self.stacks.clone(),
            order: h.deal_order(), hands_to_raise: left,
        });
        let mut pot = 0;
        for (seat, kind) in [(h.sb_seat, "sb"), (h.bb_seat, "bb")] {
            // Totals before any uncalled part is handed back.
            let paid = if kind == "sb" { sb } else { bb }.min(self.stacks[seat]);
            pot += paid;
            let stack = self.stacks[seat] - paid;
            self.push(Event::Bet { seat, kind, paid, bet: paid, stack, pot, all_in: stack == 0 });
        }
        self.hand = Some(h);
        self.pots_seen = 0;
        self.ended = false;
        self.after();
        Ok(())
    }

    /// The most that this player may give the dealer without running short:
    /// a few big blinds always stay behind.
    pub fn can_tip(&self, seat: usize) -> Chips {
        let bb = self.rules.blinds(self.hand_no.max(1)).1;
        let stack = match &self.hand {
            Some(h) if !self.ended => h.seats[seat].stack,
            _ => self.stacks[seat],
        };
        stack.saturating_sub(4 * bb).min(3 * bb)
    }

    /// Tips for the dealer, by seat, taken once the blinds are in and before
    /// anybody acts. Those that would leave a player short are not taken.
    pub fn tips(&mut self, all: &[(usize, Chips)]) {
        let Phase::Act(_) = self.phase() else { return };
        let bb = self.rules.blinds(self.hand_no).1;
        let mut any = false;
        for &(seat, amount) in all {
            let s = &mut self.hand.as_mut().unwrap().seats[seat];
            if amount > 0 && amount <= 3 * bb && s.stack >= amount + bb {
                s.stack -= amount;
                let stack = s.stack;
                self.push(Event::Tip { seat, amount, stack });
                any = true;
            }
        }
        if any {
            // What the first player can do may just have changed.
            self.after();
        }
    }

    pub fn act(&mut self, seat: usize, action: Action) -> Result<(), Error> {
        let h = self.hand.as_mut().ok_or(Error::NotYourTurn)?;
        let (before, pot, legal, high) = (h.seats[seat].clone(), h.pot(), h.legal(), h.current_bet);
        h.act(seat, action)?;
        let (kind, paid) = match action {
            Action::Fold => ("fold", 0),
            Action::Check => ("check", 0),
            Action::Call => ("call", legal.map_or(0, |l| l.to_call)),
            Action::Raise { to } => (if high == 0 { "bet" } else { "raise" }, to - before.bet),
        };
        let stack = before.stack - paid;
        self.push(Event::Bet { seat, kind, paid, bet: before.bet + paid, stack, pot: pot + paid, all_in: stack == 0 });
        self.after();
        Ok(())
    }

    pub fn board(&mut self, cards: &[Card]) -> Result<(), Error> {
        let h = self.hand.as_mut().ok_or(Error::BadCards)?;
        h.deal_board(cards)?;
        let all = h.board.iter().map(|c| c.to_string()).collect();
        self.push(Event::Board { cards: cards.iter().map(|c| c.to_string()).collect(), all });
        self.ranks();
        self.after();
        Ok(())
    }

    pub fn reveal(&mut self, seat: usize, cards: [Card; 2]) -> Result<(), Error> {
        let h = self.hand.as_mut().ok_or(Error::BadCards)?;
        h.reveal(seat, cards)?;
        let done = h.phase != Phase::Reveal;
        self.push(Event::Reveal { seat, cards: cards.map(|c| c.to_string()) });
        if done {
            self.ranks();
        }
        self.after();
        Ok(())
    }

    pub fn force_fold(&mut self, seat: usize) {
        let Some(h) = self.hand.as_mut() else { return };
        if h.phase == Phase::Done || !h.seats[seat].live() {
            return;
        }
        h.force_fold(seat);
        let s = h.seats[seat].clone();
        let pot = h.pot();
        self.push(Event::Bet { seat, kind: "fold", paid: 0, bet: s.bet, stack: s.stack, pot, all_in: false });
        self.after();
    }

    /// Removes a player for good. `can_go_on` says whether the hand can be
    /// finished without them. Nobody gains by quitting: a quitter loses at
    /// least what folding would have cost.
    pub fn leave(&mut self, seat: usize, can_go_on: bool) {
        self.push(Event::Left { seat });
        let running = !self.ended;
        let live = self.hand.as_ref().map_or(0, |h| h.seats.iter().enumerate().filter(|(i, s)| *i != seat && s.live()).count());
        if running && (can_go_on || live == 1) {
            self.force_fold(seat);
        } else if running {
            let h = self.hand.as_mut().unwrap();
            let lost = h.seats[seat].total;
            let heirs: Vec<usize> = h.deal_order().into_iter().filter(|&i| i != seat && h.seats[i].live()).collect();
            for (i, s) in h.seats.iter().enumerate() {
                self.stacks[i] = s.stack + s.total;
            }
            for (k, &i) in heirs.iter().enumerate() {
                let n = heirs.len() as Chips;
                self.stacks[i] += lost / n + Chips::from((k as Chips) < lost % n);
            }
            h.phase = Phase::Done;
            self.ended = true;
            self.stacks[seat] = 0;
            let stacks = self.stacks.clone();
            self.push(Event::Void { quitter: seat, stacks });
        }
        // Whatever the quitter had left goes out of play.
        self.gone.push(seat);
        self.drop_gone();
    }

    fn drop_gone(&mut self) {
        if !self.ended || self.over {
            return;
        }
        for i in self.gone.clone() {
            self.stacks[i] = 0;
        }
        let left: Vec<usize> = (0..self.stacks.len()).filter(|&i| self.stacks[i] > 0).collect();
        if let ([winner], false) = (&left[..], self.gone.is_empty()) {
            self.over = true;
            self.push(Event::MatchEnd { winner: *winner });
        }
    }

    pub fn gone(&self, seat: usize) -> bool {
        self.gone.contains(&seat)
    }

    /// True between hands.
    pub fn idle(&self) -> bool {
        self.ended
    }

    fn ranks(&mut self) {
        let h = self.hand.as_ref().unwrap();
        let sc: Vec<(usize, u32)> = (0..h.seats.len()).filter(|&i| h.seats[i].live()).filter_map(|i| Some((i, h.score(i)?))).collect();
        let Some(best) = sc.iter().map(|x| x.1).max() else { return };
        let e = Event::Ranks {
            ranks: sc.iter().map(|&(i, s)| (i, eval::name(s))).collect(),
            leaders: sc.iter().filter(|x| x.1 == best).map(|x| x.0).collect(),
        };
        self.push(e);
    }

    fn after(&mut self) {
        let h = self.hand.as_mut().unwrap();
        if let Some((seat, amount)) = h.refund.take() {
            // `finish` may already have paid the pots, so work the stack back.
            let won: Chips = h.pots.iter().flat_map(|p| &p.winners).filter(|w| w.0 == seat).map(|w| w.1).sum();
            let stack = h.seats[seat].stack - won;
            self.events.push(Event::Refund { seat, amount, stack });
        }
        let h = self.hand.as_ref().unwrap();
        if let (Phase::Act(seat), Some(legal)) = (h.phase, h.legal()) {
            self.events.push(Event::Turn { seat, legal, pot: h.pot() });
        }
        if h.phase != Phase::Done || self.ended {
            return;
        }
        self.ended = true;
        for (index, p) in h.pots.iter().enumerate().skip(self.pots_seen) {
            let score = h.score(p.winners[0].0);
            let best = p.winners.iter().filter_map(|w| best_five(h, w.0)).collect();
            self.events.push(Event::Pot {
                index, amount: p.amount, winners: p.winners.clone(), rank: score.map(eval::name), best,
            });
        }
        self.pots_seen = h.pots.len();
        let before = self.stacks.clone();
        self.stacks = h.seats.iter().map(|s| s.stack).collect();
        self.events.push(Event::HandEnd { stacks: self.stacks.clone() });
        self.knock_out(&before);
        self.drop_gone();
    }

    fn knock_out(&mut self, before: &[Chips]) {
        let mut out: Vec<usize> = (0..before.len()).filter(|&i| before[i] > 0 && self.stacks[i] == 0).collect();
        // Busting together: whoever started the hand with less finishes lower.
        out.sort_by_key(|&i| (before[i], i));
        let mut place = before.iter().filter(|&&s| s > 0).count();
        for seat in out {
            self.push(Event::Bust { seat, place });
            place -= 1;
        }
        let left: Vec<usize> = (0..self.stacks.len()).filter(|&i| self.stacks[i] > 0).collect();
        if let [winner] = left[..] {
            self.over = true;
            self.push(Event::MatchEnd { winner });
        }
    }
}

/// The five cards that make the winning hand, for highlighting.
fn best_five(h: &Hand, seat: usize) -> Option<Vec<String>> {
    let target = h.score(seat)?;
    let all = [&h.seats[seat].cards?[..], &h.board].concat();
    let n = all.len();
    (0..1u32 << n).filter(|m| m.count_ones() == 5).find_map(|m| {
        let five: Vec<Card> = (0..n).filter(|i| m >> i & 1 == 1).map(|i| all[i]).collect();
        (eval::score(&five, h.short) == target).then(|| five.iter().map(|c| c.to_string()).collect())
    })
}

/// Practice game: one human in seat 0, bots everywhere else.
pub struct LocalGame {
    pub game: Match,
    deck: Vec<Card>,
    hole: Vec<[Card; 2]>,
    styles: Vec<Style>,
    human: Option<usize>,
}

impl LocalGame {
    pub fn new(seats: usize, human: Option<usize>, rules: Rules) -> Self {
        let mut styles = STYLES.to_vec();
        styles.shuffle(&mut OsRng);
        let button = rand::Rng::gen_range(&mut OsRng, 0..seats);
        LocalGame { game: Match::new(seats, button, rules), deck: vec![], hole: vec![], styles, human }
    }

    pub fn next_hand(&mut self) -> Result<(), Error> {
        self.game.start_hand()?;
        self.deck = {
            let short = self.game.rules.short;
            (0..Card::count(short)).filter_map(|i| Card::nth(i, short)).collect()
        };
        self.deck.shuffle(&mut OsRng);
        self.hole = (0..self.game.stacks.len()).map(|_| [self.deck.pop().unwrap(), self.deck.pop().unwrap()]).collect();
        if let Some(seat) = self.human.filter(|&s| self.game.stacks[s] > 0) {
            let cards = self.hole[seat].map(|c| c.to_string());
            // Right after HandStart and the blinds.
            self.game.events.insert(3, Event::Hole { seat, cards });
        }
        self.pump()
    }

    pub fn act(&mut self, action: Action) -> Result<(), Error> {
        self.game.act(self.human.ok_or(Error::NotYourTurn)?, action)?;
        self.pump()
    }

    /// Lets the bot whose turn it is act. Returns false if it is not a bot's turn.
    pub fn bot_act(&mut self) -> bool {
        let Phase::Act(seat) = self.game.phase() else { return false };
        if Some(seat) == self.human {
            return false;
        }
        let bb = self.game.rules.blinds(self.game.hand_no).1;
        let h = self.game.hand.as_ref().unwrap();
        let a = bot::decide(h, self.hole[seat], self.styles[seat % self.styles.len()], bb, &mut OsRng);
        self.game.act(seat, a).and_then(|_| self.pump()).is_ok()
    }

    fn pump(&mut self) -> Result<(), Error> {
        loop {
            match self.game.phase() {
                Phase::Board(k) => {
                    let cards = self.deck.split_off(self.deck.len() - k);
                    self.game.board(&cards)?;
                }
                Phase::Reveal => {
                    let h = self.game.hand.as_ref().unwrap();
                    let seat = h.deal_order().into_iter().find(|&i| h.must_reveal(i)).unwrap();
                    self.game.reveal(seat, self.hole[seat])?;
                }
                _ => return Ok(()),
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn full_matches_and_consistent_events() {
        for round in 0..30 {
            let seats = 2 + round % 5;
            let mut g = LocalGame::new(seats, None, Rules { stack: 1000, bb: 20, raise_every: 4, short: round % 3 == 2, scene: 0 });
            let mut shown = vec![1000u64; seats];
            let mut placed = vec![];
            while !g.game.over {
                g.next_hand().unwrap();
                while g.bot_act() {}
                for e in g.game.take_events() {
                    serde_json::to_string(&e).unwrap();
                    match e {
                        Event::HandStart { stacks, .. } => assert_eq!(stacks, shown),
                        Event::Bet { seat, stack, paid, .. } => {
                            shown[seat] -= paid;
                            assert_eq!(shown[seat], stack);
                        }
                        Event::Refund { seat, amount, stack } => {
                            shown[seat] += amount;
                            assert_eq!(shown[seat], stack);
                        }
                        Event::Pot { winners, .. } => winners.iter().for_each(|w| shown[w.0] += w.1),
                        Event::HandEnd { stacks } => assert_eq!(stacks, shown),
                        Event::Bust { place, .. } => placed.push(place),
                        Event::Hole { .. } => panic!("no human at this table"),
                        _ => {}
                    }
                }
                assert_eq!(shown.iter().sum::<u64>(), 1000 * seats as u64);
            }
            assert_eq!(placed, (2..=seats).rev().collect::<Vec<_>>());
        }
    }
}
