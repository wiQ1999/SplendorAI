//! Strength estimated from who wins, for games of any number of players.

/// One game: the bots that took part and how the win was shared.
pub struct Table {
    pub bots: Vec<usize>,
    pub rewards: Vec<f32>,
}

const ELO_PER_TENFOLD: f64 = 400.0;
const ITERATIONS: usize = 500;
/// Imaginary games against an average bot, half of them won. They keep the rating of a bot
/// that never wins finite.
const PRIOR_GAMES: f64 = 1.0;

/// Elo-like ratings, with `anchor` fixed at `anchor_rating`.
///
/// The chance of winning a table is the strength of a bot divided by the sum of strengths at
/// the table (the Bradley-Terry model for more players). Strengths come from the fixed-point
/// iteration of Hunter, "MM algorithms for generalized Bradley-Terry models" (2004).
pub fn rate<'a>(
    tables: impl Iterator<Item = &'a Table> + Clone,
    bots: usize,
    anchor: usize,
    anchor_rating: f64,
) -> Vec<f64> {
    let mut wins = vec![PRIOR_GAMES / 2.0; bots];
    for table in tables.clone() {
        for (&bot, &reward) in table.bots.iter().zip(&table.rewards) {
            wins[bot] += f64::from(reward);
        }
    }
    let mut strengths = vec![1.0f64; bots];
    for _ in 0..ITERATIONS {
        let prior = strengths.iter().map(|s| PRIOR_GAMES / (s + 1.0));
        let mut weights: Vec<f64> = prior.collect();
        for table in tables.clone() {
            let total: f64 = table.bots.iter().map(|&bot| strengths[bot]).sum();
            for &bot in &table.bots {
                weights[bot] += 1.0 / total;
            }
        }
        for (strength, (won, weight)) in strengths.iter_mut().zip(wins.iter().zip(&weights)) {
            *strength = won / weight;
        }
        let mean = strengths.iter().map(|s| s.ln()).sum::<f64>() / bots as f64;
        strengths.iter_mut().for_each(|s| *s /= mean.exp());
    }
    let elo = |strength: f64| ELO_PER_TENFOLD * strength.log10();
    let shift = anchor_rating - elo(strengths[anchor]);
    strengths.into_iter().map(|s| elo(s) + shift).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn duels(results: &[(usize, usize, usize)]) -> Vec<Table> {
        let repeat = |&(winner, loser, count): &(usize, usize, usize)| {
            let table = move || Table {
                bots: vec![winner, loser],
                rewards: vec![1.0, 0.0],
            };
            std::iter::repeat_with(table).take(count)
        };
        results.iter().flat_map(repeat).collect()
    }

    #[test]
    fn ratio_of_wins_sets_the_difference() {
        let tables = duels(&[(0, 1, 10_000), (1, 0, 1_000)]);
        let ratings = rate(tables.iter(), 2, 1, 1000.0);
        assert!((ratings[1] - 1000.0).abs() < 1e-9);
        assert!((ratings[0] - 1400.0).abs() < 2.0);
    }

    #[test]
    fn bots_that_never_met_are_compared_through_others() {
        let tables = duels(&[(0, 1, 750), (1, 0, 250), (1, 2, 750), (2, 1, 250)]);
        let ratings = rate(tables.iter(), 3, 1, 0.0);
        assert!((ratings[0] + ratings[2]).abs() < 5.0);
        assert!(ratings[0] > 180.0);
    }

    #[test]
    fn a_bot_without_wins_has_a_finite_rating() {
        let tables = duels(&[(0, 1, 50)]);
        let ratings = rate(tables.iter(), 2, 0, 0.0);
        assert!(ratings[1].is_finite() && ratings[1] < -400.0);
    }
}
