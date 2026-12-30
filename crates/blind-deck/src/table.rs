//! One hand's worth of dealing, seen from one seat.
//!
//! Holds what this player knows and refuses anything out of order. It is the
//! caller's job to deliver the messages; it does not matter who carries them.

use crate::{shuffle, Bad, Deck, Lock, Public, Rng, Secret, ShuffleProof, TableKey, Token, N};

pub struct Deal {
    /// Seat among the players dealt in, 0..n. A spectator, who checks
    /// everything but holds no key to the deck, uses `n`.
    pub me: usize,
    n: usize,
    /// Cards in the deck.
    size: usize,
    ctx: Vec<u8>,
    secret: Secret,
    /// Opens notes sent to me. Separate from `secret`, so that proving a note
    /// was rubbish can never give away a card.
    mail: Secret,
    mails: Vec<Option<Public>>,
    keys: Vec<Option<Public>>,
    key: Option<TableKey>,
    deck: Deck,
    shuffled: usize,
    /// tokens[position][seat]
    tokens: Vec<Vec<Option<Token>>>,
}

impl Deal {
    /// `ctx` must be unique to this table and hand, and the same for everyone.
    pub fn new(me: usize, n: usize, size: usize, ctx: &[u8], rng: &mut impl Rng) -> Self {
        assert!(me <= n && (2..=10).contains(&n) && 2 * n + 5 <= size && size <= N);
        Deal {
            me, n, size, ctx: ctx.to_vec(), secret: Secret::new(rng), mail: Secret::new(rng), mails: vec![None; n], keys: vec![None; n], key: None,
            deck: Deck::open(size), shuffled: 0, tokens: vec![vec![None; n]; size],
        }
    }

    /// Proof context: hand, then author, so one player's proof cannot be
    /// handed in by another.
    fn by(&self, seat: usize) -> Vec<u8> {
        [&(self.ctx.len() as u64).to_le_bytes()[..], &self.ctx, &(seat as u64).to_le_bytes()].concat()
    }

    pub fn my_key(&self, rng: &mut impl Rng) -> Vec<u8> {
        let by = self.by(self.me);
        [self.secret.public(&by, rng), self.mail.public(&[&by[..], b"mail"].concat(), rng)].concat()
    }

    pub fn add_key(&mut self, seat: usize, msg: &[u8]) -> Result<(), Bad> {
        if seat >= self.n || self.keys[seat].is_some() {
            return Err(Bad::Order);
        }
        let (key, mail) = msg.split_at_checked(96).ok_or(Bad::Encoding)?;
        let key = Public::verify(key, &self.by(seat))?;
        self.mails[seat] = Some(Public::verify(mail, &[&self.by(seat)[..], b"mail"].concat())?);
        self.keys[seat] = Some(key);
        if let Some(all) = self.keys.iter().copied().collect::<Option<Vec<_>>>() {
            self.key = Some(TableKey::new(&all));
        }
        Ok(())
    }

    /// Whose turn it is to shuffle. `None` while keys are missing or when done.
    pub fn shuffler(&self) -> Option<usize> {
        (self.key.is_some() && self.shuffled < self.n).then_some(self.shuffled)
    }

    pub fn ready(&self) -> bool {
        self.shuffled == self.n
    }

    pub fn my_shuffle(&self, rng: &mut impl Rng) -> Result<Vec<u8>, Bad> {
        let (Some(key), true) = (self.key, self.shuffler() == Some(self.me)) else { return Err(Bad::Order) };
        let (deck, proof) = shuffle(&self.deck, &key, &self.by(self.me), rng);
        Ok([deck.to_bytes(), proof.to_bytes()].concat())
    }

    pub fn add_shuffle(&mut self, seat: usize, msg: &[u8]) -> Result<(), Bad> {
        let (Some(key), true) = (self.key, self.shuffler() == Some(seat)) else { return Err(Bad::Order) };
        let (d, p) = msg.split_at_checked(self.size * 64).ok_or(Bad::Encoding)?;
        let (deck, proof) = (Deck::from_bytes(d, self.size)?, ShuffleProof::from_bytes(p, self.size)?);
        proof.verify(&self.deck, &deck, &key, &self.by(seat))?;
        self.deck = deck;
        self.shuffled += 1;
        Ok(())
    }

    /// Position in the deck of hole card `k` (0 or 1) for `seat`.
    pub fn hole(&self, seat: usize, k: usize) -> usize {
        k * self.n + seat
    }

    /// Position of community card `k` (0..5).
    pub fn board(&self, k: usize) -> usize {
        2 * self.n + k
    }

    /// My token for one position. Handing this out is what reveals a card, so
    /// the caller must check the rules allow it first.
    pub fn my_token(&self, pos: usize, rng: &mut impl Rng) -> Result<Vec<u8>, Bad> {
        if !self.ready() || pos >= self.size {
            return Err(Bad::Order);
        }
        Ok(self.secret.token(self.deck.card(pos), &self.by(self.me), rng))
    }

