use splendor_bots::{Effect, effects};
use splendor_engine::{CARDS, CardId, Game, NOBLES, NobleId, PlayerPosition, Position, Tokens};

const THREE_SAPPHIRES: usize = 0; // diamond bonus, no points

fn card(index: usize) -> CardId {
    CardId::new(index).unwrap()
}

fn noble(index: usize) -> NobleId {
    NobleId::new(index).unwrap()
}

fn cards_with_bonus(gem: usize, count: usize) -> Vec<CardId> {
    (4..CARDS.len())
        .filter(|&i| CARDS[i].bonus as usize == gem && CARDS[i].points == 0)
        .take(count)
        .map(card)
        .collect()
}

/// Two players; the first one holds the given tokens and cards.
fn game(tokens: Tokens, cards: Vec<CardId>, opponent: Tokens) -> Game {
    let first = PlayerPosition {
        tokens,
        cards,
        ..Default::default()
    };
    let second = PlayerPosition {
        tokens: opponent,
        ..Default::default()
    };
    let row = |start: usize| std::array::from_fn(|slot| Some(card(start + slot)));
    let position = Position {
        players: vec![first, second],
        table: [row(0), row(40), row(70)],
        nobles: vec![noble(0), noble(1), noble(9)],
        current_player: 0,
        round: 5,
    };
    Game::from_position(position).unwrap()
}

#[test]
fn taking_gems_reports_cards_that_become_affordable() {
    let game = game([0, 2, 0, 0, 0, 0], vec![], [0; 6]);
    let found = effects(&game, "take SER".parse().unwrap());
    assert!(found.contains(&Effect::Unlocks(card(THREE_SAPPHIRES))));
    assert_eq!(effects(&game, "take DER".parse().unwrap()), []);
}

#[test]
fn buying_reports_points_and_denied_opponent() {
    // Card 40 costs 5 rubies and gives 2 points.
    let game = game([0, 0, 0, 2, 0, 3], vec![], [0, 3, 0, 0, 0, 0]);
    let found = effects(&game, "buy 2/0".parse().unwrap());
    assert!(found.contains(&Effect::Points(2)));
    assert!(!found.iter().any(|e| matches!(e, Effect::Denies { .. })));

    let found = effects(&game, "reserve 1/0".parse().unwrap());
    assert!(found.contains(&Effect::Denies { seat: 1 }));
}

#[test]
fn buying_reports_nobles() {
    // The last noble wants 4 diamond and 4 sapphire cards.
    assert_eq!(NOBLES[9].requirement, [4, 4, 0, 0, 0]);
    let mut cards = cards_with_bonus(0, 3);
    cards.extend(cards_with_bonus(1, 4));
    let buy = "buy 1/0".parse().unwrap();
    let found = effects(&game([0, 3, 0, 0, 0, 0], cards.clone(), [0; 6]), buy);
    assert!(found.contains(&Effect::Noble(noble(9))));

    cards.truncate(5);
    let found = effects(&game([0, 3, 0, 0, 0, 0], cards, [0; 6]), buy);
    let progress = Effect::NobleProgress {
        noble: noble(9),
        missing: 2,
    };
    assert!(found.contains(&progress));
}
