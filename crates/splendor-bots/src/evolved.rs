//! Weights found by `lab evolve --generations 100 --population 20 --games 1000`.

use crate::Weights;

impl Weights {
    /// For 2, 3 and 4 players.
    pub const EVOLVED: [Weights; 3] = [TWO_PLAYERS, THREE_PLAYERS, FOUR_PLAYERS];
}

const TWO_PLAYERS: Weights = Weights {
    points: 10.000,
    finish: 28.727,
    bonus: 8.406,
    bonus_fade: 0.993,
    bonus_repeat: 2.029,
    gem: 0.345,
    gem_variety: 0.940,
    gold: 0.767,
    card_points: 2.461,
    card_bonus: 1.061,
    card_noble: 1.787,
    distance: 0.569,
    second_prospect: 0.494,
    third_prospect: 1.028,
    noble: 1.942,
    noble_near: 16.592,
    reserved: -4.130,
    threat: 1.979,
};

const THREE_PLAYERS: Weights = Weights {
    points: 10.000,
    finish: 11.278,
    bonus: 10.221,
    bonus_fade: 1.070,
    bonus_repeat: 3.467,
    gem: 0.671,
    gem_variety: 1.195,
    gold: -0.110,
    card_points: 1.885,
    card_bonus: -1.894,
    card_noble: 3.547,
    distance: 0.555,
    second_prospect: 0.254,
    third_prospect: 0.863,
    noble: 1.414,
    noble_near: 27.865,
    reserved: -0.017,
    threat: 1.233,
};

const FOUR_PLAYERS: Weights = Weights {
    points: 10.000,
    finish: 6.777,
    bonus: 7.845,
    bonus_fade: 1.175,
    bonus_repeat: 1.829,
    gem: 0.349,
    gem_variety: 1.481,
    gold: 1.785,
    card_points: 1.852,
    card_bonus: -3.740,
    card_noble: 4.854,
    distance: 0.994,
    second_prospect: 0.102,
    third_prospect: 0.711,
    noble: 0.959,
    noble_near: 20.742,
    reserved: -2.060,
    threat: 1.032,
};
