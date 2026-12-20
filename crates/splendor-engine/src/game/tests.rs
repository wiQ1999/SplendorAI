use rand::SeedableRng;
use rand::seq::{IndexedRandom, SliceRandom};
use rand_pcg::Pcg64;

use super::*;
use crate::gem::Gems;

const DIAMOND: usize = Gem::Diamond as usize;
const SAPPHIRE: usize = Gem::Sapphire as usize;

fn new_game(players: usize) -> (Game, Pcg64) {
    let mut rng = Pcg64::seed_from_u64(7);
    (Game::new(players, &mut rng).unwrap(), rng)
}

fn mv(text: &str) -> Move {
    text.parse().unwrap()
}

fn id(index: usize) -> CardId {
    CardId::new(index).unwrap()
}

/// Puts a chosen card on the table in place of the one that was there.
fn place(game: &mut Game, slot: usize, card: CardId) {
    let tier = card.card().tier;
    if let Some(old) = game.table[row(tier)][slot].replace(card) {
        game.unseen.insert(old);
    }
    game.unseen.remove(card);
}

fn give_tokens(game: &mut Game, seat: usize, tokens: Tokens) {
    for (token, count) in tokens.into_iter().enumerate() {
        game.bank[token] -= count;
        game.players[seat].tokens[token] += count;
    }
}

fn has_take(game: &Game) -> bool {
    let is_take = |m: &Move| matches!(m, Move::TakeDifferent(_) | Move::TakeTwo(_));
    game.legal_moves().iter().any(is_take)
}

/// Leaves the bank without gems and fills the hands, so nobody can act.
fn block_everyone(game: &mut Game) {
    game.bank = [0; 6];
    for player in &mut game.players {
        for index in [89, 88, 87] {
            player.reserved.push(Reserved {
                tier: 3,
                card: Some(id(index)),
                hidden: false,
            });
        }
    }
}

#[test]
fn setup_depends_on_player_count() {
    for (players, gems) in [(2, 4), (3, 5), (4, 7)] {
        let (game, _) = new_game(players);
        assert_eq!(game.bank, [gems, gems, gems, gems, gems, 5]);
        assert_eq!(game.nobles.len(), players + 1);
        assert_eq!(game.deck_sizes, [36, 26, 16]);
    }
}

#[test]
fn setup_rejects_invalid_input() {
    let mut rng = Pcg64::seed_from_u64(0);
    assert_eq!(Game::new(1, &mut rng), Err(GameError::InvalidSetup));
    assert_eq!(Game::new(5, &mut rng), Err(GameError::InvalidSetup));

    let (game, _) = new_game(2);
    let table = game.table.map(|row| row.map(Option::unwrap));
    let nobles = [0, 1, 2].map(|i| NobleId::new(i).unwrap());
    assert!(Game::from_setup(2, table, &nobles).is_ok());
    assert!(Game::from_setup(2, table, &nobles[..2]).is_err());
    assert!(Game::from_setup(2, table, &[nobles[0]; 3]).is_err());
    assert!(Game::from_setup(2, [table[0]; 3], &nobles).is_err());
    assert!(Game::from_setup(2, [[table[0][0]; 4], table[1], table[2]], &nobles).is_err());
}

#[test]
fn same_seed_gives_same_game() {
    assert_eq!(new_game(3).0, new_game(3).0);
}

#[test]
fn every_move_round_trips_through_text_and_index() {
    assert_eq!(Move::all().len(), Move::COUNT);
    for (index, &listed) in Move::all().iter().enumerate() {
        assert_eq!(listed.index(), index);
        assert_eq!(mv(&listed.to_string()), listed);
    }
    assert_eq!("take GGG".parse::<Move>(), Err(GameError::UnknownMove));
}

#[test]
fn taking_three_gems_moves_tokens_and_ends_turn() {
    let (mut game, _) = new_game(2);
    game.play(mv("take DSE")).unwrap();
    assert_eq!(game.bank, [3, 3, 3, 4, 4, 5]);
    assert_eq!(game.players[0].tokens, [1, 1, 1, 0, 0, 0]);
    assert_eq!(game.current, 1);
}

