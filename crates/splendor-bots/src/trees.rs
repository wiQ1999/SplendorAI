use std::path::Path;
use std::sync::Arc;

use rand::SeedableRng;
use rand_pcg::Pcg64;
use safetensors::{Dtype, SafeTensors};
use splendor_engine::{Game, Phase};

use crate::choices::{CHOICE_NUMBERS, describe_choice};
use crate::encoding::legal_actions;
use crate::evaluator::ranked_by_prior;
use crate::features::{NUMBERS, describe};
use crate::network::floats;
use crate::{Bot, ModelError, RankedMove};

/// Decision trees whose answers add up. They predict the chance of winning from
/// `features::describe`, or how good a move is from `choices::describe_choice`.
///
/// All trees share flat lists of nodes. A negative child `-n - 1` refers to leaf `n`.
pub struct Trees {
    roots: Vec<i32>,
    features: Vec<i32>,
    thresholds: Vec<f32>,
    left: Vec<i32>,
    right: Vec<i32>,
    leaves: Vec<f32>,
}

impl Trees {
    pub fn load(path: &Path) -> Result<Arc<Trees>, ModelError> {
        let bytes = std::fs::read(path).map_err(|_| ModelError::Unreadable)?;
        Trees::from_bytes(&bytes).map(Arc::new)
    }

    pub fn from_bytes(bytes: &[u8]) -> Result<Trees, ModelError> {
        let tensors = SafeTensors::deserialize(bytes).map_err(|_| ModelError::Unreadable)?;
        let trees = Trees {
            roots: integers(&tensors, "roots")?,
            features: integers(&tensors, "features")?,
            thresholds: floats(&tensors, "thresholds")?,
            left: integers(&tensors, "left")?,
            right: integers(&tensors, "right")?,
            leaves: floats(&tensors, "leaves")?,
        };
        trees
            .is_consistent()
            .then_some(trees)
            .ok_or(ModelError::WrongShape)
    }

    fn is_consistent(&self) -> bool {
        let nodes = self.features.len();
        let exists = |&child: &i32| match usize::try_from(child) {
            Ok(node) => node < nodes,
            Err(_) => leaf(child) < self.leaves.len(),
        };
        let is_feature = |&feature: &i32| usize::try_from(feature).is_ok_and(|f| f < NUMBERS);
        [&self.left, &self.right].iter().all(|c| c.len() == nodes)
            && self.thresholds.len() == nodes
            && self.features.iter().all(is_feature)
            && [&self.roots, &self.left, &self.right]
                .iter()
                .all(|children| children.iter().all(exists))
    }

    /// Log-odds of winning, or the rating of a move.
    pub fn predict(&self, values: &[f32]) -> f32 {
        self.roots
            .iter()
            .map(|&root| self.follow(root, values))
            .sum()
    }

    fn follow(&self, root: i32, values: &[f32]) -> f32 {
        let mut node = root;
        while let Ok(id) = usize::try_from(node) {
            let goes_left = values[self.features[id] as usize] <= self.thresholds[id];
            node = if goes_left {
                self.left[id]
            } else {
                self.right[id]
            };
        }
        self.leaves[leaf(node)]
    }
}

fn leaf(child: i32) -> usize {
    (-(child + 1)) as usize
}

fn integers(tensors: &SafeTensors<'_>, name: &str) -> Result<Vec<i32>, ModelError> {
    let tensor = tensors.tensor(name).map_err(|_| ModelError::WrongShape)?;
    if tensor.dtype() != Dtype::I32 {
        return Err(ModelError::WrongShape);
    }
    let (values, _) = tensor.data().as_chunks::<4>();
    Ok(values.iter().copied().map(i32::from_le_bytes).collect())
}

/// Looks one move ahead and picks the position with the best predicted chance.
pub struct TreeBot {
    trees: Arc<Trees>,
    rng: Pcg64,
}

impl TreeBot {
    pub fn new(trees: Arc<Trees>, seed: u64) -> Self {
        TreeBot {
            trees,
            rng: Pcg64::seed_from_u64(seed),
        }
    }
}

impl Bot for TreeBot {
    fn rank(&mut self, view: &Game) -> Vec<RankedMove> {
        let seat = view.current_player();
        let actions = legal_actions(view);
        let chances = actions.iter().map(|action| {
            let mut next = view.clone();
            next.play_unchecked(action.mv);
            match next.phase() {
                Phase::Finished => next.rewards().map_or(0.0, |rewards| rewards[seat]),
                _ => logistic(self.trees.predict(&describe(&next, seat))),
            }
        });
        let chances: Vec<f32> = chances.collect();
        let mut ranked = ranked_by_prior(&actions, &chances, &mut self.rng);
        for entry in &mut ranked {
            let position = actions.iter().position(|action| action.mv == entry.mv);
            entry.win_chance = position.map(|i| chances[i]);
        }
        ranked
    }
}

/// Rates each move with a small tree that a person could follow.
pub struct RuleBot {
    trees: Arc<Trees>,
    rng: Pcg64,
}

impl RuleBot {
    pub fn new(trees: Arc<Trees>, seed: u64) -> Self {
        RuleBot {
            trees,
            rng: Pcg64::seed_from_u64(seed),
        }
    }
}

impl Bot for RuleBot {
    fn rank(&mut self, view: &Game) -> Vec<RankedMove> {
        let actions = legal_actions(view);
        let rate = |mv| self.trees.predict(&describe_choice(view, mv));
        let ratings: Vec<f32> = actions.iter().map(|action| rate(action.mv)).collect();
        ranked_by_prior(&actions, &ratings, &mut self.rng)
    }
}

const _: () = assert!(CHOICE_NUMBERS <= NUMBERS, "`is_consistent` allows NUMBERS");

fn logistic(log_odds: f32) -> f32 {
    1.0 / (1.0 + (-log_odds).exp())
}
