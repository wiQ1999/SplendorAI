use std::collections::BTreeMap;
use std::path::PathBuf;

use clap::Args;
use serde::Serialize;
use splendor_bots::encoding::legal_actions;
use splendor_bots::{BotSpec, Evaluator, choose};
use splendor_engine::{
    CardId, CardSet, GOLD, Game, NobleId, Phase, Player, PlayerPosition, Position,
};

use crate::match_play::{is_running, new_game, run_in_order};

/// Asks a network how the chance to win grows when the player to move gets something for free:
/// a card, a token or a noble. Positions come from games of the same network.
#[derive(Args)]
pub struct Options {
    /// A network file.
    #[arg(long)]
    network: String,
    #[arg(long)]
    games: usize,
    #[arg(long, value_delimiter = ',', default_value = "2,3,4")]
    players: Vec<usize>,
    /// Rounds after which positions are examined.
    #[arg(long, value_delimiter = ',', default_value = "2,8,14")]
    rounds: Vec<u16>,
    #[arg(long, default_value_t = 0)]
    seed: u64,
    #[arg(long, default_value_t = 12)]
    threads: usize,
    #[arg(long)]
    out: PathBuf,
}

/// Players, round and the name of the gift.
type Case = (usize, u16, String);

#[derive(Serialize)]
struct Gain {
    players: usize,
    round: u16,
    gift: String,
    /// Average growth of the chance to win, from 0 to 1.
    gain: f64,
    margin: f64,
    positions: usize,
}

pub fn run(options: &Options) -> Result<(), Box<dyn std::error::Error>> {
    let evaluator = BotSpec::evaluator(&options.network)?;
    let player: BotSpec = format!("policy,{}", options.network).parse()?;
    let mut gains: BTreeMap<Case, Vec<f64>> = BTreeMap::new();
    run_in_order(
        options.threads,
        options.games,
        |index| {
            let players = options.players[index % options.players.len()];
            let seed = options.seed + index as u64;
            examine_game(options, &player, &*evaluator, players, seed)
        },
        |found| {
            for (case, gain) in found {
                gains.entry(case).or_default().push(gain);
            }
        },
    );
    let report: Vec<Gain> = gains
        .into_iter()
        .map(|((players, round, gift), values)| {
            let count = values.len() as f64;
            let gain = values.iter().sum::<f64>() / count;
            let spread = values
                .iter()
                .map(|value| (value - gain).powi(2))
                .sum::<f64>();
            Gain {
                players,
                round,
                gift,
                gain,
                margin: 1.96 * spread.sqrt() / count,
                positions: values.len(),
            }
        })
        .collect();
    std::fs::write(&options.out, serde_json::to_string_pretty(&report)? + "\n")?;
    println!("{} cases", report.len());
    Ok(())
}

fn examine_game(
    options: &Options,
    player: &BotSpec,
    evaluator: &dyn Evaluator,
    players: usize,
    seed: u64,
) -> Vec<(Case, f64)> {
    let (mut game, mut rng) = new_game(players, seed);
    let mut bot = player.create(seed);
    // Each player is examined in some games, because the order of turns matters.
    let observer = (seed as usize / options.players.len()) % players;
    let mut found = Vec::new();
    while is_running(&game) {
        let is_examined = options.rounds.contains(&game.round())
            && game.current_player() == observer
            && game.phase() == Phase::Action;
        if is_examined {
            let round = game.round();
            let gains = examine(&game, evaluator);
            found.extend(gains.map(|(gift, gain)| ((players, round, gift), gain)));
        }
        let mv = choose(bot.as_mut(), &game).expect("an unfinished game has a legal move");
        game.play_and_reveal(mv, &mut rng)
            .expect("bots play legal moves");
    }
    found
}

fn examine(game: &Game, evaluator: &dyn Evaluator) -> impl Iterator<Item = (String, f64)> {
    let seat = game.current_player();
    let chance = move |position: Position| {
        let game = Game::from_position(position).ok()?;
        let view = game.view(seat);
        let evaluation = evaluator.evaluate(&view, &legal_actions(&view));
        Some(f64::from(evaluation.chances[seat]))
    };
    let before = chance(position_of(game));
    gifts(game).filter_map(move |(name, gift)| {
        let mut position = position_of(game);
        gift.give(&mut position.players[seat]);
        Some((name, chance(position)? - before?))
    })
}

enum Gift {
    Card(CardId),
    Token(usize),
}

impl Gift {
    fn give(&self, player: &mut PlayerPosition) {
        match *self {
            Gift::Card(id) => player.cards.push(id),
            Gift::Token(token) => player.tokens[token] += 1,
        }
    }
}

/// Cards that nobody has seen and tokens left in the bank.
fn gifts(game: &Game) -> impl Iterator<Item = (String, Gift)> {
    let mut unseen = CardSet::ALL;
    let on_table = game.table().iter().flatten().flatten();
    let held = game.players().iter().flat_map(|player| {
        let reserved = player.reserved.iter().filter_map(|r| r.card);
        player.cards.iter().chain(reserved)
    });
    for id in on_table.copied().chain(held) {
        unseen.remove(id);
    }
    let cards: Vec<CardId> = unseen.iter().collect();
    let player = &game.players()[game.current_player()];
    let has_room = player.token_count() < Player::MAX_TOKENS;
    let tokens = (0..=GOLD).filter(move |&token| has_room && game.bank()[token] > 0);
    let cards = cards
        .into_iter()
        .map(|id| (format!("card {}", id.index()), Gift::Card(id)));
    cards.chain(tokens.map(|token| (format!("token {token}"), Gift::Token(token))))
}

fn position_of(game: &Game) -> Position {
    let player = |player: &Player| PlayerPosition {
        tokens: player.tokens,
        cards: player.cards.iter().collect(),
        covered: Vec::new(),
        reserved: player.reserved.to_vec(),
        nobles: player.nobles.to_vec(),
    };
    let nobles: Vec<NobleId> = game.nobles().iter().flatten().copied().collect();
    Position {
        players: game.players().iter().map(player).collect(),
        table: *game.table(),
        nobles,
        current_player: game.current_player(),
        round: game.round(),
    }
}
