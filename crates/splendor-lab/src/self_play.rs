use std::path::PathBuf;

use clap::Args;
use rand::RngExt;
use rand_pcg::Pcg64;
use splendor_bots::encoding::{Action, Features, SEATS, encode};
use splendor_bots::{BotSpec, Budget, Evaluator, Noise, SearchResult, SearchSettings, search};
use splendor_engine::Move;

use crate::match_play::{is_running, new_game, rewards};
use crate::record::Record;
use crate::samples::{GameSamples, write_games};

const NOISE: Noise = Noise {
    share: 0.25,
    concentration: 10.0,
};

/// Plays games of a guided search against itself and saves every decision.
#[derive(Args)]
pub struct Options {
    /// A network file, or `evolved` for the evolved heuristic.
    #[arg(long)]
    evaluator: String,
    #[arg(long)]
    games: usize,
    /// Player counts, used in turn.
    #[arg(long, value_delimiter = ',', default_value = "2,3,4")]
    players: Vec<usize>,
    /// Iterations of a full search, whose result becomes a training target.
    #[arg(long, default_value_t = 200)]
    full: u32,
    /// Iterations of a quick search, which only moves the game on.
    #[arg(long, default_value_t = 50)]
    quick: u32,
    #[arg(long, default_value_t = 0.3)]
    full_share: f64,
    /// Rounds in which moves are drawn in proportion to their visits.
    #[arg(long, default_value_t = 10)]
    varied_rounds: u16,
    #[arg(long, default_value_t = 0)]
    seed: u64,
    #[arg(long, default_value_t = 12)]
    threads: usize,
    #[arg(long)]
    out: PathBuf,
}

struct Decision {
    features: Features,
    actions: Vec<Action>,
    policy: Vec<f32>,
    chances: [f32; SEATS],
    is_full: bool,
    observer: usize,
}

pub fn run(options: &Options) -> Result<(), Box<dyn std::error::Error>> {
    let evaluator = BotSpec::evaluator(&options.evaluator)?;
    write_games(&options.out, options.threads, options.games, |index| {
        let players = options.players[index % options.players.len()];
        play_game(options, &*evaluator, players, options.seed + index as u64)
    })
}

fn play_game(
    options: &Options,
    evaluator: &dyn Evaluator,
    players: usize,
    seed: u64,
) -> GameSamples {
    let (mut game, mut rng) = new_game(players, seed);
    let mut decisions = Vec::new();
    while is_running(&game) {
        let legal = game.legal_moves();
        let mv = if let [only] = legal[..] {
            only
        } else {
            let is_full = rng.random_bool(options.full_share);
            let settings = SearchSettings {
                noise: is_full.then_some(NOISE),
                ..SearchSettings::default()
            };
            let iterations = match is_full {
                true => options.full,
                false => options.quick,
            };
            let view = game.view(game.current_player());
            let budget = Budget::Iterations(iterations);
            let result = search(&view, evaluator, settings, budget, &mut rng);
            let is_varied = game.round() < options.varied_rounds;
            let mv = pick(&result, is_varied, &mut rng);
            decisions.push(Decision {
                features: encode(&view),
                policy: shares_of_visits(&result),
                actions: result.moves.iter().map(|stats| stats.action).collect(),
                chances: result.chances,
                is_full,
                observer: game.current_player(),
            });
            mv
        };
        game.play_and_reveal(mv, &mut rng)
            .expect("the search returns legal moves");
    }

    let rewards = rewards(&game);
    let count = decisions.len();
    let bytes = decisions.into_iter().flat_map(|decision| {
        let mut record = Record::default();
        record.features(&decision.features);
        record.actions(&decision.actions);
        record.policy(&decision.policy);
        record.by_seat(&rewards, decision.observer, players);
        record.by_seat(&decision.chances, decision.observer, players);
        record.byte(u8::from(decision.is_full));
        record.byte(players as u8);
        record.into_bytes()
    });
    GameSamples {
        bytes: bytes.collect(),
        count,
        rounds: game.round(),
    }
}

fn shares_of_visits(result: &SearchResult) -> Vec<f32> {
    let total: u32 = result.moves.iter().map(|stats| stats.visits).sum();
    let share = |visits: u32| visits as f32 / total.max(1) as f32;
    let moves = result.moves.iter();
    moves.map(|stats| share(stats.visits)).collect()
}

fn pick(result: &SearchResult, is_varied: bool, rng: &mut Pcg64) -> Move {
    let total: u32 = result.moves.iter().map(|stats| stats.visits).sum();
    if is_varied && total > 0 {
        let mut left = rng.random_range(0..total);
        for stats in &result.moves {
            if left < stats.visits {
                return stats.action.mv;
            }
            left -= stats.visits;
        }
    }
    let most_visited = result.moves.iter().max_by_key(|stats| stats.visits);
    most_visited.expect("there is a legal move").action.mv
}
