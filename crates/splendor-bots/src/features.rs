//! Numbers that describe a position in terms a person would use, for tree-based models.

use splendor_engine::{Card, Game, Player};

use crate::encoding::SEATS;
use crate::heuristic::{missing_bonuses, missing_tokens};

const PLAYER_NAMES: [&str; 27] = [
    "points",
    "cards",
    "reserved",
    "tokens",
    "token_colors",
    "gold",
    "gems_d",
    "gems_s",
    "gems_e",
    "gems_r",
    "gems_o",
    "bonus_d",
    "bonus_s",
    "bonus_e",
    "bonus_r",
    "bonus_o",
    "bonus_colors",
    "noble_distance",
    "second_noble_distance",
    "affordable",
    "affordable_points",
    "points_within_2",
    "points_within_4",
    "distance_to_points",
    "distance_to_4_points",
    "average_distance",
    "demand_covered",
];
const GAME_NAMES: [&str; 12] = [
    "players",
    "round",
    "is_last_round",
    "turns_until_move",
    "points_lead",
    "cards_lead",
    "bank_gems",
    "bank_gold",
    "bank_lowest",
    "table_points",
    "nobles_left",
    "seat",
];

pub const NUMBERS: usize = GAME_NAMES.len() + SEATS * PLAYER_NAMES.len();
/// Stands for features of players who are not in the game.
pub const ABSENT: f32 = -1.0;

/// Names in the order of the values returned by `describe`.
pub fn feature_names() -> Vec<String> {
    let game = GAME_NAMES.iter().map(ToString::to_string);
    let owners = ["own", "next", "third", "fourth"].into_iter();
    let players = owners.flat_map(|owner| {
        let names = PLAYER_NAMES.iter();
        names.map(move |name| format!("{owner}_{name}"))
    });
    game.chain(players).collect()
}

/// Describes a position from the side of `observer`, who need not be the player to move.
pub fn describe(game: &Game, observer: usize) -> [f32; NUMBERS] {
    let seats = game.players().len();
    let me = &game.players()[observer];
    let opponents = || {
        let others = game.players().iter().enumerate();
        others.filter(|&(seat, _)| seat != observer).map(|(_, p)| p)
    };
    let lead = |of: fn(&Player) -> f32| of(me) - opponents().map(of).fold(0.0, f32::max);
    let gems = &game.bank()[..5];
    let table = || game.table().iter().flatten().flatten().map(|id| id.card());

    let mut values = [ABSENT; NUMBERS];
    let (about_game, about_players) = values.split_at_mut(GAME_NAMES.len());
    about_game.copy_from_slice(&[
        seats as f32,
        f32::from(game.round()),
        f32::from(u8::from(game.is_last_round())),
        ((observer + seats - game.current_player()) % seats) as f32,
        lead(|p| f32::from(p.points)),
        lead(|p| p.cards.len() as f32),
        f32::from(gems.iter().sum::<u8>()),
        f32::from(game.bank()[5]),
        f32::from(gems.iter().copied().min().unwrap_or(0)),
        table().map(|card| f32::from(card.points)).sum(),
        game.nobles().iter().flatten().count() as f32,
        observer as f32,
    ]);
    let (blocks, _) = about_players.as_chunks_mut::<{ PLAYER_NAMES.len() }>();
    for (offset, block) in blocks.iter_mut().enumerate().take(seats) {
        let player = &game.players()[(observer + offset) % seats];
        block.copy_from_slice(&describe_player(game, player, offset == 0));
    }
    values
}

fn describe_player(game: &Game, player: &Player, is_observer: bool) -> [f32; PLAYER_NAMES.len()] {
    let on_table = game.table().iter().flatten().flatten();
    let visible = player.reserved.iter().filter(|r| is_observer || !r.hidden);
    let in_hand = visible.filter_map(|r| r.card.as_ref());
    let cards: Vec<(&Card, u8)> = on_table
        .chain(in_hand)
        .map(|id| (id.card(), missing_tokens(player, id.card())))
        .collect();
    let points_within = |limit: u8| {
        let close = cards.iter().filter(|(_, missing)| *missing <= limit);
        close.map(|(card, _)| card.points).max().unwrap_or(0)
    };
    let distance_to = |points: u8| {
        let worthy = cards.iter().filter(|(card, _)| card.points >= points);
        worthy.map(|&(_, missing)| missing).min().unwrap_or(15)
    };
    let distances = cards.iter().map(|&(_, missing)| f32::from(missing));
    let demand = |color: usize| {
        cards
            .iter()
            .map(move |(card, _)| f32::from(card.cost[color]))
    };
    let covered = (0..5).map(|color| {
        let owned = f32::from(player.bonuses[color]);
        demand(color).map(|cost| cost.min(owned)).sum::<f32>()
    });

    let mut nobles: Vec<u8> = game
        .nobles()
        .iter()
        .flatten()
        .map(|id| missing_bonuses(player, id.noble()))
        .collect();
    nobles.sort_unstable();
    let noble = |i: usize| f32::from(nobles.get(i).copied().unwrap_or(12));
    let kinds = |counts: &[u8]| counts.iter().filter(|&&n| n > 0).count() as f32;
    let gem = |i: usize| f32::from(player.tokens[i]);
    let bonus = |i: usize| f32::from(player.bonuses[i]);

    [
        f32::from(player.points),
        player.cards.len() as f32,
        player.reserved.len() as f32,
        f32::from(player.token_count()),
        kinds(&player.tokens[..5]),
        gem(5),
        gem(0),
        gem(1),
        gem(2),
        gem(3),
        gem(4),
        bonus(0),
        bonus(1),
        bonus(2),
        bonus(3),
        bonus(4),
        kinds(&player.bonuses),
        noble(0),
        noble(1),
        cards.iter().filter(|(_, missing)| *missing == 0).count() as f32,
        f32::from(points_within(0)),
        f32::from(points_within(2)),
        f32::from(points_within(4)),
        f32::from(distance_to(1)),
        f32::from(distance_to(4)),
        distances.sum::<f32>() / cards.len().max(1) as f32,
        covered.sum(),
    ]
}
