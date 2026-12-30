//! Proof that one deck is a shuffled, re-encrypted copy of another.
//!
//! Bayer & Groth, "Efficient Zero-Knowledge Argument for Correctness of a
//! Shuffle" (Eurocrypt 2012), in its single-row form: about 5 KB per shuffle.
//!
//! The prover commits to the permutation `p`, then (after challenge `x`) to
//! the powers `x^p(1) .. x^p(N)`, and shows that
//!  * both commitments hold the same permutation of 1..N, because
//!    `prod(y*p(j) + x^p(j) - z) == prod(y*i + x^i - z)` for random y, z
//!    ("single value product argument", section 5.3 of the paper), and
//!  * raising the output deck to those powers gives the input deck raised to
//!    `x^1 .. x^N`, up to re-encryption (multi-exponentiation argument).

use crate::{params, put, transcript, Bad, Deck, Fs, Masked, Point, Reader, Rng, Scalar, TableKey, G, GT};
use curve25519_dalek::traits::{MultiscalarMul, VartimeMultiscalarMul};
use merlin::Transcript;
use rand_core::RngCore;
use std::iter::once;
use zeroize::Zeroize;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ShuffleProof {
    /// c_a, c_b, c_d, c_small, c_big, t1, t2a, t2b
    points: [Point; 8],
    a: Vec<Scalar>,
    b: Vec<Scalar>,
    e: Vec<Scalar>,
    /// r, s, blind of e, re-encryption
    rest: [Scalar; 4],
}

fn com(v: &[Scalar], r: &Scalar) -> Point {
    let p = params();
    Point::multiscalar_mul(v.iter().chain(once(r)), p.gens[..v.len()].iter().chain(once(&p.h)))
}

fn com_vt(v: &[Scalar], r: &Scalar) -> Point {
    let p = params();
    Point::vartime_multiscalar_mul(v.iter().chain(once(r)), p.gens[..v.len()].iter().chain(once(&p.h)))
}

fn powers(x: Scalar, n: usize) -> Vec<Scalar> {
    std::iter::successors(Some(x), |p| Some(p * x)).take(n).collect()
}

fn random_vec(n: usize, rng: &mut impl Rng) -> Vec<Scalar> {
    (0..n).map(|_| Scalar::random(rng)).collect()
}

fn start(ctx: &[u8], key: &TableKey, from: &Deck, to: &Deck) -> Transcript {
    let mut t = transcript(b"shuffle", ctx);
    t.point(b"key", &key.0);
    t.append_message(b"from", &from.to_bytes());
    t.append_message(b"to", &to.to_bytes());
    t
}

/// Uniform permutation of 0..size (Fisher-Yates with rejection sampling).
fn permutation(size: usize, rng: &mut impl RngCore) -> Vec<usize> {
    let mut p: Vec<usize> = (0..size).collect();
    for i in (1..size).rev() {
        let n = i as u32 + 1;
        let limit = u32::MAX - u32::MAX % n;
        let r = loop {
            let r = rng.next_u32();
            if r < limit {
                break r % n;
            }
        };
        p.swap(i, r as usize);
    }
    p
}

/// Shuffles `from` with fresh randomness and proves it.
pub fn shuffle(from: &Deck, key: &TableKey, ctx: &[u8], rng: &mut impl Rng) -> (Deck, ShuffleProof) {
    let mut perm = permutation(from.0.len(), rng);
    let mut rho = random_vec(from.0.len(), rng);
    let to = Deck(
        perm.iter().zip(&rho).map(|(&i, r)| Masked { a: from.0[i].a + GT * r, b: from.0[i].b + key.0 * r }).collect(),
    );
    let proof = prove(from, &to, &perm, &rho, key, ctx, rng);
    perm.zeroize();
    rho.zeroize();
    (to, proof)
}

