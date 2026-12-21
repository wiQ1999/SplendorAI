use splendor_bots::{BotSpec, Demand, Purpose, advise, choose};
use splendor_engine::{CardId, Game, NobleId, PlayerPosition, Position, Tokens};

/// Cards with 13 points in total, none of them on the table below.
const ALMOST_WINNING: [usize; 3] = [75, 79, 47];

fn card(index: usize) -> CardId {
    CardId::new(index).unwrap()
}

fn player(tokens: Tokens, cards: &[usize]) -> PlayerPosition {
    PlayerPosition {
        tokens,
        cards: cards.iter().map(|&index| card(index)).collect(),
        ..Default::default()
    }
}

fn table(me: PlayerPosition, opponent: PlayerPosition) -> Game {
    let row = |start: usize| std::array::from_fn(|slot| Some(card(start + slot)));
    let position = Position {
        players: vec![me, opponent],
        table: [row(0), row(40), row(70)],
        nobles: (0..3).map(|i| NobleId::new(i).unwrap()).collect(),
        current_player: 0,
        round: 5,
    };
    Game::from_position(position).unwrap()
}

/// The move of the plan for the first of two players.
fn move_of(bot: &str, me: PlayerPosition, opponent: PlayerPosition) -> String {
    let game = table(me, opponent);
    let bot: BotSpec = bot.parse().unwrap();
    choose(bot.create(1).as_mut(), &game).unwrap().to_string()
}

#[test]
fn buys_the_winning_card_first() {
    // Card 40 costs 5 rubies and gives 2 points, card 0 costs 3 sapphires.
    let me = player([0, 3, 0, 4, 0, 1], &ALMOST_WINNING);
    assert_eq!(move_of("plan", me, player([0; 6], &[])), "buy 2/0");
}

#[test]
fn takes_the_winning_card_from_an_opponent() {
    let opponent = || player([0, 0, 0, 4, 0, 1], &ALMOST_WINNING);
    let nothing = || player([0; 6], &[]);
    assert_eq!(move_of("plan", nothing(), opponent()), "reserve 2/0");
    let careless = move_of("plan,without=blocking", nothing(), opponent());
    assert!(careless.starts_with("take"), "{careless}");
}

#[test]
fn buys_only_what_is_worth_the_price() {
    let nothing = || player([0; 6], &[]);
    // Two nobles need diamonds, so card 0 is worth more than 3 sapphires.
    let me = player([0, 3, 0, 0, 0, 0], &[]);
    assert_eq!(move_of("plan", me, nothing()), "buy 1/0");
    // With six diamond cards another one is not.
    let me = || player([0, 3, 0, 0, 0, 0], &[4, 5, 6, 7, 44, 45]);
    let patient = move_of("plan", me(), nothing());
    assert!(!patient.starts_with("buy"), "{patient}");
    let hasty = move_of("plan,without=waiting", me(), nothing());
    assert!(hasty.starts_with("buy"), "{hasty}");
}

#[test]
fn unknown_steps_are_rejected() {
    assert!("plan,without=thinking".parse::<BotSpec>().is_err());
    assert!("plan,blocking".parse::<BotSpec>().is_err());
}

#[test]
fn counts_the_points_of_a_noble() {
    // 12 points, and one diamond card is missing for the first noble. Cards 0 and 3 are free.
    let almost = || player([0; 6], &[4, 44, 9, 12, 47, 64, 65, 36]);
    let nothing = || player([0; 6], &[]);
    let (purpose, mv) = advise(&table(almost(), nothing()), 0).step.unwrap();
    assert_eq!(purpose, Purpose::Win);
    assert!(mv.to_string().starts_with("buy 1/"));
    let (purpose, _) = advise(&table(nothing(), almost()), 0).step.unwrap();
    assert_eq!(purpose, Purpose::Block);
}

#[test]
fn explains_what_cards_are_worth() {
    let me = player([0, 2, 0, 0, 0, 0], &[4]);
    let game = table(me, player([0; 6], &[]));
    let advice = advise(&game, 0);
    let first = advice.cards.iter().find(|found| found.card == card(0));
    let first = first.unwrap();
    assert_eq!((first.price, first.turns), (3, 1));
    // Two nobles and some cards need diamonds, and one diamond card is already there.
    let Demand { cards, nobles } = first.demand;
    assert_eq!(nobles, 2);
    assert_eq!(first.value, 1.0 + 0.5 * f32::from(cards) + 4.0 - 1.0);
    let (purpose, mv) = advice.step.unwrap();
    assert_eq!(purpose, Purpose::Collect);
    assert!(mv.to_string().starts_with("take"));
}

#[test]
fn a_waiting_player_gets_no_move() {
    let game = table(player([0; 6], &[]), player([0, 3, 0, 0, 0, 0], &[]));
    let advice = advise(&game, 1);
    assert!(advice.step.is_none());
    assert_eq!(advice.wanted.len(), 2);
    let affordable = advice.cards.iter().find(|found| found.turns == 0);
    assert_eq!(affordable.unwrap().card, card(0));
}
