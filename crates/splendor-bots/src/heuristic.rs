use splendor_engine::{Card, Game, Noble, Player};

const WINNING_POINTS: f32 = 15.0;
const BEST_PROSPECTS: usize = 3;

macro_rules! weights {
    ($($(#[$doc:meta])* $name:ident = $default:expr,)*) => {
        /// Importance of each feature of a position.
        #[derive(Clone, Copy, Debug, PartialEq)]
        pub struct Weights {
            $($(#[$doc])* pub $name: f32,)*
        }

        impl Default for Weights {
            /// Values chosen by hand.
            fn default() -> Self {
                Weights { $($name: $default,)* }
            }
        }

        impl Weights {
            pub const NAMES: &'static [&'static str] = &[$(stringify!($name),)*];
            pub const COUNT: usize = Self::NAMES.len();

            pub fn to_array(self) -> [f32; Self::COUNT] {
                [$(self.$name,)*]
            }

            pub fn from_array(values: [f32; Self::COUNT]) -> Self {
                let [$($name,)*] = values;
                Weights { $($name,)* }
            }
        }
    };
}

weights! {
    points = 10.0,
    /// Added once the player has enough points to end the game.
    finish = 0.0,
    bonus = 8.0,
    /// How much of the value of a bonus is gone when the player reaches 15 points.
    bonus_fade = 0.0,
    /// Value lost by each bonus for every earlier one of the same color.
    bonus_repeat = 0.0,
    gem = 0.3,
    gem_variety = 0.0,
    gold = 0.8,
    /// Value of a card within reach, per prestige point and for its bonus.
    card_points = 2.0,
    card_bonus = 2.0,
    /// Extra value of a card whose bonus is still needed by a noble.
    card_noble = 0.0,
    /// How quickly the value of a card falls with the square of the missing tokens.
    distance = 1.0,
    second_prospect = 0.0,
    third_prospect = 0.0,
    /// Value of each bonus that counts towards a noble.
    noble = 0.5,
    /// Value of nobles that are almost earned.
    noble_near = 0.0,
    reserved = 0.0,
    /// Worth of the best card that an opponent can buy at once.
    threat = 0.0,
}

impl Weights {
    /// How good a position is for a player. Only differences between positions matter.
    pub fn score(&self, game: &Game, seat: usize) -> f32 {
        let player = &game.players()[seat];
        let progress = (f32::from(player.points) / WINNING_POINTS).min(1.0);
        let finish = if progress >= 1.0 { self.finish } else { 0.0 };

        self.points * f32::from(player.points)
            + finish
            + self.bonuses(player) * (1.0 - self.bonus_fade * progress)
            + self.tokens(player)
            + self.prospects(game, player)
            + self.nobles(game, player)
            + self.reserved * player.reserved.len() as f32
            - self.threats(game, seat)
    }

    fn bonuses(&self, player: &Player) -> f32 {
        let value = |&count: &u8| {
            let count = f32::from(count);
            count * self.bonus - self.bonus_repeat * count * (count - 1.0) / 2.0
        };
        player.bonuses.iter().map(value).sum()
    }

    fn tokens(&self, player: &Player) -> f32 {
        let gems = &player.tokens[..5];
        let count: u8 = gems.iter().sum();
        let colors = gems.iter().filter(|&&n| n > 0).count();
        self.gem * f32::from(count)
            + self.gem_variety * colors as f32
            + self.gold * f32::from(player.tokens[5])
    }

    /// Value of the cards that the player is closest to.
    fn prospects(&self, game: &Game, player: &Player) -> f32 {
        let wanted = wanted_by_nobles(game, player);
        let on_table = game.table().iter().flatten().flatten();
        let in_hand = player.reserved.iter().filter_map(|r| r.card.as_ref());
        let mut best = [0.0f32; BEST_PROSPECTS];
        for id in on_table.chain(in_hand) {
            let card = id.card();
            let missing = f32::from(missing_tokens(player, card));
            let worth = self.worth(card, wanted[card.bonus as usize])
                / (1.0 + self.distance.max(0.0) * missing * missing);
            insert_descending(&mut best, worth);
        }
        best[0] + self.second_prospect * best[1] + self.third_prospect * best[2]
    }

    fn worth(&self, card: &Card, wanted_by_noble: bool) -> f32 {
        let for_noble = if wanted_by_noble {
            self.card_noble
        } else {
            0.0
        };
        self.card_points * f32::from(card.points) + self.card_bonus + for_noble
    }

    fn nobles(&self, game: &Game, player: &Player) -> f32 {
        let value = |noble: &Noble| {
            let needed: u8 = noble.requirement.iter().sum();
            let missing = missing_bonuses(player, noble);
            let near = 1.0 / (1.0 + f32::from(missing));
            self.noble * f32::from(needed - missing) + self.noble_near * near * near
        };
        let nobles = game.nobles().iter().flatten();
        nobles.map(|id| value(id.noble())).sum()
    }

    fn threats(&self, game: &Game, seat: usize) -> f32 {
        if self.threat == 0.0 {
            return 0.0;
        }
        let opponents = game.players().iter().enumerate();
        let opponents = opponents.filter(|&(other, _)| other != seat);
        let best_purchase = |(_, player): (usize, &Player)| {
            let cards = game.table().iter().flatten().flatten().map(|id| id.card());
            let affordable = cards.filter(|card| missing_tokens(player, card) == 0);
            let worths = affordable.map(|card| self.worth(card, false));
            worths.fold(0.0, f32::max)
        };
        self.threat * opponents.map(best_purchase).fold(0.0, f32::max)
    }
}

/// Tokens that a player still has to collect to buy a card, counting gold as any color.
pub(crate) fn missing_tokens(player: &Player, card: &Card) -> u8 {
    let cost = player.discounted_cost(card);
    let due = cost.iter().zip(&player.tokens);
    let short: u8 = due.map(|(due, own)| due.saturating_sub(*own)).sum();
    short.saturating_sub(player.tokens[5])
}

pub(crate) fn missing_bonuses(player: &Player, noble: &Noble) -> u8 {
    let needed = noble.requirement.iter().zip(&player.bonuses);
    needed.map(|(need, have)| need.saturating_sub(*have)).sum()
}

fn wanted_by_nobles(game: &Game, player: &Player) -> [bool; 5] {
    let mut wanted = [false; 5];
    for id in game.nobles().iter().flatten() {
        let needed = id.noble().requirement.iter().zip(&player.bonuses);
        for (wanted, (need, have)) in wanted.iter_mut().zip(needed) {
            *wanted |= have < need;
        }
    }
    wanted
}

fn insert_descending(best: &mut [f32], mut value: f32) {
    for slot in best {
        if value > *slot {
            std::mem::swap(slot, &mut value);
        }
    }
}