fn prove(from: &Deck, to: &Deck, perm: &[usize], rho: &[Scalar], key: &TableKey, ctx: &[u8], rng: &mut impl Rng) -> ShuffleProof {
    let n = from.0.len();
    let mut t = start(ctx, key, from, to);
    let idx: Vec<Scalar> = perm.iter().map(|&i| Scalar::from(i as u64 + 1)).collect();
    let r = Scalar::random(rng);
    let c_a = com(&idx, &r);
    t.point(b"c_a", &c_a);
    let x = t.challenge(b"x");

    let pw = powers(x, n);
    let b: Vec<Scalar> = perm.iter().map(|&i| pw[i]).collect();
    let s = Scalar::random(rng);
    let c_b = com(&b, &s);
    t.point(b"c_b", &c_b);
    let y = t.challenge(b"y");
    let z = t.challenge(b"z");

    // Product argument for v_j = y*p(j) + x^p(j) - z, blinded by y*r + s.
    let v: Vec<Scalar> = (0..n).map(|j| y * idx[j] + b[j] - z).collect();
    let v_blind = y * r + s;
    let part: Vec<Scalar> = v.iter().scan(Scalar::ONE, |acc, k| { *acc *= k; Some(*acc) }).collect();
    let d = random_vec(n, rng);
    let mut dl = random_vec(n, rng);
    dl[0] = d[0];
    dl[n - 1] = Scalar::ZERO;
    let (r_d, s_small, s_big) = (Scalar::random(rng), Scalar::random(rng), Scalar::random(rng));
    let small: Vec<Scalar> = (0..n - 1).map(|i| -dl[i] * d[i + 1]).collect();
    let big: Vec<Scalar> = (0..n - 1).map(|i| dl[i + 1] - v[i + 1] * dl[i] - part[i] * d[i + 1]).collect();
    let (c_d, c_small, c_big) = (com(&d, &r_d), com(&small, &s_small), com(&big, &s_big));

    // Multi-exponentiation argument for sum(b_j * to_j) = sum(x^i * from_i) + Enc(0).
    let beta = random_vec(n, rng);
    let (s0, k0) = (Scalar::random(rng), Scalar::random(rng));
    let re: Scalar = b.iter().zip(rho).map(|(b, r)| b * r).sum();
    let t1 = com(&beta, &s0);
    let t2a = Point::multiscalar_mul(&beta, to.0.iter().map(|c| c.a)) - GT * &k0;
    let t2b = Point::multiscalar_mul(&beta, to.0.iter().map(|c| c.b)) - key.0 * k0;

    for p in [&c_d, &c_small, &c_big, &t1, &t2a, &t2b] {
        t.point(b"m", p);
    }
    let e = t.challenge(b"e");
    let mix = |u: &[Scalar], m: &[Scalar]| -> Vec<Scalar> { u.iter().zip(m).map(|(u, m)| e * u + m).collect() };
    ShuffleProof {
        points: [c_a, c_b, c_d, c_small, c_big, t1, t2a, t2b],
        a: mix(&v, &d),
        b: mix(&part, &dl),
        e: mix(&b, &beta),
        rest: [e * v_blind + r_d, e * s_big + s_small, e * s + s0, e * re + k0],
    }
}

impl ShuffleProof {
    pub fn verify(&self, from: &Deck, to: &Deck, key: &TableKey, ctx: &[u8]) -> Result<(), Bad> {
        let n = from.0.len();
        if to.0.len() != n || [&self.a, &self.b, &self.e].iter().any(|v| v.len() != n) {
            return Err(Bad::Encoding);
        }
        // Two cards sharing their first half would open with the same tokens.
        for (i, c) in to.0.iter().enumerate() {
            if to.0[..i].iter().any(|o| o.a == c.a) {
                return Err(Bad::ShuffleProof);
            }
        }
        let [c_a, c_b, c_d, c_small, c_big, t1, t2a, t2b] = &self.points;
        let [rv, sv, se, re] = &self.rest;
        let mut t = start(ctx, key, from, to);
        t.point(b"c_a", c_a);
        let x = t.challenge(b"x");
        t.point(b"c_b", c_b);
        let y = t.challenge(b"y");
        let z = t.challenge(b"z");
        for p in [c_d, c_small, c_big, t1, t2a, t2b] {
            t.point(b"m", p);
        }
        let e = t.challenge(b"e");
        let pw = powers(x, n);

        let c_v = c_a * y + c_b + com_vt(&vec![-z; n], &Scalar::ZERO);
        let product: Scalar = pw.iter().enumerate().map(|(i, p)| y * Scalar::from(i as u64 + 1) + p - z).product();
        let steps: Vec<Scalar> = (0..n - 1).map(|i| e * self.b[i + 1] - self.b[i] * self.a[i + 1]).collect();
        let x_a = Point::vartime_multiscalar_mul(&pw, from.0.iter().map(|c| c.a));
        let x_b = Point::vartime_multiscalar_mul(&pw, from.0.iter().map(|c| c.b));

        let ok = self.b[0] == self.a[0]
            && self.b[n - 1] == e * product
            && c_v * e + c_d == com_vt(&self.a, rv)
            && c_big * e + c_small == com_vt(&steps, sv)
            && c_b * e + t1 == com_vt(&self.e, se)
            && x_a * e + t2a == Point::vartime_multiscalar_mul(self.e.iter().chain(once(&-re)), to.0.iter().map(|c| c.a).chain(once(G)))
            && x_b * e + t2b == Point::vartime_multiscalar_mul(self.e.iter().chain(once(&-re)), to.0.iter().map(|c| c.b).chain(once(key.0)));
        if ok { Ok(()) } else { Err(Bad::ShuffleProof) }
    }

