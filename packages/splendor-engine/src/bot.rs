use std::path::PathBuf;
use std::sync::Arc;

use bots::{Budget, Greedy, Mcts, ModelError, PolicyBot, Random, SearchBot, TreeBot, Weights};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use crate::game::{Game, parse};

#[pyclass(frozen, get_all, module = "splendor_engine")]
pub struct RankedMove {
    r#move: String,
    win_chance: Option<f32>,
}

/// Loaded once and shared by any number of bots.
#[pyclass(frozen, module = "splendor_engine")]
pub struct Network(Arc<bots::Network>);

#[pymethods]
impl Network {
    #[new]
    fn new(path: PathBuf) -> PyResult<Self> {
        bots::Network::load(&path).map(Network).map_err(to_py_error)
    }
}

/// Loaded once and shared by any number of bots.
#[pyclass(frozen, module = "splendor_engine")]
pub struct Trees(Arc<bots::Trees>);

#[pymethods]
impl Trees {
    #[new]
    fn new(path: PathBuf) -> PyResult<Self> {
        bots::Trees::load(&path).map(Trees).map_err(to_py_error)
    }
}

#[pyclass(frozen, module = "splendor_engine")]
#[derive(Default)]
pub struct Stop(bots::Stop);

#[pymethods]
impl Stop {
    #[new]
    fn new() -> Self {
        Stop::default()
    }

    fn request(&self) {
        self.0.request();
    }

    #[getter]
    fn is_requested(&self) -> bool {
        self.0.is_requested()
    }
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
    fn trees(model: &Trees, seed: u64) -> Self {
        Bot {
            bot: Box::new(TreeBot::new(model.0.clone(), seed)),
        }
    }

    #[staticmethod]
    fn policy(model: &Network, seed: u64) -> Self {
        Bot {
            bot: Box::new(PolicyBot::new(model.0.clone(), seed)),
        }
    }

    #[staticmethod]
    #[pyo3(signature = (model, iterations, seed, stop=None))]
    fn search(model: &Network, iterations: u32, seed: u64, stop: Option<&Stop>) -> Self {
        let evaluator = Arc::new(model.0.clone());
        Bot {
            bot: Box::new(SearchBot::new(evaluator, budget(iterations, stop), seed)),
        }
    }

    #[staticmethod]
    #[pyo3(signature = (iterations, seed, stop=None))]
    fn mcts(iterations: u32, seed: u64, stop: Option<&Stop>) -> Self {
        Bot {
            bot: Box::new(Mcts::new(budget(iterations, stop), seed)),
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

fn budget(iterations: u32, stop: Option<&Stop>) -> Budget {
    let stop = stop.map(|stop| stop.0.clone()).unwrap_or_default();
    Budget::new(iterations).with_stop(stop)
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

/// What the plan for people says about a position.
#[pyclass(frozen, get_all, module = "splendor_engine")]
pub struct Plan {
    step: Option<&'static str>,
    r#move: Option<String>,
    wanted: Vec<usize>,
    cards: Vec<CardWorth>,
}

#[pyclass(frozen, get_all, module = "splendor_engine")]
#[derive(Clone)]
pub struct CardWorth {
    card: usize,
    value: f32,
    price: u32,
    turns: u32,
    cards: u32,
    nobles: u32,
}

impl From<&bots::CardWorth> for CardWorth {
    fn from(worth: &bots::CardWorth) -> Self {
        CardWorth {
            card: worth.card.index(),
            value: worth.value,
            price: worth.price.into(),
            turns: worth.turns.into(),
            cards: worth.demand.cards.into(),
            nobles: worth.demand.nobles.into(),
        }
    }
}

#[pyfunction]
pub fn plan(game: &Game, player: usize) -> PyResult<Plan> {
    if player >= game.game.players().len() {
        return Err(PyValueError::new_err("player index out of range"));
    }
    let advice = bots::advise(&game.game.view(player), player);
    Ok(Plan {
        step: advice.step.map(|(purpose, _)| name_of(purpose)),
        r#move: advice.step.map(|(_, mv)| mv.to_string()),
        wanted: advice.wanted.iter().map(|id| id.index()).collect(),
        cards: advice.cards.iter().map(CardWorth::from).collect(),
    })
}

fn name_of(purpose: bots::Purpose) -> &'static str {
    match purpose {
        bots::Purpose::Win => "win",
        bots::Purpose::Block => "block",
        bots::Purpose::Buy => "buy",
        bots::Purpose::Reserve => "reserve",
        bots::Purpose::Collect => "collect",
    }
}
