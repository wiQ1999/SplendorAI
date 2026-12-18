use splendor_engine::{CARDS, CardSet, Gem, NOBLES, TIERS};

#[test]
fn every_tier_has_equal_numbers_of_each_bonus() {
    for (tier, per_color) in TIERS.into_iter().zip([8, 6, 4]) {
        for gem in Gem::ALL {
            let cards = CARDS.iter().filter(|c| c.tier == tier && c.bonus == gem);
            assert_eq!(cards.count(), per_color);
        }
    }
}

#[test]
fn tier_sets_match_card_tiers() {
    for tier in TIERS {
        assert!(
            CardSet::of_tier(tier)
                .iter()
                .all(|id| id.card().tier == tier)
        );
    }
    let total: usize = TIERS.map(|tier| CardSet::of_tier(tier).len()).iter().sum();
    assert_eq!(total, CARDS.len());
}

#[test]
fn cards_and_nobles_are_unique() {
    assert!((1..CARDS.len()).all(|i| !CARDS[..i].contains(&CARDS[i])));
    assert!((1..NOBLES.len()).all(|i| !NOBLES[..i].contains(&NOBLES[i])));
}
