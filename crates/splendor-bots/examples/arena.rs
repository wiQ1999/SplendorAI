//! Plays bots against each other from rotating seats:
//! `cargo run --release --example arena -- <games> <bot> <bot> [<bot> <bot>]`
//! where a bot is `random`, `greedy` or `mcts:<iterations>`.

use std::sync::Mutex;
use std::sync::atomic::{AtomicU64, Ordering};

use rand::SeedableRng;
use rand_pcg::Pcg64;
use splendor_bots::{Bot, Budget, Greedy, Mcts, Random, Weights, choose};
use splendor_engine::Game;

const MAX_MOVES: u32 = 5_000;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let games: u64 = args[0]
        .parse()
        .expect("the first argument is a number of games");
    let names = &args[1..];
    let next = AtomicU64::new(0);
    let totals = Mutex::new((vec![0.0f64; names.len()], 0u64, 0u64));

    std::thread::scope(|scope| {
        for _ in 0..std::thread::available_parallelism().map_or(1, |n| n.get() / 2) {
            scope.spawn(|| {
                loop {
                    let seed = next.fetch_add(1, Ordering::Relaxed);
                    if seed >= games {
                        break;
                    }
                    let result = play(names, seed);
                    let mut totals = totals.lock().expect("no worker panics");
                    match result {
                        Some((rewards, rounds)) => {
                            rewards
                                .iter()
                                .zip(&mut totals.0)
                                .for_each(|(r, sum)| *sum += r);
                            totals.1 += rounds;
                        }
                        None => totals.2 += 1,
                    }
                }
            });
        }
    });

    let (wins, rounds, unfinished) = totals.into_inner().expect("no worker panics");
    let finished = (games - unfinished) as f64;
    for (name, total) in names.iter().zip(wins) {
        let rate = total / finished;
        let margin = 1.96 * (rate * (1.0 - rate) / finished).sqrt();
        println!("{name}: {:.1}% ± {:.1}", rate * 100.0, margin * 100.0);
    }
    println!(
        "{:.1} rounds per game, {unfinished} unfinished",
        rounds as f64 / finished
    );
}

/// Rewards in the order of `names`, or `None` if the game drags on.
fn play(names: &[String], seed: u64) -> Option<(Vec<f64>, u64)> {
    let players = names.len();
    let mut rng = Pcg64::seed_from_u64(seed);
    let mut game = Game::new(players, &mut rng).expect("2 to 4 bots are given");
    let mut bots: Vec<_> = names.iter().map(|name| create(name, seed)).collect();
    let bot_at = |seat: usize| (seat + seed as usize) % players;
    for _ in 0..MAX_MOVES {
        let bot = &mut bots[bot_at(game.current_player())];
        let Some(mv) = choose(bot.as_mut(), &game) else {
            break;
        };
        game.play_and_reveal(mv, &mut rng)
            .expect("bots play legal moves");
    }
    let rewards = game.rewards()?;
    let mut by_bot = vec![0.0; players];
    for (seat, &reward) in rewards.iter().enumerate() {
        by_bot[bot_at(seat)] = f64::from(reward);
    }
    Some((by_bot, u64::from(game.round())))
}

fn create(name: &str, seed: u64) -> Box<dyn Bot> {
    match name.split_once(':') {
        None if name == "random" => Box::new(Random::new(seed)),
        None if name == "greedy" => Box::new(Greedy::new(Weights::default(), seed)),
        Some(("mcts", iterations)) => {
            let iterations = iterations.parse().expect("iterations are a number");
            Box::new(Mcts::new(Budget::Iterations(iterations), 1, seed))
        }
        _ => panic!("unknown bot: {name}"),
    }
}
