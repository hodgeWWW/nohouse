//! Mental poker for NO HOUSE.
//!
//! Every card is an ElGamal ciphertext under the *sum* of all players' keys
//! (ristretto255). Opening one takes a token from every player at the table.
//!
//! 1. Each player publishes a fresh key and proves they know its secret
//!    ([`Secret::public`]), so nobody can cancel out somebody else's key.
//! 2. Each player in turn permutes and re-encrypts the whole deck, with a
//!    Bayer-Groth proof ([`shuffle`]) that no card was added, lost or changed.
//!    If one player shuffled honestly, the order is random and unknown to all.
//!    You always trust one shuffler: yourself.
//! 3. To open a card, players release tokens for that one position, each with
//!    a proof that it was made with the key from step 1 ([`Secret::token`]).
//!
//! **Not independently audited.** Do not play for money with it.

mod shuffle;
pub mod table;

use curve25519_dalek::constants::{RISTRETTO_BASEPOINT_POINT as G, RISTRETTO_BASEPOINT_TABLE as GT};
use curve25519_dalek::ristretto::{CompressedRistretto, RistrettoPoint as Point};
use curve25519_dalek::scalar::Scalar;
use curve25519_dalek::traits::{Identity, IsIdentity, VartimeMultiscalarMul};
use merlin::Transcript;
use rand_core::{CryptoRng, RngCore};
use sha2::Sha512;
use std::sync::OnceLock;
use zeroize::{Zeroize, ZeroizeOnDrop};

pub use shuffle::{shuffle, ShuffleProof};

/// The largest deck. Smaller games use the first cards of it.
pub const N: usize = 52;

pub trait Rng: RngCore + CryptoRng {}
impl<T: RngCore + CryptoRng> Rng for T {}

/// Something another player sent does not check out.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Bad {
    Encoding,
    KeyProof,
    ShuffleProof,
    TokenProof,
    Order,
}

/// The 52 card points and the commitment generators. Derived from fixed labels
/// by hashing, so nobody knows any relation between them.
struct Params {
    cards: [Point; N],
    gens: [Point; N],
    h: Point,
}

fn params() -> &'static Params {
    static P: OnceLock<Params> = OnceLock::new();
    P.get_or_init(|| {
        let point = |label: &str, i: usize| Point::hash_from_bytes::<Sha512>(format!("nohouse/v1/{label}/{i}").as_bytes());
        Params {
            cards: std::array::from_fn(|i| point("card", i)),
            gens: std::array::from_fn(|i| point("gen", i)),
            h: point("blind", 0),
        }
    })
}

// ------------------------------------------------------------- encodings

pub(crate) fn put(out: &mut Vec<u8>, p: &Point) {
    out.extend_from_slice(p.compress().as_bytes());
}

/// Reads fixed-size fields; refuses non-canonical points and scalars.
pub(crate) struct Reader<'a>(&'a [u8]);

impl<'a> Reader<'a> {
    fn new(b: &'a [u8]) -> Self {
        Reader(b)
    }
    fn chunk(&mut self) -> Result<[u8; 32], Bad> {
        let (a, rest) = self.0.split_first_chunk::<32>().ok_or(Bad::Encoding)?;
        self.0 = rest;
        Ok(*a)
    }
    fn point(&mut self) -> Result<Point, Bad> {
        CompressedRistretto(self.chunk()?).decompress().ok_or(Bad::Encoding)
    }
    fn scalar(&mut self) -> Result<Scalar, Bad> {
        Option::from(Scalar::from_canonical_bytes(self.chunk()?)).ok_or(Bad::Encoding)
    }
    fn end(self) -> Result<(), Bad> {
        if self.0.is_empty() { Ok(()) } else { Err(Bad::Encoding) }
    }
}

