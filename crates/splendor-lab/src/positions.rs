use std::path::PathBuf;

use clap::Args;
use rand::RngExt;
use rand::seq::IndexedRandom;
use splendor_bots::features::{describe, feature_names};
use splendor_bots::{BotSpec, choose};

use crate::match_play::{is_running, new_game, rewards};
use crate::samples::{GameSamples, write_games};

/// Plays games and saves a description of the position after every move, for tree models.
///
/// Records hold the described features followed by the final reward of the player, as `f32`.
/// The names of the features are printed as the last line.
#[derive(Args)]
pub struct Options {
    /// Every seat gets one of these bots at random.
    #[arg(long = "bot", required = true)]
    bots: Vec<BotSpec>,
    #[arg(long)]
    games: usize,
    #[arg(long, value_delimiter = ',', default_value = "2,3,4")]
    players: Vec<usize>,
    /// How often a random move replaces the choice of the bot.
    #[arg(long, default_value_t = 0.05)]
    random_share: f64,
    #[arg(long, default_value_t = 0)]
    seed: u64,
    #[arg(long, default_value_t = 12)]
    threads: usize,
    #[arg(long)]
    out: PathBuf,
}

pub fn run(options: &Options) -> Result<(), Box<dyn std::error::Error>> {
    write_games(&options.out, options.threads, options.games, |index| {
        play_game(options, index)
    })?;
    println!("{}", feature_names().join(","));
    Ok(())
}

fn play_game(options: &Options, index: usize) -> GameSamples {
    let players = options.players[index % options.players.len()];
    let seed = options.seed + index as u64;
    let (mut game, mut rng) = new_game(players, seed);
    let mut bots: Vec<_> = (0..players)
        .map(|seat| {
            let spec = options.bots.choose(&mut rng).expect("a bot is given");
            spec.create(seed ^ (seat as u64) << 60)
        })
        .collect();

    let mut positions = Vec::new();
    while is_running(&game) {
        let seat = game.current_player();
        let legal = game.legal_moves();
        let mv = match rng.random_bool(options.random_share) {
            true => legal.choose(&mut rng).copied(),
            false => choose(bots[seat].as_mut(), &game),
        };
        let mv = mv.expect("an unfinished game has a legal move");
        if legal.len() > 1 {
            let mut next = game.view(seat);
            next.play_unchecked(mv);
            positions.push((seat, describe(&next, seat)));
        }
        game.play_and_reveal(mv, &mut rng)
            .expect("only legal moves are chosen");
    }

    let rewards = rewards(&game);
    let count = positions.len();
    let records = positions.into_iter().flat_map(|(seat, values)| {
        let record = values.into_iter().chain([rewards[seat]]);
        record.flat_map(f32::to_le_bytes)
    });
    GameSamples {
        bytes: records.collect(),
        count,
        rounds: game.round(),
    }
}