    pub fn to_bytes(&self) -> Vec<u8> {
        let mut out = vec![];
        self.points.iter().for_each(|p| put(&mut out, p));
        for s in self.a.iter().chain(&self.b).chain(&self.e).chain(&self.rest) {
            out.extend_from_slice(s.as_bytes());
        }
        out
    }

    /// `n` is the size of the deck.
    pub fn from_bytes(b: &[u8], n: usize) -> Result<Self, Bad> {
        let mut rd = Reader::new(b);
        let mut points = [G; 8];
        for p in &mut points {
            *p = rd.point()?;
        }
        let mut vec = || (0..n).map(|_| rd.scalar()).collect::<Result<Vec<_>, _>>();
        let (a, b, e) = (vec()?, vec()?, vec()?);
        let mut rest = [Scalar::ZERO; 4];
        for s in &mut rest {
            *s = rd.scalar()?;
        }
        rd.end()?;
        Ok(ShuffleProof { points, a, b, e, rest })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Secret, N};
    use curve25519_dalek::traits::Identity;
    use rand_core::OsRng;

    fn setup() -> (Secret, TableKey, Deck, Deck, Vec<usize>, Vec<Scalar>) {
        let sk = Secret::new(&mut OsRng);
        let key = TableKey(GT * &sk.0);
        let (from, _) = shuffle(&Deck::open(N), &key, b"0", &mut OsRng);
        let perm = permutation(N, &mut OsRng);
        let rho = random_vec(N, &mut OsRng);
        let to = Deck(perm.iter().zip(&rho).map(|(&i, r)| Masked { a: from.0[i].a + GT * r, b: from.0[i].b + key.0 * r }).collect());
        (sk, key, from, to, perm, rho)
    }

    #[test]
    fn honest_shuffle_passes_and_survives_encoding() {
        let (_, key, from, to, perm, rho) = setup();
        let p = prove(&from, &to, &perm, &rho, &key, b"c", &mut OsRng);
        assert_eq!(p.verify(&from, &to, &key, b"c"), Ok(()));
        let q = ShuffleProof::from_bytes(&p.to_bytes(), N).unwrap();
        assert_eq!(p, q);
        println!("deck {} bytes, proof {} bytes", to.to_bytes().len(), p.to_bytes().len());
        assert!(p.verify(&from, &to, &key, b"other hand").is_err());
        assert!(p.verify(&to, &from, &key, b"c").is_err());
        assert!(p.verify(&from, &to, &TableKey(G), b"c").is_err());
    }