#[test]
fn fewer_gems_may_be_taken_only_when_colors_run_out() {
    let (mut game, _) = new_game(2);
    assert_eq!(game.play(mv("take DS")), Err(GameError::IllegalMove));
    assert_eq!(game.play(mv("take D")), Err(GameError::IllegalMove));

    game.bank = [1, 1, 0, 0, 0, 5];
    assert!(game.legal_moves().contains(&mv("take DS")));
    assert!(!game.legal_moves().contains(&mv("take D")));

    game.bank = [0, 1, 0, 0, 0, 5];
    assert!(game.legal_moves().contains(&mv("take S")));

    game.bank = [0, 0, 0, 0, 0, 5];
    assert!(!has_take(&game));
}

#[test]
fn taking_two_needs_four_in_the_pile() {
    let (mut game, _) = new_game(2);
    game.bank[DIAMOND] = 3;
    assert_eq!(game.play(mv("take DD")), Err(GameError::IllegalMove));
    game.play(mv("take SS")).unwrap();
    assert_eq!(game.players[0].tokens[SAPPHIRE], 2);
}

#[test]
fn reserving_from_table_gives_gold_and_waits_for_replacement() {
    let (mut game, mut rng) = new_game(2);
    let card = game.table[1][2];
    game.play(mv("reserve 2/2")).unwrap();
    assert_eq!(
        game.phase,
        Phase::Reveal(Reveal::Table { tier: 2, slot: 2 })
    );
    assert!(game.legal_moves().is_empty());

    game.reveal_random(&mut rng).unwrap();
    assert!(game.table[1][2].is_some_and(|new| Some(new) != card));
    assert_eq!(
        game.players[0].reserved[0],
        Reserved {
            tier: 2,
            card,
            hidden: false
        }
    );
    assert_eq!(game.players[0].tokens[GOLD], 1);
    assert_eq!(game.deck_sizes[1], 25);
    assert_eq!(game.current, 1);
}

#[test]
fn reserving_without_gold_is_allowed() {
    let (mut game, mut rng) = new_game(2);
    game.bank[GOLD] = 0;
    game.play_and_reveal(mv("reserve 1/deck"), &mut rng)
        .unwrap();
    assert_eq!(game.players[0].reserved.len(), 1);
    assert_eq!(game.players[0].tokens[GOLD], 0);
}

#[test]
fn hand_holds_at_most_three_cards() {
    let (mut game, mut rng) = new_game(2);
    for _ in 0..3 {
        game.play_and_reveal(mv("reserve 1/deck"), &mut rng)
            .unwrap();
        game.current = 0;
    }
    assert_eq!(game.play(mv("reserve 1/deck")), Err(GameError::IllegalMove));
    assert_eq!(game.play(mv("reserve 1/0")), Err(GameError::IllegalMove));
}

#[test]
fn empty_deck_leaves_the_slot_empty() {
    let (mut game, _) = new_game(2);
    game.deck_sizes[0] = 0;
    assert_eq!(game.play(mv("reserve 1/deck")), Err(GameError::IllegalMove));
    game.play(mv("reserve 1/0")).unwrap();
    assert_eq!(game.table[0][0], None);
    assert_eq!(game.current, 1);
    assert_eq!(game.play(mv("reserve 1/0")), Err(GameError::IllegalMove));
}

#[test]
fn reveal_accepts_only_unseen_cards_of_the_tier() {
    let (mut game, _) = new_game(2);
    let visible = game.table[0][1].unwrap();
    let unseen = game.unseen_of_tier(1).iter().next().unwrap();
    assert_eq!(game.reveal(unseen), Err(GameError::UnexpectedReveal));

    game.play(mv("reserve 1/0")).unwrap();
    assert_eq!(game.reveal(visible), Err(GameError::ImpossibleCard));
    assert_eq!(game.reveal(id(89)), Err(GameError::ImpossibleCard));
    assert_eq!(game.keep_hidden(), Err(GameError::UnexpectedReveal));
    game.reveal(unseen).unwrap();
    assert_eq!(game.table[0][0], Some(unseen));
}

