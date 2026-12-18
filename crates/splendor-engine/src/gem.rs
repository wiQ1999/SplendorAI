use std::fmt;

/// Counts per gem color, indexed by `Gem`.
pub type Gems = [u8; 5];

/// Counts per gem color followed by gold, indexed by `Token::index`.
pub type Tokens = [u8; 6];

pub const GOLD: usize = 5;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[repr(u8)]
pub enum Gem {
    Diamond,
    Sapphire,
    Emerald,
    Ruby,
    Onyx,
}

impl Gem {
    pub const ALL: [Gem; 5] = [
        Gem::Diamond,
        Gem::Sapphire,
        Gem::Emerald,
        Gem::Ruby,
        Gem::Onyx,
    ];

    pub fn letter(self) -> char {
        ['D', 'S', 'E', 'R', 'O'][self as usize]
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Token {
    Gem(Gem),
    Gold,
}

impl Token {
    pub const ALL: [Token; 6] = [
        Token::Gem(Gem::Diamond),
        Token::Gem(Gem::Sapphire),
        Token::Gem(Gem::Emerald),
        Token::Gem(Gem::Ruby),
        Token::Gem(Gem::Onyx),
        Token::Gold,
    ];

    pub fn index(self) -> usize {
        match self {
            Token::Gem(gem) => gem as usize,
            Token::Gold => GOLD,
        }
    }
}

impl fmt::Display for Token {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Token::Gem(gem) => write!(f, "{}", gem.letter()),
            Token::Gold => write!(f, "G"),
        }
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub struct GemSet(u8);

impl GemSet {
    pub fn all_of_size(size: usize) -> impl Iterator<Item = GemSet> {
        (0..1 << Gem::ALL.len())
            .map(GemSet)
            .filter(move |set| set.len() == size)
    }

    pub fn len(self) -> usize {
        self.0.count_ones() as usize
    }

    pub fn is_empty(self) -> bool {
        self.0 == 0
    }

    pub fn contains(self, gem: Gem) -> bool {
        self.0 & (1 << gem as u8) != 0
    }

    pub fn is_subset(self, other: GemSet) -> bool {
        self.0 & !other.0 == 0
    }

    pub fn iter(self) -> impl Iterator<Item = Gem> {
        Gem::ALL.into_iter().filter(move |&gem| self.contains(gem))
    }
}

impl FromIterator<Gem> for GemSet {
    fn from_iter<I: IntoIterator<Item = Gem>>(gems: I) -> Self {
        GemSet(gems.into_iter().fold(0, |bits, gem| bits | 1 << gem as u8))
    }
}
