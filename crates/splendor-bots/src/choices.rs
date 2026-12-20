//! Numbers that describe a move in terms a person can check at the table.

use splendor_engine::{Card, CardId, Game, Move, Phase, Player};

use crate::habit::bought_card;
use crate::heuristic::{missing_bonuses, missing_tokens};

/// Stands for a distance when there is no such card.
const OUT_OF_REACH: u8 = 15;
/// A card with at least this many points is worth saving for.
const VALUABLE: u8 = 3;

pub const CHOICE_NAMES: [&str; 24] = [
    "buys",
    "reserves",
    "points_gained",
    "points_of_card",
    "level",
    "tokens_spent",
    "same_color_owned",
    "cards_needing_gem",
    "nobles_nearer",
    "gold_taken",
    "gems_taken",
    "tokens_after",
    "cards_ready_after",
    "points_ready_after",
    "distance_to_any",
    "distance_to_valuable",
    "wins",
    "opponent_could_buy",
    "most_points_now",
    "own_points",
    "own_cards",
    "own_reserved",
    "highest_opponent",
    "players",
];
pub const CHOICE_NUMBERS: usize = CHOICE_NAMES.len();

/// Describes a legal move of the current player.
pub fn describe_choice(view: &Game, mv: Move) -> [f32; CHOICE_NUMBERS] {
    let seat = view.current_player();
    let before = &view.players()[seat];
    let mut next = view.clone();
    next.play_unchecked(mv);
    // Nobles come only after a new card is revealed. Which one it is does not matter here.
    let is_waiting = matches!(next.phase(), Phase::Reveal(_));
    let left = cards_in_reach(&next, seat);
    if let Some(any) = next.possible_reveals().iter().next().filter(|_| is_waiting) {
        next.reveal(any).expect("the card is possible");
    }
    let after = &next.players()[seat];

    let bought = bought_card(view, mv);
    let reserved = match mv {
        Move::ReserveTable { tier, slot } => view.table()[tier as usize - 1][slot as usize],
        _ => None,
    };
    let card = bought.or(reserved.map(CardId::card));
    let of_card = |value: fn(&Card) -> u8| card.map_or(0, value);
    let level = match mv {
        Move::ReserveDeck { tier } => tier,
        _ => of_card(|card| card.tier),
    };

    let gained = |i: usize| after.tokens[i].saturating_sub(before.tokens[i]);
    let spent = before.token_count().saturating_sub(after.token_count());
    let distances = || left.iter().map(|card| (card, missing_tokens(after, card)));
    let ready = || distances().filter(|(_, missing)| *missing == 0);
    let nearest = |points: u8| {
        let worthy = distances().filter(|(card, _)| card.points >= points);
        worthy
            .map(|(_, missing)| missing)
            .min()
            .unwrap_or(OUT_OF_REACH)
    };
    let nobles_nearer = || {
        let nobles = view.nobles().iter().flatten().map(|id| id.noble());
        nobles.filter(|n| missing_bonuses(after, n) < missing_bonuses(before, n))
    };
    let opponents = || {
        let players = view.players().iter().enumerate();
        players.filter(|&(other, _)| other != seat).map(|(_, p)| p)
    };
    let purchases = view.legal_moves();
    let purchases = purchases.iter().filter_map(|&mv| bought_card(view, mv));

    [
        u8::from(bought.is_some()),
        u8::from(matches!(
            mv,
            Move::ReserveTable { .. } | Move::ReserveDeck { .. }
        )),
        after.points - before.points,
        of_card(|card| card.points),
        level,
        if bought.is_some() { spent } else { 0 },
        card.map_or(0, |card| before.bonuses[card.bonus as usize]),
        card.map_or(0, |card| cards_needing(view, before, card)),
        nobles_nearer().count() as u8,
        gained(5),
        (0..5).map(gained).sum(),
        after.token_count(),
        ready().count() as u8,
        ready().map(|(card, _)| card.points).max().unwrap_or(0),
        nearest(0),
        nearest(VALUABLE),
        u8::from(after.points >= 15),
        u8::from(
            card.is_some_and(|card| {
                opponents().any(|player| player.default_payment(card).is_some())
            }),
        ),
        purchases.map(|card| card.points).max().unwrap_or(0),
        before.points,
        before.cards.len() as u8,
        before.reserved.len() as u8,
        opponents().map(|player| player.points).max().unwrap_or(0),
        view.players().len() as u8,
    ]
    .map(f32::from)
}

/// Cards that the player can buy now or later: on the table and reserved.
fn cards_in_reach(game: &Game, seat: usize) -> Vec<&'static Card> {
    let on_table = game.table().iter().flatten().flatten();
    let in_hand = game.players()[seat].reserved.iter();
    let in_hand = in_hand.filter_map(|reserved| reserved.card.as_ref());
    on_table.chain(in_hand).map(|id| id.card()).collect()
}

/// How many other cards in reach would cost less with the bonus of this one.
fn cards_needing(view: &Game, player: &Player, card: &Card) -> u8 {
    let color = card.bonus as usize;
    let cards = cards_in_reach(view, view.current_player());
    let others = cards.iter().filter(|other| !std::ptr::eq(**other, card));
    others
        .filter(|other| other.cost[color] > player.bonuses[color])
        .count() as u8
}
