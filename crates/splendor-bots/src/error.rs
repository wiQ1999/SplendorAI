use std::fmt;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ModelError {
    UnknownBot,
    Unreadable,
    WrongShape,
}

impl std::error::Error for ModelError {}

impl fmt::Display for ModelError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            ModelError::UnknownBot => "unknown bot",
            ModelError::Unreadable => "the model file cannot be read",
            ModelError::WrongShape => "the model does not fit this version of the program",
        })
    }
}
