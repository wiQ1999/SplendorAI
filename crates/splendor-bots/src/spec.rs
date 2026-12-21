use std::path::Path;
use std::str::FromStr;
use std::sync::Arc;

use crate::evaluator::{Evaluator, HeuristicEvaluator};
use crate::{
    Bot, Budget, Greedy, Mcts, ModelError, Network, Planner, PolicyBot, Random, RuleBot, SearchBot,
    SearchSettings, Step, TreeBot, Trees, Weights,
};

/// A bot described by text, with its model already loaded:
///
/// - `random`, `greedy`, `evolved`,
/// - `plan`, or `plan,without=<step>`, a plan for people,
/// - `mcts,<iterations>`,
/// - `trees,<file>`,
/// - `policy,<file>`,
/// - `search,<file or "evolved">,<iterations>[,<setting>=<value>...]`, where the settings
///   `exploration` and `penalty` change `SearchSettings`, and `without=<habit>` forbids some
///   moves,
/// - `rules,<file>`, a small tree that rates moves.
#[derive(Clone)]
pub enum BotSpec {
    Random,
    Greedy,
    Evolved,
    Plan(Option<Step>),
    Mcts(u32),
    Trees(Arc<Trees>),
    Rules(Arc<Trees>),
    Policy(Arc<Network>),
    Search {
        evaluator: Arc<dyn Evaluator>,
        iterations: u32,
        settings: SearchSettings,
    },
}

impl FromStr for BotSpec {
    type Err = ModelError;

    fn from_str(text: &str) -> Result<Self, Self::Err> {
        let parts: Vec<&str> = text.split(',').collect();
        match parts[..] {
            ["random"] => Ok(BotSpec::Random),
            ["greedy"] => Ok(BotSpec::Greedy),
            ["evolved"] => Ok(BotSpec::Evolved),
            ["plan"] => Ok(BotSpec::Plan(None)),
            ["plan", option] => {
                let step = option.strip_prefix("without=");
                Ok(BotSpec::Plan(Some(
                    step.ok_or(ModelError::UnknownBot)?.parse()?,
                )))
            }
            ["mcts", iterations] => Ok(BotSpec::Mcts(number(iterations)?)),
            ["trees", file] => Ok(BotSpec::Trees(Trees::load(Path::new(file))?)),
            ["rules", file] => Ok(BotSpec::Rules(Trees::load(Path::new(file))?)),
            ["policy", file] => Ok(BotSpec::Policy(Network::load(Path::new(file))?)),
            ["search", source, iterations, ref options @ ..] => {
                let mut settings = SearchSettings::default();
                for option in options {
                    let (name, value) = option.split_once('=').ok_or(ModelError::UnknownBot)?;
                    match name {
                        "exploration" => settings.exploration = number(value)?,
                        "without" => settings.given_up = Some(value.parse()?),
                        "penalty" => settings.first_visit_penalty = number(value)?,
                        _ => return Err(ModelError::UnknownBot),
                    }
                }
                Ok(BotSpec::Search {
                    evaluator: BotSpec::evaluator(source)?,
                    iterations: number(iterations)?,
                    settings,
                })
            }
            _ => Err(ModelError::UnknownBot),
        }
    }
}

impl BotSpec {
    /// Loads a network, or the evolved heuristic for the name `evolved`.
    pub fn evaluator(source: &str) -> Result<Arc<dyn Evaluator>, ModelError> {
        match source {
            "evolved" => Ok(Arc::new(HeuristicEvaluator::evolved())),
            file => Ok(Arc::new(Network::load(Path::new(file))?)),
        }
    }

    pub fn create(&self, seed: u64) -> Box<dyn Bot + Send + Sync> {
        match self {
            BotSpec::Random => Box::new(Random::new(seed)),
            BotSpec::Greedy => Box::new(Greedy::new(Weights::default(), seed)),
            BotSpec::Evolved => Box::new(Greedy::evolved(seed)),
            BotSpec::Plan(left_out) => Box::new(Planner::new(*left_out, seed)),
            BotSpec::Mcts(iterations) => {
                Box::new(Mcts::new(Budget::Iterations(*iterations), 1, seed))
            }
            BotSpec::Trees(trees) => Box::new(TreeBot::new(trees.clone(), seed)),
            BotSpec::Rules(trees) => Box::new(RuleBot::new(trees.clone(), seed)),
            BotSpec::Policy(network) => Box::new(PolicyBot::new(network.clone(), seed)),
            BotSpec::Search {
                evaluator,
                iterations,
                settings,
            } => {
                let budget = Budget::Iterations(*iterations);
                let bot = SearchBot::new(evaluator.clone(), budget, 1, seed);
                Box::new(bot.with_settings(*settings))
            }
        }
    }
}

fn number<T: FromStr>(text: &str) -> Result<T, ModelError> {
    text.parse().map_err(|_| ModelError::UnknownBot)
}
