use arrayvec::ArrayVec;
use rand::Rng;
use rand::seq::IteratorRandom;

use crate::card::{CardId, CardSet, NobleId, TIERS};
use crate::data::NOBLES;
use crate::error::GameError;
use crate::gem::{GOLD, Gem, GemSet, Token, Tokens};
use crate::moves::{Move, MoveList};
use crate::player::{Player, Reserved};
use crate::position::{PlayerPosition, Position, PositionError};

#[cfg(test)]
mod tests;

const SLOTS: usize = 4;
pub(crate) const GOLD_TOKENS: u8 = 5;
pub(crate) const WINNING_POINTS: u8 = 15;
const MIN_PILE_FOR_TWO: u8 = 4;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase {
    Action,
    /// A card has left a deck and must be revealed before play continues.
    Reveal(Reveal),
    ReturnTokens,
    ChooseNoble,
    Finished,
    Stalemate,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Reveal {
    Table { tier: u8, slot: u8 },
    Reserved { tier: u8 },
}

/// A position, possibly with cards unknown to whoever holds it.
///
/// Decks have no order: a drawn card is any unseen card of the tier, chosen at random or
/// supplied from a physical game.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Game {
    pub(crate) bank: Tokens,
    pub(crate) table: [[Option<CardId>; SLOTS]; 3],
    pub(crate) deck_sizes: [u8; 3],
    /// Cards in the decks, plus reserved cards with an unknown identity.
    pub(crate) unseen: CardSet,
    /// Bought cards of which only the face is known. Each stands for any unseen card with
    /// the same face and gives way when that very card turns up elsewhere.
    pub(crate) guessed: CardSet,
    pub(crate) nobles: ArrayVec<Option<NobleId>, 5>,
    pub(crate) players: ArrayVec<Player, 4>,
    pub(crate) current: usize,
    pub(crate) round: u16,
    pub(crate) phase: Phase,
    pub(crate) last_round: bool,
    pub(crate) consecutive_passes: usize,
}

impl Game {
    /// Starts a game with random cards and nobles.
    pub fn new(players: usize, rng: &mut impl Rng) -> Result<Game, GameError> {
        let table = TIERS.map(|tier| {
            let mut deck = CardSet::of_tier(tier);
            std::array::from_fn(|_| {
                let id = deck.choose(rng).expect("a full deck has enough cards");
                deck.remove(id);
                id
            })
        });
        let nobles = (0..NOBLES.len())
            .filter_map(NobleId::new)
            .sample(rng, players + 1);
        Game::from_setup(players, table, &nobles)
    }

    /// Starts a game from the cards and nobles revealed on a physical table.
    pub fn from_setup(
        players: usize,
        table: [[CardId; SLOTS]; 3],
        nobles: &[NobleId],
    ) -> Result<Game, GameError> {
        let position = Position {
            players: vec![PlayerPosition::default(); players],
            table: table.map(|row| row.map(Some)),
            nobles: nobles.to_vec(),
            current_player: 0,
            round: 0,
        };
        Game::from_position(position).map_err(|_| GameError::InvalidSetup)
    }

    /// Continues a game from any position at the start of a turn.
    pub fn from_position(position: Position) -> Result<Game, PositionError> {
        position.into_game()
    }

    pub fn bank(&self) -> &Tokens {
        &self.bank
    }

    pub fn table(&self) -> &[[Option<CardId>; SLOTS]; 3] {
        &self.table
    }

    pub fn deck_sizes(&self) -> &[u8; 3] {
        &self.deck_sizes
    }

    pub fn nobles(&self) -> &[Option<NobleId>] {
        &self.nobles
    }

    pub fn players(&self) -> &[Player] {
        &self.players
    }

    /// Bought cards of which only the face is known, not the cost.
    pub fn guessed(&self) -> CardSet {
        self.guessed
    }

    pub fn current_player(&self) -> usize {
        self.current
    }

    pub fn round(&self) -> u16 {
        self.round
    }

    pub fn phase(&self) -> Phase {
        self.phase
    }

    /// Whether a player has enough points, so the game ends with this round.
    pub fn is_last_round(&self) -> bool {
        self.last_round
    }

