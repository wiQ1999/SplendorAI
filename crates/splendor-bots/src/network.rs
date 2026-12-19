use std::path::Path;
use std::sync::Arc;

use rand::SeedableRng;
use rand_pcg::Pcg64;
use safetensors::{Dtype, SafeTensors};
use splendor_engine::Game;

use crate::encoding::{ACTIONS, Action, FEATURES, SEATS, encode, legal_actions};
use crate::evaluator::{Evaluation, Evaluator, ranked_by_prior, softmax};
use crate::{Bot, ModelError, RankedMove};

/// Outputs computed together. Their sums fit in the registers of common processors.
const TILE: usize = 64;

/// A trained network: an embedding of the active features, residual layers, and two heads.
///
/// Weights are written by `training/src/splendor_training/network.py`.
pub struct Network {
    /// Every feature is an input of this layer, with the value 0 or 1.
    embedding: Columns,
    residual: Vec<Columns>,
    policy: Columns,
    value_hidden: Columns,
    value: Columns,
}

/// A linear layer. Weights are grouped by input, so that inputs equal to zero cost nothing.
struct Columns {
    /// Weights of all inputs for the first tile of outputs, then for the next one.
    weights: Vec<Tile>,
    bias: Vec<Tile>,
    outputs: usize,
}

/// Aligned to the cache lines of the processor.
#[derive(Clone, Copy)]
#[repr(align(64))]
struct Tile([f32; TILE]);

impl Columns {
    /// `weights` are grouped by input.
    fn new(weights: &[f32], bias: &[f32]) -> Self {
        let outputs = bias.len();
        let starts = (0..outputs).step_by(TILE);
        let tile = |row: &[f32], start: usize| {
            let mut tile = Tile([0.0; TILE]);
            let values = &row[start..outputs.min(start + TILE)];
            tile.0[..values.len()].copy_from_slice(values);
            tile
        };
        let rows = || weights.chunks(outputs);
        let of_tile = |start| rows().map(move |row| tile(row, start));
        Columns {
            weights: starts.clone().flat_map(of_tile).collect(),
            bias: starts.map(|start| tile(bias, start)).collect(),
            outputs,
        }
    }

    fn inputs(&self) -> usize {
        self.weights.len() / self.bias.len()
    }

    /// Sum of the weights of all inputs, multiplied by their values.
    fn apply(&self, inputs: &[(u16, f32)]) -> Vec<f32> {
        let mut outputs = Vec::with_capacity(self.bias.len() * TILE);
        let weights = self.weights.chunks(self.inputs());
        for (bias, weights) in self.bias.iter().zip(weights) {
            outputs.extend_from_slice(&sum_tile(bias, weights, inputs).0);
        }
        outputs.truncate(self.outputs);
        outputs
    }
}

/// Adds `value * weights[input]` for every input.
///
/// Inputs are taken by four, because each addition to a sum has to wait for the previous one.
fn sum_tile(bias: &Tile, weights: &[Tile], inputs: &[(u16, f32)]) -> Tile {
    let mut sums = *bias;
    let (groups, rest) = inputs.as_chunks::<4>();
    for group in groups {
        let [a, b, c, d] = group.map(|(input, _)| &weights[usize::from(input)].0);
        let values = group.map(|(_, value)| value);
        for i in 0..TILE {
            let first = a[i] * values[0] + b[i] * values[1];
            let second = c[i] * values[2] + d[i] * values[3];
            sums.0[i] += first + second;
        }
    }
    for &(input, value) in rest {
        let weights = &weights[usize::from(input)].0;
        for i in 0..TILE {
            sums.0[i] += weights[i] * value;
        }
    }
    sums
}

fn relu(values: &mut [f32]) {
    for x in values {
        *x = x.max(0.0);
    }
}

/// Positions and values of the numbers other than zero. Writing every number and keeping
/// only some avoids branches, which the processor could not predict.
fn nonzero(values: &[f32]) -> Vec<(u16, f32)> {
    let mut found = vec![(0, 0.0); values.len()];
    let mut count = 0;
    for (i, &value) in values.iter().enumerate() {
        found[count] = (i as u16, value);
        count += usize::from(value != 0.0);
    }
    found.truncate(count);
    found
}

impl Network {
    pub fn load(path: &Path) -> Result<Arc<Network>, ModelError> {
        let bytes = std::fs::read(path).map_err(|_| ModelError::Unreadable)?;
        Network::from_bytes(&bytes).map(Arc::new)
    }