    pub fn add_token(&mut self, seat: usize, pos: usize, msg: &[u8]) -> Result<(), Bad> {
        if !self.ready() || seat >= self.n || pos >= self.size {
            return Err(Bad::Order);
        }
        let key = self.keys[seat].ok_or(Bad::Order)?;
        self.tokens[pos][seat] = Some(Token::verify(msg, &key, self.deck.card(pos), &self.by(seat))?);
        Ok(())
    }

    fn note(&self, from: usize, to: usize) -> Vec<u8> {
        [&self.by(from)[..], b"note", &(to as u64).to_le_bytes()].concat()
    }

    /// My tokens for another player's two hole cards, readable only by them.
    pub fn my_hole_note(&self, to: usize, rng: &mut impl Rng) -> Result<Vec<u8>, Bad> {
        let mail = self.mails[to].ok_or(Bad::Order)?;
        let both = [self.my_token(self.hole(to, 0), rng)?, self.my_token(self.hole(to, 1), rng)?].concat();
        Ok(mail.seal(&both, &self.note(self.me, to), rng))
    }

    fn read_tokens(&mut self, from: usize, to: usize, both: &[u8]) -> Result<[Vec<u8>; 2], Bad> {
        let (a, b) = both.split_at_checked(128).ok_or(Bad::Encoding)?;
        self.add_token(from, self.hole(to, 0), a)?;
        self.add_token(from, self.hole(to, 1), b)?;
        Ok([a.to_vec(), b.to_vec()])
    }

    /// Opens a note to me. On `Err`, [`Deal::complain`] shows everyone why.
    pub fn add_hole_note(&mut self, from: usize, note: &[u8]) -> Result<[Vec<u8>; 2], Bad> {
        let both = self.mail.unseal(note, &self.note(from, self.me))?;
        self.read_tokens(from, self.me, &both)
    }

    pub fn complain(&self, from: usize, note: &[u8], rng: &mut impl Rng) -> Result<Vec<u8>, Bad> {
        self.mail.unlock(note, &self.note(from, self.me), rng)
    }

    /// Judges a complaint by `to` about a note from `from`: true if the note
    /// really was bad, false if the complaint is.
    pub fn judge(&mut self, from: usize, to: usize, note: &[u8], proof: &[u8]) -> bool {
        let (Ok(lock), Some(mail)) = (Lock::read(note), self.mails[to]) else { return true };
        match lock.open(note, &mail, proof, &self.note(from, to)) {
            Ok(both) => self.read_tokens(from, to, &both).is_err(),
            Err(_) => false,
        }
    }

    pub fn has_key(&self, seat: usize) -> bool {
        self.keys[seat].is_some()
    }

    pub fn has_token(&self, seat: usize, pos: usize) -> bool {
        self.tokens[pos][seat].is_some()
    }

