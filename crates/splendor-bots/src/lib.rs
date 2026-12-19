//! Splendor bots. Every bot sees only what its player would see at the table.

mod effects;
mod evolved;
mod greedy;
mod heuristic;
mod mcts;
mod random;

pub use effects::{Effect, effects};
pub use greedy::Greedy;
pub use heuristic::Weights;
pub use mcts::{Budget, Mcts};
pub use random::Random;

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
