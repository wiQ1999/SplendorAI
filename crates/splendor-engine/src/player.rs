use arrayvec::ArrayVec;

use crate::card::{Card, CardId, CardSet, Noble, NobleId};
use crate::gem::{GOLD, Gems, Tokens};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Reserved {
    pub tier: u8,
    /// `None` when the holder of this game state does not know the card.
    pub card: Option<CardId>,
    /// Drawn from a deck, so only its owner has seen it.
    pub hidden: bool,
}

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Player {
    pub tokens: Tokens,
    pub bonuses: Gems,
    pub points: u8,
    pub cards: CardSet,
    pub reserved: ArrayVec<Reserved, 3>,
    pub nobles: ArrayVec<NobleId, 5>,
}

impl Player {
    pub const MAX_TOKENS: u8 = 10;

    pub fn token_count(&self) -> u8 {
        self.tokens.iter().sum()
    }

    /// Gems still owed for a card after applying bonuses.
    pub fn discounted_cost(&self, card: &Card) -> Gems {
        std::array::from_fn(|i| card.cost[i].saturating_sub(self.bonuses[i]))
    }

    /// Payment that spends gems before gold, or `None` if the card is too expensive.
    pub fn default_payment(&self, card: &Card) -> Option<Tokens> {
        let cost = self.discounted_cost(card);
        let mut payment = Tokens::default();
        for (i, &due) in cost.iter().enumerate() {
            payment[i] = due.min(self.tokens[i]);
            payment[GOLD] += due - payment[i];
        }
        (payment[GOLD] <= self.tokens[GOLD]).then_some(payment)
    }

    pub fn is_valid_payment(&self, card: &Card, payment: &Tokens) -> bool {
        let cost = self.discounted_cost(card);
        let within_cost = cost.iter().zip(payment).all(|(due, paid)| paid <= due);
        let owned = payment
            .iter()
            .zip(&self.tokens)
            .all(|(paid, own)| paid <= own);
        let due: u32 = cost.iter().map(|&n| u32::from(n)).sum();
        let paid: u32 = payment.iter().map(|&n| u32::from(n)).sum();
        within_cost && owned && paid == due
    }

    pub fn qualifies_for(&self, noble: &Noble) -> bool {
        self.bonuses
            .iter()
            .zip(&noble.requirement)
            .all(|(have, need)| have >= need)
    }

    pub(crate) fn add_card(&mut self, id: CardId) {
        let card = id.card();
        self.cards.insert(id);
        self.bonuses[card.bonus as usize] += 1;
        self.points += card.points;
    }

    pub(crate) fn add_noble(&mut self, id: NobleId) {
        self.nobles.push(id);
        self.points += Noble::POINTS;
    }
}
