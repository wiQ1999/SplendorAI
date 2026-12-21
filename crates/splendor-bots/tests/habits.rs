use rand::SeedableRng;
use rand_pcg::Pcg64;
use splendor_bots::choices::{CHOICE_NAMES, describe_choice};
use splendor_bots::{BotSpec, choose};
use splendor_engine::{CardId, Game, Move, NobleId, PlayerPosition, Position, Tokens};

fn card(index: usize) -> CardId {
    CardId::new(index).unwrap()
}

/// Two players without cards. The first one is to move.
fn game(tokens: Tokens, opponent: Tokens) -> Game {
    let player = |tokens| PlayerPosition {
        tokens,
        ..Default::default()
    };
    let row = |start: usize| std::array::from_fn(|slot| Some(card(start + slot)));
    let position = Position {
        players: vec![player(tokens), player(opponent)],
        table: [row(0), row(40), row(70)],
        nobles: (0..3).map(|i| NobleId::new(i).unwrap()).collect(),
        current_player: 0,
        round: 5,
    };
    Game::from_position(position).unwrap()
}

fn choice_without(habit: &str, game: &Game) -> Move {
    let bot: BotSpec = format!("search,evolved,60,without={habit}")
        .parse()
        .unwrap();
    choose(bot.create(1).as_mut(), game).unwrap()
}

#[test]
fn a_given_up_habit_never_shows() {
    let bot: BotSpec = "search,evolved,20,without=reserving".parse().unwrap();
    let mut bot = bot.create(1);
    let mut rng = Pcg64::seed_from_u64(1);
    let mut game = Game::new(2, &mut rng).unwrap();
    for _ in 0..300 {
        let Some(mv) = choose(bot.as_mut(), &game) else {
            break;
        };
        let others_exist = game
            .legal_moves()
            .iter()
            .any(|mv| !mv.to_string().starts_with("reserve"));
        assert!(!others_exist || !mv.to_string().starts_with("reserve"));
        game.play_and_reveal(mv, &mut rng).unwrap();
    }
}

#[test]
fn points_are_taken_at_once_when_waiting_is_forbidden() {
    // Card 40 costs 5 rubies and gives 2 points; card 0 costs 3 sapphires and gives none.
    let game = game([0, 3, 0, 4, 0, 1], [0; 6]);
    assert_eq!(
        choice_without("postponing-points", &game).to_string(),
        "buy 2/0"
    );
    let bought = choice_without("buying-level-one", &game).to_string();
    assert!(!bought.starts_with("buy 1/"));
}

#[test]
fn a_style_forbids_a_whole_level() {
    let game = game([0, 3, 0, 4, 0, 1], [0; 6]);
    let chosen = choice_without("level-two", &game).to_string();
    assert!(!chosen.contains(" 2/"));
    let chosen = choice_without("nobles", &game);
    assert!(game.legal_moves().contains(&chosen));
}

#[test]
fn unknown_habits_are_rejected() {
    assert!(
        "search,evolved,20,without=cheating"
            .parse::<BotSpec>()
            .is_err()
    );
}

#[test]
fn choices_are_described_like_at_the_table() {
    let describe = |game: &Game, mv: &str, name: &str| {
        let place = CHOICE_NAMES.iter().position(|other| *other == name);
        describe_choice(game, mv.parse().unwrap())[place.unwrap()]
    };
    let threatened = game([0, 0, 0, 4, 0, 1], [0, 3, 0, 0, 0, 0]);
    let of_reserved = describe(&threatened, "reserve 1/0", "opponent_could_buy");
    assert_eq!(of_reserved, 1.0);

    let game = game([0, 3, 0, 4, 0, 1], [0; 6]);
    let of = |mv, name| describe(&game, mv, name);
    assert_eq!(of("buy 2/0", "points_gained"), 2.0);
    assert_eq!(of("buy 2/0", "level"), 2.0);
    assert_eq!(of("buy 2/0", "tokens_spent"), 5.0);
    assert_eq!(of("buy 1/0", "opponent_could_buy"), 0.0);
    assert_eq!(of("buy 1/0", "nobles_nearer"), 2.0);
    assert_eq!(of("reserve 3/0", "gold_taken"), 1.0);
    assert_eq!(of("take DEO", "gems_taken"), 3.0);
    assert_eq!(of("take DEO", "tokens_after"), 11.0);
    assert_eq!(of("take DEO", "most_points_now"), 2.0);
    assert_eq!(of("take DEO", "points_ready_after"), 2.0);
}
