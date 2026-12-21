use std::collections::BTreeMap;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc;
use std::time::{Duration, Instant};

use rand::SeedableRng;
use rand_pcg::Pcg64;
use serde::Serialize;
use splendor_bots::{Bot, choose};
use splendor_engine::{CardId, Game};

/// Weak bots can trade tokens forever. Longer games are split equally between the players.
pub const MAX_ROUNDS: u16 = 200;

pub struct Outcome {
    /// Share of the win for each seat.
    pub rewards: Vec<f32>,
    pub rounds: u16,
    pub is_finished: bool,
    /// Time spent and moves made by each seat.
    pub effort: Vec<(Duration, u32)>,
}

pub fn new_game(players: usize, seed: u64) -> (Game, Pcg64) {
    let mut rng = Pcg64::seed_from_u64(seed);
    let game = Game::new(players, &mut rng).expect("2 to 4 players are given");
    (game, rng)
}

/// Cards on the table by level, and nobles.
#[derive(Serialize)]
pub struct Start {
    table: Vec<Vec<usize>>,
    nobles: Vec<usize>,
}

pub fn start_of(game: &Game) -> Start {
    let row = |row: &[Option<CardId>; 4]| row.iter().flatten().map(|id| id.index()).collect();
    Start {
        table: game.table().iter().map(row).collect(),
        nobles: game
            .nobles()
            .iter()
            .flatten()
            .map(|id| id.index())
            .collect(),
    }
}

pub fn is_running(game: &Game) -> bool {
    !game.is_over() && game.round() < MAX_ROUNDS
}

pub fn rewards(game: &Game) -> Vec<f32> {
    let players = game.players().len();
    let split = || vec![1.0 / players as f32; players];
    game.rewards()
        .map_or_else(split, |rewards| rewards.to_vec())
}

/// Plays one game; `bots` are in seat order.
pub fn play(bots: &mut [Box<dyn Bot + Send + Sync>], seed: u64) -> Outcome {
    let (mut game, mut rng) = new_game(bots.len(), seed);
    let mut effort = vec![(Duration::ZERO, 0); bots.len()];
    while is_running(&game) {
        let seat = game.current_player();
        let start = Instant::now();
        let mv = choose(bots[seat].as_mut(), &game).expect("an unfinished game has a legal move");
        effort[seat].0 += start.elapsed();
        effort[seat].1 += 1;
        game.play_and_reveal(mv, &mut rng)
            .expect("bots play legal moves");
    }
    Outcome {
        rewards: rewards(&game),
        rounds: game.round(),
        is_finished: game.is_over(),
        effort,
    }
}

/// Runs `job` for every index and passes the results to `collect` in order.
pub fn run_in_order<T: Send>(
    threads: usize,
    count: usize,
    job: impl Fn(usize) -> T + Sync,
    mut collect: impl FnMut(T),
) {
    let next = AtomicUsize::new(0);
    let (sender, receiver) = mpsc::channel();
    std::thread::scope(|scope| {
        for _ in 0..threads.max(1) {
            let sender = sender.clone();
            let (next, job) = (&next, &job);
            scope.spawn(move || {
                loop {
                    let index = next.fetch_add(1, Ordering::Relaxed);
                    if index >= count || sender.send((index, job(index))).is_err() {
                        break;
                    }
                }
            });
        }
        drop(sender);

        let mut waiting = BTreeMap::new();
        let mut expected = 0;
        for (index, result) in receiver {
            waiting.insert(index, result);
            while let Some(result) = waiting.remove(&expected) {
                collect(result);
                expected += 1;
            }
        }
    });
}

/// Physical cores, because search bots gain little from sharing one.
pub fn default_threads() -> usize {
    std::thread::available_parallelism().map_or(1, |n| n.get().div_ceil(2))
}
