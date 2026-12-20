use rand::{Rng, RngExt};

use crate::data::{CARDS, NOBLES};
use crate::gem::{Gem, Gems};

pub const TIERS: [u8; 3] = [1, 2, 3];

#[derive(Debug, PartialEq, Eq)]
pub struct Card {
    pub tier: u8,
    pub bonus: Gem,
    pub points: u8,
    pub cost: Gems,
}

/// What can still be seen of a card that lies under another one.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CardFace {
    pub tier: u8,
    pub bonus: Gem,
    pub points: u8,
}

impl Card {
    pub fn face(&self) -> CardFace {
        CardFace {
            tier: self.tier,
            bonus: self.bonus,
            points: self.points,
        }
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct Noble {
    pub requirement: Gems,
}

impl Noble {
    pub const POINTS: u8 = 3;
}

/// Index into `CARDS`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct CardId(u8);

impl CardId {
    pub fn new(index: usize) -> Option<CardId> {
        (index < CARDS.len()).then_some(CardId(index as u8))
    }

    pub fn index(self) -> usize {
        self.0 as usize
    }

    pub fn card(self) -> &'static Card {
        &CARDS[self.index()]
    }
}

/// Index into `NOBLES`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct NobleId(u8);

impl NobleId {
    pub fn new(index: usize) -> Option<NobleId> {
        (index < NOBLES.len()).then_some(NobleId(index as u8))
    }

    pub fn index(self) -> usize {
        self.0 as usize
    }

    pub fn noble(self) -> &'static Noble {
        &NOBLES[self.index()]
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct CardSet(u128);

impl CardSet {
    pub const ALL: CardSet = CardSet((1 << CARDS.len()) - 1);

    /// All cards of a tier. `CARDS` is sorted by tier.
    pub fn of_tier(tier: u8) -> CardSet {
        let (start, len) = [(0, 40), (40, 30), (70, 20)][tier as usize - 1];
        CardSet(((1 << len) - 1) << start)
    }

    /// All cards that look the same when only their top can be seen.
    pub fn with_face(face: CardFace) -> CardSet {
        let mut cards = CardSet::default();
        for id in CardSet::ALL.iter().filter(|id| id.card().face() == face) {
            cards.insert(id);
        }
        cards
    }

    pub fn len(self) -> usize {
        self.0.count_ones() as usize
    }

    pub fn is_empty(self) -> bool {
        self.0 == 0
    }

    pub fn contains(self, id: CardId) -> bool {
        self.0 & (1 << id.0) != 0
    }

    pub fn insert(&mut self, id: CardId) {
        self.0 |= 1 << id.0;
    }

    /// Returns whether the card was present.
    pub fn remove(&mut self, id: CardId) -> bool {
        let present = self.contains(id);
        self.0 &= !(1 << id.0);
        present
    }

    pub fn intersection(self, other: CardSet) -> CardSet {
        CardSet(self.0 & other.0)
    }

    pub fn iter(self) -> impl Iterator<Item = CardId> {
        let mut bits = self.0;
        std::iter::from_fn(move || {
            (bits != 0).then(|| {
                let id = CardId(bits.trailing_zeros() as u8);
                bits &= bits - 1;
                id
            })
        })
    }

    pub fn choose(self, rng: &mut impl Rng) -> Option<CardId> {
        if self.is_empty() {
            return None;
        }
        self.iter().nth(rng.random_range(0..self.len()))
    }
}
