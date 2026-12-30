//! Proving that both sides know a room's password without revealing it.
//!
//! A balanced PAKE in the style of CPace over ristretto255: the generator is
//! derived from the password and both identities. Somebody pretending to be the
//! room, or a visitor, learns only whether one single guess was right, and gets
//! nothing to try other passwords against afterwards.

use curve25519_dalek::ristretto::{CompressedRistretto, RistrettoPoint};
use curve25519_dalek::scalar::Scalar;
use curve25519_dalek::traits::Identity;
use sha2::{Digest, Sha256, Sha512};

pub struct Side {
    secret: Scalar,
    pub share: [u8; 32],
    context: Vec<u8>,
}

/// What the visitor sends to prove it, and the key it was made from.
pub type Tag = [u8; 32];

impl Side {
    pub fn new(password: &str, room: &[u8; 32], visitor: &[u8; 32]) -> Self {
        let context = [&b"nohouse/password/v1"[..], room, visitor].concat();
        let h = Sha512::new().chain_update(&context).chain_update(password.trim().as_bytes());
        let g = RistrettoPoint::from_hash(h);
        let secret = Scalar::from_bytes_mod_order_wide(&{
            let mut b = [0; 64];
            rand::RngCore::fill_bytes(&mut rand::rngs::OsRng, &mut b);
            b
        });
        Side { secret, share: (g * secret).compress().to_bytes(), context }
    }

    /// The visitor's proof. Both sides arrive at the same one only with the
    /// same password. `None` if the other share is not acceptable.
    pub fn tag(&self, visitor: &[u8; 32], room: &[u8; 32]) -> Option<Tag> {
        let other = if *visitor == self.share { room } else { visitor };
        let p = CompressedRistretto(*other).decompress()?;
        if p == RistrettoPoint::identity() {
            return None;
        }
        let h = Sha256::new().chain_update(&self.context).chain_update(visitor).chain_update(room);
        Some(h.chain_update((p * self.secret).compress().as_bytes()).finalize().into())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_the_same_password_agrees() {
        let (r, v) = ([1; 32], [2; 32]);
        let run = |a: &str, b: &str, v2: &[u8; 32]| {
            let (room, visitor) = (Side::new(a, &r, &v), Side::new(b, &r, v2));
            room.tag(&visitor.share, &room.share) == visitor.tag(&visitor.share, &room.share)
        };
        assert!(run("fish", "fish", &v));
        assert!(run("fish ", "fish", &v));
        assert!(!run("fish", "Fish", &v));
        assert!(!run("fish", "", &v));
        assert!(!run("fish", "fish", &[3; 32]), "a proof is no good for somebody else");
        assert!(Side::new("fish", &r, &v).tag(&[0; 32], &[5; 32]).is_none());
    }
}
