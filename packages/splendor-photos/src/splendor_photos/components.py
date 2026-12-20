"""Numbers that the networks use for the parts of the game."""

CARDS = 90
BACKS = 3
NOBLES = 10
TOKENS = 6
NOT_A_TOKEN = TOKENS
"""What the counter says instead of a color."""
TALLEST_STACK = 7
SUPPLY = {2: 4, 3: 5, 4: 7}
"""Tokens of each gem in play, by the number of players."""
GOLD_SUPPLY = 5

# What the detector finds.
CARD = 0
NOBLE = 1
COVERED = 2
"""A card under another one, with only its top in view."""
FIRST_TOKEN = 3
KINDS = FIRST_TOKEN + TOKENS

# What the reader tells apart: cards, backs of the three decks and nobles.
FIRST_BACK = CARDS
FIRST_NOBLE = FIRST_BACK + BACKS
FACES = FIRST_NOBLE + NOBLES