    pub fn from_bytes(bytes: &[u8]) -> Result<Network, ModelError> {
        let tensors = SafeTensors::deserialize(bytes).map_err(|_| ModelError::Unreadable)?;
        let embedding_bias = floats(&tensors, "embedding_bias")?;
        let hidden = embedding_bias.len();
        let columns = |name: &str| {
            let weights = floats(&tensors, &format!("{name}.weight"))?;
            let bias = floats(&tensors, &format!("{name}.bias"))?;
            let outputs = bias.len();
            if outputs == 0 || !weights.len().is_multiple_of(outputs) {
                return Err(ModelError::WrongShape);
            }
            // PyTorch groups the weights by output.
            let inputs = weights.len() / outputs;
            let of_input = |input| (0..outputs).map(move |output| output * inputs + input);
            let order = (0..inputs).flat_map(of_input);
            let weights: Vec<f32> = order.map(|i| weights[i]).collect();
            Ok(Columns::new(&weights, &bias))
        };
        let depth = (0..).take_while(|i| tensors.tensor(&format!("residual.{i}.bias")).is_ok());
        let residual = depth.map(|i| columns(&format!("residual.{i}")));
        let embedding = floats(&tensors, "embedding.weight")?;
        if hidden == 0 || embedding.len() != hidden * FEATURES {
            return Err(ModelError::WrongShape);
        }
        let network = Network {
            embedding: Columns::new(&embedding, &embedding_bias),
            residual: residual.collect::<Result<_, _>>()?,
            policy: columns("policy")?,
            value_hidden: columns("value_hidden")?,
            value: columns("value")?,
        };
        let has_shape =
            |layer: &Columns, inputs, outputs| layer.inputs() == inputs && layer.outputs == outputs;
        let fits = network
            .residual
            .iter()
            .all(|l| has_shape(l, hidden, hidden))
            && has_shape(&network.policy, hidden, ACTIONS)
            && network.value_hidden.inputs() == hidden
            && has_shape(&network.value, network.value_hidden.outputs, SEATS);
        fits.then_some(network).ok_or(ModelError::WrongShape)
    }

    /// Raw scores of the given moves and of each seat, counted from the current player.
    fn forward(&self, features: &[u16], actions: &[Action]) -> (Vec<f32>, [f32; SEATS]) {
        let mut active = Vec::with_capacity(features.len());
        for &feature in features {
            active.push((feature, 1.0));
        }
        let mut state = self.embedding.apply(&active);
        relu(&mut state);
        for layer in &self.residual {
            let mut change = layer.apply(&nonzero(&state));
            relu(&mut change);
            for (x, d) in state.iter_mut().zip(&change) {
                *x += d;
            }
        }
        let inputs = nonzero(&state);
        let scores = self.policy.apply(&inputs);
        let policy = actions.iter().map(|a| scores[usize::from(a.index)]);
        let policy = policy.collect();
        let mut value_state = self.value_hidden.apply(&inputs);
        relu(&mut value_state);
        let scores = self.value.apply(&nonzero(&value_state));
        let mut value = [0.0; SEATS];
        value.copy_from_slice(&scores);
        (policy, value)
    }
}

/// Turns raw scores into move probabilities and win chances by absolute seat.
fn finish(game: &Game, mut priors: Vec<f32>, value: [f32; SEATS]) -> Evaluation {
    softmax(&mut priors);
    let seats = game.players().len();
    let mut relative = value;
    softmax(&mut relative[..seats]);
    let mut chances = [0.0; SEATS];
    for offset in 0..seats {
        chances[(game.current_player() + offset) % seats] = relative[offset];
    }
    Evaluation { priors, chances }
}

pub(crate) fn floats(tensors: &SafeTensors<'_>, name: &str) -> Result<Vec<f32>, ModelError> {
    let tensor = tensors.tensor(name).map_err(|_| ModelError::WrongShape)?;
    if tensor.dtype() != Dtype::F32 {
        return Err(ModelError::WrongShape);
    }
    let (values, _) = tensor.data().as_chunks::<4>();
    Ok(values.iter().copied().map(f32::from_le_bytes).collect())
}

impl Evaluator for Arc<Network> {
    fn evaluate(&self, game: &Game, actions: &[Action]) -> Evaluation {
        let (policy, value) = self.forward(&encode(game), actions);
        finish(game, policy, value)
    }
}

/// Plays the move that the network finds most promising, without looking ahead.
pub struct PolicyBot {
    network: Arc<Network>,
    rng: Pcg64,
}

impl PolicyBot {
    pub fn new(network: Arc<Network>, seed: u64) -> Self {
        PolicyBot {
            network,
            rng: Pcg64::seed_from_u64(seed),
        }
    }
}

impl Bot for PolicyBot {
    fn rank(&mut self, view: &Game) -> Vec<RankedMove> {
        let actions = legal_actions(view);
        if actions.is_empty() {
            return Vec::new();
        }
        let evaluation = self.network.evaluate(view, &actions);
        ranked_by_prior(&actions, &evaluation.priors, &mut self.rng)
    }
}
