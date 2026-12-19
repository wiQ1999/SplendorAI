//! Translates positions and moves into the input and output of a neural network.
//!
//! The input is a list of active binary features, so the first layer only adds up a few
//! columns of weights. Cards are identified by what they are, not by their slot, which makes
//! the encoding independent of their order on the table. Changing any layout here
//! invalidates trained models.

use arrayvec::ArrayVec;
use splendor_engine::{CARDS, Card, CardId, Game, Move, NOBLES, Phase, Player};

use crate::heuristic::{missing_bonuses, missing_tokens};

pub const SEATS: usize = 4;
/// Upper limit of features active at the same time.
pub const MAX_ACTIVE: usize = 192;
/// Upper limit of legal moves in one position.
pub const MAX_LEGAL: usize = 48;

const POINTS: usize = 21;
const COUNTS: usize = 8;
const TOKEN_TOTALS: usize = 14;
const CARD_TOTALS: usize = 25;
const PLAYER_FEATURES: usize =
    POINTS + 6 * COUNTS + 5 * COUNTS + TOKEN_TOTALS + CARD_TOTALS + 4 + CARDS.len() + 3 * 3;
const OWN_DISTANCES: usize = 6;
const OPPONENT_DISTANCES: usize = 3;
const NOBLE_DISTANCES: usize = 5;
const DECK_LEVELS: usize = 5;
const ROUNDS: usize = 21;

pub const FEATURES: usize = SEATS * PLAYER_FEATURES
    + CARDS.len()
    + CARDS.len() * OWN_DISTANCES
    + (SEATS - 1) * CARDS.len() * OPPONENT_DISTANCES
    + NOBLES.len()
    + SEATS * NOBLES.len() * NOBLE_DISTANCES
    + 6 * COUNTS
    + 3 * DECK_LEVELS
    + (SEATS - 1)
    + SEATS
    + 3
    + 1
    + ROUNDS;

const TAKES: usize = 30;
const TAKE_TWO: usize = 25;
const RESERVE_DECK: usize = TAKES;
const RETURN: usize = RESERVE_DECK + 3;
const NOBLE: usize = RETURN + 6;
const PASS: usize = NOBLE + NOBLES.len();
const BUY: usize = PASS + 1;
const RESERVE: usize = BUY + CARDS.len();

/// Number of network outputs that stand for moves.
pub const ACTIONS: usize = RESERVE + CARDS.len();

pub type Features = ArrayVec<u16, MAX_ACTIVE>;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Action {
    pub mv: Move,
    /// Output of the network that stands for the move.
    pub index: u8,
}

pub type Actions = ArrayVec<Action, MAX_LEGAL>;

pub fn legal_actions(game: &Game) -> Actions {
    let moves = game.legal_moves();
    let action = |mv| Action {
        mv,
        index: action_index(game, mv) as u8,
    };
    moves.into_iter().map(action).collect()
}

fn action_index(game: &Game, mv: Move) -> usize {
    let on_table = |tier: u8, slot: u8| {
        let id = game.table()[tier as usize - 1][slot as usize];
        id.expect("a legal move refers to a present card").index()
    };
    match mv {
        Move::TakeDifferent(_) => mv.index(),
        Move::TakeTwo(gem) => TAKE_TWO + gem as usize,
        Move::ReserveDeck { tier } => RESERVE_DECK + tier as usize - 1,
        Move::Return(token) => RETURN + token.index(),
        Move::ChooseNoble { index } => {
            let id = game.nobles()[index as usize];
            NOBLE + id.expect("a visiting noble is present").index()
        }
        Move::Pass => PASS,
        Move::BuyTable { tier, slot } => BUY + on_table(tier, slot),
        Move::BuyReserved { index } => {
            let reserved = &game.players()[game.current_player()].reserved;
            let id = reserved[index as usize].card;
            BUY + id.expect("a legal purchase has a known card").index()
        }
        Move::ReserveTable { tier, slot } => RESERVE + on_table(tier, slot),
    }
}

