use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::Path;

use crate::match_play::run_in_order;

pub struct GameSamples {
    pub bytes: Vec<u8>,
    pub count: usize,
    pub rounds: u16,
}

/// Plays games in parallel and writes their samples to one file, in the order of the games.
pub fn write_games(
    path: &Path,
    threads: usize,
    games: usize,
    play: impl Fn(usize) -> GameSamples + Sync,
) -> Result<(), Box<dyn std::error::Error>> {
    let mut file = BufWriter::new(File::create(path)?);
    let mut written = Ok(());
    let (mut samples, mut rounds) = (0, 0);
    run_in_order(threads, games, play, |game| {
        samples += game.count;
        rounds += usize::from(game.rounds);
        if written.is_ok() {
            written = file.write_all(&game.bytes);
        }
    });
    written?;
    file.flush()?;
    let average = rounds as f64 / games as f64;
    println!("{samples} samples, {average:.1} rounds per game");
    Ok(())
}