    pub fn is_over(&self) -> bool {
        matches!(self.phase, Phase::Finished | Phase::Stalemate)
    }

    /// Moves open to the current player. Empty while a reveal is pending and after the game.
    pub fn legal_moves(&self) -> MoveList {
        let mut moves = MoveList::new();
        match self.phase {
            Phase::Action => {
                self.add_takes(&mut moves);
                self.add_reserves(&mut moves);
                self.add_buys(&mut moves);
                if moves.is_empty() {
                    moves.push(Move::Pass);
                }
            }
            Phase::ReturnTokens => {
                let tokens = &self.player().tokens;
                let held = Token::ALL.into_iter().filter(|t| tokens[t.index()] > 0);
                moves.extend(held.map(Move::Return));
            }
            Phase::ChooseNoble => {
                moves.extend(
                    self.visiting_nobles()
                        .map(|index| Move::ChooseNoble { index }),
                );
            }
            Phase::Reveal(_) | Phase::Finished | Phase::Stalemate => {}
        }
        moves
    }

    pub fn play(&mut self, mv: Move) -> Result<(), GameError> {
        if !self.legal_moves().contains(&mv) {
            return Err(GameError::IllegalMove);
        }
        self.play_unchecked(mv);
        Ok(())
    }

    /// Plays a move and draws the card it uncovers, if any, at random.
    pub fn play_and_reveal(&mut self, mv: Move, rng: &mut impl Rng) -> Result<(), GameError> {
        self.play(mv)?;
        match self.phase {
            Phase::Reveal(_) => self.reveal_random(rng),
            _ => Ok(()),
        }
    }

    /// Plays a move taken from `legal_moves` without validating it again.
    pub fn play_unchecked(&mut self, mv: Move) {
        debug_assert!(self.legal_moves().contains(&mv));
        if self.phase == Phase::Action {
            self.consecutive_passes = match mv {
                Move::Pass => self.consecutive_passes + 1,
                _ => 0,
            };
        }
        match mv {
            Move::TakeDifferent(gems) => {
                gems.iter()
                    .for_each(|gem| self.take_from_bank(gem as usize, 1));
                self.settle_turn();
            }
            Move::TakeTwo(gem) => {
                self.take_from_bank(gem as usize, 2);
                self.settle_turn();
            }
            Move::ReserveTable { tier, slot } => {
                let card = self.table[row(tier)][slot as usize].take();
                self.reserve(Reserved {
                    tier,
                    card,
                    hidden: false,
                });
                self.refill(tier, slot);
            }
            Move::ReserveDeck { tier } => {
                self.reserve(Reserved {
                    tier,
                    card: None,
                    hidden: true,
                });
                self.draw(Reveal::Reserved { tier });
            }
            Move::BuyTable { .. } | Move::BuyReserved { .. } => {
                let card = self
                    .card_for_sale(mv)
                    .expect("a legal purchase has a known card");
                let payment = self
                    .player()
                    .default_payment(card.card())
                    .expect("a legal purchase is affordable");
                self.buy(mv, card, &payment);
            }
            Move::Return(token) => {
                self.player_mut().tokens[token.index()] -= 1;
                self.bank[token.index()] += 1;
                self.settle_turn();
            }
            Move::ChooseNoble { index } => {
                self.take_noble(index);
                self.end_turn();
            }
            Move::Pass => self.settle_turn(),
        }
    }

    /// Buys a card with a payment chosen by the player, e.g. gold instead of an owned gem.
    pub fn buy_with_payment(&mut self, mv: Move, payment: &Tokens) -> Result<(), GameError> {
        let card = match self.phase {
            Phase::Action => self.card_for_sale(mv).ok_or(GameError::IllegalMove)?,
            _ => return Err(GameError::IllegalMove),
        };
        if !self.player().is_valid_payment(card.card(), payment) {
            return Err(GameError::InvalidPayment);
        }
        self.consecutive_passes = 0;
        self.buy(mv, card, payment);
        Ok(())
    }

