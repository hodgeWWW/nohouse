//! No-limit hold'em rules for NO HOUSE.
//!
//! This crate never touches a deck. Cards only enter through
//! [`hand::Hand::deal_board`] and [`hand::Hand::reveal`], once they are public.
//! Every player runs the same code on the same public inputs, so nobody has to
//! be trusted to keep the books.

pub mod bot;
pub mod cards;
pub mod eval;
pub mod hand;
pub mod table;

pub type Chips = u64;
pub const MAX_SEATS: usize = 6;
