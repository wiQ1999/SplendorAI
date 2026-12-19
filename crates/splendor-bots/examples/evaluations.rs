//! Measures a network on one thread:
//! `cargo run --release --example evaluations -- models/alphazero.safetensors`

use std::hint::black_box;
use std::path::Path;
use std::time::Instant;

use rand::SeedableRng;
use rand::seq::IndexedRandom;
use rand_pcg::Pcg64;
use splendor_bots::encoding::{encode, legal_actions};
use splendor_bots::{Budget, Evaluator, Network, SearchSettings, search};
use splendor_engine::Game;

const REPEATS: usize = 20;

fn main() {
    let path = std::env::args().nth(1).expect("give a network file");
    let network = Network::load(Path::new(&path)).expect("the network is valid");
    let positions = positions();
    let count = (positions.len() * REPEATS) as f64;
    let measure = |name: &str, per_position: f64, job: &dyn Fn(&Game)| {
        let start = Instant::now();
        (0..REPEATS).for_each(|_| positions.iter().for_each(job));
        let micros = start.elapsed().as_secs_f64() * 1e6 / count / per_position;
        println!("{name:<10} {micros:6.2} µs");
    };

    measure("moves", 1.0, &|game| drop(black_box(legal_actions(game))));
    measure("encoding", 1.0, &|game| drop(black_box(encode(game))));
    measure("evaluation", 1.0, &|game| {
        drop(black_box(network.evaluate(game, &legal_actions(game))));
    });
    let iterations = 200;
    measure("search", f64::from(iterations), &|game| {
        let mut rng = Pcg64::seed_from_u64(1);
        let budget = Budget::Iterations(iterations);
        let settings = SearchSettings::default();
        black_box(search(game, &network, settings, budget, &mut rng));
    });
}

fn positions() -> Vec<Game> {
    let mut rng = Pcg64::seed_from_u64(1);
    let mut positions = Vec::new();
    for players in 2..=4 {
        let mut game = Game::new(players, &mut rng).expect("the player count is valid");
        while !game.is_over() && game.round() < 25 {
            positions.push(game.view(game.current_player()));
            let moves = game.legal_moves();
            let mv = *moves
                .last()
                .unwrap_or_else(|| moves.choose(&mut rng).unwrap());
            game.play_and_reveal(mv, &mut rng)
                .expect("the move is legal");
        }
    }
    positions
}
