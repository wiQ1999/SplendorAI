use std::path::PathBuf;
use std::process::Command;
use std::time::Duration;

use clap::Args;
use rand::SeedableRng;
use rand::seq::{IndexedRandom, SliceRandom};
use rand_pcg::Pcg64;
use serde::Serialize;
use splendor_bots::BotSpec;

use crate::match_play::{Outcome, default_threads, play, run_in_order};
use crate::rating::{Table, rate};

const RESAMPLES: usize = 200;
const ANCHOR_RATING: f64 = 1000.0;

/// Rates bots under identical conditions: shared deals and every bot in every seat.
#[derive(Args)]
pub struct Options {
    /// `<name>=<bot>`, for example `search=search,evolved,400`. Repeat for every bot.
    #[arg(long = "bot", required = true, value_parser = parse_entry)]
    bots: Vec<Entry>,
    #[arg(long, default_value_t = 2)]
    players: usize,
    /// Deals per pair of bots for 2 players, or in total for more players.
    #[arg(long, default_value_t = 50)]
    deals: usize,
    /// Name of the bot whose rating is set to 1000.
    #[arg(long, default_value = "greedy")]
    anchor: String,
    #[arg(long, default_value_t = 1)]
    seed: u64,
    #[arg(long, default_value_t = default_threads())]
    threads: usize,
    /// File for the full result, as JSON.
    #[arg(long)]
    out: Option<PathBuf>,
}

#[derive(Clone)]
struct Entry {
    name: String,
    text: String,
    spec: BotSpec,
}

fn parse_entry(text: &str) -> Result<Entry, String> {
    let (name, spec) = text.split_once('=').ok_or("expected <name>=<bot>")?;
    Ok(Entry {
        name: name.to_owned(),
        text: spec.to_owned(),
        spec: spec.parse().map_err(|error| format!("{spec}: {error}"))?,
    })
}

#[derive(Serialize)]
struct Report {
    players: usize,
    deals: usize,
    games: usize,
    seed: u64,
    threads: usize,
    code_version: String,
    unfinished: usize,
    average_rounds: f64,
    bots: Vec<BotReport>,
    /// `pairs[a][b]`: share of wins of `a` against `b`, only for 2 players.
    pairs: Option<Vec<Vec<Option<f64>>>>,
}

#[derive(Serialize)]
struct BotReport {
    name: String,
    bot: String,
    rating: f64,
    /// Half of the width of the 95% confidence interval.
    rating_margin: f64,
    games: usize,
    win_rate: f64,
    win_rate_margin: f64,
    milliseconds_per_move: f64,
}

pub fn run(options: &Options) -> Result<(), Box<dyn std::error::Error>> {
    let count = options.bots.len();
    if count < options.players || !(2..=4).contains(&options.players) {
        return Err("give 2 to 4 players and at least as many bots".into());
    }
    let anchor = options.bots.iter().position(|b| b.name == options.anchor);
    let anchor = anchor.ok_or("the anchor is not one of the bots")?;

    let deals = draw_deals(options);
    let mut outcomes: Vec<(Table, Outcome)> = Vec::new();
    let total = deals.len() * options.players;
    run_in_order(
        options.threads,
        total,
        |job| {
            let deal = &deals[job / options.players];
            let mut bots = deal.bots.clone();
            bots.rotate_left(job % options.players);
            play_table(options, bots, deal.seed)
        },
        |result| {
            outcomes.push(result);
            if outcomes.len().is_multiple_of(500) {
                eprintln!("{} of {total} games", outcomes.len());
            }
        },
    );

    let report = summarize(options, anchor, &outcomes);
    print(&report);
    if let Some(path) = &options.out {
        std::fs::write(path, serde_json::to_string_pretty(&report)? + "\n")?;
    }
    Ok(())
}

struct Deal {
    bots: Vec<usize>,
    seed: u64,
}

fn draw_deals(options: &Options) -> Vec<Deal> {
    let count = options.bots.len();
    let seeds = (0..options.deals as u64).map(|i| options.seed * 1_000_000 + i);
    if options.players == 2 {
        let pairs = (0..count).flat_map(|a| (a + 1..count).map(move |b| vec![a, b]));
        let deals = |bots: Vec<usize>| {
            seeds.clone().map(move |seed| Deal {
                bots: bots.clone(),
                seed,
            })
        };
        return pairs.flat_map(deals).collect();
    }
    let everyone: Vec<usize> = (0..count).collect();
    let mut rng = Pcg64::seed_from_u64(options.seed);
    seeds
        .map(|seed| {
            let drawn = everyone.sample(&mut rng, options.players).copied();
            let mut bots: Vec<usize> = drawn.collect();
            bots.shuffle(&mut rng);
            Deal { bots, seed }
        })
        .collect()
}

fn play_table(options: &Options, bots: Vec<usize>, seed: u64) -> (Table, Outcome) {
    let create = |(seat, &bot): (usize, &usize)| {
        let bot_seed = seed.wrapping_mul(31) ^ (seat as u64) << 48;
        options.bots[bot].spec.create(bot_seed)
    };
    let mut seated: Vec<_> = bots.iter().enumerate().map(create).collect();
    let outcome = play(&mut seated, seed);
    let rewards = outcome.rewards.clone();
    (Table { bots, rewards }, outcome)
}