/// The position as the current player knows it. Seats are counted from that player.
pub fn encode(game: &Game) -> Features {
    let seats = game.players().len();
    let observer = game.current_player();
    let mut writer = Writer::default();

    for offset in 0..SEATS {
        match offset < seats {
            true => {
                let player = &game.players()[(observer + offset) % seats];
                write_player(&mut writer, player, offset == 0);
            }
            false => writer.skip(PLAYER_FEATURES),
        }
    }

    let table = || game.table().iter().flatten().flatten().copied();
    writer.set_all(CARDS.len(), table().map(CardId::index));

    let me = &game.players()[observer];
    let mine = known_reserved(me, true);
    let distances = table().chain(mine).map(|id| {
        let missing = usize::from(missing_tokens(me, id.card()));
        id.index() * OWN_DISTANCES + missing.min(OWN_DISTANCES - 1)
    });
    writer.set_all(CARDS.len() * OWN_DISTANCES, distances);

    for offset in 1..SEATS {
        let block = CARDS.len() * OPPONENT_DISTANCES;
        if offset >= seats {
            writer.skip(block);
            continue;
        }
        let player = &game.players()[(observer + offset) % seats];
        let cards = table().chain(known_reserved(player, false));
        let close = cards.filter_map(|id| {
            let distance = opponent_distance(player, id.card())?;
            Some(id.index() * OPPONENT_DISTANCES + distance)
        });
        writer.set_all(block, close);
    }

    let nobles = || game.nobles().iter().flatten().copied();
    writer.set_all(NOBLES.len(), nobles().map(|id| id.index()));
    for offset in 0..SEATS {
        let block = NOBLES.len() * NOBLE_DISTANCES;
        if offset >= seats {
            writer.skip(block);
            continue;
        }
        let player = &game.players()[(observer + offset) % seats];
        let distances = nobles().map(|id| {
            let missing = usize::from(missing_bonuses(player, id.noble()));
            id.index() * NOBLE_DISTANCES + missing.clamp(1, NOBLE_DISTANCES) - 1
        });
        writer.set_all(block, distances);
    }

    for &count in game.bank() {
        writer.one_of(COUNTS, usize::from(count));
    }
    for &size in game.deck_sizes() {
        writer.one_of(DECK_LEVELS, usize::from(size).div_ceil(8));
    }
    writer.one_of(SEATS - 1, seats - 2);
    writer.one_of(SEATS, observer);
    let phase = match game.phase() {
        Phase::ReturnTokens => 1,
        Phase::ChooseNoble => 2,
        _ => 0,
    };
    writer.one_of(3, phase);
    writer.set_all(1, game.is_last_round().then_some(0).into_iter());
    writer.one_of(ROUNDS, usize::from(game.round()) / 2);

    debug_assert_eq!(writer.offset, FEATURES);
    writer.features
}

fn write_player(writer: &mut Writer, player: &Player, is_observer: bool) {
    writer.one_of(POINTS, usize::from(player.points));
    for &count in &player.tokens {
        writer.one_of(COUNTS, usize::from(count));
    }
    for &count in &player.bonuses {
        writer.one_of(COUNTS, usize::from(count));
    }
    writer.one_of(TOKEN_TOTALS, usize::from(player.token_count()));
    writer.one_of(CARD_TOTALS, player.cards.len());
    writer.one_of(4, player.reserved.len());
    let known = known_reserved(player, is_observer);
    writer.set_all(CARDS.len(), known.map(CardId::index));
    for tier in 1..=3 {
        let hidden = player.reserved.iter().filter(|r| r.hidden);
        let count = match is_observer {
            true => 0,
            false => hidden.filter(|r| r.tier == tier).count(),
        };
        writer.set_all(3, count.checked_sub(1).into_iter());
    }
}

/// Reserved cards visible to the observer, whatever else this game state knows.
fn known_reserved(player: &Player, is_observer: bool) -> impl Iterator<Item = CardId> {
    let visible = player
        .reserved
        .iter()
        .filter(move |r| is_observer || !r.hidden);
    visible.filter_map(|r| r.card)
}

fn opponent_distance(player: &Player, card: &Card) -> Option<usize> {
    match missing_tokens(player, card) {
        0 => Some(0),
        1 => Some(1),
        2 | 3 => Some(2),
        _ => None,
    }
}

#[derive(Default)]
struct Writer {
    features: Features,
    offset: usize,
}

impl Writer {
    /// Marks one of `size` values; larger values count as the last one.
    fn one_of(&mut self, size: usize, value: usize) {
        self.features
            .push((self.offset + value.min(size - 1)) as u16);
        self.offset += size;
    }

    fn set_all(&mut self, size: usize, active: impl Iterator<Item = usize>) {
        let offset = self.offset;
        self.features
            .extend(active.map(|value| (offset + value) as u16));
        self.offset += size;
    }

    fn skip(&mut self, size: usize) {
        self.offset += size;
    }
}
