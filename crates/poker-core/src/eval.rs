//! Hand strength. Works directly on 5 to 7 cards, without enumerating subsets.
//!
//! With a short deck (no 2 to 5) a flush is harder to make than a full house
//! and beats it, and the ace also counts as a five: A-6-7-8-9 is a straight.

use crate::cards::Card;

pub const NAMES: [&str; 9] = [
    "high_card", "pair", "two_pair", "trips", "straight", "flush", "full_house", "quads",
    "straight_flush",
];

/// Highest straight in a rank bitmask (bit r = rank r is present).
fn straight(mask: u16) -> Option<u8> {
    let m = if mask & (1 << 14) != 0 { mask | 2 } else { mask };
    (5..=14u8).rev().find(|&hi| (m >> (hi - 4)) & 0b11111 == 0b11111)
}

fn pack(cat: u32, ranks: &[u8]) -> u32 {
    let mut v = cat;
    for i in 0..5 {
        v = v << 4 | ranks.get(i).copied().unwrap_or(0) as u32;
    }
    v
}

/// Marks a score made under short-deck rules.
const SHORT: u32 = 1 << 24;

/// Larger is stronger; equal means a split. Only compare scores made with the
/// same `short`. Fewer than five cards give the best hand so far.
pub fn score(cards: &[Card], short: bool) -> u32 {
    let s = rate(cards, short);
    if !short {
        return s;
    }
    SHORT | match s >> 20 {
        5 => s + (1 << 20),
        6 => s - (1 << 20),
        _ => s,
    }
}

fn category(score: u32) -> usize {
    match (score & SHORT != 0, (score & !SHORT) >> 20) {
        (true, 5) => 6,
        (true, 6) => 5,
        (_, c) => c as usize,
    }
}

fn rate(cards: &[Card], short: bool) -> u32 {
    let straight = |mask: u16| straight(if short && mask & (1 << 14) != 0 { mask | 1 << 5 } else { mask });
    debug_assert!((1..=7).contains(&cards.len()));
    let mut count = [0u8; 15];
    let mut suits = [0u16; 4];
    let mut all = 0u16;
    for c in cards {
        count[c.rank() as usize] += 1;
        suits[c.suit() as usize] |= 1 << c.rank();
        all |= 1 << c.rank();
    }
    let flush = suits.iter().copied().find(|m| m.count_ones() >= 5);
    if let Some(hi) = flush.and_then(straight) {
        return pack(8, &[hi]);
    }
    let of = |n: u8, skip: &[u8]| (2..=14u8).rev().find(|&r| count[r as usize] >= n && !skip.contains(&r));
    let kick = |n: usize, skip: &[u8]| -> Vec<u8> {
        (2..=14u8).rev().filter(|&r| count[r as usize] > 0 && !skip.contains(&r)).take(n).collect()
    };
    let with = |head: &[u8], n: usize| [head, &kick(n, head)].concat();

    if let Some(q) = of(4, &[]) {
        return pack(7, &with(&[q], 1));
    }
    let trips = of(3, &[]);
    if let Some(t) = trips {
        if let Some(p) = of(2, &[t]) {
            return pack(6, &[t, p]);
        }
    }
    if let Some(m) = flush {
        let r: Vec<u8> = (2..=14u8).rev().filter(|&r| m & (1 << r) != 0).take(5).collect();
        return pack(5, &r);
    }
    if let Some(hi) = straight(all) {
        return pack(4, &[hi]);
    }
    if let Some(t) = trips {
        return pack(3, &with(&[t], 2));
    }
    match of(2, &[]) {
        Some(a) => match of(2, &[a]) {
            Some(b) => pack(2, &with(&[a, b], 1)),
            None => pack(1, &with(&[a], 3)),
        },
        None => pack(0, &kick(5, &[])),
    }
}

/// The ranks that name a hand: the pair, both pairs, the top of the straight...
pub fn key_ranks(score: u32) -> Vec<u8> {
    let n = match category(score) {
        2 | 6 => 2,
        _ => 1,
    };
    (0..n).map(|i| (score >> (16 - 4 * i) & 15) as u8).collect()
}

pub fn name(score: u32) -> &'static str {
    NAMES[category(score)]
}

#[cfg(test)]
mod tests {
    use super::*;

    fn s(x: &str) -> u32 {
        score(&x.split(' ').map(|c| c.parse().unwrap()).collect::<Vec<_>>(), false)
    }

    #[test]
    fn categories_in_order() {
        let hands = [
            "As Kd 9c 7h 2s", "2s 2d 9c 7h 3s", "2s 2d 3c 3h 4s", "2s 2d 2c 7h 3s", "As 2d 3c 4h 5s",
            "2s 3s 4s 5s 7s", "2s 2d 2c 3h 3s", "2s 2d 2c 2h 3s", "As 2s 3s 4s 5s",
        ];
        for (i, h) in hands.iter().enumerate() {
            assert_eq!(name(s(h)), NAMES[i]);
            if i > 0 {
                assert!(s(h) > s(hands[i - 1]));
            }
        }
    }

