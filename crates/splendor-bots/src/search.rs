use std::num::NonZeroU32;
use std::sync::Arc;
use std::time::Instant;

use rand::{RngExt, SeedableRng};
use rand_distr::{Distribution, Gamma};
use rand_pcg::Pcg64;
use splendor_engine::{Game, Move, Phase};

use crate::encoding::{Action, SEATS, legal_actions};
use crate::evaluator::Evaluator;
use crate::{Bot, Budget, Habit, RankedMove};

const ROOT: usize = 0;

#[derive(Clone, Copy, Debug)]
pub struct SearchSettings {
    /// Weight of the priors against the results of the search.
    pub exploration: f32,
    /// Assumed loss of a move that was not tried yet, compared with the position's value.
    pub first_visit_penalty: f32,
    /// Random change of the priors of the first move, used only for training.
    pub noise: Option<Noise>,
    /// Not used by the player to move, now and later in the search. The others may.
    pub given_up: Option<Habit>,
}

impl Default for SearchSettings {
    fn default() -> Self {
        SearchSettings {
            exploration: 0.5,
            first_visit_penalty: 0.2,
            noise: None,
            given_up: None,
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Noise {
    pub share: f32,
    /// Total concentration, divided by the number of legal moves.
    pub concentration: f32,
}

#[derive(Clone, Debug)]
pub struct MoveStats {
    pub action: Action,
    pub visits: u32,
    /// Sum of the chances of winning of the player who makes the move.
    pub value: f32,
}

#[derive(Clone, Debug)]
pub struct SearchResult {
    pub moves: Vec<MoveStats>,
    /// Average chance of winning for each seat.
    pub chances: [f32; SEATS],
}

/// Tree search guided by an evaluator instead of random playouts, as in AlphaZero.
///
/// As in `Mcts`, every iteration guesses the hidden cards and draws new ones. A node can thus
/// meet moves it has not seen, because a different card lies on the table. They get an average
/// prior. Evaluating the position again instead proved weaker, as the search went less deep.
pub fn search(
    view: &Game,
    evaluator: &dyn Evaluator,
    settings: SearchSettings,
    budget: Budget,
    rng: &mut Pcg64,
) -> SearchResult {
    let mut tree = Tree {
        nodes: vec![Node::default()],
        evaluator,
        settings,
    };
    match budget {
        Budget::Iterations(count) => (0..count).for_each(|_| tree.iterate(view, rng)),
        Budget::Time(limit) => {
            let start = Instant::now();
            while start.elapsed() < limit {
                tree.iterate(view, rng);
            }
        }
    }
    tree.into_result(view)
}

#[derive(Default)]
struct Node {
    edges: Vec<Edge>,
    visits: u32,
    /// Sum of the chances of winning of each seat.
    chances: [f32; SEATS],
}

struct Edge {
    index: u8,
    prior: f32,
    visits: u32,
    value: f32,
    /// Index of the next node. The root, with index zero, is never a child.
    child: Option<NonZeroU32>,
}

struct Tree<'a> {
    nodes: Vec<Node>,
    evaluator: &'a dyn Evaluator,
    settings: SearchSettings,
}

struct Step {
    node: usize,
    edge: usize,
    seat: usize,
}

impl Tree<'_> {
    fn iterate(&mut self, view: &Game, rng: &mut Pcg64) {
        let mut game = view.clone();
        game.determinize(rng);
        if self.settings.given_up == Some(Habit::Nobles) {
            game.dismiss_nobles();
        }

        let mut path: Vec<Step> = Vec::new();
        let mut node = ROOT;
        let mut visited = vec![ROOT];
        let chances = loop {
            if let Some(rewards) = game.rewards() {
                let mut chances = [0.0; SEATS];
                chances[..rewards.len()].copy_from_slice(&rewards);
                break chances;
            }
            let mut actions = legal_actions(&game);
            if let Some(habit) = self.settings.given_up
                && game.current_player() == view.current_player()
            {
                actions = habit.give_up(&game, actions);
            }
            if let [forced] = actions[..] {
                advance(&mut game, forced.mv, rng);
                continue;
            }
            let edges = &self.nodes[node].edges;
            let is_known = |action: &Action| edges.iter().any(|e| e.index == action.index);
            if !actions.iter().all(is_known) {
                if edges.is_empty() {
                    break self.expand(node, &game, &actions, rng);
                }
                self.add_average_moves(node, &actions);
            }
            let (edge, mv) = self.select(node, &actions, game.current_player());
            path.push(Step {
                node,
                edge,
                seat: game.current_player(),
            });
            advance(&mut game, mv, rng);
            node = self.child(node, edge);
            visited.push(node);
        };

        for id in visited {
            let node = &mut self.nodes[id];
            node.visits += 1;
            let sums = node.chances.iter_mut().zip(chances);
            sums.for_each(|(sum, chance)| *sum += chance);
        }
        for step in path {
            let edge = &mut self.nodes[step.node].edges[step.edge];
            edge.visits += 1;
            edge.value += chances[step.seat];
        }
    }

    /// Fills a new node with moves and returns the evaluated chances.
    fn expand(
        &mut self,
        node: usize,
        game: &Game,
        actions: &[Action],
        rng: &mut Pcg64,
    ) -> [f32; SEATS] {
        let mut evaluation = self.evaluator.evaluate(game, actions);
        if let (ROOT, Some(noise)) = (node, self.settings.noise) {
            add_noise(&mut evaluation.priors, noise, rng);
        }
        let edges = &mut self.nodes[node].edges;
        let moves = actions.iter().map(|action| action.index);
        add_missing(edges, moves.zip(evaluation.priors));
        evaluation.chances
    }

    fn add_average_moves(&mut self, node: usize, actions: &[Action]) {
        let edges = &mut self.nodes[node].edges;
        let average = edges.iter().map(|edge| edge.prior).sum::<f32>() / edges.len() as f32;
        add_missing(edges, actions.iter().map(|action| (action.index, average)));
    }

    fn select(&self, node: usize, actions: &[Action], seat: usize) -> (usize, Move) {
        let node = &self.nodes[node];
        let expected = node.chances[seat] / node.visits as f32;
        let untried = (expected - self.settings.first_visit_penalty).max(0.0);
        let exploration = self.settings.exploration * (node.visits as f32).sqrt();
        let mut best = (f32::NEG_INFINITY, 0, Move::Pass);
        for (id, edge) in node.edges.iter().enumerate() {
            let Some(action) = actions.iter().find(|a| a.index == edge.index) else {
                continue;
            };
            let value = match edge.visits {
                0 => untried,
                visits => edge.value / visits as f32,
            };
            let bound = value + exploration * edge.prior / (1.0 + edge.visits as f32);
            if bound > best.0 {
                best = (bound, id, action.mv);
            }
        }
        (best.1, best.2)
    }

    fn child(&mut self, node: usize, edge: usize) -> usize {
        if let Some(child) = self.nodes[node].edges[edge].child {
            return child.get() as usize;
        }
        let next = self.nodes.len();
        let index = u32::try_from(next).expect("the tree fits in memory");
        self.nodes[node].edges[edge].child = NonZeroU32::new(index);
        self.nodes.push(Node::default());
        next
    }

    fn into_result(self, view: &Game) -> SearchResult {
        let root = &self.nodes[ROOT];
        let stats = |action: Action| {
            let edge = root.edges.iter().find(|e| e.index == action.index);
            MoveStats {
                action,
                visits: edge.map_or(0, |e| e.visits),
                value: edge.map_or(0.0, |e| e.value),
            }
        };
        SearchResult {
            moves: legal_actions(view).into_iter().map(stats).collect(),
            chances: root.chances.map(|sum| sum / root.visits.max(1) as f32),
        }
    }
}

fn add_missing(edges: &mut Vec<Edge>, moves: impl Iterator<Item = (u8, f32)>) {
    for (index, prior) in moves {
        if edges.iter().all(|edge| edge.index != index) {
            edges.push(Edge {
                index,
                prior,
                visits: 0,
                value: 0.0,
                child: None,
            });
        }
    }
}

fn advance(game: &mut Game, mv: Move, rng: &mut Pcg64) {
    game.play_unchecked(mv);
    if let Phase::Reveal(_) = game.phase() {
        game.reveal_random(rng).expect("a card is waiting");
    }
}

fn add_noise(priors: &mut [f32], noise: Noise, rng: &mut Pcg64) {
    let shape = noise.concentration / priors.len() as f32;
    let gamma = Gamma::new(shape, 1.0).expect("the concentration is positive");
    let samples: Vec<f32> = priors.iter().map(|_| gamma.sample(rng)).collect();
    let sum: f32 = samples.iter().sum();
    if sum > 0.0 {
        for (prior, sample) in priors.iter_mut().zip(samples) {
            *prior = (1.0 - noise.share) * *prior + noise.share * sample / sum;
        }
    }
}

/// Plays the move that a guided search visited most.
pub struct SearchBot {
    evaluator: Arc<dyn Evaluator>,
    settings: SearchSettings,
    budget: Budget,
    threads: usize,
    rng: Pcg64,
}

impl SearchBot {
    pub fn new(evaluator: Arc<dyn Evaluator>, budget: Budget, threads: usize, seed: u64) -> Self {
        SearchBot {
            evaluator,
            settings: SearchSettings::default(),
            budget,
            threads: threads.max(1),
            rng: Pcg64::seed_from_u64(seed),
        }
    }