    /// Cards that could be the one waiting to be revealed.
    pub fn possible_reveals(&self) -> CardSet {
        match self.phase {
            Phase::Reveal(Reveal::Table { tier, .. } | Reveal::Reserved { tier }) => {
                self.possible_cards(tier)
            }
            _ => CardSet::default(),
        }
    }

    pub fn reveal(&mut self, id: CardId) -> Result<(), GameError> {
        let Phase::Reveal(reveal) = self.phase else {
            return Err(GameError::UnexpectedReveal);
        };
        if !self.possible_reveals().contains(id) {
            return Err(GameError::ImpossibleCard);
        }
        self.release(id);
        self.unseen.remove(id);
        match reveal {
            Reveal::Table { tier, slot } => self.table[row(tier)][slot as usize] = Some(id),
            Reveal::Reserved { .. } => {
                let reserved = self.player_mut().reserved.last_mut();
                reserved.expect("a card was just reserved").card = Some(id);
            }
        }
        self.settle_turn();
        Ok(())
    }

    pub fn reveal_random(&mut self, rng: &mut impl Rng) -> Result<(), GameError> {
        let id = match self.phase {
            Phase::Reveal(Reveal::Table { tier, .. } | Reveal::Reserved { tier }) => {
                self.unseen_of_tier(tier).choose(rng)
            }
            _ => None,
        };
        self.reveal(id.ok_or(GameError::UnexpectedReveal)?)
    }

    /// Continues after a blind reservation whose card is known only to its owner.
    pub fn keep_hidden(&mut self) -> Result<(), GameError> {
        match self.phase {
            Phase::Reveal(Reveal::Reserved { .. }) => {
                self.settle_turn();
                Ok(())
            }
            _ => Err(GameError::UnexpectedReveal),
        }
    }

    /// Cards that an unknown reserved card of the current player could be, if they buy it now.
    pub fn possible_purchases(&self, index: usize) -> CardSet {
        let player = self.player();
        let mut cards = match player.reserved.get(index) {
            Some(reserved) if reserved.card.is_none() && self.phase == Phase::Action => {
                self.possible_cards(reserved.tier)
            }
            _ => CardSet::default(),
        };
        for id in cards.iter() {
            if player.default_payment(id.card()).is_none() {
                cards.remove(id);
            }
        }
        cards
    }

    /// Records the identity of a reserved card that was unknown until now.
    pub fn identify_reserved(
        &mut self,
        player: usize,
        index: usize,
        id: CardId,
    ) -> Result<(), GameError> {
        if matches!(self.phase, Phase::Reveal(_)) {
            return Err(GameError::UnexpectedReveal);
        }
        let tier = self
            .players
            .get(player)
            .and_then(|p| p.reserved.get(index))
            .filter(|reserved| reserved.card.is_none())
            .ok_or(GameError::UnexpectedReveal)?
            .tier;
        if !self.possible_cards(tier).contains(id) {
            return Err(GameError::ImpossibleCard);
        }
        self.release(id);
        self.unseen.remove(id);
        self.players[player].reserved[index].card = Some(id);
        Ok(())
    }

    /// The position as one player knows it, without opponents' blind reservations.
    pub fn view(&self, observer: usize) -> Game {
        let mut view = self.clone();
        for (seat, player) in view.players.iter_mut().enumerate() {
            if seat == observer {
                continue;
            }
            for reserved in player.reserved.iter_mut().filter(|r| r.hidden) {
                if let Some(id) = reserved.card.take() {
                    view.unseen.insert(id);
                }
            }
        }
        view
    }

    /// Continues the game as if all nobles were gone, to see what they are worth.
    pub fn dismiss_nobles(&mut self) {
        if self.phase != Phase::ChooseNoble {
            self.nobles.iter_mut().for_each(|noble| *noble = None);
        }
    }

