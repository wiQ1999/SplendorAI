//! Splendor bots. Every bot sees only what its player would see at the table.

mod budget;
pub mod choices;
mod effects;
pub mod encoding;
mod error;
mod evaluator;
mod evolved;
pub mod features;
mod greedy;
mod habit;
mod heuristic;
mod mcts;
mod network;
mod plan;
mod random;
mod search;
mod spec;
mod trees;

pub use budget::{Budget, Stop};
pub use effects::{Effect, effects};
pub use error::ModelError;
pub use evaluator::{Evaluation, Evaluator, HeuristicEvaluator};
pub use greedy::Greedy;
pub use habit::Habit;
pub use heuristic::Weights;
pub use mcts::Mcts;
pub use network::{Network, PolicyBot};
pub use plan::{Advice, CardWorth, Demand, Planner, Purpose, Step, advise};
pub use random::Random;
pub use search::{MoveStats, Noise, SearchBot, SearchResult, SearchSettings, search};
pub use spec::BotSpec;
pub use trees::{RuleBot, TreeBot, Trees};

use splendor_engine::{Game, Move};

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RankedMove {
    pub mv: Move,
    /// Estimated probability of winning, for bots that can tell.
    pub win_chance: Option<f32>,
}

pub trait Bot {
    /// Legal moves from best to worst. `view` is the position as the current player knows it.
    fn rank(&mut self, view: &Game) -> Vec<RankedMove>;
}

/// The bot's best move, or `None` when nobody is to move.
pub fn choose(bot: &mut dyn Bot, game: &Game) -> Option<Move> {
    let view = game.view(game.current_player());
    bot.rank(&view).first().map(|ranked| ranked.mv)
}
