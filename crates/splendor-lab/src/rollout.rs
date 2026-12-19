use std::path::PathBuf;
use std::sync::Arc;

use clap::Args;
use rand::{Rng, RngExt};
use splendor_bots::encoding::{Action, Features, encode, legal_actions};
use splendor_bots::{Evaluation, Evaluator, Network};

use crate::match_play::{is_running, new_game, rewards};
use crate::record::Record;
use crate::samples::{GameSamples, write_games};

/// Plays games with moves drawn from a network and saves them with advantages, for PPO.
#[derive(Args)]
pub struct Options {
    #[arg(long)]
    network: PathBuf,
    /// Earlier networks that take some of the seats. Their moves are not saved.
    #[arg(long, value_delimiter = ',')]
    opponents: Vec<PathBuf>,
    /// Share of games in which earlier networks take all seats but one.
    #[arg(long, default_value_t = 0.3)]
    opponent_share: f64,
    #[arg(long)]
    games: usize,
    #[arg(long, value_delimiter = ',', default_value = "2,3,4")]
    players: Vec<usize>,
    /// Decay of the generalized advantage estimation.
    #[arg(long, default_value_t = 0.95)]
    lambda: f32,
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
    chosen: usize,
    probability: f32,
    /// Expected reward of the player, as seen by the network.
    expected: f32,
}

pub fn run(options: &Options) -> Result<(), Box<dyn std::error::Error>> {
    let network = Network::load(&options.network)?;
    let opponents = options.opponents.iter().map(|path| Network::load(path));
    let opponents: Vec<Arc<Network>> = opponents.collect::<Result<_, _>>()?;
    write_games(&options.out, options.threads, options.games, |index| {
        play_game(options, &network, &opponents, index)
    })
}

fn play_game(
    options: &Options,
    network: &Arc<Network>,
    opponents: &[Arc<Network>],
    index: usize,
) -> GameSamples {
    let players = options.players[index % options.players.len()];
    let (mut game, mut rng) = new_game(players, options.seed + index as u64);
    let learner = rng.random_range(0..players);
    let has_opponents = !opponents.is_empty() && rng.random_bool(options.opponent_share);
    let seats: Vec<Option<&Arc<Network>>> = (0..players)
        .map(|seat| match has_opponents && seat != learner {
            true => Some(&opponents[rng.random_range(0..opponents.len())]),
            false => None,
        })
        .collect();

    let mut decisions: Vec<Vec<Decision>> = (0..players).map(|_| Vec::new()).collect();
    while is_running(&game) {
        let seat = game.current_player();
        let view = game.view(seat);
        let actions = legal_actions(&view);
        let chosen = if actions.len() == 1 {
            0
        } else {
            let player = seats[seat].unwrap_or(network);
            let Evaluation { priors, chances } = player.evaluate(&view, &actions);
            let chosen = draw(&priors, &mut rng);
            if seats[seat].is_none() {
                decisions[seat].push(Decision {
                    features: encode(&view),
                    actions: actions.to_vec(),
                    chosen,
                    probability: priors[chosen],
                    expected: chances[seat],
                });
            }
            chosen
        };
        game.play_and_reveal(actions[chosen].mv, &mut rng)
            .expect("only legal moves are drawn");
    }

    let rewards = rewards(&game);
    let mut samples = GameSamples {
        bytes: Vec::new(),
        count: 0,
        rounds: game.round(),
    };
    for (seat, decisions) in decisions.into_iter().enumerate() {
        let advantages = advantages(&decisions, rewards[seat], options.lambda);
        samples.count += decisions.len();
        for (decision, advantage) in decisions.into_iter().zip(advantages) {
            let mut record = Record::default();
            record.features(&decision.features);
            record.actions(&decision.actions);
            record.by_seat(&rewards, seat, players);
            record.float(decision.probability);
            record.float(advantage);
            record.byte(decision.chosen as u8);
            record.byte(players as u8);
            samples.bytes.extend(record.into_bytes());
        }
    }
    samples
}

/// Generalized advantage estimation without discounting; the only reward comes at the end.
fn advantages(decisions: &[Decision], reward: f32, lambda: f32) -> Vec<f32> {
    let mut advantages = vec![0.0; decisions.len()];
    let mut next_expected = reward;
    let mut advantage = 0.0;
    for (decision, result) in decisions.iter().zip(&mut advantages).rev() {
        advantage = next_expected - decision.expected + lambda * advantage;
        *result = advantage;
        next_expected = decision.expected;
    }
    advantages
}

fn draw(probabilities: &[f32], rng: &mut impl Rng) -> usize {
    let mut left = rng.random::<f32>();
    let chosen = probabilities.iter().position(|p| {
        left -= p;
        left < 0.0
    });
    chosen.unwrap_or(probabilities.len() - 1)
}
