use pyo3::prelude::*;

/// Widens counts, because PyO3 turns sequences of `u8` into `bytes`.
pub fn widen<const N: usize>(counts: &[u8; N]) -> [u32; N] {
    counts.map(u32::from)
}

#[pyclass(frozen, get_all, module = "splendor_engine")]
pub struct Card {
    tier: u8,
    bonus: usize,
    points: u8,
    cost: [u32; 5],
}

impl From<&rules::Card> for Card {
    fn from(card: &rules::Card) -> Self {
        Card {
            tier: card.tier,
            bonus: card.bonus as usize,
            points: card.points,
            cost: widen(&card.cost),
        }
    }
}

#[pyclass(frozen, get_all, module = "splendor_engine")]
pub struct Noble {
    points: u8,
    requirement: [u32; 5],
}

impl From<&rules::Noble> for Noble {
    fn from(noble: &rules::Noble) -> Self {
        Noble {
            points: rules::Noble::POINTS,
            requirement: widen(&noble.requirement),
        }
    }
}

#[pyclass(frozen, get_all, module = "splendor_engine")]
#[derive(Clone)]
pub struct Reserved {
    tier: u8,
    card: Option<usize>,
    hidden: bool,
}

#[pyclass(frozen, get_all, module = "splendor_engine")]
pub struct Player {
    tokens: [u32; 6],
    bonuses: [u32; 5],
    points: u8,
    cards: Vec<usize>,
    covered: Vec<(u8, usize, u8)>,
    reserved: Vec<Reserved>,
    nobles: Vec<usize>,
}

impl Player {
    /// Cards in `guessed` are described only by what can be seen of them.
    pub fn new(player: &rules::Player, guessed: rules::CardSet) -> Self {
        let (covered, known): (Vec<_>, Vec<_>) =
            player.cards.iter().partition(|&id| guessed.contains(id));
        let covered = covered.into_iter().map(|id| {
            let face = id.card().face();
            (face.tier, face.bonus as usize, face.points)
        });
        let reserved = player.reserved.iter().map(|reserved| Reserved {
            tier: reserved.tier,
            card: reserved.card.map(rules::CardId::index),
            hidden: reserved.hidden,
        });
        Player {
            tokens: widen(&player.tokens),
            bonuses: widen(&player.bonuses),
            points: player.points,
            cards: known.into_iter().map(rules::CardId::index).collect(),
            covered: covered.collect(),
            reserved: reserved.collect(),
            nobles: player.nobles.iter().map(|id| id.index()).collect(),
        }
    }
}
