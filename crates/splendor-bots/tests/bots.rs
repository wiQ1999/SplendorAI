use std::time::{Duration, Instant};

use rand::SeedableRng;
use rand_pcg::Pcg64;
use splendor_bots::{Bot, Budget, Greedy, Mcts, Planner, Random, Weights, choose};
use splendor_engine::Game;

fn greedy(seed: u64) -> Box<dyn Bot> {
    Box::new(Greedy::new(Weights::default(), seed))
}

fn mcts(iterations: u32, seed: u64) -> Box<dyn Bot> {
    Box::new(Mcts::new(Budget::Iterations(iterations), 1, seed))
}

/// Share of wins of the first bot over games played from alternating seats.
fn win_rate(first: &mut dyn Bot, second: &mut dyn Bot, games: u64) -> f32 {
    let mut total = 0.0;
    for seed in 0..games {
        let mut rng = Pcg64::seed_from_u64(seed);
        let mut game = Game::new(2, &mut rng).unwrap();
        let seat = (seed % 2) as usize;
        for _ in 0..2_000 {
            let bot: &mut dyn Bot = if game.current_player() == seat {
                first
            } else {
                second
            };
            let Some(mv) = choose(bot, &game) else { break };
            game.play_and_reveal(mv, &mut rng).unwrap();
        }
        total += game.rewards().map_or(0.0, |rewards| rewards[seat]);
    }
    total / games as f32
}

#[test]
fn every_bot_ranks_exactly_the_legal_moves() {
    for players in 2..=4 {
        let mut rng = Pcg64::seed_from_u64(1);
        let mut game = Game::new(players, &mut rng).unwrap();
        let plan = Box::new(Planner::new(None, 0));
        let mut bots = [Box::new(Random::new(0)), greedy(0), mcts(40, 0), plan];
        for turn in 0..60 {
            let view = game.view(game.current_player());
            let legal = game.legal_moves();
            for bot in &mut bots {
                let ranked = bot.rank(&view);
                assert_eq!(ranked.len(), legal.len());
                assert!(ranked.iter().all(|r| legal.contains(&r.mv)));
            }
            let Some(mv) = choose(bots[turn % 4].as_mut(), &game) else {
                break;
            };
            game.play_and_reveal(mv, &mut rng).unwrap();
        }
    }
}

#[test]
fn greedy_beats_random() {
    assert!(win_rate(greedy(1).as_mut(), &mut Random::new(2), 60) > 0.95);
}

#[test]
fn mcts_beats_greedy() {
    assert!(win_rate(mcts(600, 1).as_mut(), greedy(2).as_mut(), 20) > 0.5);
}

#[test]
fn mcts_is_repeatable_with_an_iteration_budget() {
    let mut rng = Pcg64::seed_from_u64(4);
    let game = Game::new(3, &mut rng).unwrap();
    assert_eq!(mcts(200, 9).rank(&game), mcts(200, 9).rank(&game));
}

#[test]
fn mcts_respects_its_time_budget() {
    let mut rng = Pcg64::seed_from_u64(4);
    let game = Game::new(4, &mut rng).unwrap();
    let start = Instant::now();
    Mcts::new(Budget::Time(Duration::from_millis(100)), 2, 0).rank(&game);
    assert!(start.elapsed() < Duration::from_millis(600));
}
