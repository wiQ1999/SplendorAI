use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::PathBuf;

use clap::Args;
use rand::RngExt;
use serde::Serialize;
use splendor_bots::choices::{CHOICE_NAMES, describe_choice};
use splendor_bots::{BotSpec, Budget, Evaluator, MoveStats, SearchSettings, choose, search};
use splendor_engine::{CardId, Game, Move};

use crate::match_play::{
    Start, default_threads, is_running, new_game, rewards, run_in_order, start_of,
};

/// Records games of the strongest bot against itself, to find out how it plays.
///
/// `--games-out` gets one JSON object per game. `--choices-out` gets every move that was
/// possible, as `f32`: the number of the decision, the features of the move, the share of visits
/// it got and the chance to win with it, or -1 if the search did not try it. The names of the
/// features are printed as the last line.
#[derive(Args)]
pub struct Options {
    /// A network file, or `evolved` for the evolved heuristic.
    #[arg(long)]
    evaluator: String,
    #[arg(long)]
    games: usize,
    #[arg(long, value_delimiter = ',', default_value = "2,3,4")]
    players: Vec<usize>,
    /// A weaker bot that makes the moves in half of the seats, while the strongest one only says
    /// what it would do. This shows what to do in positions to which the weaker bot leads.
    #[arg(long)]
    pupil: Option<BotSpec>,
    #[arg(long, default_value_t = 400)]
    iterations: u32,
    #[arg(long, default_value_t = 0)]
    seed: u64,
    #[arg(long, default_value_t = default_threads())]
    threads: usize,
    #[arg(long)]
    games_out: PathBuf,
    #[arg(long)]
    choices_out: PathBuf,
}

#[derive(Serialize)]
struct Story {
    players: usize,
    seed: u64,
    start: Start,
    rounds: u16,
    finished: bool,
    rewards: Vec<f32>,
    ends: Vec<End>,
    turns: Vec<Turn>,
}

/// What a player has at the end.
#[derive(Serialize)]
struct End {
    points: u8,
    cards: Vec<usize>,
    nobles: Vec<usize>,
    reserved: usize,
    tokens: u8,
}

#[derive(Serialize)]
struct Turn {
    round: u16,
    seat: usize,
    #[serde(rename = "move")]
    mv: String,
    /// The card bought or reserved, unless it was drawn from a deck.
    card: Option<usize>,
    /// Tokens held after the move.
    tokens: u8,
    /// Chance to win before the move, as the search sees it.
    chance: Option<f32>,
}

struct Played {
    story: Story,
    /// Features, shares of visits and chances for each possible move of each decision.
    decisions: Vec<Vec<f32>>,
}

pub fn run(options: &Options) -> Result<(), Box<dyn std::error::Error>> {
    let evaluator = BotSpec::evaluator(&options.evaluator)?;
    let mut games = BufWriter::new(File::create(&options.games_out)?);
    let mut choices = BufWriter::new(File::create(&options.choices_out)?);
    let mut written = Ok(());
    let (mut done, mut decisions) = (0, 0);
    let mut write = |played: Played| -> Result<(), Box<dyn std::error::Error>> {
        writeln!(games, "{}", serde_json::to_string(&played.story)?)?;
        for decision in played.decisions {
            for record in decision.chunks(CHOICE_NAMES.len() + 2) {
                choices.write_all(&(decisions as f32).to_le_bytes())?;
                for value in record {
                    choices.write_all(&value.to_le_bytes())?;
                }
            }
            decisions += 1;
        }
        done += 1;
        if done % 500 == 0 {
            eprintln!("{done} of {} games", options.games);
        }
        Ok(())
    };
    run_in_order(
        options.threads,
        options.games,
        |index| {
            let players = options.players[index % options.players.len()];
            play_game(options, &*evaluator, players, options.seed + index as u64)
        },
        |played| {
            if written.is_ok() {
                written = write(played);
            }
        },
    );
    written?;
    games.flush()?;
    choices.flush()?;
    println!("{}", CHOICE_NAMES.join(","));
    Ok(())
}

fn play_game(options: &Options, evaluator: &dyn Evaluator, players: usize, seed: u64) -> Played {
    let (mut game, mut rng) = new_game(players, seed);
    let mut pupils: Vec<_> = (0..players)
        .map(|seat| {
            let pupil = options.pupil.as_ref().filter(|_| rng.random_bool(0.5));
            pupil.map(|bot| bot.create(seed ^ (seat as u64) << 60))
        })
        .collect();
    let start = start_of(&game);
    let mut turns = Vec::new();
    let mut decisions = Vec::new();
    while is_running(&game) {
        let seat = game.current_player();
        let round = game.round();
        let legal = game.legal_moves();
        let (mv, chance) = if let [only] = legal[..] {
            (only, None)
        } else {
            let view = game.view(seat);
            let budget = Budget::Iterations(options.iterations);
            let result = search(
                &view,
                evaluator,
                SearchSettings::default(),
                budget,
                &mut rng,
            );
            let total: u32 = result.moves.iter().map(|stats| stats.visits).sum();
            let records = result.moves.iter().flat_map(|stats| {
                let share = stats.visits as f32 / total.max(1) as f32;
                describe_choice(&view, stats.action.mv)
                    .into_iter()
                    .chain([share, chance_of(stats)])
            });
            decisions.push(records.collect());
            let best = result.moves.iter().max_by_key(|stats| stats.visits);
            let best = best.expect("there is a legal move").action.mv;
            let mv = match &mut pupils[seat] {
                Some(pupil) => choose(pupil.as_mut(), &game).expect("there is a legal move"),
                None => best,
            };
            (mv, Some(result.chances[seat]))
        };
        let card = card_of(&game, mv);
        game.play_and_reveal(mv, &mut rng)
            .expect("the search returns legal moves");
        turns.push(Turn {
            round,
            seat,
            mv: mv.to_string(),
            card: card.map(CardId::index),
            tokens: game.players()[seat].token_count(),
            chance,
        });
    }

    let ends = game.players().iter().map(|player| End {
        points: player.points,
        cards: player.cards.iter().map(CardId::index).collect(),
        nobles: player.nobles.iter().map(|id| id.index()).collect(),
        reserved: player.reserved.len(),
        tokens: player.token_count(),
    });
    Played {
        story: Story {
            players,
            seed,
            start,
            rounds: game.round(),
            finished: game.is_over(),
            rewards: rewards(&game),
            ends: ends.collect(),
            turns,
        },
        decisions,
    }
}

fn chance_of(stats: &MoveStats) -> f32 {
    match stats.visits {
        0 => -1.0,
        visits => stats.value / visits as f32,
    }
}

fn card_of(game: &Game, mv: Move) -> Option<CardId> {
    match mv {
        Move::BuyTable { tier, slot } | Move::ReserveTable { tier, slot } => {
            game.table()[tier as usize - 1][slot as usize]
        }
        Move::BuyReserved { index } => {
            game.players()[game.current_player()].reserved[index as usize].card
        }
        _ => None,
    }
}