#[test]
fn buying_spends_gems_before_gold() {
    let (mut game, mut rng) = new_game(2);
    place(&mut game, 0, id(0)); // costs 3 sapphires
    assert_eq!(game.play(mv("buy 1/0")), Err(GameError::IllegalMove));

    give_tokens(&mut game, 0, [0, 2, 0, 0, 0, 2]);
    game.play_and_reveal(mv("buy 1/0"), &mut rng).unwrap();
    assert_eq!(game.players[0].tokens, [0, 0, 0, 0, 0, 1]);
    assert_eq!(game.players[0].bonuses[DIAMOND], 1);
    assert_eq!(game.bank, [4, 4, 4, 4, 4, 4]);
}

#[test]
fn gold_may_replace_a_gem_the_player_owns() {
    let (mut game, _) = new_game(2);
    place(&mut game, 0, id(0));
    give_tokens(&mut game, 0, [1, 3, 0, 0, 0, 1]);
    for wrong in [[0, 3, 0, 0, 0, 1], [1, 2, 0, 0, 0, 0], [0, 1, 0, 0, 0, 2]] {
        let result = game.buy_with_payment(mv("buy 1/0"), &wrong);
        assert_eq!(result, Err(GameError::InvalidPayment));
    }
    game.buy_with_payment(mv("buy 1/0"), &[0, 2, 0, 0, 0, 1])
        .unwrap();
    assert_eq!(game.players[0].tokens, [1, 1, 0, 0, 0, 0]);
}

#[test]
fn bonuses_can_make_a_card_free() {
    let (mut game, _) = new_game(2);
    place(&mut game, 0, id(0));
    game.players[0].bonuses[SAPPHIRE] = 5;
    game.play(mv("buy 1/0")).unwrap();
    assert_eq!(game.players[0].tokens, Tokens::default());
}

#[test]
fn buying_from_hand_frees_the_place() {
    let (mut game, _) = new_game(2);
    game.unseen.remove(id(0));
    game.players[0].reserved.push(Reserved {
        tier: 1,
        card: Some(id(0)),
        hidden: true,
    });
    give_tokens(&mut game, 0, [0, 3, 0, 0, 0, 0]);
    game.play(mv("buy hand/0")).unwrap();
    assert!(game.players[0].reserved.is_empty());
    assert!(game.players[0].cards.contains(id(0)));
    assert_eq!(game.current, 1);
}

#[test]
fn player_chooses_which_excess_tokens_to_return() {
    let (mut game, _) = new_game(4);
    give_tokens(&mut game, 0, [3, 3, 2, 0, 0, 1]);
    game.play(mv("take ERO")).unwrap();
    assert_eq!(game.phase, Phase::ReturnTokens);
    assert_eq!(game.play(mv("take DSE")), Err(GameError::IllegalMove));

    game.play(mv("return G")).unwrap();
    assert_eq!(game.play(mv("return G")), Err(GameError::IllegalMove));
    assert_eq!(game.current, 0);
    game.play(mv("return R")).unwrap();
    assert_eq!(game.players[0].tokens, [3, 3, 3, 0, 1, 0]);
    assert_eq!(game.current, 1);
}

#[test]
fn single_qualifying_noble_visits_automatically() {
    let (mut game, _) = new_game(2);
    game.players[0].bonuses = game.nobles[1].unwrap().noble().requirement;
    game.play(mv("take DSE")).unwrap();
    assert_eq!(game.players[0].points, 3);
    assert_eq!(game.nobles[1], None);
    assert_eq!(game.current, 1);
}

#[test]
fn player_chooses_between_nobles_and_gets_one_per_turn() {
    let (mut game, _) = new_game(2);
    game.players[0].bonuses = [4; 5];
    game.play(mv("take DSE")).unwrap();
    assert_eq!(game.phase, Phase::ChooseNoble);
    game.play(mv("noble 2")).unwrap();
    assert_eq!(game.players[0].points, 3);
    assert_eq!(game.current, 1);

    game.play(mv("take DSE")).unwrap();
    game.play(mv("take DSE")).unwrap();
    assert_eq!(game.play(mv("noble 2")), Err(GameError::IllegalMove));
    game.play(mv("noble 0")).unwrap();
    assert_eq!(game.players[0].points, 6);
}

