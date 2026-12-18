use std::fmt;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum GameError {
    InvalidSetup,
    IllegalMove,
    InvalidPayment,
    UnexpectedReveal,
    ImpossibleCard,
    UnknownMove,
}

impl fmt::Display for GameError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            GameError::InvalidSetup => "invalid number of players, cards or nobles",
            GameError::IllegalMove => "move is not legal in the current position",
            GameError::InvalidPayment => "payment does not match the card cost",
            GameError::UnexpectedReveal => "no such card is waiting to be revealed",
            GameError::ImpossibleCard => "card is already visible or has the wrong tier",
            GameError::UnknownMove => "text does not describe a move",
        })
    }
}

impl std::error::Error for GameError {}
