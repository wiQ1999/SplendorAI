//! A plan for the whole game that a person can follow, written down as a bot.
//!
//! Every turn goes through the same steps: win, stop an opponent from winning, buy the best card
//! that is worth its price, keep the wanted card from an opponent, or collect for that card.
//! The numbers were tuned against simple bots and then rounded.

use std::str::FromStr;

use arrayvec::ArrayVec;
use rand::SeedableRng;
use rand::seq::SliceRandom;
use rand_pcg::Pcg64;
use splendor_engine::{Card, CardId, GOLD, Game, Gems, Move, Noble, Player};

use crate::habit::bought_card;
use crate::{Bot, ModelError, RankedMove};

const WINNING_POINTS: u8 = 15;
const FOR_ANY_CARD: f32 = 1.0;
const FOR_CARD_THAT_NEEDS_COLOR: f32 = 0.5;
const FOR_NOBLE_THAT_NEEDS_COLOR: f32 = 2.0;
/// Cards with fewer points are not worth a reservation.
const WORTH_RESERVING: u8 = 3;
/// Breaks ties between cards that take the same number of turns.
const FOR_MISSING_GEM: f32 = 0.1;

/// A part of the plan that can be left out, which shows how much it is worth.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Step {
    /// Buying the card that reaches 15 points before anything else.
    Winning,
    /// Taking away a card with which an opponent would reach 15 points.
    Blocking,
    /// Buying only cards that are worth their price.
    Waiting,
    /// Reserving the wanted card when an opponent can buy it.
    Reserving,
    /// Collecting gems for chosen cards instead of any gems.
    Collecting,
    /// Preferring cards that take few turns.
    Hurrying,
    /// Valuing colors that other cards cost.
    Colors,
    Nobles,
    /// Valuing a color less with each card of that color.
    Repeating,
}

const NAMES: [(&str, Step); 9] = [
    ("winning", Step::Winning),
    ("blocking", Step::Blocking),
    ("waiting", Step::Waiting),
    ("reserving", Step::Reserving),
    ("collecting", Step::Collecting),
    ("hurrying", Step::Hurrying),
    ("colors", Step::Colors),
    ("nobles", Step::Nobles),
    ("repeating", Step::Repeating),
];

impl FromStr for Step {
    type Err = ModelError;

    fn from_str(text: &str) -> Result<Self, Self::Err> {
        let known = NAMES.iter().find(|(name, _)| *name == text);
        known.map(|&(_, step)| step).ok_or(ModelError::UnknownBot)
    }
}

/// Follows the plan, possibly without one of its steps.
pub struct Planner {
    left_out: Option<Step>,
    rng: Pcg64,
}

impl Planner {
    pub fn new(left_out: Option<Step>, seed: u64) -> Self {
        Planner {
            left_out,
            rng: Pcg64::seed_from_u64(seed),
        }
    }
}

impl Bot for Planner {
    fn rank(&mut self, view: &Game) -> Vec<RankedMove> {
        let mut moves = view.legal_moves();
        moves.shuffle(&mut self.rng);
        let turn = Turn::new(view, view.current_player(), self.left_out);
        let mut rated: Vec<_> = moves.into_iter().map(|mv| (mv, turn.rate(mv))).collect();
        rated.sort_by(|(_, a), (_, b)| b.partial_cmp(a).expect("ratings are numbers"));
        let unrated = |(mv, _)| RankedMove {
            mv,
            win_chance: None,
        };
        rated.into_iter().map(unrated).collect()
    }
}

/// What a move is good for, from the least to the most urgent purpose.
#[derive(Clone, Copy, Debug, PartialEq, PartialOrd)]
pub enum Purpose {
    Collect,
    Reserve,
    Buy,
    Block,
    Win,
}

/// The plan applied to one position.
pub struct Advice {
    /// What to do now, if it is the player's turn and the plan has an answer.
    pub step: Option<(Purpose, Move)>,
    /// The card to collect for, and the next one.
    pub wanted: ArrayVec<CardId, 2>,
    /// Cards on the table and own reserved ones.
    pub cards: Vec<CardWorth>,
}

/// What a card is worth to a player, and how far away it is.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CardWorth {
    pub card: CardId,
    pub value: f32,
    /// Tokens to pay.
    pub price: u8,
    /// Turns of collecting before the player can buy the card.
    pub turns: u8,
    pub demand: Demand,
}

/// Who still needs a color.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Demand {
    pub cards: u8,
    pub nobles: u8,
}

/// Advice for the player in `seat`, who may also be waiting for their turn.
pub fn advise(view: &Game, seat: usize) -> Advice {
    let turn = Turn::new(view, seat, None);
    let mut best: (Option<Purpose>, f32) = (None, 0.0);
    let mut step = None;
    let moves = view.legal_moves();
    for &mv in moves.iter().filter(|_| seat == view.current_player()) {
        let rating = turn.rate(mv);
        if rating.0.is_some() && (step.is_none() || rating > best) {
            best = rating;
            step = rating.0.map(|purpose| (purpose, mv));
        }
    }
    Advice {
        step,
        cards: turn.in_reach().map(|id| turn.describe(id)).collect(),
        wanted: turn.wanted,
    }
}

