//! Practice opponents. A bot is given exactly what a human in its seat would
//! see: its own two cards and the public state of the hand.

use crate::cards::Card;
use crate::hand::{Action, Hand, Phase};
use crate::{eval, Chips};
use rand::{seq::SliceRandom, Rng};

#[derive(Clone, Copy, Debug)]
pub struct Style {
    /// How good a hand must be before it plays. 0 = plays anything.
    pub tight: f32,
    /// How often it raises instead of calling.
    pub aggression: f32,
    pub bluff: f32,
}

pub const STYLES: [Style; 5] = [
    Style { tight: 0.55, aggression: 0.55, bluff: 0.10 }, // solid
    Style { tight: 0.20, aggression: 0.75, bluff: 0.22 }, // maniac
    Style { tight: 0.25, aggression: 0.15, bluff: 0.03 }, // calling station
    Style { tight: 0.80, aggression: 0.45, bluff: 0.04 }, // rock
    Style { tight: 0.45, aggression: 0.65, bluff: 0.16 }, // shark
];

/// Chance of winning against `foes` random hands, splits counted as shares.
pub fn equity(hole: [Card; 2], board: &[Card], foes: usize, short: bool, trials: usize, rng: &mut impl Rng) -> f32 {
    let mut deck: Vec<Card> = (0..Card::count(short))
        .filter_map(|i| Card::nth(i, short))
        .filter(|c| !hole.contains(c) && !board.contains(c))
        .collect();
    let need = 5 - board.len();
    let mut won = 0.0;
    for _ in 0..trials {
        let (drawn, _) = deck.partial_shuffle(rng, need + 2 * foes);
        let full = [board, &drawn[..need]].concat();
        let mine = eval::score(&[&hole[..], &full].concat(), short);
        let mut ties = 1;
        let mut lost = false;
        for foe in drawn[need..].chunks(2) {
            let s = eval::score(&[foe, &full].concat(), short);
            lost |= s > mine;
            ties += (s == mine) as usize;
        }
        if !lost {
            won += 1.0 / ties as f32;
        }
    }
    won / trials as f32
}

pub fn decide(hand: &Hand, hole: [Card; 2], style: Style, bb: Chips, rng: &mut impl Rng) -> Action {
    let (Phase::Act(me), Some(l)) = (hand.phase, hand.legal()) else { return Action::Fold };
    let foes = hand.seats.iter().enumerate().filter(|(i, s)| *i != me && s.live()).count();
    let pot = hand.pot();
    let raw = equity(hole, &hand.board, foes, hand.short, 400, rng);
    // 1.0 is an average hand for this many players.
    let mut strength = raw * (foes + 1) as f32;
    // A large bet means the opponent is not holding a random hand.
    let pressure = l.to_call as f32 / (pot.max(1)) as f32;
    strength *= 1.0 - 0.35 * pressure.min(1.0);
    strength += rng.gen_range(-0.08..0.08);

    let price = l.to_call as f32 / (pot + l.to_call).max(1) as f32;
    let worth = strength / (foes + 1) as f32;
    let commit = l.to_call as f32 / l.max_to.max(1) as f32;

    let size = |rng: &mut dyn rand::RngCore, frac: f32| {
        let f = frac * (0.8 + 0.4 * (rng.next_u32() as f32 / u32::MAX as f32));
        let to = hand.current_bet + ((pot + l.to_call) as f32 * f) as Chips;
        let round = (bb / 2).max(1);
        let to = (to / round * round).clamp(l.min_to, l.max_to);
        // Leaving a few chips behind is pointless.
        Action::Raise { to: if to * 10 >= l.max_to * 8 { l.max_to } else { to } }
    };

    let want_raise = strength > 1.35 + 0.35 * style.tight && rng.gen::<f32>() < style.aggression + 0.25;
    let bluff = pressure < 0.4 && foes <= 2 && rng.gen::<f32>() < style.bluff;
    if l.can_raise && (want_raise || bluff) && (commit < 0.35 || strength > 1.6) {
        let f = if bluff && !want_raise { 0.55 } else { 0.45 + 0.35 * (strength - 1.2).clamp(0.0, 1.0) };
        return size(rng, f);
    }
    if l.can_check {
        return Action::Check;
    }
    let margin = 0.10 * style.tight + 0.12 * commit - 0.05;
    let preflop_junk = hand.board.is_empty() && strength < 0.75 + 0.35 * style.tight && l.to_call > bb / 2;
    if worth > price + margin && !preflop_junk {
        Action::Call
    } else {
        Action::Fold
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use rand::{rngs::StdRng, SeedableRng};

    #[test]
    fn equity_is_sane() {
        let mut r = StdRng::seed_from_u64(3);
        let h = |a: &str, b: &str| [a.parse().unwrap(), b.parse().unwrap()];
        let aces = equity(h("As", "Ah"), &[], 1, false, 20_000, &mut r);
        assert!((aces - 0.852).abs() < 0.015, "{aces}");
        let trash = equity(h("7s", "2h"), &[], 1, false, 20_000, &mut r);
        assert!((trash - 0.346).abs() < 0.015, "{trash}");
    }

    #[test]
    fn bots_only_make_legal_moves_and_games_end() {
        let mut r = StdRng::seed_from_u64(4);
        let mut hands = 0;
        let mut showdowns = 0;
        for _ in 0..40 {
            let mut stacks = vec![1000u64; 4];
            let mut button = 0;
            while stacks.iter().filter(|&&s| s > 0).count() > 1 && hands < 20_000 {
                hands += 1;
                let bb = 10 << (hands % 40 / 10);
                while stacks[button] == 0 {
                    button = (button + 1) % 4;
                }
                let mut h = Hand::new(&stacks, button, bb / 2, bb).unwrap();
                let mut deck: Vec<Card> = (0..52).filter_map(Card::from_index).collect();
                deck.shuffle(&mut r);
                let hole: Vec<[Card; 2]> = (0..4).map(|_| [deck.pop().unwrap(), deck.pop().unwrap()]).collect();
                loop {
                    match h.phase {
                        Phase::Act(i) => {
                            let a = decide(&h, hole[i], STYLES[i], bb, &mut r);
                            h.act(i, a).unwrap();
                        }
                        Phase::Board(k) => {
                            let at = deck.len() - k;
                            h.deal_board(&deck.split_off(at)).unwrap()
                        }
                        Phase::Reveal => {
                            let i = (0..4).find(|&i| h.must_reveal(i)).unwrap();
                            h.reveal(i, hole[i]).unwrap();
                            showdowns += 1;
                        }
                        Phase::Done => break,
                    }
                }
                stacks = h.seats.iter().map(|s| s.stack).collect();
                button = (button + 1) % 4;
            }
        }
        println!("{hands} hands in 40 games, {showdowns} hands shown");
        assert!(hands / 40 > 15 && hands / 40 < 400);
    }
}
