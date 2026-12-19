use clap::Args;
use rand::SeedableRng;
use rand::seq::IndexedRandom;
use rand_distr::{Distribution, StandardNormal};
use rand_pcg::Pcg64;
use splendor_bots::{Bot, Greedy, Weights};

use crate::match_play::{play, run_in_order};
use crate::rating::{Table, rate};

const N: usize = Weights::COUNT;
const CHECK_EVERY: usize = 5;
/// Without a limit, the search can drift away from weights that already play well.
const MAX_STEP: f64 = 0.5;

/// Tunes the weights of the heuristic by evolution.
///
/// Opponents are drawn from the hand-made weights and all earlier checkpoints. At the end,
/// the checkpoints play a league, and its winner is printed. Choosing by results against the
/// hand-made weights alone would favor a specialist that loses to everyone else.
#[derive(Args)]
pub struct Options {
    #[arg(long, default_value_t = 2)]
    players: usize,
    #[arg(long, default_value_t = 100)]
    generations: usize,
    #[arg(long, default_value_t = 24)]
    population: usize,
    /// Games played by every candidate in each generation.
    #[arg(long, default_value_t = 600)]
    games: usize,
    /// Deals of the final league.
    #[arg(long, default_value_t = 20_000)]
    league_deals: usize,
    #[arg(long, default_value_t = 0.3)]
    step: f64,
    #[arg(long, default_value_t = 1)]
    seed: u64,
    #[arg(long, default_value_t = 12)]
    threads: usize,
}

/// Evolution strategy with covariance matrix adaptation, limited to a diagonal matrix.
///
/// Follows Ros and Hansen, "A Simple Modification in CMA-ES Achieving Linear Time and Space
/// Complexity" (2008). Weights are searched as multiples of `scales`.
struct Evolution {
    mean: [f64; N],
    step: f64,
    variance: [f64; N],
    step_path: [f64; N],
    variance_path: [f64; N],
    recombination: Vec<f64>,
}

impl Evolution {
    fn new(start: [f64; N], step: f64, population: usize) -> Self {
        let parents = population / 2;
        let raw = (1..=parents).map(|i| ((parents as f64 + 0.5) / i as f64).ln());
        let raw: Vec<f64> = raw.collect();
        let sum: f64 = raw.iter().sum();
        Evolution {
            mean: start,
            step,
            variance: [1.0; N],
            step_path: [0.0; N],
            variance_path: [0.0; N],
            recombination: raw.iter().map(|w| w / sum).collect(),
        }
    }

    fn sample(&self, rng: &mut Pcg64) -> [f64; N] {
        std::array::from_fn(|i| {
            let normal: f64 = StandardNormal.sample(rng);
            self.mean[i] + self.step * self.variance[i].sqrt() * normal
        })
    }

    /// Moves the distribution towards candidates sorted from best to worst.
    fn update(&mut self, ranked: &[[f64; N]]) {
        let n = N as f64;
        let mass = 1.0 / self.recombination.iter().map(|w| w * w).sum::<f64>();
        let step_rate = (mass + 2.0) / (n + mass + 5.0);
        let damping = 1.0 + step_rate + 2.0 * (((mass - 1.0) / (n + 1.0)).sqrt() - 1.0).max(0.0);
        let path_rate = (4.0 + mass / n) / (n + 4.0 + 2.0 * mass / n);
        let faster = (n + 2.0) / 3.0;
        let rank_one = faster * 2.0 / ((n + 1.3).powi(2) + mass);
        let rank_many = faster * 2.0 * (mass - 2.0 + 1.0 / mass) / ((n + 2.0).powi(2) + mass);
        let rank_many = rank_many.min(1.0 - rank_one);

        let shift = |candidate: &[f64; N], i: usize| (candidate[i] - self.mean[i]) / self.step;
        let weighted = |i: usize, power: i32| {
            let parents = self.recombination.iter().zip(ranked);
            parents
                .map(|(w, candidate)| w * shift(candidate, i).powi(power))
                .sum::<f64>()
        };
        let average: [f64; N] = std::array::from_fn(|i| weighted(i, 1));
        let spread: [f64; N] = std::array::from_fn(|i| weighted(i, 2));

        for i in 0..N {
            self.step_path[i] = (1.0 - step_rate) * self.step_path[i]
                + (step_rate * (2.0 - step_rate) * mass).sqrt() * average[i]
                    / self.variance[i].sqrt();
            self.variance_path[i] = (1.0 - path_rate) * self.variance_path[i]
                + (path_rate * (2.0 - path_rate) * mass).sqrt() * average[i];
            self.variance[i] = (1.0 - rank_one - rank_many) * self.variance[i]
                + rank_one * self.variance_path[i].powi(2)
                + rank_many * spread[i];
            self.mean[i] += self.step * average[i];
        }
        let expected = n.sqrt() * (1.0 - 1.0 / (4.0 * n) + 1.0 / (21.0 * n * n));
        let length = self.step_path.iter().map(|x| x * x).sum::<f64>().sqrt();
        self.step *= (step_rate / damping * (length / expected - 1.0)).exp();
        self.step = self.step.min(MAX_STEP);
    }
}