pub(crate) trait Fs {
    fn point(&mut self, label: &'static [u8], p: &Point);
    fn challenge(&mut self, label: &'static [u8]) -> Scalar;
}

impl Fs for Transcript {
    fn point(&mut self, label: &'static [u8], p: &Point) {
        self.append_message(label, p.compress().as_bytes());
    }
    fn challenge(&mut self, label: &'static [u8]) -> Scalar {
        let mut b = [0; 64];
        self.challenge_bytes(label, &mut b);
        Scalar::from_bytes_mod_order_wide(&b)
    }
}

/// Every proof is tied to `ctx` (table, hand, player), so it cannot be replayed.
pub(crate) fn transcript(what: &'static [u8], ctx: &[u8]) -> Transcript {
    let mut t = Transcript::new(b"nohouse/blind-deck/v1");
    t.append_message(b"what", what);
    t.append_message(b"ctx", ctx);
    t
}

// ------------------------------------------------------------- keys

/// One player's share of the deck key. Fresh for every hand.
#[derive(Zeroize, ZeroizeOnDrop)]
pub struct Secret(Scalar);

/// A key whose owner has proved they know the secret behind it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Public(Point);

impl Secret {
    pub fn new(rng: &mut impl Rng) -> Self {
        Secret(Scalar::random(rng))
    }

    /// The public key with its proof: 96 bytes.
    pub fn public(&self, ctx: &[u8], rng: &mut impl Rng) -> Vec<u8> {
        let p = GT * &self.0;
        let k = Scalar::random(rng);
        let r = GT * &k;
        let e = key_challenge(ctx, &p, &r);
        let mut out = vec![];
        put(&mut out, &p);
        put(&mut out, &r);
        out.extend_from_slice((k + e * self.0).as_bytes());
        out
    }

    /// This player's token for one card, with proof: 128 bytes.
    pub fn token(&self, card: &Masked, ctx: &[u8], rng: &mut impl Rng) -> Vec<u8> {
        let p = GT * &self.0;
        let t = card.a * self.0;
        let k = Scalar::random(rng);
        let (r1, r2) = (GT * &k, card.a * k);
        let e = token_challenge(ctx, &p, card, &t, &r1, &r2);
        let mut out = vec![];
        [t, r1, r2].iter().for_each(|x| put(&mut out, x));
        out.extend_from_slice((k + e * self.0).as_bytes());
        out
    }
}

fn key_challenge(ctx: &[u8], p: &Point, r: &Point) -> Scalar {
    let mut t = transcript(b"key", ctx);
    t.point(b"p", p);
    t.point(b"r", r);
    t.challenge(b"e")
}

fn token_challenge(ctx: &[u8], p: &Point, c: &Masked, tok: &Point, r1: &Point, r2: &Point) -> Scalar {
    let mut t = transcript(b"token", ctx);
    for x in [p, &c.a, &c.b, tok, r1, r2] {
        t.point(b"x", x);
    }
    t.challenge(b"e")
}

impl Public {
    pub fn verify(msg: &[u8], ctx: &[u8]) -> Result<Self, Bad> {
        let mut rd = Reader::new(msg);
        let (p, r, s) = (rd.point()?, rd.point()?, rd.scalar()?);
        rd.end()?;
        let e = key_challenge(ctx, &p, &r);
        if p.is_identity() || GT * &s != r + p * e {
            return Err(Bad::KeyProof);
        }
        Ok(Public(p))
    }
}

/// The key the whole deck is locked with.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct TableKey(Point);

impl TableKey {
    pub fn new(keys: &[Public]) -> Self {
        TableKey(keys.iter().map(|k| k.0).sum())
    }
}

// ------------------------------------------------------------- cards

/// One face-down card.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Masked {
    a: Point,
    b: Point,
}

/// A verified contribution towards opening one card.
#[derive(Clone, Copy, Debug)]
pub struct Token(Point);

impl Token {
    pub fn verify(msg: &[u8], key: &Public, card: &Masked, ctx: &[u8]) -> Result<Self, Bad> {
        let mut rd = Reader::new(msg);
        let (t, r1, r2, s) = (rd.point()?, rd.point()?, rd.point()?, rd.scalar()?);
        rd.end()?;
        let e = token_challenge(ctx, &key.0, card, &t, &r1, &r2);
        let ok = Point::vartime_multiscalar_mul([s, -e], [G, key.0]) == r1
            && Point::vartime_multiscalar_mul([s, -e], [card.a, t]) == r2;
        if ok { Ok(Token(t)) } else { Err(Bad::TokenProof) }
    }
}

impl Masked {
    /// Which card this is, given one token from every key holder.
    pub fn open(&self, tokens: &[Token]) -> Option<usize> {
        let m = self.b - tokens.iter().map(|t| t.0).sum::<Point>();
        params().cards.iter().position(|c| *c == m)
    }
}

// ------------------------------------------------------------- sealed notes

/// A note to one player that can travel in public. If the note turns out to be
/// rubbish, the receiver can prove it ([`Secret::unlock`]) without giving
/// away their key. Use a key made only for this, never a deck key.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Lock(Point);

impl Lock {
    pub fn read(note: &[u8]) -> Result<Self, Bad> {
        let (e, _) = note.split_at_checked(32).ok_or(Bad::Encoding)?;
        Ok(Lock(Reader::new(e).point()?))
    }