    /// Replaces unknown cards with random ones consistent with the position.
    pub fn determinize(&mut self, rng: &mut impl Rng) {
        for id in self.guessed.iter() {
            let mut candidates = self.lookalikes(id);
            candidates.insert(id);
            let other = candidates.choose(rng).expect("the card itself is possible");
            self.swap_guess(id, other);
        }
        for player in &mut self.players {
            for reserved in player.reserved.iter_mut().filter(|r| r.card.is_none()) {
                let candidates = self.unseen.intersection(CardSet::of_tier(reserved.tier));
                let id = candidates.choose(rng).expect("unknown cards are unseen");
                self.unseen.remove(id);
                reserved.card = Some(id);
            }
        }
        if let Phase::Reveal(Reveal::Reserved { .. }) = self.phase {
            self.settle_turn();
        }
    }

    /// Final reward per player: 1 shared among the winners. `None` while the game lasts.
    pub fn rewards(&self) -> Option<ArrayVec<f32, 4>> {
        let score = |p: &Player| (p.points, std::cmp::Reverse(p.cards.len()));
        let best = match self.phase {
            Phase::Finished => self.players.iter().map(score).max(),
            Phase::Stalemate => None,
            _ => return None,
        };
        let wins = |p: &Player| best.is_none_or(|best| score(p) == best);
        let share = 1.0 / self.players.iter().filter(|p| wins(p)).count() as f32;
        let reward = |p| if wins(p) { share } else { 0.0 };
        Some(self.players.iter().map(reward).collect())
    }

    fn player(&self) -> &Player {
        &self.players[self.current]
    }

    fn player_mut(&mut self) -> &mut Player {
        &mut self.players[self.current]
    }

    fn unseen_of_tier(&self, tier: u8) -> CardSet {
        self.unseen.intersection(CardSet::of_tier(tier))
    }

    /// Cards of a tier that could turn up next, including guesses that can be changed.
    fn possible_cards(&self, tier: u8) -> CardSet {
        let mut cards = self.unseen_of_tier(tier);
        let guessed = self.guessed.intersection(CardSet::of_tier(tier));
        for id in guessed.iter().filter(|&id| !self.lookalikes(id).is_empty()) {
            cards.insert(id);
        }
        cards
    }

    /// Unseen cards with the same face as the given one.
    fn lookalikes(&self, id: CardId) -> CardSet {
        self.unseen
            .intersection(CardSet::with_face(id.card().face()))
    }

    /// Makes a card unseen again if it was only a guess.
    fn release(&mut self, id: CardId) {
        if self.guessed.contains(id)
            && let Some(other) = self.lookalikes(id).iter().next()
        {
            self.swap_guess(id, other);
        }
    }

    fn swap_guess(&mut self, id: CardId, other: CardId) {
        if id == other {
            return;
        }
        let owner = self.players.iter_mut().find(|p| p.cards.contains(id));
        let cards = &mut owner.expect("a guessed card was bought").cards;
        cards.remove(id);
        cards.insert(other);
        self.guessed.remove(id);
        self.guessed.insert(other);
        self.unseen.remove(other);
        self.unseen.insert(id);
    }

    fn add_takes(&self, moves: &mut MoveList) {
        let in_bank = |gem: &Gem| self.bank[*gem as usize] > 0;
        let available: GemSet = Gem::ALL.into_iter().filter(in_bank).collect();
        match available.len() {
            0 => {}
            1 | 2 => moves.push(Move::TakeDifferent(available)),
            _ => moves.extend(
                GemSet::all_of_size(3)
                    .filter(|gems| gems.is_subset(available))
                    .map(Move::TakeDifferent),
            ),
        }
        let has_pile = |gem: &Gem| self.bank[*gem as usize] >= MIN_PILE_FOR_TWO;
        moves.extend(Gem::ALL.into_iter().filter(has_pile).map(Move::TakeTwo));
    }

    fn add_reserves(&self, moves: &mut MoveList) {
        if self.player().reserved.is_full() {
            return;
        }
        for (tier, slot, _) in self.table_cards() {
            moves.push(Move::ReserveTable { tier, slot });
        }
        let has_cards = |tier: &u8| self.deck_sizes[row(*tier)] > 0;
        let tiers = TIERS.into_iter().filter(has_cards);
        moves.extend(tiers.map(|tier| Move::ReserveDeck { tier }));
    }

