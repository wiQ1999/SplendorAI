use rand::SeedableRng;
use rand::seq::SliceRandom;
use rand_pcg::Pcg64;
use splendor_engine::Game;

use crate::{Bot, RankedMove};

pub struct Random {
    rng: Pcg64,
}

impl Random {
    pub fn new(seed: u64) -> Self {
        Random {
            rng: Pcg64::seed_from_u64(seed),
        }
    }
}

impl Bot for Random {
    fn rank(&mut self, view: &Game) -> Vec<RankedMove> {
        let mut moves = view.legal_moves();
        moves.shuffle(&mut self.rng);
        let unrated = |mv| RankedMove {
            mv,
            win_chance: None,
        };
        moves.into_iter().map(unrated).collect()
    }
}
