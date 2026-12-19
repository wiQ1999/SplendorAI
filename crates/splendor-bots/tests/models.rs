use std::collections::HashSet;

use rand::seq::IndexedRandom;
use rand::{RngExt, SeedableRng};
use rand_pcg::Pcg64;
use splendor_bots::encoding::{ACTIONS, FEATURES, encode, legal_actions};
use splendor_bots::features::{ABSENT, describe, feature_names};
use splendor_bots::{
    BotSpec, Budget, HeuristicEvaluator, ModelError, Network, SearchSettings, Trees, search,
};
use splendor_engine::{CardId, Game, Move, NobleId, PlayerPosition, Position};

/// Positions from random games that buy cards whenever possible.
fn positions(players: usize, games: u64) -> Vec<Game> {
    let mut positions = Vec::new();
    for seed in 0..games {
        let mut rng = Pcg64::seed_from_u64(seed);
        let mut game = Game::new(players, &mut rng).unwrap();
        while !game.is_over() && game.round() < 100 {
            positions.push(game.clone());
            let moves = game.legal_moves();
            let is_buy = |mv: &&Move| matches!(mv, Move::BuyTable { .. });
            let buy = moves.iter().find(is_buy).filter(|_| rng.random_bool(0.7));
            let mv = *buy.unwrap_or_else(|| moves.choose(&mut rng).unwrap());
            game.play_and_reveal(mv, &mut rng).unwrap();
        }
    }
    positions
}

#[test]
fn encoding_stays_within_its_limits() {
    for players in 2..=4 {
        for game in positions(players, 20) {
            let features = encode(&game);
            let distinct: HashSet<_> = features.iter().collect();
            assert_eq!(distinct.len(), features.len());
            assert!(features.iter().all(|&f| usize::from(f) < FEATURES));

            let actions = legal_actions(&game);
            let outputs: HashSet<_> = actions.iter().map(|action| action.index).collect();
            assert_eq!(outputs.len(), game.legal_moves().len());
            assert!(outputs.iter().all(|&i| usize::from(i) < ACTIONS));
        }
    }
}

#[test]
fn encoding_hides_what_the_player_cannot_see() {
    for game in positions(3, 20) {
        let view = game.view(game.current_player());
        assert_eq!(encode(&game), encode(&view));
        let seat = game.current_player();
        assert_eq!(describe(&game, seat), describe(&view, seat));
    }
}

#[test]
fn encoding_ignores_the_order_of_cards_on_the_table() {
    let cards = |ids: [usize; 4]| ids.map(|id| CardId::new(id).unwrap());
    let nobles = [0, 1, 2].map(|id| NobleId::new(id).unwrap());
    let game = |first_row| {
        let table = [
            cards(first_row),
            cards([40, 41, 42, 43]),
            cards([70, 71, 72, 73]),
        ];
        Game::from_setup(2, table, &nobles).unwrap()
    };
    let (one, other) = (game([0, 1, 2, 3]), game([3, 1, 0, 2]));
    let sorted = |game: &Game| {
        let mut features = encode(game);
        features.sort_unstable();
        features
    };
    assert_eq!(sorted(&one), sorted(&other));
}

#[test]
fn descriptions_mark_absent_players() {
    let names = feature_names();
    let game = &positions(2, 1)[10];
    let values = describe(game, 1);
    assert_eq!(values.len(), names.len());
    for (name, value) in names.iter().zip(values) {
        let is_absent = name.starts_with("third_") || name.starts_with("fourth_");
        assert_eq!(is_absent, value == ABSENT && is_absent, "{name}");
    }
}

/// The last player of the round has 14 points and can afford only a card worth one point.
fn one_move_from_winning() -> Game {
    let cards = |tier: u8, points: u8| {
        let cards = (0..90).filter_map(CardId::new);
        cards.filter(move |id| id.card().tier == tier && id.card().points == points)
    };
    let mut player = PlayerPosition {
        cards: cards(3, 5).take(2).chain(cards(3, 4).take(1)).collect(),
        ..PlayerPosition::default()
    };
    let winning = cards(1, 1).next().unwrap();
    player.tokens[..5].copy_from_slice(&winning.card().cost);
    let rows: [Vec<CardId>; 3] = [
        cards(1, 0).take(3).chain([winning]).collect(),
        cards(2, 3).take(4).collect(),
        cards(3, 3).take(4).collect(),
    ];
    Game::from_position(Position {
        players: vec![PlayerPosition::default(), player],
        table: rows.map(|row| std::array::from_fn(|slot| Some(row[slot]))),
        nobles: (0..3).filter_map(NobleId::new).collect(),
        current_player: 1,
        round: 12,
    })
    .unwrap()
}

#[test]
fn guided_search_takes_a_certain_win() {
    let game = one_move_from_winning();
    let evaluator = HeuristicEvaluator::evolved();
    let mut rng = Pcg64::seed_from_u64(1);
    let budget = Budget::Iterations(300);
    let result = search(
        &game,
        &evaluator,
        SearchSettings::default(),
        budget,
        &mut rng,
    );
    let best = result.moves.iter().max_by_key(|stats| stats.visits);
    assert_eq!(best.unwrap().action.mv, Move::BuyTable { tier: 1, slot: 3 });
    assert!(result.chances[1] > 0.9, "{:?}", result.chances);
}

#[test]
fn guided_search_is_repeatable_and_ranks_legal_moves() {
    let spec: BotSpec = "search,evolved,60".parse().unwrap();
    for players in 2..=4 {
        for game in positions(players, 2).iter().step_by(15) {
            let view = game.view(game.current_player());
            let ranked = spec.create(5).rank(&view);
            assert_eq!(ranked, spec.create(5).rank(&view));
            let legal = view.legal_moves();
            assert_eq!(ranked.len(), legal.len());
            assert!(ranked.iter().all(|r| legal.contains(&r.mv)));
        }
    }
}

#[test]
fn invalid_bots_and_models_are_rejected() {
    let error = |text: &str| text.parse::<BotSpec>().err();
    assert_eq!(error("genius"), Some(ModelError::UnknownBot));
    assert_eq!(error("mcts,many"), Some(ModelError::UnknownBot));
    assert_eq!(error("policy,missing.file"), Some(ModelError::Unreadable));
    assert!(Network::from_bytes(b"not a model").is_err());
    assert!(Trees::from_bytes(b"not a model").is_err());
}