    fn add_buys(&self, moves: &mut MoveList) {
        let player = self.player();
        let affordable = |id: CardId| player.default_payment(id.card()).is_some();
        for (tier, slot, id) in self.table_cards() {
            if affordable(id) {
                moves.push(Move::BuyTable { tier, slot });
            }
        }
        for (index, reserved) in player.reserved.iter().enumerate() {
            if reserved.card.is_some_and(affordable) {
                moves.push(Move::BuyReserved { index: index as u8 });
            }
        }
    }

    fn table_cards(&self) -> impl Iterator<Item = (u8, u8, CardId)> {
        TIERS.into_iter().zip(&self.table).flat_map(|(tier, row)| {
            let slots = row.iter().enumerate();
            slots.filter_map(move |(slot, id)| id.map(|id| (tier, slot as u8, id)))
        })
    }

    fn card_for_sale(&self, mv: Move) -> Option<CardId> {
        match mv {
            Move::BuyTable { tier, slot } => {
                let row = tier
                    .checked_sub(1)
                    .and_then(|row| self.table.get(row as usize))?;
                *row.get(slot as usize)?
            }
            Move::BuyReserved { index } => self.player().reserved.get(index as usize)?.card,
            _ => None,
        }
    }

    fn take_from_bank(&mut self, token: usize, count: u8) {
        self.bank[token] -= count;
        self.player_mut().tokens[token] += count;
    }

    fn reserve(&mut self, reserved: Reserved) {
        self.player_mut().reserved.push(reserved);
        if self.bank[GOLD] > 0 {
            self.take_from_bank(GOLD, 1);
        }
    }

    fn buy(&mut self, mv: Move, id: CardId, payment: &Tokens) {
        for (token, &count) in payment.iter().enumerate() {
            self.player_mut().tokens[token] -= count;
            self.bank[token] += count;
        }
        self.player_mut().add_card(id);
        match mv {
            Move::BuyTable { tier, slot } => {
                self.table[row(tier)][slot as usize] = None;
                self.refill(tier, slot);
            }
            Move::BuyReserved { index } => {
                self.player_mut().reserved.remove(index as usize);
                self.settle_turn();
            }
            _ => unreachable!("only purchases reach this point"),
        }
    }

    fn refill(&mut self, tier: u8, slot: u8) {
        if self.deck_sizes[row(tier)] > 0 {
            self.draw(Reveal::Table { tier, slot });
        } else {
            self.settle_turn();
        }
    }

    fn draw(&mut self, reveal: Reveal) {
        let (Reveal::Table { tier, .. } | Reveal::Reserved { tier }) = reveal;
        self.deck_sizes[row(tier)] -= 1;
        self.phase = Phase::Reveal(reveal);
    }

    /// Runs the steps that follow an action: the token limit, then nobles.
    fn settle_turn(&mut self) {
        if self.player().token_count() > Player::MAX_TOKENS {
            self.phase = Phase::ReturnTokens;
            return;
        }
        let visiting: ArrayVec<u8, 5> = self.visiting_nobles().collect();
        match visiting[..] {
            [] => self.end_turn(),
            [index] => {
                self.take_noble(index);
                self.end_turn();
            }
            _ => self.phase = Phase::ChooseNoble,
        }
    }

    fn visiting_nobles(&self) -> impl Iterator<Item = u8> {
        let player = self.player();
        let visits = |id: NobleId| player.qualifies_for(id.noble());
        let nobles = self.nobles.iter().enumerate();
        nobles.filter_map(move |(index, id)| id.is_some_and(visits).then_some(index as u8))
    }

    fn take_noble(&mut self, index: u8) {
        let id = self.nobles[index as usize].take();
        self.player_mut()
            .add_noble(id.expect("a visiting noble is present"));
    }

    fn end_turn(&mut self) {
        self.last_round |= self.player().points >= WINNING_POINTS;
        self.current = (self.current + 1) % self.players.len();
        self.round += u16::from(self.current == 0);
        self.phase = if self.last_round && self.current == 0 {
            Phase::Finished
        } else if !self.last_round && self.consecutive_passes >= self.players.len() {
            Phase::Stalemate
        } else {
            Phase::Action
        };
    }
}

fn row(tier: u8) -> usize {
    tier as usize - 1
}