#[test]
fn round_is_completed_after_fifteen_points() {
    let (mut game, _) = new_game(3);
    game.play(mv("take DSE")).unwrap();
    game.players[1].points = 15;
    game.play(mv("take DSE")).unwrap();
    assert_eq!(game.rewards(), None);
    game.play(mv("take DSE")).unwrap();
    assert_eq!(game.phase, Phase::Finished);
    assert!(game.legal_moves().is_empty());
    assert_eq!(game.play(mv("take DSE")), Err(GameError::IllegalMove));
    assert_eq!(&game.rewards().unwrap()[..], [0.0, 1.0, 0.0]);
}

#[test]
fn ties_go_to_fewer_cards_and_are_otherwise_shared() {
    let (mut game, _) = new_game(3);
    game.phase = Phase::Finished;
    for player in &mut game.players {
        player.points = 15;
    }
    game.players[0].cards.insert(id(0));
    assert_eq!(&game.rewards().unwrap()[..], [0.0, 0.5, 0.5]);
    game.players[1].cards.insert(id(1));
    assert_eq!(&game.rewards().unwrap()[..], [0.0, 0.0, 1.0]);
}

#[test]
fn passing_is_possible_only_without_other_moves() {
    let (mut game, _) = new_game(2);
    assert_eq!(game.play(mv("pass")), Err(GameError::IllegalMove));
    block_everyone(&mut game);
    assert_eq!(game.legal_moves()[..], [Move::Pass]);
    game.play(mv("pass")).unwrap();
    assert_eq!(game.phase, Phase::Action);
    game.play(mv("pass")).unwrap();
    assert_eq!(game.phase, Phase::Stalemate);
    assert_eq!(&game.rewards().unwrap()[..], [0.5, 0.5]);
}

#[test]
fn final_round_ends_even_when_the_last_player_is_blocked() {
    let (mut game, _) = new_game(2);
    block_everyone(&mut game);
    game.players[0].points = 15;
    game.play(mv("pass")).unwrap();
    game.play(mv("pass")).unwrap();
    assert_eq!(game.phase, Phase::Finished);
    assert_eq!(&game.rewards().unwrap()[..], [1.0, 0.0]);
}

#[test]
fn view_hides_only_opponents_blind_reservations() {
    let (mut game, mut rng) = new_game(2);
    game.play_and_reveal(mv("reserve 1/deck"), &mut rng)
        .unwrap();
    game.play_and_reveal(mv("reserve 2/0"), &mut rng).unwrap();
    assert_eq!(game.view(0), game);

    let view = game.view(1);
    assert_eq!(view.players[0].reserved[0].card, None);
    assert!(view.players[1].reserved[0].card.is_some());
    assert_eq!(view.unseen.len(), game.unseen.len() + 1);
}

#[test]
fn determinizing_fills_unknown_cards_consistently() {
    let (mut game, mut rng) = new_game(2);
    game.play(mv("reserve 3/deck")).unwrap();
    let mut pending = game.clone();
    game.keep_hidden().unwrap();
    game.determinize(&mut rng);
    pending.determinize(&mut rng);
    for game in [&game, &pending] {
        assert_eq!(game.current, 1);
        assert_eq!(game.players[0].reserved[0].card.unwrap().card().tier, 3);
        assert_consistent(game);
    }
}

#[test]
fn unknown_reserved_card_must_be_identified_before_buying() {
    let (mut game, _) = new_game(2);
    game.play(mv("reserve 1/deck")).unwrap();
    game.keep_hidden().unwrap();
    game.play(mv("take DSE")).unwrap();
    game.players[0].bonuses = [9; 5];
    assert_eq!(game.play(mv("buy hand/0")), Err(GameError::IllegalMove));
    assert_eq!(game.possible_purchases(0), game.unseen_of_tier(1));
    assert!(game.possible_purchases(1).is_empty());

    let visible = game.table[0][0].unwrap();
    let unseen = game.unseen_of_tier(1).iter().next().unwrap();
    assert_eq!(
        game.identify_reserved(0, 0, visible),
        Err(GameError::ImpossibleCard)
    );
    assert_eq!(
        game.identify_reserved(0, 1, unseen),
        Err(GameError::UnexpectedReveal)
    );
    game.identify_reserved(0, 0, unseen).unwrap();
    game.play(mv("buy hand/0")).unwrap();
    assert!(game.players[0].cards.contains(unseen));
}

