use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::PathBuf;

use clap::Args;
use serde::Serialize;
use splendor_bots::BotSpec;

use crate::match_play::{Start, default_threads, new_game, play, run_in_order, start_of};

/// Plays one bot against a table of others and records how each game started, to find out
/// which starts suit the bot. Writes one JSON object per game.
#[derive(Args)]
pub struct Options {
    #[arg(long)]
    bot: BotSpec,
    /// The bot on all other seats.
    #[arg(long)]
    opponent: BotSpec,
    #[arg(long, default_value_t = 2)]
    players: usize,
    /// Each deal is played from every seat.
    #[arg(long)]
    deals: usize,
    #[arg(long, default_value_t = 0)]
    seed: u64,
    #[arg(long, default_value_t = default_threads())]
    threads: usize,
    #[arg(long)]
    out: PathBuf,
}

#[derive(Serialize)]
struct Record {
    deal: u64,
    seat: usize,
    start: Start,
    reward: f32,
}

pub fn run(options: &Options) -> Result<(), Box<dyn std::error::Error>> {
    let mut out = BufWriter::new(File::create(&options.out)?);
    let mut written = Ok(());
    run_in_order(
        options.threads,
        options.deals * options.players,
        |index| {
            let deal = options.seed + (index / options.players) as u64;
            play_from(options, deal, index % options.players)
        },
        |record| {
            if written.is_ok() {
                let line = serde_json::to_string(&record).expect("a record is plain data");
                written = writeln!(out, "{line}");
            }
        },
    );
    written?;
    out.flush()?;
    Ok(())
}

fn play_from(options: &Options, deal: u64, seat: usize) -> Record {
    let mut bots: Vec<_> = (0..options.players)
        .map(|other| {
            let bot = [&options.opponent, &options.bot][usize::from(other == seat)];
            bot.create(deal.wrapping_mul(31) ^ (other as u64) << 48)
        })
        .collect();
    let (game, _) = new_game(options.players, deal);
    let outcome = play(&mut bots, deal);
    Record {
        deal,
        seat,
        start: start_of(&game),
        reward: outcome.rewards[seat],
    }
}
