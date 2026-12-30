//! One hand of no-limit hold'em as a state machine over public information.

use crate::cards::Card;
use crate::{eval, Chips, MAX_SEATS};
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Action {
    Fold,
    Check,
    /// Call, for less than the full bet if short.
    Call,
    /// Bet or raise so that this street's total becomes `to`.
    Raise { to: Chips },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase {
    /// Waiting for this seat to act.
    Act(usize),
    /// Betting is closed; this many community cards must be opened.
    Board(usize),
    /// These hands must be shown: at showdown, or when everyone is all-in.
    Reveal,
    Done,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct Legal {
    pub to_call: Chips,
    pub can_check: bool,
    pub can_raise: bool,
    pub min_to: Chips,
    pub max_to: Chips,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Pot {
    pub amount: Chips,
    /// (seat, share), clockwise from the button.
    pub winners: Vec<(usize, Chips)>,
}

#[derive(Clone, Debug)]
pub struct Seat {
    pub stack: Chips,
    /// Put in on this street.
    pub bet: Chips,
    /// Put in over the whole hand.
    pub total: Chips,
    pub dealt: bool,
    pub folded: bool,
    pub cards: Option<[Card; 2]>,
    must_act: bool,
    /// The bet this seat last answered on this street.
    answered: Option<Chips>,
}

impl Seat {
    pub fn live(&self) -> bool {
        self.dealt && !self.folded
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    BadTable,
    NotYourTurn,
    Illegal,
    BadCards,
}

#[derive(Clone, Debug)]
pub struct Hand {
    /// Short-deck ranking: flush over full house, A-6-7-8-9 is a straight.
    pub short: bool,
    pub seats: Vec<Seat>,
    pub button: usize,
    pub sb_seat: usize,
    pub bb_seat: usize,
    pub board: Vec<Card>,
    pub current_bet: Chips,
    pub phase: Phase,
    /// Chips returned because nobody matched them.
    pub refund: Option<(usize, Chips)>,
    pub pots: Vec<Pot>,
    min_raise: Chips,
    bb: Chips,
}

impl Hand {
    /// Seats with an empty stack are not dealt in.
    pub fn new(stacks: &[Chips], button: usize, sb: Chips, bb: Chips) -> Result<Self, Error> {
        let players = stacks.iter().filter(|&&s| s > 0).count();
        if stacks.len() > MAX_SEATS || players < 2 || sb == 0 || bb < sb || stacks.get(button).copied().unwrap_or(0) == 0 {
            return Err(Error::BadTable);
        }
        let seats = stacks
            .iter()
            .map(|&stack| Seat {
                stack, bet: 0, total: 0, dealt: stack > 0, folded: false, cards: None,
                must_act: stack > 0, answered: None,
            })
            .collect();
        let mut h = Hand {
            seats, button, sb_seat: button, bb_seat: button, board: vec![], current_bet: bb,
            phase: Phase::Done, refund: None, pots: vec![], min_raise: bb, bb, short: false,
        };
        // Heads-up, the button posts the small blind.
        h.sb_seat = if players == 2 { button } else { h.next(button, |s| s.dealt).unwrap() };
        h.bb_seat = h.next(h.sb_seat, |s| s.dealt).unwrap();
        h.pay(h.sb_seat, sb);
        h.pay(h.bb_seat, bb);
        for s in &mut h.seats {
            s.must_act &= s.stack > 0;
        }
        h.advance(h.bb_seat);
        Ok(h)
    }

    /// Seats in dealing order, starting left of the button.
    pub fn deal_order(&self) -> Vec<usize> {
        self.clockwise().filter(|&i| self.seats[i].dealt).collect()
    }

    pub fn pot(&self) -> Chips {
        self.seats.iter().map(|s| s.total).sum()
    }

    pub fn legal(&self) -> Option<Legal> {
        let Phase::Act(i) = self.phase else { return None };
        let s = &self.seats[i];
        let max_to = s.bet + s.stack;
        // A short all-in does not reopen the betting for someone who already
        // answered, until the increases add up to a full raise.
        let open = s.answered.is_none_or(|a| self.current_bet - a >= self.min_raise);
        let someone_can_answer =
            self.seats.iter().enumerate().any(|(j, o)| j != i && o.live() && o.stack > 0);
        Some(Legal {
            to_call: (self.current_bet - s.bet).min(s.stack),
            can_check: self.current_bet == s.bet,
            can_raise: open && max_to > self.current_bet && someone_can_answer,
            min_to: (self.current_bet + self.min_raise).min(max_to),
            max_to,
        })
    }

    pub fn act(&mut self, seat: usize, action: Action) -> Result<(), Error> {
        if self.phase != Phase::Act(seat) {
            return Err(Error::NotYourTurn);
        }
        let legal = self.legal().unwrap();
        match action {
            Action::Fold => self.seats[seat].folded = true,
            Action::Check if legal.can_check => {}
            Action::Call if !legal.can_check => self.pay(seat, legal.to_call),
            Action::Raise { to } if legal.can_raise && (legal.min_to..=legal.max_to).contains(&to) => {
                self.pay(seat, to - self.seats[seat].bet);
                let by = to - self.current_bet;
                self.min_raise = self.min_raise.max(by);
                self.current_bet = to;
                for (i, s) in self.seats.iter_mut().enumerate() {
                    s.must_act = i != seat && s.live() && s.stack > 0;
                }
            }
            _ => return Err(Error::Illegal),
        }
        let bet = self.current_bet;
        self.seats[seat].must_act = false;
        self.seats[seat].answered = Some(bet);
        self.advance(seat);
        Ok(())
    }

    /// A player has left the table: fold them, whether or not it is their turn.
    pub fn force_fold(&mut self, seat: usize) {
        if self.phase == Phase::Done || !self.seats[seat].live() {
            return;
        }
        self.seats[seat].folded = true;
        self.seats[seat].must_act = false;
        match self.phase {
            Phase::Act(s) if s != seat && self.live() > 1 => {}
            _ => self.advance(seat),
        }
    }

    pub fn deal_board(&mut self, cards: &[Card]) -> Result<(), Error> {
        if self.phase != Phase::Board(cards.len()) || cards.iter().enumerate().any(|(i, c)| self.seen(*c) || cards[..i].contains(c)) {
            return Err(Error::BadCards);
        }
        self.board.extend_from_slice(cards);
        self.current_bet = 0;
        self.min_raise = self.bb;
        for s in &mut self.seats {
            s.bet = 0;
            s.answered = None;
            s.must_act = s.live() && s.stack > 0;
        }
        if self.can_bet() < 2 {
            self.seats.iter_mut().for_each(|s| s.must_act = false);
        }
        self.advance(self.button);
        Ok(())
    }

    pub fn reveal(&mut self, seat: usize, cards: [Card; 2]) -> Result<(), Error> {
        let ok = self.phase == Phase::Reveal && self.seats[seat].live() && self.seats[seat].cards.is_none();
        if !ok || cards[0] == cards[1] || cards.iter().any(|c| self.seen(*c)) {
            return Err(Error::BadCards);
        }
        self.seats[seat].cards = Some(cards);
        self.advance(self.button);
        Ok(())
    }

    pub fn must_reveal(&self, seat: usize) -> bool {
        self.phase == Phase::Reveal && self.seats[seat].live() && self.seats[seat].cards.is_none()
    }

    pub fn score(&self, seat: usize) -> Option<u32> {
        let hole = self.seats[seat].cards?;
        (self.board.len() >= 3).then(|| eval::score(&[&hole[..], &self.board].concat(), self.short))
    }

    fn seen(&self, c: Card) -> bool {
        self.board.contains(&c) || self.seats.iter().any(|s| s.cards.is_some_and(|h| h.contains(&c)))
    }

    fn live(&self) -> usize {
        self.seats.iter().filter(|s| s.live()).count()
    }

    fn can_bet(&self) -> usize {
        self.seats.iter().filter(|s| s.live() && s.stack > 0).count()
    }

    fn clockwise(&self) -> impl Iterator<Item = usize> + '_ {
        (1..=self.seats.len()).map(|k| (self.button + k) % self.seats.len())
    }

    fn next(&self, from: usize, f: impl Fn(&Seat) -> bool) -> Option<usize> {
        let n = self.seats.len();
        (1..=n).map(|k| (from + k) % n).find(|&i| f(&self.seats[i]))
    }

    fn pay(&mut self, seat: usize, amount: Chips) {
        let s = &mut self.seats[seat];
        let a = amount.min(s.stack);
        s.stack -= a;
        s.bet += a;
        s.total += a;
    }

    fn advance(&mut self, from: usize) {
        if self.live() == 1 {
            return self.finish();
        }
        // The last player with chips has nobody left to bet against once the
        // current bet is matched.
        if self.can_bet() == 1 {
            let bet = self.current_bet;
            for s in &mut self.seats {
                if s.must_act && s.bet >= bet {
                    s.must_act = false;
                }
            }
        }
        // A lone big blind facing only short all-ins below its own bet is also done.
        if self.can_bet() == 1 {
            let top_other = |i: usize| {
                self.seats.iter().enumerate().filter(|(j, s)| *j != i && s.live()).map(|(_, s)| s.bet).max().unwrap_or(0)
            };
            if let Some(i) = self.seats.iter().position(|s| s.must_act) {
                if self.seats[i].bet >= top_other(i) {
                    self.seats[i].must_act = false;
                }
            }
        }
        if let Some(i) = self.next(from, |s| s.must_act) {
            self.phase = Phase::Act(i);
            return;
        }
        self.return_uncalled();
        let shown = self.seats.iter().filter(|s| s.live()).all(|s| s.cards.is_some());
        self.phase = match self.board.len() {
            // All-in: hands go face up before the remaining cards are dealt.
            _ if !shown && (self.board.len() == 5 || self.can_bet() < 2) => Phase::Reveal,
            0 => Phase::Board(3),
            3 | 4 => Phase::Board(1),
            _ => return self.finish(),
        };
    }

    fn return_uncalled(&mut self) {
        let mut bets: Vec<Chips> = self.seats.iter().map(|s| s.total).collect();
        bets.sort_unstable();
        let (top, second) = (bets[bets.len() - 1], bets[bets.len() - 2]);
        if top > second {
            let i = self.seats.iter().position(|s| s.total == top).unwrap();
            let s = &mut self.seats[i];
            // A folded player's chips stay in the middle.
            if s.live() {
                let back = top - second;
                s.total -= back;
                s.bet = s.bet.saturating_sub(back);
                s.stack += back;
                self.refund = Some((i, back));
            }
        }
    }

    fn finish(&mut self) {
        self.return_uncalled();
        self.phase = Phase::Done;
        let mut levels: Vec<Chips> = self.seats.iter().filter(|s| s.live()).map(|s| s.total).collect();
        levels.sort_unstable();
        levels.dedup();
        let mut floor = 0;
        let top = *levels.last().unwrap();
        for level in levels {
            // Whatever folded players put in above the last live level goes to the top pot.
            let cap = if level == top { Chips::MAX } else { level };
            let amount: Chips = self.seats.iter().map(|s| s.total.min(cap).saturating_sub(floor)).sum();
            let eligible: Vec<usize> =
                self.clockwise().filter(|&i| self.seats[i].live() && self.seats[i].total >= level).collect();
            let best = eligible.iter().map(|&i| self.score(i).unwrap_or(0)).max().unwrap();
            let won: Vec<usize> = eligible.into_iter().filter(|&i| self.score(i).unwrap_or(0) == best).collect();
            floor = level;
            if amount == 0 {
                continue;
            }
            // Odd chips go to the first winners left of the button.
            let (each, odd) = (amount / won.len() as Chips, amount % won.len() as Chips);
            let winners: Vec<_> =
                won.iter().enumerate().map(|(k, &i)| (i, each + Chips::from((k as Chips) < odd))).collect();
            for &(i, a) in &winners {
                self.seats[i].stack += a;
            }
            self.pots.push(Pot { amount, winners });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use Action::*;

    fn c(x: &str) -> Vec<Card> {
        x.split(' ').map(|c| c.parse().unwrap()).collect()
    }
    fn show(h: &mut Hand, seat: usize, x: &str) {
        let c = c(x);
        h.reveal(seat, [c[0], c[1]]).unwrap();
    }
    fn stacks(h: &Hand) -> Vec<Chips> {
        h.seats.iter().map(|s| s.stack).collect()
    }

    #[test]
    fn heads_up_order_and_walk() {
        let mut h = Hand::new(&[100, 100], 0, 5, 10).unwrap();
        assert_eq!((h.sb_seat, h.bb_seat, h.phase), (0, 1, Phase::Act(0)));
        h.act(0, Call).unwrap();
        assert_eq!(h.phase, Phase::Act(1)); // the big blind keeps its option
        h.act(1, Check).unwrap();
        h.deal_board(&c("2c 3c 4c")).unwrap();
        assert_eq!(h.phase, Phase::Act(1)); // the button acts last after the flop
        h.act(1, Raise { to: 10 }).unwrap();
        h.act(0, Fold).unwrap();
        assert_eq!(stacks(&h), [90, 110]);
        assert_eq!(h.refund, Some((1, 10)));
    }

    #[test]
    fn min_raise_and_short_all_in_does_not_reopen() {
        let mut h = Hand::new(&[1000, 1000, 130, 1000], 3, 5, 10).unwrap();
        // seat 0 is SB, 1 is BB, 2 UTG, 3 the button
        assert_eq!(h.phase, Phase::Act(2));
        h.act(2, Call).unwrap();
        h.act(3, Raise { to: 100 }).unwrap();
        assert_eq!(h.legal().unwrap().min_to, 190);
        h.act(0, Fold).unwrap();
        h.act(1, Call).unwrap();
        h.act(2, Raise { to: 130 }).unwrap(); // short, only 30 more
        let l = h.legal().unwrap();
        assert_eq!((h.phase, l.can_raise, l.to_call), (Phase::Act(3), false, 30));
        assert_eq!(h.act(3, Raise { to: 300 }), Err(Error::Illegal));
        h.act(3, Call).unwrap();
        h.act(1, Call).unwrap();
        assert_eq!(h.phase, Phase::Board(3));
    }

    #[test]
    fn short_all_ins_add_up_to_a_reopening() {
        let mut h = Hand::new(&[1000, 150, 210, 1000], 3, 5, 10).unwrap();
        h.act(2, Call).unwrap();
        h.act(3, Raise { to: 100 }).unwrap(); // raise of 90
        h.act(0, Call).unwrap();
        h.act(1, Raise { to: 150 }).unwrap(); // +50
        h.act(2, Raise { to: 210 }).unwrap(); // +60, 110 in all
        assert!(h.legal().unwrap().can_raise);
    }

    #[test]
    fn side_pots() {
        let mut h = Hand::new(&[50, 100, 300, 300], 3, 5, 10).unwrap();
        h.act(2, Raise { to: 300 }).unwrap();
        h.act(3, Call).unwrap();
        h.act(0, Call).unwrap();
        h.act(1, Call).unwrap();
        assert_eq!(h.phase, Phase::Reveal);
        show(&mut h, 0, "As Ad");
        show(&mut h, 1, "Ks Kd");
        show(&mut h, 2, "Qs Qd");
        show(&mut h, 3, "Js Jd");
        h.deal_board(&c("2c 3c 7h")).unwrap();
        h.deal_board(&c("8h")).unwrap();
        h.deal_board(&c("9d")).unwrap();
        assert_eq!(h.phase, Phase::Done);
        assert_eq!(h.pots.iter().map(|p| p.amount).collect::<Vec<_>>(), [200, 150, 400]);
        assert_eq!(stacks(&h), [200, 150, 400, 0]);
    }

    #[test]
    fn odd_chip_goes_left_of_the_button() {
        let mut h = Hand::new(&[100, 100, 100], 0, 5, 11).unwrap();
        h.act(0, Call).unwrap();
        h.act(1, Fold).unwrap();
        h.act(2, Check).unwrap();
        for b in ["Tc Jc Qc", "Kc", "Ac"] {
            h.deal_board(&c(b)).unwrap();
            h.act(2, Check).unwrap();
            h.act(0, Check).unwrap();
        }
        show(&mut h, 0, "2s 3s");
        show(&mut h, 2, "2d 3d");
        assert_eq!(h.pots[0].winners, [(2, 14), (0, 13)]);
    }

    #[test]
    fn blind_bigger_than_stack() {
        // The big blind can only post 4; the small blind already covers it.
        let mut h = Hand::new(&[100, 4], 0, 5, 10).unwrap();
        assert_eq!(h.phase, Phase::Reveal);
        assert_eq!(h.refund, Some((0, 1)));
        show(&mut h, 0, "As Ad");
        show(&mut h, 1, "Ks Kd");
        h.deal_board(&c("2c 3c 7h")).unwrap();
    }

    #[test]
    fn duplicate_cards_are_refused() {
        let mut h = Hand::new(&[10, 10], 0, 5, 10).unwrap();
        h.act(0, Call).unwrap();
        show(&mut h, 0, "As Ad");
        assert_eq!(h.reveal(1, [c("As")[0], c("Kd")[0]]), Err(Error::BadCards));
        show(&mut h, 1, "Ks Kd");
        assert_eq!(h.deal_board(&c("2c 2c 7h")), Err(Error::BadCards));
        assert_eq!(h.deal_board(&c("As 2c 7h")), Err(Error::BadCards));
    }

    #[test]
    fn leaving_out_of_turn() {
        let mut h = Hand::new(&[100, 100, 100], 0, 5, 10).unwrap();
        h.force_fold(2);
        assert_eq!(h.phase, Phase::Act(0));
        h.act(0, Fold).unwrap();
        assert_eq!(stacks(&h), [100, 110, 90]);
    }

    /// Random play over many tables: chips are conserved and hands always end.
    #[test]
    fn random_play_conserves_chips() {
        use rand::{rngs::StdRng, seq::SliceRandom, Rng, SeedableRng};
        let mut rng = StdRng::seed_from_u64(7);
        for _ in 0..30_000 {
            let n = rng.gen_range(2..=6);
            let st: Vec<Chips> = (0..n).map(|_| if rng.gen_bool(0.1) { 0 } else { rng.gen_range(1..400) }).collect();
            let button = rng.gen_range(0..n);
            let Ok(mut h) = Hand::new(&st, button, 5, 10) else { continue };
            let mut deck: Vec<Card> = (0..52).map(|i| Card::from_index(i).unwrap()).collect();
            deck.shuffle(&mut rng);
            for steps in 0.. {
                assert!(steps < 500);
                match h.phase {
                    Phase::Act(i) => {
                        assert!(h.seats[i].stack > 0 && h.seats[i].live());
                        let l = h.legal().unwrap();
                        if rng.gen_bool(0.02) {
                            h.force_fold(rng.gen_range(0..n));
                            continue;
                        }
                        let a = match rng.gen_range(0..10) {
                            0 => Fold,
                            1..=3 if l.can_raise => Raise { to: rng.gen_range(l.min_to..=l.max_to) },
                            _ if l.can_check => Check,
                            _ => Call,
                        };
                        h.act(i, a).unwrap();
                    }
                    Phase::Board(k) => {
                        let b: Vec<Card> = (0..k).map(|_| deck.pop().unwrap()).collect();
                        h.deal_board(&b).unwrap();
                    }
                    Phase::Reveal => {
                        let i = (0..n).find(|&i| h.must_reveal(i)).unwrap();
                        h.reveal(i, [deck.pop().unwrap(), deck.pop().unwrap()]).unwrap();
                    }
                    Phase::Done => break,
                }
                let sum: Chips = h.seats.iter().map(|s| s.stack + s.total).sum();
                if h.phase != Phase::Done {
                    assert_eq!(sum, st.iter().sum::<Chips>());
                }
            }
            assert_eq!(stacks(&h).iter().sum::<Chips>(), st.iter().sum::<Chips>());
            assert_eq!(h.pots.iter().map(|p| p.amount).sum::<Chips>(), h.pot());
        }
    }
}
