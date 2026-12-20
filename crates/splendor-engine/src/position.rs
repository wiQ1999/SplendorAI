use std::fmt;

use arrayvec::ArrayVec;

use crate::card::{CardFace, CardId, CardSet, NobleId, TIERS};
use crate::game::{GOLD_TOKENS, Game, Phase, WINNING_POINTS};
use crate::gem::{GOLD, Tokens};
use crate::player::{Player, Reserved};

/// What can be seen on a physical table at the start of a turn.
///
/// The bank and the deck sizes are not listed, because they follow from the rest.
#[derive(Clone, Debug)]
pub struct Position {
    pub players: Vec<PlayerPosition>,
    pub table: [[Option<CardId>; 4]; 3],
    /// Nobles that have not visited anyone yet.
    pub nobles: Vec<NobleId>,
    pub current_player: usize,
    pub round: u16,
}

#[derive(Clone, Debug, Default)]
pub struct PlayerPosition {
    pub tokens: Tokens,
    pub cards: Vec<CardId>,
    /// Bought cards whose cost is hidden, e.g. under other cards.
    pub covered: Vec<CardFace>,
    pub reserved: Vec<Reserved>,
    pub nobles: Vec<NobleId>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PositionError {
    PlayerCount,
    TokenLimit,
    TokenSupply,
    HandLimit,
    RepeatedCard,
    WrongTier,
    /// A slot is empty although its deck still has cards.
    MissingCard,
    NobleCount,
    RepeatedNoble,
    UnearnedNoble,
}

/// Stable names, meant to be translated by the user interface.
impl fmt::Display for PositionError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            PositionError::PlayerCount => "player_count",
            PositionError::TokenLimit => "token_limit",
            PositionError::TokenSupply => "token_supply",
            PositionError::HandLimit => "hand_limit",
            PositionError::RepeatedCard => "repeated_card",
            PositionError::WrongTier => "wrong_tier",
            PositionError::MissingCard => "missing_card",
            PositionError::NobleCount => "noble_count",
            PositionError::RepeatedNoble => "repeated_noble",
            PositionError::UnearnedNoble => "unearned_noble",
        })
    }
}

impl std::error::Error for PositionError {}

impl Position {
    pub(crate) fn into_game(mut self) -> Result<Game, PositionError> {
        let gems = match self.players.len() {
            2 => 4,
            3 => 5,
            4 => 7,
            _ => return Err(PositionError::PlayerCount),
        };
        if self.current_player >= self.players.len() {
            return Err(PositionError::PlayerCount);
        }

        let bank = self.bank([gems, gems, gems, gems, gems, GOLD_TOKENS])?;
        let mut unseen = self.unseen_cards()?;
        let guessed = self.guess_covered(&mut unseen)?;
        let deck_sizes = self.deck_sizes(unseen)?;
        let nobles = self.nobles_on_table()?;
        let players: ArrayVec<Player, 4> = self
            .players
            .iter()
            .map(PlayerPosition::to_player)
            .collect::<Result<_, _>>()?;

        let last_round = players.iter().any(|p| p.points >= WINNING_POINTS);
        Ok(Game {
            bank,
            table: self.table,
            deck_sizes,
            unseen,
            guessed,
            nobles,
            players,
            current: self.current_player,
            round: self.round,
            phase: if last_round && self.current_player == 0 {
                Phase::Finished
            } else {
                Phase::Action
            },
            last_round,
            consecutive_passes: 0,
        })
    }

    fn bank(&self, mut bank: Tokens) -> Result<Tokens, PositionError> {
        debug_assert_eq!(bank[GOLD], GOLD_TOKENS);
        for player in &self.players {
            let held: u32 = player.tokens.iter().map(|&n| u32::from(n)).sum();
            if held > u32::from(Player::MAX_TOKENS) {
                return Err(PositionError::TokenLimit);
            }
            for (left, &count) in bank.iter_mut().zip(&player.tokens) {
                *left = left.checked_sub(count).ok_or(PositionError::TokenSupply)?;
            }
        }
        Ok(bank)
    }

    fn unseen_cards(&self) -> Result<CardSet, PositionError> {
        let mut unseen = CardSet::ALL;
        let mut see = |id: CardId, tier: u8| {
            if id.card().tier != tier {
                Err(PositionError::WrongTier)
            } else if !unseen.remove(id) {
                Err(PositionError::RepeatedCard)
            } else {
                Ok(())
            }
        };
        for (tier, row) in TIERS.into_iter().zip(&self.table) {
            for &id in row.iter().flatten() {
                see(id, tier)?;
            }
        }
        for player in &self.players {
            for &id in &player.cards {
                see(id, id.card().tier)?;
            }
            for reserved in &player.reserved {
                if let Some(id) = reserved.card {
                    see(id, reserved.tier)?;
                }
            }
        }
        Ok(unseen)
    }

    /// Gives every covered card the identity of some unseen card that looks the same.
    fn guess_covered(&mut self, unseen: &mut CardSet) -> Result<CardSet, PositionError> {
        let mut guessed = CardSet::default();
        for player in &mut self.players {
            for face in player.covered.drain(..) {
                let candidates = unseen.intersection(CardSet::with_face(face));
                let id = candidates
                    .iter()
                    .next()
                    .ok_or(PositionError::RepeatedCard)?;
                unseen.remove(id);
                guessed.insert(id);
                player.cards.push(id);
            }
        }
        Ok(guessed)
    }

    fn deck_sizes(&self, unseen: CardSet) -> Result<[u8; 3], PositionError> {
        let mut sizes = TIERS.map(|tier| unseen.intersection(CardSet::of_tier(tier)).len() as u8);
        let reserved = self.players.iter().flat_map(|p| &p.reserved);
        for unknown in reserved.filter(|r| r.card.is_none()) {
            let size = TIERS
                .iter()
                .position(|&tier| tier == unknown.tier)
                .map(|row| &mut sizes[row])
                .ok_or(PositionError::WrongTier)?;
            *size = size.checked_sub(1).ok_or(PositionError::RepeatedCard)?;
        }
        let has_gap = |(row, &size): (&[Option<CardId>; 4], &u8)| size > 0 && row.contains(&None);
        if self.table.iter().zip(&sizes).any(has_gap) {
            return Err(PositionError::MissingCard);
        }
        Ok(sizes)
    }

    fn nobles_on_table(&self) -> Result<ArrayVec<Option<NobleId>, 5>, PositionError> {
        let received = self.players.iter().flat_map(|p| &p.nobles);
        let all: Vec<NobleId> = self.nobles.iter().chain(received).copied().collect();
        if all.len() != self.players.len() + 1 {
            return Err(PositionError::NobleCount);
        }
        if (1..all.len()).any(|i| all[..i].contains(&all[i])) {
            return Err(PositionError::RepeatedNoble);
        }
        Ok(self.nobles.iter().copied().map(Some).collect())
    }
}

impl PlayerPosition {
    fn to_player(&self) -> Result<Player, PositionError> {
        let mut player = Player {
            tokens: self.tokens,
            reserved: ArrayVec::try_from(self.reserved.as_slice())
                .map_err(|_| PositionError::HandLimit)?,
            ..Player::default()
        };
        for &id in &self.cards {
            player.add_card(id);
        }
        for &id in &self.nobles {
            if !player.qualifies_for(id.noble()) {
                return Err(PositionError::UnearnedNoble);
            }
            player.add_noble(id);
        }
        Ok(player)
    }
}
