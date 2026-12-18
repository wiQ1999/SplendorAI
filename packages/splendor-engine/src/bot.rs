use std::time::Duration;

use bots::{Budget, Greedy, Mcts, Random, Weights};
use pyo3::prelude::*;

use crate::game::Game;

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