    /// The card at a position, once a token from every player is in.
    pub fn card(&self, pos: usize) -> Option<usize> {
        let t = self.tokens.get(pos)?.iter().copied().collect::<Option<Vec<_>>>()?;
        self.deck.card(pos).open(&t)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use rand_core::OsRng;

    fn dealt(n: usize, ctx: &[u8]) -> Vec<Deal> {
        dealt_from(n, N, ctx)
    }

    fn dealt_from(n: usize, size: usize, ctx: &[u8]) -> Vec<Deal> {
        let mut p: Vec<Deal> = (0..n).map(|i| Deal::new(i, n, size, ctx, &mut OsRng)).collect();
        for i in 0..n {
            let k = p[i].my_key(&mut OsRng);
            p.iter_mut().for_each(|q| q.add_key(i, &k).unwrap());
        }
        for i in 0..n {
            let s = p[i].my_shuffle(&mut OsRng).unwrap();
            p.iter_mut().for_each(|q| q.add_shuffle(i, &s).unwrap());
        }
        p
    }

    #[test]
    fn whole_deck_is_a_permutation_and_everyone_agrees() {
        for (n, size) in [(2, N), (4, 36), (6, N), (6, 36)] {
            let mut p = dealt_from(n, size, b"t");
            let mut seen = vec![];
            for pos in 0..size {
                for i in 0..n {
                    assert_eq!(p[0].card(pos), None, "opened with only {i} tokens");
                    let t = p[i].my_token(pos, &mut OsRng).unwrap();
                    p.iter_mut().for_each(|q| q.add_token(i, pos, &t).unwrap());
                }
                let c = p[0].card(pos).unwrap();
                assert!(p.iter().all(|q| q.card(pos) == Some(c)));
                seen.push(c);
            }
            assert_ne!(seen, (0..size).collect::<Vec<_>>());
            seen.sort_unstable();
            assert_eq!(seen, (0..size).collect::<Vec<_>>());
        }
    }

    #[test]
    fn hole_cards_stay_private_even_if_everyone_else_colludes() {
        let mut p = dealt(4, b"t");
        let pos = p[0].hole(0, 0);
        let tokens: Vec<_> = (1..4).map(|i| p[i].my_token(pos, &mut OsRng).unwrap()).collect();
        for i in 1..4 {
            p[0].add_token(i, pos, &tokens[i - 1]).unwrap();
            p[1].add_token(i, pos, &tokens[i - 1]).unwrap();
        }
        let own = p[0].my_token(pos, &mut OsRng).unwrap();
        p[0].add_token(0, pos, &own).unwrap();
        assert!(p[0].card(pos).is_some());
        // Seats 1 to 3 pool everything they have and still lack seat 0's token.
        assert_eq!(p[1].card(pos), None);
        // Opening it with a stand-in token gives no card at all.
        let three: Vec<Token> = p[1].tokens[pos].iter().flatten().copied().collect();
        assert_eq!(p[1].deck.card(pos).open(&three), None);
    }

    #[test]
    fn bad_notes_can_be_proved_and_good_ones_cannot_be_smeared() {
        let mut p = dealt(3, b"t");
        let good = p[0].my_hole_note(1, &mut OsRng).unwrap();
        assert!(p[2].add_hole_note(0, &good).is_err()); // not for seat 2
        assert!(p[1].add_hole_note(0, &good).is_ok());
        let smear = p[1].complain(0, &good, &mut OsRng).unwrap();
        assert!(!p[2].judge(0, 1, &good, &smear));
        assert!(!p[2].judge(0, 1, &good, &vec![0; 128]));
        let mut bad = good.clone();
        bad[50] ^= 1;
        assert!(p[1].add_hole_note(0, &bad).is_err());
        let proof = p[1].complain(0, &bad, &mut OsRng).unwrap();
        assert!(p[2].judge(0, 1, &bad, &proof));
        // A proof about one note says nothing about another.
        let other = p[0].my_hole_note(1, &mut OsRng).unwrap();
        assert!(!p[2].judge(0, 1, &other, &proof));
    }

    #[test]
    fn cheating_messages_are_refused() {
        let mut p = dealt(3, b"hand 1");
        let (a, b) = (p[0].board(0), p[0].board(1));
        let t = p[1].my_token(a, &mut OsRng).unwrap();
        assert_eq!(p[0].add_token(1, b, &t), Err(Bad::TokenProof)); // token for another card
        assert_eq!(p[0].add_token(2, a, &t), Err(Bad::TokenProof)); // someone else's token
        for at in [0, 40, 70, 100] {
            let mut bad = t.clone();
            bad[at] ^= 1;
            assert!(p[0].add_token(1, a, &bad).is_err());
        }
        assert!(p[0].add_token(1, a, &t[..127]).is_err());
        assert_eq!(p[0].add_token(1, a, &t), Ok(()));

        // Replaying last hand's key, or passing off another player's as your own.
        let mut q: Vec<Deal> = (0..3).map(|i| Deal::new(i, 3, N, b"hand 2", &mut OsRng)).collect();
        let old = p[1].my_key(&mut OsRng);
        assert_eq!(q[0].add_key(1, &old), Err(Bad::KeyProof));
        let k1 = q[1].my_key(&mut OsRng);
        assert_eq!(q[0].add_key(2, &k1), Err(Bad::KeyProof));
        assert_eq!(q[0].my_shuffle(&mut OsRng), Err(Bad::Order)); // keys missing
        for i in 0..3 {
            let k = q[i].my_key(&mut OsRng);
            q[0].add_key(i, &k).unwrap();
            if i > 0 { q[1].add_key(i, &k).unwrap() } else { q[1].add_key(0, &k).unwrap() }
        }
        assert_eq!(q[1].my_shuffle(&mut OsRng), Err(Bad::Order)); // not your turn
        assert_eq!(q[0].my_token(0, &mut OsRng), Err(Bad::Order)); // deck not finished
        let s = q[0].my_shuffle(&mut OsRng).unwrap();
        for at in [5, 2000, 3400, 5000, 8000] {
            let mut bad = s.clone();
            bad[at] ^= 1;
            assert!(q[1].add_shuffle(0, &bad).is_err());
        }
        assert_eq!(q[1].add_shuffle(2, &s), Err(Bad::Order));
        assert_eq!(q[1].add_shuffle(0, &s), Ok(()));
        assert_eq!(q[1].add_shuffle(0, &s), Err(Bad::Order)); // twice
    }

    #[test]
    fn timing() {
        use std::time::Instant;
        let mut p = dealt(2, b"t");
        let mut fresh: Vec<Deal> = (0..2).map(|i| Deal::new(i, 2, N, b"u", &mut OsRng)).collect();
        for i in 0..2 {
            let k = fresh[i].my_key(&mut OsRng);
            fresh.iter_mut().for_each(|q| q.add_key(i, &k).unwrap());
        }
        let t = Instant::now();
        let s = fresh[0].my_shuffle(&mut OsRng).unwrap();
        let made = t.elapsed();
        let t = Instant::now();
        fresh[1].add_shuffle(0, &s).unwrap();
        let checked = t.elapsed();
        let t = Instant::now();
        let tok = p[1].my_token(0, &mut OsRng).unwrap();
        p[0].add_token(1, 0, &tok).unwrap();
        println!("shuffle {made:?}, check {checked:?}, token {:?}, message {} bytes", t.elapsed(), s.len());
    }
}