fn summarize(options: &Options, anchor: usize, outcomes: &[(Table, Outcome)]) -> Report {
    let count = options.bots.len();
    let tables = || outcomes.iter().map(|(table, _)| table);
    let ratings = rate(tables(), count, anchor, ANCHOR_RATING);
    let margins = rating_margins(options, anchor, outcomes);
    let rounds: usize = outcomes.iter().map(|(_, o)| usize::from(o.rounds)).sum();

    let bots = options.bots.iter().enumerate().map(|(id, entry)| {
        let (mut games, mut wins, mut time, mut moves) = (0, 0.0, Duration::ZERO, 0);
        for (table, outcome) in outcomes {
            let seats = table.bots.iter().enumerate();
            for (seat, _) in seats.filter(|&(_, &bot)| bot == id) {
                games += 1;
                wins += f64::from(table.rewards[seat]);
                time += outcome.effort[seat].0;
                moves += outcome.effort[seat].1;
            }
        }
        let win_rate = wins / games.max(1) as f64;
        let variance = win_rate * (1.0 - win_rate) / games.max(1) as f64;
        BotReport {
            name: entry.name.clone(),
            bot: entry.text.clone(),
            rating: ratings[id],
            rating_margin: margins[id],
            games,
            win_rate,
            win_rate_margin: 1.96 * variance.sqrt(),
            milliseconds_per_move: time.as_secs_f64() * 1000.0 / f64::from(moves.max(1)),
        }
    });

    Report {
        players: options.players,
        deals: options.deals,
        games: outcomes.len(),
        seed: options.seed,
        threads: options.threads,
        code_version: code_version(),
        unfinished: outcomes.iter().filter(|(_, o)| !o.is_finished).count(),
        average_rounds: rounds as f64 / outcomes.len() as f64,
        bots: bots.collect(),
        pairs: (options.players == 2).then(|| pair_results(count, tables())),
    }
}

/// Repeats the rating on resampled deals. Games of one deal are drawn together, because the
/// cards they share make them similar.
fn rating_margins(options: &Options, anchor: usize, outcomes: &[(Table, Outcome)]) -> Vec<f64> {
    let count = options.bots.len();
    let deals: Vec<_> = outcomes.chunks(options.players).collect();
    let mut rng = Pcg64::seed_from_u64(options.seed);
    let samples: Vec<Vec<f64>> = (0..RESAMPLES)
        .map(|_| {
            let drawn: Vec<_> = (0..deals.len())
                .flat_map(|_| *deals.choose(&mut rng).expect("games were played"))
                .collect();
            let tables = drawn.iter().map(|(table, _)| table);
            rate(tables, count, anchor, ANCHOR_RATING)
        })
        .collect();
    (0..count)
        .map(|bot| {
            let mut ratings: Vec<f64> = samples.iter().map(|sample| sample[bot]).collect();
            ratings.sort_by(f64::total_cmp);
            let edge = RESAMPLES / 40;
            (ratings[RESAMPLES - 1 - edge] - ratings[edge]) / 2.0
        })
        .collect()
}

fn pair_results<'a>(
    count: usize,
    tables: impl Iterator<Item = &'a Table>,
) -> Vec<Vec<Option<f64>>> {
    let mut sums = vec![vec![(0.0, 0u32); count]; count];
    for table in tables {
        let [a, b] = table.bots[..] else { continue };
        for (bot, other, seat) in [(a, b, 0), (b, a, 1)] {
            sums[bot][other].0 += f64::from(table.rewards[seat]);
            sums[bot][other].1 += 1;
        }
    }
    let share = |(wins, games): (f64, u32)| (games > 0).then(|| wins / f64::from(games));
    let rows = sums.into_iter();
    rows.map(|row| row.into_iter().map(share).collect())
        .collect()
}

fn print(report: &Report) {
    println!(
        "{} players, {} games, {:.1} rounds on average, {} unfinished",
        report.players, report.games, report.average_rounds, report.unfinished
    );
    let mut bots: Vec<&BotReport> = report.bots.iter().collect();
    bots.sort_by(|a, b| b.rating.total_cmp(&a.rating));
    for bot in bots {
        println!(
            "{:<20} {:>6.0} ± {:<4.0} {:>5.1}% ± {:<4.1} {:>8.3} ms/move",
            bot.name,
            bot.rating,
            bot.rating_margin,
            bot.win_rate * 100.0,
            bot.win_rate_margin * 100.0,
            bot.milliseconds_per_move
        );
    }
}

fn code_version() -> String {
    let git = |args: &[&str]| {
        let output = Command::new("git").args(args).output().ok()?;
        let text = String::from_utf8(output.stdout).ok()?;
        output.status.success().then(|| text.trim().to_owned())
    };
    let Some(commit) = git(&["rev-parse", "--short", "HEAD"]) else {
        return "unknown".to_owned();
    };
    match git(&["status", "--porcelain", "--", "crates", "models"]).as_deref() {
        Some("") => commit,
        _ => format!("{commit} with uncommitted changes"),
    }
}