    #[test]
    fn hands_in_the_making() {
        let k = |x: &str| (name(s(x)), key_ranks(s(x)));
        assert_eq!(k("As Kd"), ("high_card", vec![14]));
        assert_eq!(k("9s 9d"), ("pair", vec![9]));
        assert_eq!(k("9s 9d Kc Kh 2s"), ("two_pair", vec![13, 9]));
        assert_eq!(k("As 2d 3c 4h 5s"), ("straight", vec![5]));
        assert_eq!(k("Ts Js Qs Ks As 2d"), ("straight_flush", vec![14]));
        assert_eq!(k("9s 9d 9c Kh Kd 2s"), ("full_house", vec![9, 13]));
    }

    #[test]
    fn short_deck_order() {
        let s = |x: &str| score(&x.split(' ').map(|c| c.parse().unwrap()).collect::<Vec<_>>(), true);
        let hands = [
            ("As Kd 9c 7h 6s", "high_card"), ("6s 6d 9c 7h 8s", "pair"), ("6s 6d 7c 7h 8s", "two_pair"), ("6s 6d 6c 7h 8s", "trips"),
            ("As 6d 7c 8h 9s", "straight"), ("6d 7c 8h 9s Td", "straight"), ("6s 6d 6c 7h 7s", "full_house"), ("6s 7s 8s 9s Js", "flush"),
            ("6s 6d 6c 6h 7s", "quads"), ("As 6s 7s 8s 9s", "straight_flush"), ("Ts Js Qs Ks As", "straight_flush"),
        ];
        for (i, h) in hands.iter().enumerate() {
            assert_eq!(name(s(h.0)), h.1);
            assert!(i == 0 || s(h.0) > s(hands[i - 1].0), "{}", h.0);
        }
        assert_eq!(key_ranks(s("6s 6d 6c 7h 7s")), [6, 7]);
        assert_eq!(key_ranks(s("As 6d 7c 8h 9s")), [9]);
        // Seven cards holding both a flush and a full house cannot exist, but
        // a flush and three of a kind can.
        assert_eq!(name(s("6s 7s 8s Js Ks 6d 6c")), "flush");
        let all: Vec<Card> = (0..36).map(|i| Card::nth(i, true).unwrap()).collect();
        assert!(all.iter().all(|c| c.rank() >= 6) && Card::nth(36, true).is_none());
        assert_eq!(all.iter().collect::<std::collections::HashSet<_>>().len(), 36);
    }

    #[test]
    fn seven_card_traps() {
        // Three pairs: best two plus the best kicker, which may be the third pair.
        assert_eq!(s("As Ad Ks Kd Qs Qd 2c"), s("As Ad Ks Kd Qs"));
        // Two sets make a full house.
        assert_eq!(s("As Ad Ac Ks Kd Kc 2c"), s("As Ad Ac Ks Kd"));
        // Flush and straight in different suits is not a straight flush.
        assert_eq!(name(s("5s 6s 7s 8s 9d Ts 2c")), "flush");
        // A straight flush beats a higher plain straight.
        assert_eq!(s("5s 6s 7s 8s 9s Td Jc"), s("5s 6s 7s 8s 9s"));
        // No wrapping around the ace.
        assert_eq!(name(s("Qs Kd Ac 2h 3s")), "high_card");
        // Six suited cards: only the top five count.
        assert_eq!(s("As Js 9s 7s 3s 2s Kd"), s("As Js 9s 7s 3s"));
        assert!(s("As 2d 3c 4h 5s") < s("2d 3c 4h 5s 6s"));
    }

    /// Compare with a plain five-card evaluator over all 21 subsets.
    #[test]
    fn matches_brute_force() {
        use rand::{seq::SliceRandom, SeedableRng};
        let mut deck: Vec<Card> = (0..52).map(|i| Card::from_index(i).unwrap()).collect();
        let mut rng = rand::rngs::StdRng::seed_from_u64(1);
        for _ in 0..20_000 {
            deck.shuffle(&mut rng);
            let c = &deck[..7];
            let mut best = 0;
            for a in 0..7 {
                for b in a + 1..7 {
                    let five: Vec<Card> = (0..7).filter(|&i| i != a && i != b).map(|i| c[i]).collect();
                    best = best.max(naive(&five));
                }
            }
            assert_eq!(best, score(c, false), "{c:?}");
        }
    }

    fn naive(c: &[Card]) -> u32 {
        let mut r: Vec<u8> = c.iter().map(|c| c.rank()).collect();
        r.sort_by(|a, b| b.cmp(a));
        let n = |x: u8| r.iter().filter(|&&y| y == x).count();
        let mut by = r.clone();
        by.sort_by_key(|&x| std::cmp::Reverse((n(x), x)));
        let shape: Vec<usize> = by.iter().map(|&x| n(x)).collect();
        by.dedup();
        let flush = c.iter().all(|x| x.suit() == c[0].suit());
        let st = if r == [14, 5, 4, 3, 2] { 5 } else if by.len() == 5 && r[0] - r[4] == 4 { r[0] } else { 0 };
        match (shape[0], shape.get(2).copied().unwrap_or(0), shape[3]) {
            _ if flush && st > 0 => pack(8, &[st]),
            (4, _, _) => pack(7, &by),
            (3, _, 2) => pack(6, &by),
            _ if flush => pack(5, &r),
            _ if st > 0 => pack(4, &[st]),
            (3, _, _) => pack(3, &by),
            (2, 2, _) => pack(2, &by),
            (2, _, _) => pack(1, &by),
            _ => pack(0, &r),
        }
    }
}