    fn card(&self) -> Masked {
        Masked { a: self.0, b: Point::identity() }
    }

    fn apply(&self, shared: &Point, ctx: &[u8], data: &mut [u8]) {
        let mut t = transcript(b"note", ctx);
        t.point(b"lock", &self.0);
        t.point(b"shared", shared);
        let mut pad = vec![0; data.len()];
        t.challenge_bytes(b"pad", &mut pad);
        data.iter_mut().zip(&pad).for_each(|(d, p)| *d ^= p);
        pad.zeroize();
    }

    /// Opens a note with the proof the receiver published. `Err` means the
    /// proof itself is false.
    pub fn open(&self, note: &[u8], to: &Public, proof: &[u8], ctx: &[u8]) -> Result<Vec<u8>, Bad> {
        let shared = Token::verify(proof, to, &self.card(), ctx)?;
        let mut data = note[32..].to_vec();
        self.apply(&shared.0, ctx, &mut data);
        Ok(data)
    }
}

impl Public {
    pub fn seal(&self, data: &[u8], ctx: &[u8], rng: &mut impl Rng) -> Vec<u8> {
        let e = Scalar::random(rng);
        let lock = Lock(GT * &e);
        let mut body = data.to_vec();
        lock.apply(&(self.0 * e), ctx, &mut body);
        let mut out = vec![];
        put(&mut out, &lock.0);
        out.append(&mut body);
        out
    }
}

impl Secret {
    pub fn unseal(&self, note: &[u8], ctx: &[u8]) -> Result<Vec<u8>, Bad> {
        let lock = Lock::read(note)?;
        let mut data = note[32..].to_vec();
        lock.apply(&(lock.0 * self.0), ctx, &mut data);
        Ok(data)
    }

    /// Lets everybody open this one note, with proof that it is the real key.
    pub fn unlock(&self, note: &[u8], ctx: &[u8], rng: &mut impl Rng) -> Result<Vec<u8>, Bad> {
        Ok(self.token(&Lock::read(note)?.card(), ctx, rng))
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Deck(pub(crate) Vec<Masked>);

impl Deck {
    /// The first `n` cards in order, face up. The first shuffle starts from here.
    pub fn open(n: usize) -> Self {
        Deck(params().cards[..n].iter().map(|&b| Masked { a: Point::identity(), b }).collect())
    }
    pub fn card(&self, i: usize) -> &Masked {
        &self.0[i]
    }
    pub fn to_bytes(&self) -> Vec<u8> {
        let mut out = Vec::with_capacity(self.0.len() * 64);
        for c in &self.0 {
            put(&mut out, &c.a);
            put(&mut out, &c.b);
        }
        out
    }
    pub fn from_bytes(b: &[u8], n: usize) -> Result<Self, Bad> {
        let mut rd = Reader::new(b);
        let cards = (0..n).map(|_| Ok(Masked { a: rd.point()?, b: rd.point()? })).collect::<Result<Vec<_>, Bad>>()?;
        rd.end()?;
        Ok(Deck(cards))
    }
}
