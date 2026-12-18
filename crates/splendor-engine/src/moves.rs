use std::fmt;
use std::str::FromStr;
use std::sync::LazyLock;

use arrayvec::ArrayVec;

use crate::card::TIERS;
use crate::error::GameError;
use crate::gem::{Gem, GemSet, Token};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Move {
    TakeDifferent(GemSet),
    TakeTwo(Gem),
    ReserveTable { tier: u8, slot: u8 },
    ReserveDeck { tier: u8 },
    BuyTable { tier: u8, slot: u8 },
    BuyReserved { index: u8 },
    Return(Token),
    ChooseNoble { index: u8 },
    Pass,
}

pub type MoveList = ArrayVec<Move, { Move::COUNT }>;

static ALL: LazyLock<MoveList> = LazyLock::new(|| {
    let slots = || {
        TIERS
            .into_iter()
            .flat_map(|tier| (0..4).map(move |slot| (tier, slot)))
    };
    let mut moves = MoveList::new();
    for size in [3, 2, 1] {
        moves.extend(GemSet::all_of_size(size).map(Move::TakeDifferent));
    }
    moves.extend(Gem::ALL.map(Move::TakeTwo));
    moves.extend(slots().map(|(tier, slot)| Move::ReserveTable { tier, slot }));
    moves.extend(TIERS.map(|tier| Move::ReserveDeck { tier }));
    moves.extend(slots().map(|(tier, slot)| Move::BuyTable { tier, slot }));
    moves.extend((0..3).map(|index| Move::BuyReserved { index }));
    moves.extend(Token::ALL.map(Move::Return));
    moves.extend((0..5).map(|index| Move::ChooseNoble { index }));
    moves.push(Move::Pass);
    moves
});

impl Move {
    pub const COUNT: usize = 72;

    /// Every move in a fixed order, so that a position can serve as a model output index.
    pub fn all() -> &'static [Move] {
        &ALL
    }

    pub fn index(self) -> usize {
        ALL.iter()
            .position(|&other| other == self)
            .expect("every constructible move is listed")
    }
}

impl fmt::Display for Move {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Move::TakeDifferent(gems) => {
                let letters: String = gems.iter().map(Gem::letter).collect();
                write!(f, "take {letters}")
            }
            Move::TakeTwo(gem) => write!(f, "take {0}{0}", gem.letter()),
            Move::ReserveTable { tier, slot } => write!(f, "reserve {tier}/{slot}"),
            Move::ReserveDeck { tier } => write!(f, "reserve {tier}/deck"),
            Move::BuyTable { tier, slot } => write!(f, "buy {tier}/{slot}"),
            Move::BuyReserved { index } => write!(f, "buy hand/{index}"),
            Move::Return(token) => write!(f, "return {token}"),
            Move::ChooseNoble { index } => write!(f, "noble {index}"),
            Move::Pass => write!(f, "pass"),
        }
    }
}

impl FromStr for Move {
    type Err = GameError;

    fn from_str(text: &str) -> Result<Self, Self::Err> {
        ALL.iter()
            .find(|candidate| candidate.to_string() == text)
            .copied()
            .ok_or(GameError::UnknownMove)
    }
}
