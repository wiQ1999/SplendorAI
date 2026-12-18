use rand::SeedableRng;
use rand::seq::SliceRandom;
use rand_pcg::Pcg64;
use splendor_engine::{Card, Game, Player};

use crate::{Bot, RankedMove};

/// Importance of each feature of a position.
#[derive(Clone, Copy, Debug)]
pub struct Weights {
    pub points: f32,
    pub bonus: f32,
    pub gem: f32,
    pub gold: f32,
    /// Value of a card within reach, per prestige point and for its bonus.
    pub card_points: f32,
    pub card_bonus: f32,
    /// Value of each bonus that counts towards a noble.
    pub noble: f32,
}

impl Default for Weights {
    fn default() -> Self {
        Weights {
            points: 10.0,
            bonus: 8.0,
            gem: 0.3,
            gold: 0.8,
            card_points: 2.0,
            card_bonus: 2.0,
            noble: 0.5,
        }
    }
}

/// Looks one move ahead and picks the position that scores best.
pub struct Greedy {
    weights: Weights,
    rng: Pcg64,
}

impl Greedy {
    pub fn new(weights: Weights, seed: u64) -> Self {
        Greedy {
            weights,
            rng: Pcg64::seed_from_u64(seed),
        }
    }

    fn score(&self, game: &Game, seat: usize) -> f32 {
        let w = &self.weights;
        let player = &game.players()[seat];
        let gems: u8 = player.tokens[..5].iter().sum();
        let gold = player.tokens[5];
        let bonuses: u8 = player.bonuses.iter().sum();

        let on_table = game.table().iter().flatten().flatten();
        let in_hand = player.reserved.iter().filter_map(|r| r.card.as_ref());
        let best_prospect = on_table
            .chain(in_hand)
            .map(|id| self.prospect(player, id.card()))
            .fold(0.0, f32::max);

        let towards_nobles: u8 = game
            .nobles()
            .iter()
            .flatten()
            .map(|id| id.noble().requirement)
            .flat_map(|needed| {
                std::array::from_fn::<u8, 5, _>(|i| needed[i].min(player.bonuses[i]))
            })
            .sum();

        w.points * f32::from(player.points)
            + w.bonus * f32::from(bonuses)
            + w.gem * f32::from(gems)
            + w.gold * f32::from(gold)
            + w.noble * f32::from(towards_nobles)
            + best_prospect
    }

    /// Worth of a card, falling quickly with the number of missing tokens.
    fn prospect(&self, player: &Player, card: &Card) -> f32 {
        let cost = player.discounted_cost(card);
        let short: u8 = cost
            .iter()
            .zip(&player.tokens)
            .map(|(due, own)| due.saturating_sub(*own))
            .sum();
        let missing = f32::from(short.saturating_sub(player.tokens[5]));
        let worth = self.weights.card_points * f32::from(card.points) + self.weights.card_bonus;
        worth / (1.0 + missing * missing)
    }
}

impl Bot for Greedy {
    fn rank(&mut self, view: &Game) -> Vec<RankedMove> {
        let seat = view.current_player();
        let mut moves = view.legal_moves();
        moves.shuffle(&mut self.rng);
        let mut scored: Vec<_> = moves
            .into_iter()
            .map(|mv| {
                let mut next = view.clone();
                next.play_unchecked(mv);
                (mv, self.score(&next, seat))
            })
            .collect();
        scored.sort_by(|a, b| b.1.total_cmp(&a.1));
        let unrated = |(mv, _)| RankedMove {
            mv,
            win_chance: None,
        };
        scored.into_iter().map(unrated).collect()
    }
}
