use std::cmp::Reverse;

use splendor_engine::{CardId, Game, Move, NobleId, Phase, Player};

const WINNING_POINTS: u8 = 15;
const MAX_UNLOCKED: usize = 2;

/// A fact about what a move changes. Facts do not depend on the bot that suggested the move.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Effect {
    /// Reaches the score that ends the game.
    Finishes,
    Points(u8),
    Noble(NobleId),
    /// The closest noble that the new card brings nearer, and how many cards it still needs.
    NobleProgress {
        noble: NobleId,
        missing: u8,
    },
    /// A card that becomes affordable.
    Unlocks(CardId),
    /// Takes a card that an opponent could buy now.
    Denies {
        seat: usize,
    },
}

/// Consequences of a legal move, seen by the current player.
pub fn effects(view: &Game, mv: Move) -> Vec<Effect> {
    let seat = view.current_player();
    let before = &view.players()[seat];
    let mut next = view.clone();
    next.play_unchecked(mv);
    // Nobles come only after a new card is revealed. Which one it is does not matter here.
    if let Some(any) = next.possible_reveals().iter().next() {
        next.reveal(any).expect("the card is possible");
    }
    let after = &next.players()[seat];

    let mut effects = Vec::new();
    if before.points < WINNING_POINTS && after.points >= WINNING_POINTS {
        effects.push(Effect::Finishes);
    }
    let new_nobles = &after.nobles[before.nobles.len()..];
    let noble_points = splendor_engine::Noble::POINTS * new_nobles.len() as u8;
    let card_points = after.points - before.points - noble_points;
    if card_points > 0 {
        effects.push(Effect::Points(card_points));
    }
    effects.extend(new_nobles.iter().map(|&id| Effect::Noble(id)));
    effects.extend(noble_progress(&next, before, after));
    if next.phase() != Phase::ReturnTokens {
        effects.extend(unlocked(view, before, after));
    }
    effects.extend(denied(view, mv));
    effects
}

fn noble_progress(next: &Game, before: &Player, after: &Player) -> Option<Effect> {
    let missing = |player: &Player, id: NobleId| -> u8 {
        let needs = id.noble().requirement.iter().zip(&player.bonuses);
        needs.map(|(need, have)| need.saturating_sub(*have)).sum()
    };
    next.nobles()
        .iter()
        .flatten()
        .map(|&id| (id, missing(after, id)))
        .filter(|&(id, left)| left > 0 && left < missing(before, id))
        .min_by_key(|&(_, left)| left)
        .map(|(noble, missing)| Effect::NobleProgress { noble, missing })
}

/// The most valuable cards that the player can buy after the move but could not before.
fn unlocked(view: &Game, before: &Player, after: &Player) -> Vec<Effect> {
    let on_table = view.table().iter().flatten().flatten().copied();
    let in_hand = before.reserved.iter().filter_map(|r| r.card);
    let affords = |player: &Player, id: CardId| player.default_payment(id.card()).is_some();
    let mut cards: Vec<CardId> = on_table
        .chain(in_hand)
        .filter(|&id| affords(after, id) && !affords(before, id) && !after.cards.contains(id))
        .collect();
    cards.sort_by_key(|id| Reverse(id.card().points));
    cards.truncate(MAX_UNLOCKED);
    cards.into_iter().map(Effect::Unlocks).collect()
}

fn denied(view: &Game, mv: Move) -> Option<Effect> {
    let (Move::BuyTable { tier, slot } | Move::ReserveTable { tier, slot }) = mv else {
        return None;
    };
    let card = view.table()[tier as usize - 1][slot as usize]?.card();
    let players = view.players().iter().enumerate();
    players
        .filter(|&(seat, _)| seat != view.current_player())
        .find(|(_, player)| player.default_payment(card).is_some())
        .map(|(seat, _)| Effect::Denies { seat })
}
