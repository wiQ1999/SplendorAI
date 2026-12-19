use rand::Rng;
use rand::seq::SliceRandom;
use splendor_engine::Game;

use crate::encoding::{Action, SEATS};
use crate::{RankedMove, Weights};

/// What a search needs to know about a position.
pub struct Evaluation {
    /// Probability of each legal move being the best, in the order of the moves.
    pub priors: Vec<f32>,
    /// Chance of winning for each seat.
    pub chances: [f32; SEATS],
}

pub trait Evaluator: Send + Sync {
    fn evaluate(&self, game: &Game, actions: &[Action]) -> Evaluation;
}

/// Reads priorities and chances from the scores of a heuristic.
#[derive(Clone, Copy, Debug)]
pub struct HeuristicEvaluator {
    /// For 2, 3 and 4 players.
    pub weights: [Weights; 3],
    /// Score difference that makes a move `e` times more likely.
    pub move_scale: f32,
    /// Score difference that makes a player `e` times more likely to win.
    pub chance_scale: f32,
}

impl HeuristicEvaluator {
    pub fn evolved() -> Self {
        HeuristicEvaluator {
            weights: Weights::EVOLVED,
            move_scale: 1.5,
            chance_scale: 10.0,
        }
    }
}

impl Evaluator for HeuristicEvaluator {
    fn evaluate(&self, game: &Game, actions: &[Action]) -> Evaluation {
        let seats = game.players().len();
        let weights = &self.weights[seats - 2];
        let seat = game.current_player();
        let score = |action: &Action| {
            let mut next = game.clone();
            next.play_unchecked(action.mv);
            weights.score(&next, seat) / self.move_scale
        };
        let mut priors: Vec<f32> = actions.iter().map(score).collect();
        softmax(&mut priors);

        let mut chances = [0.0; SEATS];
        for (seat, chance) in chances[..seats].iter_mut().enumerate() {
            *chance = weights.score(game, seat) / self.chance_scale;
        }
        softmax(&mut chances[..seats]);
        Evaluation { priors, chances }
    }
}

pub(crate) fn softmax(values: &mut [f32]) {
    let highest = values.iter().copied().fold(f32::NEG_INFINITY, f32::max);
    values.iter_mut().for_each(|x| *x = (*x - highest).exp());
    let sum: f32 = values.iter().sum();
    values.iter_mut().for_each(|x| *x /= sum);
}

/// Moves from the highest prior to the lowest, with ties in random order.
pub(crate) fn ranked_by_prior(
    actions: &[Action],
    priors: &[f32],
    rng: &mut impl Rng,
) -> Vec<RankedMove> {
    let mut scored: Vec<_> = actions.iter().zip(priors).collect();
    scored.shuffle(rng);
    scored.sort_by(|a, b| b.1.total_cmp(a.1));
    let unrated = |(action, _): (&Action, _)| RankedMove {
        mv: action.mv,
        win_chance: None,
    };
    scored.into_iter().map(unrated).collect()
}
