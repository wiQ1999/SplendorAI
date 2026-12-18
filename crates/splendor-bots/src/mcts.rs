use std::time::{Duration, Instant};

use rand::seq::IndexedRandom;
use rand::{Rng, RngExt, SeedableRng};
use rand_pcg::Pcg64;
use splendor_engine::{Game, Move, MoveList, Phase};

use crate::{Bot, RankedMove};

const EXPLORATION: f32 = 0.7;
const ROOT: usize = 0;

#[derive(Clone, Copy, Debug)]
pub enum Budget {
    /// Iterations per thread; gives repeatable results.
    Iterations(u32),
    Time(Duration),
}

/// Information-set Monte Carlo tree search.
///
/// Every iteration guesses the hidden cards and draws new ones, so a tree node stands for a
/// sequence of moves rather than one exact position. Each player maximizes their own reward.
pub struct Mcts {
    budget: Budget,
    threads: usize,
    rng: Pcg64,
}

impl Mcts {
    pub fn new(budget: Budget, threads: usize, seed: u64) -> Self {
        Mcts {
            budget,
            threads: threads.max(1),
            rng: Pcg64::seed_from_u64(seed),
        }
    }
}

impl Bot for Mcts {
    fn rank(&mut self, view: &Game) -> Vec<RankedMove> {
        let moves = view.legal_moves();
        if moves.len() <= 1 {
            let only = |mv| RankedMove {
                mv,
                win_chance: None,
            };
            return moves.into_iter().map(only).collect();
        }

        let budget = self.budget;
        let seeds: Vec<u64> = (0..self.threads).map(|_| self.rng.random()).collect();
        let trees: Vec<Tree> = std::thread::scope(|scope| {
            let workers: Vec<_> = seeds
                .into_iter()
                .map(|seed| scope.spawn(move || Tree::search(view, budget, seed)))
                .collect();
            let join = |worker: std::thread::ScopedJoinHandle<'_, Tree>| {
                worker.join().expect("search does not panic")
            };
            workers.into_iter().map(join).collect()
        });

        let mut totals: Vec<_> = moves
            .into_iter()
            .map(|mv| {
                let stats = trees.iter().filter_map(|tree| tree.root_child(mv));
                let (visits, reward) = stats.fold((0, 0.0), |sum, node| {
                    (sum.0 + node.visits, sum.1 + node.reward)
                });
                (mv, visits, reward)
            })
            .collect();
        totals.sort_by_key(|&(_, visits, _)| std::cmp::Reverse(visits));
        totals
            .into_iter()
            .map(|(mv, visits, reward)| RankedMove {
                mv,
                win_chance: (visits > 0).then(|| reward / visits as f32),
            })
            .collect()
    }
}

struct Node {
    mv: Move,
    children: Vec<usize>,
    visits: u32,
    /// How often the move was legal when its parent was visited.
    available: u32,
    /// Total reward of the player who made the move.
    reward: f32,
}

impl Node {
    fn new(mv: Move) -> Self {
        Node {
            mv,
            children: Vec::new(),
            visits: 0,
            available: 0,
            reward: 0.0,
        }
    }

    fn upper_bound(&self) -> f32 {
        let visits = self.visits as f32;
        self.reward / visits + EXPLORATION * ((self.available as f32).ln() / visits).sqrt()
    }
}

struct Tree {
    nodes: Vec<Node>,
    rng: Pcg64,
}

impl Tree {
    fn search(view: &Game, budget: Budget, seed: u64) -> Tree {
        let mut tree = Tree {
            nodes: vec![Node::new(Move::Pass)],
            rng: Pcg64::seed_from_u64(seed),
        };
        match budget {
            Budget::Iterations(count) => (0..count).for_each(|_| tree.iterate(view)),
            Budget::Time(limit) => {
                let start = Instant::now();
                while start.elapsed() < limit {
                    tree.iterate(view);
                }
            }
        }
        tree
    }

    fn root_child(&self, mv: Move) -> Option<&Node> {
        let children = self.nodes[ROOT].children.iter();
        children
            .map(|&id| &self.nodes[id])
            .find(|node| node.mv == mv)
    }

    fn iterate(&mut self, view: &Game) {
        let mut game = view.clone();
        game.determinize(&mut self.rng);

        let mut path = Vec::new();
        let mut node = ROOT;
        while !game.is_over() {
            let (child, is_new) = self.descend(node, &game.legal_moves());
            path.push((child, game.current_player()));
            advance(&mut game, self.nodes[child].mv, &mut self.rng);
            node = child;
            if is_new {
                break;
            }
        }

        play_out(&mut game, &mut self.rng);
        let rewards = game.rewards().expect("a playout ends the game");
        for (id, player) in path {
            self.nodes[id].visits += 1;
            self.nodes[id].reward += rewards[player];
        }
    }

    /// Adds an untried move if there is one, otherwise follows the most promising child.
    fn descend(&mut self, parent: usize, legal: &MoveList) -> (usize, bool) {
        let mut untried = legal.clone();
        let mut best = None;
        for i in 0..self.nodes[parent].children.len() {
            let id = self.nodes[parent].children[i];
            let node = &mut self.nodes[id];
            let Some(position) = untried.iter().position(|&mv| mv == node.mv) else {
                continue;
            };
            untried.swap_remove(position);
            node.available += 1;
            let bound = node.upper_bound();
            if best.is_none_or(|(_, highest)| bound > highest) {
                best = Some((id, bound));
            }
        }
        match (untried.choose(&mut self.rng), best) {
            (None, Some((id, _))) => (id, false),
            (Some(&mv), _) => {
                let id = self.nodes.len();
                let mut node = Node::new(mv);
                node.available = 1;
                self.nodes.push(node);
                self.nodes[parent].children.push(id);
                (id, true)
            }
            (None, None) => unreachable!("an unfinished game has a legal move"),
        }
    }
}

fn advance(game: &mut Game, mv: Move, rng: &mut impl Rng) {
    game.play_unchecked(mv);
    if let Phase::Reveal(_) = game.phase() {
        game.reveal_random(rng).expect("a card is waiting");
    }
}

/// Finishes the game with random moves, buying a card whenever possible.
fn play_out(game: &mut Game, rng: &mut impl Rng) {
    while !game.is_over() {
        let moves = game.legal_moves();
        let is_buy = |mv: &Move| matches!(mv, Move::BuyTable { .. } | Move::BuyReserved { .. });
        let first_buy = moves.iter().position(is_buy).unwrap_or(0);
        let mv = *moves[first_buy..]
            .choose(rng)
            .expect("an unfinished game has a legal move");
        advance(game, mv, rng);
    }
}
