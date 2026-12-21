//! Compares bots and prepares training data. Run `lab help` for the list of commands.

mod catalog;
mod duel;
mod evolve;
mod match_play;
mod positions;
mod rating;
mod record;
mod rollout;
mod samples;
mod self_play;
mod study;
mod tournament;
mod worth;

use clap::{Parser, Subcommand};

#[derive(Parser)]
#[command(about = "Compares Splendor bots and prepares training data")]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Prints the cards and nobles of the game
    Catalog,
    Tournament(tournament::Options),
    Evolve(evolve::Options),
    SelfPlay(self_play::Options),
    Rollout(rollout::Options),
    Positions(positions::Options),
    Study(study::Options),
    Duel(duel::Options),
    Worth(worth::Options),
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    match Cli::parse().command {
        Command::Catalog => {
            catalog::run();
            Ok(())
        }
        Command::Tournament(options) => tournament::run(&options),
        Command::Evolve(options) => {
            evolve::run(&options);
            Ok(())
        }
        Command::SelfPlay(options) => self_play::run(&options),
        Command::Rollout(options) => rollout::run(&options),
        Command::Positions(options) => positions::run(&options),
        Command::Duel(options) => duel::run(&options),
        Command::Study(options) => study::run(&options),
        Command::Worth(options) => worth::run(&options),
    }
}
