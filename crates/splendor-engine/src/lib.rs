//! Splendor rules engine. See `docs/game-rules.md` for the specification.

mod card;
mod data;
mod error;
mod game;
mod gem;
mod moves;
mod player;
mod position;

pub use card::{Card, CardFace, CardId, CardSet, Noble, NobleId, TIERS};
pub use data::{CARDS, NOBLES};
pub use error::GameError;
pub use game::{Game, Phase, Reveal};
pub use gem::{GOLD, Gem, GemSet, Gems, Token, Tokens};
pub use moves::{Move, MoveList};
pub use player::{Player, Reserved};
pub use position::{PlayerPosition, Position, PositionError};
