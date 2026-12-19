use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use bots::{
    Budget, Greedy, Mcts, ModelError, Network, PolicyBot, Random, SearchBot, TreeBot, Trees,
    Weights,
};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use crate::game::{Game, parse};

#[pyclass(frozen, get_all, module = "splendor_engine")]
pub struct RankedMove {
    r#move: String,
    win_chance: Option<f32>,
}

#[pyclass(module = "splendor_engine")]
pub struct Bot {
    bot: Box<dyn bots::Bot + Send + Sync>,
}

#[pymethods]
impl Bot {
    #[staticmethod]
    fn random(seed: u64) -> Self {
        Bot {
            bot: Box::new(Random::new(seed)),
        }
    }

    #[staticmethod]
    fn greedy(seed: u64) -> Self {
        Bot {
            bot: Box::new(Greedy::new(Weights::default(), seed)),
        }
    }

    #[staticmethod]
    fn evolved(seed: u64) -> Self {
        Bot {
            bot: Box::new(Greedy::evolved(seed)),
        }
    }

    #[staticmethod]
    fn trees(model: PathBuf, seed: u64) -> PyResult<Self> {
        let trees = Trees::load(&model).map_err(to_py_error)?;
        Ok(Bot {
            bot: Box::new(TreeBot::new(trees, seed)),
        })
    }

    #[staticmethod]
    fn policy(model: PathBuf, seed: u64) -> PyResult<Self> {
        let network = Network::load(&model).map_err(to_py_error)?;
        Ok(Bot {
            bot: Box::new(PolicyBot::new(network, seed)),
        })
    }

    #[staticmethod]
    fn search(model: PathBuf, milliseconds: u64, threads: usize, seed: u64) -> PyResult<Self> {
        let network = Network::load(&model).map_err(to_py_error)?;
        let budget = Budget::Time(Duration::from_millis(milliseconds));
        Ok(Bot {
            bot: Box::new(SearchBot::new(Arc::new(network), budget, threads, seed)),
        })
    }

    #[staticmethod]
    fn mcts(milliseconds: u64, threads: usize, seed: u64) -> Self {
        let budget = Budget::Time(Duration::from_millis(milliseconds));
        Bot {
            bot: Box::new(Mcts::new(budget, threads, seed)),
        }
    }

    fn rank(&mut self, py: Python<'_>, game: &Game) -> Vec<RankedMove> {
        let view = game.game.view(game.game.current_player());
        let ranked = py.detach(|| self.bot.rank(&view));
        ranked
            .into_iter()
            .map(|ranked| RankedMove {
                r#move: ranked.mv.to_string(),
                win_chance: ranked.win_chance,
            })
            .collect()
    }
}

fn to_py_error(error: ModelError) -> PyErr {
    PyValueError::new_err(error.to_string())
}

/// One consequence of a move; only the fields that fit its kind are set.
#[pyclass(frozen, get_all, module = "splendor_engine")]
#[derive(Default)]
pub struct Effect {
    kind: &'static str,
    amount: Option<u8>,
    card: Option<usize>,
    noble: Option<usize>,
    seat: Option<usize>,
}

impl From<bots::Effect> for Effect {
    fn from(effect: bots::Effect) -> Self {
        let empty = Effect::default();
        match effect {
            bots::Effect::Finishes => Effect {
                kind: "finishes",
                ..empty
            },
            bots::Effect::Points(points) => Effect {
                kind: "points",
                amount: Some(points),
                ..empty
            },
            bots::Effect::Noble(id) => Effect {
                kind: "noble",
                noble: Some(id.index()),
                ..empty
            },
            bots::Effect::NobleProgress { noble, missing } => Effect {
                kind: "noble_progress",
                noble: Some(noble.index()),
                amount: Some(missing),
                ..empty
            },
            bots::Effect::Unlocks(id) => Effect {
                kind: "unlocks",
                card: Some(id.index()),
                ..empty
            },
            bots::Effect::Denies { seat } => Effect {
                kind: "denies",
                seat: Some(seat),
                ..empty
            },
        }
    }
}

#[pyfunction]
pub fn effects(game: &Game, r#move: &str) -> PyResult<Vec<Effect>> {
    let mv = parse(r#move)?;
    let view = game.game.view(game.game.current_player());
    if !view.legal_moves().contains(&mv) {
        return Err(PyValueError::new_err("move is not legal"));
    }
    let found = bots::effects(&view, mv);
    Ok(found.into_iter().map(Effect::from).collect())
}
