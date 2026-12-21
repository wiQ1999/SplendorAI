use std::str::FromStr;

use splendor_engine::{Card, Game, Move, Player};

use crate::ModelError;
use crate::encoding::Actions;

/// Cards after which a player no longer builds up, but collects points.
const MANY_CARDS: usize = 8;
const MANY_OF_A_COLOR: u8 = 3;

/// A way of playing that a bot can be told to give up, which shows how much it is worth.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Habit {
    Reserving,
    /// Reserving the top card of a deck.
    ReservingBlind,
    /// Reserving a card that an opponent could buy at once.
    Denying,
    TakingPairs,
    /// Taking so much that tokens have to be returned.
    Overflowing,
    /// Doing something else although a card with points could be bought.
    PostponingPoints,
    /// Doing something else although any card could be bought.
    PostponingCards,
    BuyingLevelOne,
    /// Buying or reserving cards of level 2.
    LevelTwo,
    LevelThree,
    /// Planning with nobles in mind. Without it they come only by accident.
    Nobles,
    /// Buying cards without points when there are already many cards.
    BuildingLate,
    /// Buying a card without points in a color owned several times.
    RepeatingColors,
}

const NAMES: [(&str, Habit); 13] = [
    ("reserving", Habit::Reserving),
    ("reserving-blind", Habit::ReservingBlind),
    ("denying", Habit::Denying),
    ("taking-pairs", Habit::TakingPairs),
    ("overflowing", Habit::Overflowing),
    ("postponing-points", Habit::PostponingPoints),
    ("postponing-cards", Habit::PostponingCards),
    ("buying-level-one", Habit::BuyingLevelOne),
    ("level-two", Habit::LevelTwo),
    ("level-three", Habit::LevelThree),
    ("nobles", Habit::Nobles),
    ("building-late", Habit::BuildingLate),
    ("repeating-colors", Habit::RepeatingColors),
];

impl FromStr for Habit {
    type Err = ModelError;

    fn from_str(text: &str) -> Result<Self, Self::Err> {
        let known = NAMES.iter().find(|(name, _)| *name == text);
        known.map(|&(_, habit)| habit).ok_or(ModelError::UnknownBot)
    }
}

impl Habit {
    /// Removes the moves that show the habit, unless there is no other move.
    pub(crate) fn give_up(self, view: &Game, actions: Actions) -> Actions {
        let moves: Vec<Move> = actions.iter().map(|action| action.mv).collect();
        let others = actions.iter().copied();
        let others: Actions = others
            .filter(|action| !self.is_shown_by(view, action.mv, &moves))
            .collect();
        if others.is_empty() { actions } else { others }
    }

    fn is_shown_by(self, view: &Game, mv: Move, legal: &[Move]) -> bool {
        let player = &view.players()[view.current_player()];
        let bought = bought_card(view, mv);
        let is_main = !matches!(mv, Move::Return(_) | Move::ChooseNoble { .. });
        match self {
            Habit::Reserving => is_reservation(mv),
            Habit::ReservingBlind => matches!(mv, Move::ReserveDeck { .. }),
            Habit::Denying => is_denying(view, mv),
            Habit::TakingPairs => matches!(mv, Move::TakeTwo(_)),
            Habit::Overflowing => tokens_after(view, player, mv) > Player::MAX_TOKENS,
            Habit::PostponingPoints => {
                let has_points = |mv| bought_card(view, mv).is_some_and(|card| card.points > 0);
                is_main && !has_points(mv) && legal.iter().any(|&other| has_points(other))
            }
            Habit::PostponingCards => {
                let is_purchase = |mv| bought_card(view, mv).is_some();
                is_main && bought.is_none() && legal.iter().any(|&other| is_purchase(other))
            }
            Habit::BuyingLevelOne => bought.is_some_and(|card| card.tier == 1),
            Habit::LevelTwo => level_of(mv, bought) == Some(2),
            Habit::LevelThree => level_of(mv, bought) == Some(3),
            Habit::Nobles => false,
            Habit::BuildingLate => {
                player.cards.len() >= MANY_CARDS && bought.is_some_and(|card| card.points == 0)
            }
            Habit::RepeatingColors => bought.is_some_and(|card| {
                card.points == 0 && player.bonuses[card.bonus as usize] >= MANY_OF_A_COLOR
            }),
        }
    }
}

fn is_reservation(mv: Move) -> bool {
    matches!(mv, Move::ReserveTable { .. } | Move::ReserveDeck { .. })
}

fn level_of(mv: Move, bought: Option<&Card>) -> Option<u8> {
    match mv {
        Move::ReserveTable { tier, .. } | Move::ReserveDeck { tier } => Some(tier),
        _ => bought.map(|card| card.tier),
    }
}

fn is_denying(view: &Game, mv: Move) -> bool {
    let Move::ReserveTable { tier, slot } = mv else {
        return false;
    };
    view.table()[tier as usize - 1][slot as usize].is_some_and(|id| {
        let players = view.players().iter().enumerate();
        players
            .filter(|&(seat, _)| seat != view.current_player())
            .any(|(_, player)| player.default_payment(id.card()).is_some())
    })
}

fn tokens_after(view: &Game, player: &Player, mv: Move) -> u8 {
    player.token_count()
        + match mv {
            Move::TakeDifferent(gems) => gems.iter().count() as u8,
            Move::TakeTwo(_) => 2,
            mv if is_reservation(mv) => view.bank()[5].min(1),
            _ => 0,
        }
}

/// The card that a move buys.
pub(crate) fn bought_card(view: &Game, mv: Move) -> Option<&'static Card> {
    let id = match mv {
        Move::BuyTable { tier, slot } => view.table()[tier as usize - 1][slot as usize],
        Move::BuyReserved { index } => {
            let player = &view.players()[view.current_player()];
            player.reserved[index as usize].card
        }
        _ => None,
    };
    id.map(|id| id.card())
}