    pub fn with_settings(self, settings: SearchSettings) -> Self {
        SearchBot { settings, ..self }
    }
}

impl Bot for SearchBot {
    fn rank(&mut self, view: &Game) -> Vec<RankedMove> {
        let moves = view.legal_moves();
        let mut actions = legal_actions(view);
        if let Some(habit) = self.settings.given_up {
            actions = habit.give_up(view, actions);
        }
        if actions.len() <= 1 {
            let only = |action: Action| RankedMove {
                mv: action.mv,
                win_chance: None,
            };
            return actions.into_iter().map(only).collect();
        }

        let seeds: Vec<u64> = (0..self.threads).map(|_| self.rng.random()).collect();
        let (evaluator, settings, budget) = (&*self.evaluator, self.settings, self.budget);
        let results: Vec<SearchResult> = std::thread::scope(|scope| {
            let workers: Vec<_> = seeds
                .into_iter()
                .map(|seed| {
                    let mut rng = Pcg64::seed_from_u64(seed);
                    scope.spawn(move || search(view, evaluator, settings, budget, &mut rng))
                })
                .collect();
            let join = |worker: std::thread::ScopedJoinHandle<'_, SearchResult>| {
                worker.join().expect("search does not panic")
            };
            workers.into_iter().map(join).collect()
        });

        let mut totals: Vec<_> = moves
            .into_iter()
            .enumerate()
            .map(|(i, mv)| {
                let stats = results.iter().map(|result| &result.moves[i]);
                let (visits, value) = stats.fold((0, 0.0), |sum, stats| {
                    (sum.0 + stats.visits, sum.1 + stats.value)
                });
                (mv, visits, value)
            })
            .collect();
        totals.sort_by_key(|&(_, visits, _)| std::cmp::Reverse(visits));
        totals
            .into_iter()
            .map(|(mv, visits, value)| RankedMove {
                mv,
                win_chance: (visits > 0).then(|| value / visits as f32),
            })
            .collect()
    }
}