/// The position as someone looking at the table would write it down.
fn describe(game: &Game) -> Position {
    let player = |p: &Player| PlayerPosition {
        tokens: p.tokens,
        cards: p.cards.iter().collect(),
        covered: Vec::new(),
        reserved: p.reserved.to_vec(),
        nobles: p.nobles.to_vec(),
    };
    Position {
        players: game.players.iter().map(player).collect(),
        table: game.table,
        nobles: game.nobles.iter().flatten().copied().collect(),
        current_player: game.current,
        round: game.round,
    }
}

#[test]
fn any_position_can_be_rebuilt_from_its_description() {
    for seed in 0..60 {
        let mut rng = Pcg64::seed_from_u64(seed);
        let mut game = Game::new(2 + seed as usize % 3, &mut rng).unwrap();
        while let Some(&mv) = game.legal_moves().choose(&mut rng) {
            game.play_and_reveal(mv, &mut rng).unwrap();
            if game.phase != Phase::Action {
                continue;
            }
            for known in [game.clone(), game.view(0)] {
                let rebuilt = Game::from_position(describe(&known)).unwrap();
                assert_consistent(&rebuilt);
                assert_eq!(rebuilt.bank, known.bank);
                assert_eq!(rebuilt.deck_sizes, known.deck_sizes);
                assert_eq!(rebuilt.unseen, known.unseen);
                assert_eq!(rebuilt.players, known.players);
                assert_eq!(rebuilt.last_round, known.last_round);
                let moves = known.legal_moves();
                let same = rebuilt.legal_moves() == moves || known.phase != rebuilt.phase;
                assert!(same);
            }
        }
    }
}

/// Two players, of whom the first has bought cards with only their tops visible.
fn position_with_covered(covered: &[CardId]) -> Position {
    let (game, _) = new_game(2);
    let mut position = describe(&game);
    position.players[0].covered = covered.iter().map(|id| id.card().face()).collect();
    position
}

#[test]
fn covered_cards_count_without_their_cost() {
    let game = Game::from_position(position_with_covered(&[id(0), id(0), id(41)])).unwrap();
    assert_consistent(&game);
    assert_eq!(game.players[0].bonuses, [3, 0, 0, 0, 0]);
    assert_eq!(game.players[0].points, 3);
    assert_eq!(game.guessed.len(), 3);
}

#[test]
fn a_guess_gives_way_to_the_real_card() {
    let mut game = Game::from_position(position_with_covered(&[id(0)])).unwrap();
    let guess = game.guessed.iter().next().unwrap();
    let face = guess.card().face();
    game.play(mv("reserve 1/0")).unwrap();
    assert!(game.possible_reveals().contains(guess));
    game.reveal(guess).unwrap();
    assert_consistent(&game);
    assert_eq!(game.table[0][0], Some(guess));
    let other = game.guessed.iter().next().unwrap();
    assert_ne!(other, guess);
    assert_eq!(other.card().face(), face);
}

#[test]
fn a_certain_guess_cannot_turn_up_elsewhere() {
    let only = id(41);
    let mut position = position_with_covered(&[only]);
    position.table[1] = [44, 45, 46, 48].map(|i| Some(id(i)));
    let mut game = Game::from_position(position.clone()).unwrap();
    game.play(mv("reserve 2/0")).unwrap();
    assert!(!game.possible_reveals().contains(only));
    position.players[1].covered.push(only.card().face());
    let error = Game::from_position(position).unwrap_err();
    assert_eq!(error, PositionError::RepeatedCard);
}

#[test]
fn determinizing_tries_every_card_with_the_same_face() {
    let game = Game::from_position(position_with_covered(&[id(0)])).unwrap();
    let guess = game.guessed.iter().next().unwrap();
    let mut seen = CardSet::default();
    let mut rng = Pcg64::seed_from_u64(1);
    for _ in 0..200 {
        let mut guessed = game.clone();
        guessed.determinize(&mut rng);
        assert_consistent(&guessed);
        guessed.guessed.iter().for_each(|id| seen.insert(id));
    }
    let mut possible = game.lookalikes(guess);
    possible.insert(guess);
    assert_eq!(seen, possible);
}

