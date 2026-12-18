//! Measures random playouts: `cargo run --release --example playouts`.

use std::time::Instant;

use rand::SeedableRng;
use rand::seq::IndexedRandom;
use rand_pcg::Pcg64;
use splendor_engine::{Game, Phase};

const GAMES: u32 = 20_000;

fn main() {
    let mut rng = Pcg64::seed_from_u64(0);
    for players in 2..=4 {
        let start = Instant::now();
        let mut moves = 0u32;
        let mut rounds = 0u32;
        let mut stalemates = 0u32;
        for _ in 0..GAMES {
            let mut game = Game::new(players, &mut rng).expect("valid player count");
            while let Some(&mv) = game.legal_moves().choose(&mut rng) {
                game.play_unchecked(mv);
                if let Phase::Reveal(_) = game.phase() {
                    game.reveal_random(&mut rng).expect("a card is waiting");
                }
                moves += 1;
            }
            rounds += u32::from(game.round());
            stalemates += u32::from(game.phase() == Phase::Stalemate);
        }
        let seconds = start.elapsed().as_secs_f64();
        println!(
            "{players} players: {:.0} moves/s, {:.0} games/s, {:.1} rounds per game, {stalemates} stalemates",
            f64::from(moves) / seconds,
            f64::from(GAMES) / seconds,
            f64::from(rounds) / f64::from(GAMES),
        );
    }
}
