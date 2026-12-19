use serde_json::json;
use splendor_engine::{CARDS, NOBLES};

/// Prints all cards and nobles as JSON, for programs outside of Rust.
pub fn run() {
    let cards: Vec<_> = CARDS
        .iter()
        .map(|card| {
            json!({
                "tier": card.tier,
                "bonus": card.bonus as u8,
                "points": card.points,
                "cost": card.cost,
            })
        })
        .collect();
    let nobles: Vec<_> = NOBLES.iter().map(|noble| noble.requirement).collect();
    println!("{}", json!({ "cards": cards, "nobles": nobles }));
}
