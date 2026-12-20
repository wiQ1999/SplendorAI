use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rand::SeedableRng;
use rand_pcg::Pcg64;
use rules::{CardId, GameError, Move, NobleId, Phase};

use crate::types::{Player, widen};

/// Tokens, owned cards, covered cards as (tier, bonus, points), reserved cards as
/// (tier, card, hidden) and nobles.
type PlayerPosition = (
    [u8; 6],
    Vec<usize>,
    Vec<(u8, usize, u8)>,
    Vec<(u8, Option<usize>, bool)>,
    Vec<usize>,
);

#[pyclass(module = "splendor_engine")]
pub struct Game {
    pub game: rules::Game,
    rng: Pcg64,
}

#[pymethods]
impl Game {
    #[new]
    fn new(players: usize, seed: u64) -> PyResult<Self> {
        let mut rng = Pcg64::seed_from_u64(seed);
        let game = rules::Game::new(players, &mut rng).map_err(to_py_error)?;
        Ok(Game { game, rng })
    }

    #[staticmethod]
    fn from_position(
        players: Vec<PlayerPosition>,
        table: [[Option<usize>; 4]; 3],
        nobles: Vec<usize>,
        current_player: usize,
        round: u16,
        seed: u64,
    ) -> PyResult<Self> {
        let players = players.into_iter().map(player_position);
        let mut cards = [[None; 4]; 3];
        for (target, &index) in cards.iter_mut().flatten().zip(table.iter().flatten()) {
            *target = index.map(card_id).transpose()?;
        }
        let position = rules::Position {
            players: players.collect::<PyResult<_>>()?,
            table: cards,
            nobles: noble_ids(nobles)?,
            current_player,
            round,
        };
        let game = rules::Game::from_position(position)
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        let rng = Pcg64::seed_from_u64(seed);
        Ok(Game { game, rng })
    }

    #[getter]
    fn bank(&self) -> [u32; 6] {
        widen(self.game.bank())
    }

    #[getter]
    fn table(&self) -> [[Option<usize>; 4]; 3] {
        self.game
            .table()
            .map(|row| row.map(|id| id.map(CardId::index)))
    }

    #[getter]
    fn deck_sizes(&self) -> [u32; 3] {
        widen(self.game.deck_sizes())
    }

    #[getter]
    fn nobles(&self) -> Vec<Option<usize>> {
        let nobles = self.game.nobles().iter();
        nobles.map(|id| id.map(NobleId::index)).collect()
    }

    #[getter]
    fn players(&self) -> Vec<Player> {
        let guessed = self.game.guessed();
        let players = self.game.players().iter();
        players.map(|p| Player::new(p, guessed)).collect()
    }

    #[getter]
    fn current_player(&self) -> usize {
        self.game.current_player()
    }

    #[getter]
    fn round(&self) -> u16 {
        self.game.round()
    }

    #[getter]
    fn phase(&self) -> &'static str {
        match self.game.phase() {
            Phase::Action => "action",
            Phase::Reveal(_) => "reveal",
            Phase::ReturnTokens => "return_tokens",
            Phase::ChooseNoble => "choose_noble",
            Phase::Finished => "finished",
            Phase::Stalemate => "stalemate",
        }
    }

    #[getter]
    fn is_over(&self) -> bool {
        self.game.is_over()
    }

    fn legal_moves(&self) -> Vec<String> {
        self.game
            .legal_moves()
            .iter()
            .map(Move::to_string)
            .collect()
    }

    fn play(&mut self, r#move: &str) -> PyResult<()> {
        let mv = parse(r#move)?;
        self.game
            .play_and_reveal(mv, &mut self.rng)
            .map_err(to_py_error)
    }

    #[pyo3(signature = (r#move, payment=None))]
    fn record(&mut self, r#move: &str, payment: Option<[u8; 6]>) -> PyResult<()> {
        let mv = parse(r#move)?;
        match payment {
            Some(payment) => self.game.buy_with_payment(mv, &payment),
            None => self.game.play(mv),
        }
        .map_err(to_py_error)
    }

    fn possible_reveals(&self) -> Vec<usize> {
        self.game
            .possible_reveals()
            .iter()
            .map(CardId::index)
            .collect()
    }

    fn reveal(&mut self, card: Option<usize>) -> PyResult<()> {
        match card {
            Some(index) => self.game.reveal(card_id(index)?),
            None => self.game.keep_hidden(),
        }
        .map_err(to_py_error)
    }

    fn possible_purchases(&self, index: usize) -> Vec<usize> {
        let cards = self.game.possible_purchases(index);
        cards.iter().map(CardId::index).collect()
    }

    fn identify_reserved(&mut self, player: usize, index: usize, card: usize) -> PyResult<()> {
        let id = card_id(card)?;
        self.game
            .identify_reserved(player, index, id)
            .map_err(to_py_error)
    }

    fn view(&self, observer: usize) -> Self {
        Game {
            game: self.game.view(observer),
            rng: self.rng.clone(),
        }
    }

    fn determinize(&mut self) {
        self.game.determinize(&mut self.rng);
    }

    fn copy(&self) -> Self {
        Game {
            game: self.game.clone(),
            rng: self.rng.clone(),
        }
    }

    fn rewards(&self) -> Option<Vec<f32>> {
        self.game.rewards().map(|rewards| rewards.to_vec())
    }
}

fn player_position(player: PlayerPosition) -> PyResult<rules::PlayerPosition> {
    let (tokens, cards, covered, reserved, nobles) = player;
    let covered = covered.into_iter().map(|(tier, bonus, points)| {
        let bonus = rules::Gem::ALL.get(bonus).copied();
        let bonus = bonus.ok_or_else(|| PyValueError::new_err("gem index out of range"))?;
        Ok(rules::CardFace {
            tier,
            bonus,
            points,
        })
    });
    let reserved = reserved.into_iter().map(|(tier, card, hidden)| {
        let card = card.map(card_id).transpose()?;
        Ok(rules::Reserved { tier, card, hidden })
    });
    Ok(rules::PlayerPosition {
        tokens,
        cards: cards.into_iter().map(card_id).collect::<PyResult<_>>()?,
        covered: covered.collect::<PyResult<_>>()?,
        reserved: reserved.collect::<PyResult<_>>()?,
        nobles: noble_ids(nobles)?,
    })
}

pub fn parse(text: &str) -> PyResult<Move> {
    text.parse().map_err(to_py_error)
}

fn card_id(index: usize) -> PyResult<CardId> {
    CardId::new(index).ok_or_else(|| PyValueError::new_err("card index out of range"))
}

fn noble_ids(indices: Vec<usize>) -> PyResult<Vec<NobleId>> {
    indices.into_iter().map(noble_id).collect()
}

fn noble_id(index: usize) -> PyResult<NobleId> {
    NobleId::new(index).ok_or_else(|| PyValueError::new_err("noble index out of range"))
}

fn to_py_error(error: GameError) -> PyErr {
    PyValueError::new_err(error.to_string())
}