/// What a player has to consider in one turn.
struct Turn<'a> {
    view: &'a Game,
    left_out: Option<Step>,
    seat: usize,
    me: &'a Player,
    /// Demand for each color.
    demand: [Demand; 5],
    /// The card to collect for, and the next one.
    wanted: ArrayVec<CardId, 2>,
    /// Cards with which an opponent would win in the next turn.
    threats: Vec<CardId>,
}

impl<'a> Turn<'a> {
    fn new(view: &'a Game, seat: usize, left_out: Option<Step>) -> Self {
        let mut turn = Turn {
            view,
            left_out,
            seat,
            me: &view.players()[seat],
            demand: [Demand::default(); 5],
            wanted: ArrayVec::new(),
            threats: Vec::new(),
        };
        turn.demand = turn.demand();
        turn.wanted = turn.wanted_cards();
        turn.threats = turn.winning_cards_of_opponents();
        turn
    }

    /// Moves with the same purpose are compared by the second number.
    fn rate(&self, mv: Move) -> (Option<Purpose>, f32) {
        if let Some(card) = bought_card(self.view, mv) {
            return self.rate_purchase(mv, card);
        }
        match mv {
            Move::ReserveTable { tier, slot } => {
                let id = self.on_table(tier, slot).expect("legal moves name cards");
                if self.threats.contains(&id) {
                    (Some(Purpose::Block), 0.0)
                } else if self.should_reserve(id) {
                    (Some(Purpose::Reserve), 0.0)
                } else {
                    (None, 0.0)
                }
            }
            Move::TakeDifferent(_) | Move::TakeTwo(_) | Move::Return(_) => {
                (Some(Purpose::Collect), self.rate_tokens(mv))
            }
            _ => (None, 0.0),
        }
    }

    fn rate_purchase(&self, mv: Move, card: &Card) -> (Option<Purpose>, f32) {
        let points = self.points_after(self.me, card);
        if points >= WINNING_POINTS && self.follows(Step::Winning) {
            return (Some(Purpose::Win), f32::from(points));
        }
        let gain = self.worth(card) - f32::from(self.price(card));
        let is_threat = match mv {
            Move::BuyTable { tier, slot } => {
                let id = self.on_table(tier, slot);
                id.is_some_and(|id| self.threats.contains(&id))
            }
            _ => false,
        };
        if is_threat {
            // Buying the card is better than only reserving it.
            (Some(Purpose::Block), 1.0)
        } else if gain >= 0.0 || !self.follows(Step::Waiting) {
            (Some(Purpose::Buy), gain)
        } else {
            (None, gain)
        }
    }

    fn rate_tokens(&self, mv: Move) -> f32 {
        if !self.follows(Step::Collecting) {
            return 0.0;
        }
        let mut after = self.me.clone();
        match mv {
            Move::TakeDifferent(gems) => gems.iter().for_each(|g| after.tokens[g as usize] += 1),
            Move::TakeTwo(gem) => after.tokens[gem as usize] += 2,
            Move::Return(token) => after.tokens[token.index()] -= 1,
            _ => {}
        }
        let wanted = self.wanted.iter().map(|id| id.card());
        let turns: f32 = wanted.map(|card| self.turns_until(&after, card)).sum();
        let colors = after.tokens[..GOLD].iter().filter(|&&n| n > 0).count();
        colors as f32 - turns
    }

    /// The wanted card should not go to an opponent who can buy it now.
    fn should_reserve(&self, id: CardId) -> bool {
        self.follows(Step::Reserving)
            && self.view.bank()[GOLD] > 0
            && id.card().points >= WORTH_RESERVING
            && self.wanted.first() == Some(&id)
            && self.opponents().any(|other| can_buy(other, id))
    }

    /// Points of the card and what its color is worth later.
    fn worth(&self, card: &Card) -> f32 {
        let color = card.bonus as usize;
        let Demand { cards, nobles } = self.demand[color];
        let mut worth = FOR_ANY_CARD
            + f32::from(card.points)
            + FOR_CARD_THAT_NEEDS_COLOR * f32::from(cards)
            + FOR_NOBLE_THAT_NEEDS_COLOR * f32::from(nobles);
        if self.follows(Step::Repeating) {
            worth -= f32::from(self.me.bonuses[color]);
        }
        worth
    }