#[test]
fn impossible_positions_are_rejected() {
    let (game, _) = new_game(2);
    let check = |change: &dyn Fn(&mut Position), expected| {
        let mut position = describe(&game);
        change(&mut position);
        assert_eq!(Game::from_position(position).unwrap_err(), expected);
    };
    let on_table = game.table[0][0].unwrap();
    let unknown = Reserved {
        tier: 1,
        card: None,
        hidden: true,
    };

    check(&|p| p.current_player = 2, PositionError::PlayerCount);
    check(
        &|p| p.players[0].tokens = [4, 4, 3, 0, 0, 0],
        PositionError::TokenLimit,
    );
    check(&|p| p.players[0].tokens[0] = 5, PositionError::TokenSupply);
    check(
        &|p| p.players[0].reserved = vec![unknown; 4],
        PositionError::HandLimit,
    );
    check(
        &|p| p.players[0].cards.push(on_table),
        PositionError::RepeatedCard,
    );
    check(&|p| p.table[0][0] = p.table[1][0], PositionError::WrongTier);
    check(&|p| p.table[2][1] = None, PositionError::MissingCard);
    check(&|p| p.nobles.truncate(2), PositionError::NobleCount);
    check(&|p| p.nobles[0] = p.nobles[1], PositionError::RepeatedNoble);
    check(
        &|p| {
            let noble = p.nobles.pop().unwrap();
            p.players[1].nobles.push(noble);
        },
        PositionError::UnearnedNoble,
    );
}

#[test]
fn random_games_stay_consistent() {
    for seed in 0..600 {
        let mut rng = Pcg64::seed_from_u64(seed);
        let mut game = Game::new(2 + seed as usize % 3, &mut rng).unwrap();
        for _ in 0..20_000 {
            assert_consistent(&game);
            assert_consistent(&game.view(0));
            let Some(&mv) = game.legal_moves().choose(&mut rng) else {
                break;
            };
            game.play_and_reveal(mv, &mut rng).unwrap();
        }
        assert!(game.is_over());
        let total: f32 = game.rewards().unwrap().iter().sum();
        assert!((total - 1.0).abs() < 1e-6);
    }
}

#[test]
fn legal_moves_match_move_by_move_validation() {
    let mut rng = Pcg64::seed_from_u64(3);
    let mut game = Game::new(4, &mut rng).unwrap();
    while !game.is_over() {
        let legal = game.legal_moves();
        for &candidate in Move::all() {
            let accepted = game.clone().play(candidate).is_ok();
            assert_eq!(accepted, legal.contains(&candidate));
        }
        let mut shuffled = legal.clone();
        shuffled.shuffle(&mut rng);
        game.play_and_reveal(shuffled[0], &mut rng).unwrap();
    }
}

fn assert_consistent(game: &Game) {
    let gems = [4, 5, 7][game.players.len() - 2];
    for token in 0..6 {
        let held: u8 = game.players.iter().map(|p| p.tokens[token]).sum();
        let expected = if token == GOLD { GOLD_TOKENS } else { gems };
        assert_eq!(game.bank[token] + held, expected);
    }

    let table = game.table.iter().flatten().flatten().copied();
    let reserved = || game.players.iter().flat_map(|p| &p.reserved);
    let bought = game.players.iter().flat_map(|p| p.cards.iter());
    let mut known = CardSet::default();
    let mut count = 0;
    for id in table.chain(reserved().filter_map(|r| r.card)).chain(bought) {
        known.insert(id);
        count += 1;
    }
    let unknown = reserved().filter(|r| r.card.is_none()).count();
    let in_decks: usize = game.deck_sizes.iter().map(|&n| n as usize).sum();
    assert_eq!(known.len(), count);
    assert!(known.intersection(game.unseen).is_empty());
    assert_eq!(known.len() + game.unseen.len(), 90);
    assert_eq!(game.unseen.len(), in_decks + unknown);

    for player in &game.players {
        let mut bonuses = Gems::default();
        let mut points = 3 * player.nobles.len() as u8;
        for id in player.cards.iter() {
            bonuses[id.card().bonus as usize] += 1;
            points += id.card().points;
        }
        assert_eq!((player.bonuses, player.points), (bonuses, points));
        if game.phase == Phase::Action {
            assert!(player.token_count() <= Player::MAX_TOKENS);
        }
    }
}
