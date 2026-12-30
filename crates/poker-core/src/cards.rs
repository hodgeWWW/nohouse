use std::fmt;
use std::str::FromStr;

pub const DECK: usize = 52;
const RANKS: &[u8; 13] = b"23456789TJQKA";
const SUITS: &[u8; 4] = b"cdhs";

/// A card is its position in the canonical deck: `suit * 13 + rank`.
#[derive(Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct Card(u8);

impl Card {
    /// How many cards a game is dealt from.
    pub fn count(short: bool) -> usize {
        if short { 36 } else { DECK }
    }
    /// The card at a place of the deck in use. A short deck has no 2 to 5.
    pub fn nth(i: usize, short: bool) -> Option<Self> {
        if short { (i < 36).then(|| Card((i / 9 * 13 + i % 9 + 4) as u8)) } else { Self::from_index(i) }
    }
    pub fn from_index(i: usize) -> Option<Self> {
        (i < DECK).then_some(Card(i as u8))
    }
    pub fn index(self) -> usize {
        self.0 as usize
    }
    /// 2..=14, ace high.
    pub fn rank(self) -> u8 {
        self.0 % 13 + 2
    }
    pub fn suit(self) -> u8 {
        self.0 / 13
    }
}

impl fmt::Display for Card {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let r = RANKS[(self.0 % 13) as usize] as char;
        let s = SUITS[self.suit() as usize] as char;
        write!(f, "{r}{s}")
    }
}

impl fmt::Debug for Card {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        fmt::Display::fmt(self, f)
    }
}

impl FromStr for Card {
    type Err = ();
    fn from_str(s: &str) -> Result<Self, ()> {
        let [r, s] = s.as_bytes() else { return Err(()) };
        let r = RANKS.iter().position(|x| x == r).ok_or(())?;
        let s = SUITS.iter().position(|x| x == s).ok_or(())?;
        Ok(Card((s * 13 + r) as u8))
    }
}