    fn demand(&self) -> [Demand; 5] {
        let mut demand = [Demand::default(); 5];
        if self.follows(Step::Colors) {
            for card in self.in_reach().map(CardId::card) {
                let cost = self.me.discounted_cost(card);
                for (demand, _) in demand.iter_mut().zip(cost).filter(|(_, due)| *due > 0) {
                    demand.cards += 1;
                }
            }
        }
        if self.follows(Step::Nobles) {
            for noble in self.nobles() {
                let needed = noble.requirement.iter().zip(&self.me.bonuses);
                for (demand, (need, own)) in demand.iter_mut().zip(needed) {
                    demand.nobles += u8::from(own < need);
                }
            }
        }
        demand
    }

    fn describe(&self, id: CardId) -> CardWorth {
        let card = id.card();
        CardWorth {
            card: id,
            value: self.worth(card),
            price: self.price(card),
            turns: self.turns(&missing_gems(self.me, card)),
            demand: self.demand[card.bonus as usize],
        }
    }

    fn price(&self, card: &Card) -> u8 {
        self.me.discounted_cost(card).iter().sum()
    }

    /// Points of the player after buying the card, with the noble that it brings.
    fn points_after(&self, player: &Player, card: &Card) -> u8 {
        let mut bonuses = player.bonuses;
        bonuses[card.bonus as usize] += 1;
        let visits = |noble: &Noble| (0..bonuses.len()).all(|i| bonuses[i] >= noble.requirement[i]);
        let from_noble = if self.nobles().any(visits) {
            Noble::POINTS
        } else {
            0
        };
        player.points + card.points + from_noble
    }

    /// Cards with the highest worth for each turn that they take.
    fn wanted_cards(&self) -> ArrayVec<CardId, 2> {
        let score = |id: CardId| {
            let worth = self.worth(id.card());
            if !self.follows(Step::Hurrying) {
                return worth;
            }
            let turns = self.turns_until(self.me, id.card());
            if worth > 0.0 {
                worth / (1.0 + turns)
            } else {
                worth - turns
            }
        };
        let mut cards: Vec<_> = self.in_reach().map(|id| (id, score(id))).collect();
        cards.sort_by(|(_, a), (_, b)| b.total_cmp(a));
        cards.into_iter().map(|(id, _)| id).take(2).collect()
    }

    fn winning_cards_of_opponents(&self) -> Vec<CardId> {
        if !self.follows(Step::Blocking) {
            return Vec::new();
        }
        let wins = |other: &Player, id: CardId| {
            self.points_after(other, id.card()) >= WINNING_POINTS && can_buy(other, id)
        };
        let cards = self.view.table().iter().flatten().flatten().copied();
        cards
            .filter(|&id| self.opponents().any(|other| wins(other, id)))
            .collect()
    }

    /// Turns of collecting before the player can buy the card, and a little more for each
    /// missing gem.
    fn turns_until(&self, player: &Player, card: &Card) -> f32 {
        let missing = missing_gems(player, card);
        let total: u8 = missing.iter().sum();
        f32::from(self.turns(&missing)) + FOR_MISSING_GEM * f32::from(total)
    }

    fn turns(&self, missing: &Gems) -> u8 {
        let of_one_color = |(&missing, &bank): (&u8, &u8)| {
            // The first two can be taken together.
            if missing >= 2 && bank >= 4 {
                missing - 1
            } else {
                missing
            }
        };
        let longest = missing.iter().zip(self.view.bank()).map(of_one_color).max();
        let total: u8 = missing.iter().sum();
        total.div_ceil(3).max(longest.unwrap_or(0))
    }

    fn follows(&self, step: Step) -> bool {
        self.left_out != Some(step)
    }

    fn on_table(&self, tier: u8, slot: u8) -> Option<CardId> {
        self.view.table()[tier as usize - 1][slot as usize]
    }

    /// Cards on the table and own reserved ones.
    fn in_reach(&self) -> impl Iterator<Item = CardId> {
        let on_table = self.view.table().iter().flatten().flatten().copied();
        let in_hand = self.me.reserved.iter().filter_map(|reserved| reserved.card);
        on_table.chain(in_hand)
    }

    fn opponents(&self) -> impl Iterator<Item = &Player> {
        let players = self.view.players().iter().enumerate();
        let others = players.filter(|&(seat, _)| seat != self.seat);
        others.map(|(_, player)| player)
    }

    fn nobles(&self) -> impl Iterator<Item = &'static Noble> {
        self.view.nobles().iter().flatten().map(|id| id.noble())
    }
}

fn can_buy(player: &Player, id: CardId) -> bool {
    player.default_payment(id.card()).is_some()
}

/// Gems that the player lacks for the card, after using gold for the scarcest colors.
fn missing_gems(player: &Player, card: &Card) -> Gems {
    let mut missing = player.discounted_cost(card);
    for (missing, own) in missing.iter_mut().zip(&player.tokens) {
        *missing = missing.saturating_sub(*own);
    }
    for _ in 0..player.tokens[GOLD] {
        let largest = missing.iter_mut().max().expect("there are five colors");
        *largest = largest.saturating_sub(1);
    }
    missing
}