    #[test]
    fn small_decks_work_and_sizes_cannot_be_mixed() {
        let key = TableKey(GT * &Scalar::random(&mut OsRng));
        let from = Deck::open(36);
        let (to, p) = shuffle(&from, &key, b"c", &mut OsRng);
        assert_eq!(ShuffleProof::from_bytes(&p.to_bytes(), 36).unwrap().verify(&from, &to, &key, b"c"), Ok(()));
        assert!(ShuffleProof::from_bytes(&p.to_bytes(), 52).is_err());
        assert!(Deck::from_bytes(&to.to_bytes(), 52).is_err());
        let (big, q) = shuffle(&Deck::open(N), &key, b"c", &mut OsRng);
        assert!(p.verify(&from, &big, &key, b"c").is_err());
        assert!(q.verify(&from, &to, &key, b"c").is_err());
        assert!(q.verify(&from, &big, &key, b"c").is_err());
    }

    /// A cheating shuffler runs the real prover on a deck that is not a shuffle.
    #[test]
    fn stacked_decks_are_caught() {
        let (_, key, from, to, perm, rho) = setup();
        let fails = |to: &Deck, perm: &[usize], rho: &[Scalar]| {
            let p = prove(&from, to, perm, rho, &key, b"c", &mut OsRng);
            assert!(p.verify(&from, to, &key, b"c").is_err());
        };
        // One card dealt twice, another missing. The witness even matches.
        let mut dup = perm.clone();
        dup[7] = dup[30];
        let mut t = to.clone();
        t.0[7] = Masked { a: from.0[dup[7]].a + GT * &rho[7], b: from.0[dup[7]].b + key.0 * rho[7] };
        fails(&t, &dup, &rho);
        fails(&t, &perm, &rho);
        // A card of the cheater's choice slipped in.
        let mut t = to.clone();
        t.0[0] = Masked { a: GT * &rho[0], b: params().cards[51] + key.0 * rho[0] };
        fails(&t, &perm, &rho);
        // Two cards nudged in opposite directions, so sums still agree.
        let mut t = to.clone();
        t.0[3].b += G;
        t.0[4].b -= G;
        fails(&t, &perm, &rho);
        // Wrong re-encryption of a single card.
        let mut bad = rho.clone();
        bad[9] += Scalar::ONE;
        fails(&to, &perm, &bad);
    }

    #[test]
    fn cards_that_would_open_together_are_refused() {
        let key = TableKey(GT * &Scalar::random(&mut OsRng));
        let from = Deck::open(N);
        let perm: Vec<usize> = (0..N).collect();
        let mut rho = random_vec(N, &mut OsRng);
        rho[1] = rho[0]; // both cards get the same first half
        let to = Deck(perm.iter().zip(&rho).map(|(&i, r)| Masked { a: Point::identity() + GT * r, b: from.0[i].b + key.0 * r }).collect());
        let p = prove(&from, &to, &perm, &rho, &key, b"c", &mut OsRng);
        assert_eq!(p.verify(&from, &to, &key, b"c"), Err(Bad::ShuffleProof));
    }

    /// Changing any single field of a valid proof must break it.
    #[test]
    fn every_field_of_the_proof_matters() {
        let (_, key, from, to, perm, rho) = setup();
        let p = prove(&from, &to, &perm, &rho, &key, b"c", &mut OsRng);
        for i in 0..8 {
            let mut q = p.clone();
            q.points[i] += G;
            assert!(q.verify(&from, &to, &key, b"c").is_err(), "point {i}");
        }
        for i in 0..N {
            for f in 0..3 {
                let mut q = p.clone();
                [&mut q.a, &mut q.b, &mut q.e][f][i] += Scalar::ONE;
                assert!(q.verify(&from, &to, &key, b"c").is_err(), "scalar {f}/{i}");
            }
        }
        for i in 0..4 {
            let mut q = p.clone();
            q.rest[i] += Scalar::ONE;
            assert!(q.verify(&from, &to, &key, b"c").is_err(), "rest {i}");
        }
    }

    #[test]
    fn permutations_are_uniform() {
        let mut seen = vec![0u32; N];
        for _ in 0..20_000 {
            seen[permutation(N, &mut OsRng)[0]] += 1;
        }
        let expect = 20_000.0 / N as f64;
        let chi: f64 = seen.iter().map(|&s| (s as f64 - expect).powi(2) / expect).sum();
        assert!(chi < 105.0, "chi-squared {chi}"); // 51 degrees of freedom, p < 1e-5
    }
}
