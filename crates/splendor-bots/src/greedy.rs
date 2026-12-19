use rand::SeedableRng;
use rand::seq::SliceRandom;
use rand_pcg::Pcg64;
use splendor_engine::Game;

use crate::{Bot, RankedMove, Weights};

/// Looks one move ahead and picks the position that scores best.
pub struct Greedy {
    /// For 2, 3 and 4 players.
    weights: [Weights; 3],
    rng: Pcg64,
}

impl Greedy {
    pub fn new(weights: Weights, seed: u64) -> Self {
        Greedy {
            weights: [weights; 3],
            rng: Pcg64::seed_from_u64(seed),
        }
    }

    /// Uses the weights found by evolution.
    pub fn evolved(seed: u64) -> Self {
        Greedy {
            weights: Weights::EVOLVED,
            rng: Pcg64::seed_from_u64(seed),
        }
    }
}

impl Bot for Greedy {
    fn rank(&mut self, view: &Game) -> Vec<RankedMove> {
        let seat = view.current_player();
        let weights = &self.weights[view.players().len() - 2];
        let mut moves = view.legal_moves();
        moves.shuffle(&mut self.rng);
        let mut scored: Vec<_> = moves
            .into_iter()
            .map(|mv| {
                let mut next = view.clone();
                next.play_unchecked(mv);
                (mv, weights.score(&next, seat))
            })
            .collect();
        scored.sort_by(|a, b| b.1.total_cmp(&a.1));
        let unrated = |(mv, _)| RankedMove {
            mv,
            win_chance: None,
        };
        scored.into_iter().map(unrated).collect()
    }
}
