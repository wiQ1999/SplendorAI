use pyo3::prelude::*;

mod bot;
mod game;
mod types;

#[pymodule]
mod splendor_engine {
    use pyo3::prelude::*;
    use pyo3::types::PyTuple;

    #[pymodule_export]
    use crate::bot::{
        Bot, CardWorth, Effect, Network, Plan, RankedMove, Stop, Trees, effects, plan,
    };
    #[pymodule_export]
    use crate::game::Game;
    #[pymodule_export]
    use crate::types::{Card, Noble, Player, Reserved};

    #[pymodule_init]
    fn init(module: &Bound<'_, PyModule>) -> PyResult<()> {
        let py = module.py();
        let moves = rules::Move::all().iter().map(ToString::to_string);
        module.add(
            "CARDS",
            PyTuple::new(py, rules::CARDS.iter().map(Card::from))?,
        )?;
        module.add(
            "NOBLES",
            PyTuple::new(py, rules::NOBLES.iter().map(Noble::from))?,
        )?;
        module.add("MOVES", PyTuple::new(py, moves.collect::<Vec<_>>())?)
    }
}