pub fn run(options: &Options) {
    let scales = scales();
    // Multiplying all weights by one number changes nothing, so one of them stays fixed.
    let to_weights = |point: &[f64; N]| Weights {
        points: Weights::default().points,
        ..Weights::from_array(std::array::from_fn(|i| (point[i] * scales[i]) as f32))
    };
    let hand_made = Weights::default().to_array();
    let start = std::array::from_fn(|i| f64::from(hand_made[i]) / scales[i]);
    let mut evolution = Evolution::new(start, options.step, options.population);
    let mut rng = Pcg64::seed_from_u64(options.seed);
    let mut opponents = vec![Weights::default()];

    for generation in 1..=options.generations {
        let mut candidates: Vec<_> = (0..options.population)
            .map(|_| evolution.sample(&mut rng))
            .collect();
        let seed = options.seed << 32 | (generation as u64) << 16;
        let mut wins = Vec::with_capacity(candidates.len() * options.games);
        run_in_order(
            options.threads,
            candidates.len() * options.games,
            |job| {
                let candidate = to_weights(&candidates[job / options.games]);
                let game = job % options.games;
                win_share(candidate, &opponents, options.players, seed, game)
            },
            |share| wins.push(share),
        );
        let totals: Vec<f32> = wins.chunks(options.games).map(|w| w.iter().sum()).collect();
        let mut order: Vec<usize> = (0..candidates.len()).collect();
        order.sort_by(|&a, &b| totals[b].total_cmp(&totals[a]));
        candidates = order.iter().map(|&i| candidates[i]).collect();
        evolution.update(&candidates);

        if generation.is_multiple_of(CHECK_EVERY) {
            let mean = to_weights(&evolution.mean);
            let wins = benchmark(mean, options);
            eprintln!(
                "generation {generation}: step {:.3}, wins {wins:.3} against hand-made weights",
                evolution.step,
            );
            opponents.push(mean);
        }
    }

    let best = league_winner(&opponents, options);
    println!("Weights {{");
    for (name, value) in Weights::NAMES.iter().zip(best.to_array()) {
        println!("    {name}: {value:.3},");
    }
    println!("}}");
}

/// Typical size of every weight, so that evolution changes all of them at a similar pace.
fn scales() -> [f64; N] {
    let typical = Weights {
        points: 10.0,
        finish: 20.0,
        bonus: 8.0,
        bonus_fade: 0.5,
        bonus_repeat: 1.0,
        gem: 1.0,
        gem_variety: 1.0,
        gold: 2.0,
        card_points: 5.0,
        card_bonus: 5.0,
        card_noble: 2.0,
        distance: 0.5,
        second_prospect: 0.5,
        third_prospect: 0.5,
        noble: 1.0,
        noble_near: 5.0,
        reserved: 2.0,
        threat: 0.5,
    };
    typical.to_array().map(f64::from)
}

/// Reward in one game. Consecutive games repeat a deal from every seat.
fn win_share(weights: Weights, pool: &[Weights], players: usize, seed: u64, game: usize) -> f32 {
    let deal = game / players;
    let seat = game % players;
    let seed = seed + deal as u64;
    let mut rng = Pcg64::seed_from_u64(seed ^ 1 << 63);
    let mut bots: Vec<Box<dyn Bot + Send + Sync>> = Vec::new();
    for other in 0..players {
        let weights = match other == seat {
            true => weights,
            false => *pool.choose(&mut rng).expect("there are opponents"),
        };
        bots.push(Box::new(Greedy::new(weights, seed + other as u64)));
    }
    play(&mut bots, seed).rewards[seat]
}

fn benchmark(weights: Weights, options: &Options) -> f32 {
    let games = 2_000 * options.players;
    let opponents = [Weights::default()];
    let mut total = 0.0;
    run_in_order(
        options.threads,
        games,
        |game| win_share(weights, &opponents, options.players, u64::MAX / 2, game),
        |share| total += share,
    );
    total / games as f32
}

/// Plays tables of random checkpoints and returns the one with the highest rating.
fn league_winner(checkpoints: &[Weights], options: &Options) -> Weights {
    let ids: Vec<usize> = (0..checkpoints.len()).collect();
    let mut tables = Vec::new();
    run_in_order(
        options.threads,
        options.league_deals * options.players,
        |game| {
            let seed = u64::MAX / 4 + (game / options.players) as u64;
            let mut rng = Pcg64::seed_from_u64(seed);
            let drawn = ids.sample(&mut rng, options.players).copied();
            let mut bots: Vec<usize> = drawn.collect();
            bots.rotate_left(game % options.players);
            let mut seated: Vec<Box<dyn Bot + Send + Sync>> = Vec::new();
            for &id in &bots {
                seated.push(Box::new(Greedy::new(checkpoints[id], seed)));
            }
            let rewards = play(&mut seated, seed).rewards;
            Table { bots, rewards }
        },
        |table| tables.push(table),
    );
    let ratings = rate(tables.iter(), checkpoints.len(), 0, 0.0);
    for (id, rating) in ratings.iter().enumerate() {
        eprintln!("generation {}: rating {rating:.0}", id * CHECK_EVERY);
    }
    let best = ids
        .into_iter()
        .max_by(|&a, &b| ratings[a].total_cmp(&ratings[b]));
    checkpoints[best.expect("there are checkpoints")]
}
