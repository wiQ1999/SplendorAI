//! Training samples as fixed-size binary records, read by `splendor_training/records.py`.

use splendor_bots::encoding::{ACTIONS, Action, FEATURES, Features, MAX_ACTIVE, MAX_LEGAL, SEATS};

/// Fills unused places in the lists of features and moves.
const NO_FEATURE: u16 = FEATURES as u16;
const NO_ACTION: u8 = ACTIONS as u8;

#[derive(Default)]
pub struct Record {
    bytes: Vec<u8>,
}

impl Record {
    pub fn features(&mut self, features: &Features) {
        let unused = std::iter::repeat_n(NO_FEATURE, MAX_ACTIVE - features.len());
        for feature in features.iter().copied().chain(unused) {
            self.bytes.extend(feature.to_le_bytes());
        }
    }

    pub fn actions(&mut self, actions: &[Action]) {
        self.bytes.extend(actions.iter().map(|action| action.index));
        let unused = MAX_LEGAL - actions.len();
        self.bytes.extend(std::iter::repeat_n(NO_ACTION, unused));
    }

    /// Probabilities in the order of the moves, as fractions of 65535.
    pub fn policy(&mut self, probabilities: &[f32]) {
        let unused = std::iter::repeat_n(0.0, MAX_LEGAL - probabilities.len());
        for probability in probabilities.iter().copied().chain(unused) {
            let fraction = (probability * f32::from(u16::MAX)).round() as u16;
            self.bytes.extend(fraction.to_le_bytes());
        }
    }

    /// Values given by absolute seat, stored starting from the player to move.
    pub fn by_seat(&mut self, values: &[f32], observer: usize, seats: usize) {
        for offset in 0..SEATS {
            let value = match offset < seats {
                true => values[(observer + offset) % seats],
                false => 0.0,
            };
            self.float(value);
        }
    }

    pub fn float(&mut self, value: f32) {
        self.bytes.extend(value.to_le_bytes());
    }

    pub fn byte(&mut self, value: u8) {
        self.bytes.push(value);
    }

    pub fn into_bytes(self) -> Vec<u8> {
        self.bytes
    }
}
