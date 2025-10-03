from dataclasses import dataclass
from enum import Enum, auto


class Category(Enum):
    SUSPECT = auto()
    WEAPON = auto()
    ROOM = auto()

# Enumerations for classic Clue (English names).


class Suspect(Enum):
    SCARLETT = "Miss Scarlett"
    MUSTARD = "Colonel Mustard"
    WHITE = "Mrs. White"
    GREEN = "Reverend Green"
    PEACOCK = "Mrs. Peacock"
    PLUM = "Professor Plum"


class Weapon(Enum):
    CANDLESTICK = "Candlestick"
    KNIFE = "Knife"
    LEAD_PIPE = "Lead Pipe"
    REVOLVER = "Revolver"
    ROPE = "Rope"
    WRENCH = "Wrench"


class Room(Enum):
    KITCHEN = "Kitchen"
    BALLROOM = "Ballroom"
    CONSERVATORY = "Conservatory"
    DINING_ROOM = "Dining Room"
    BILLIARD = "Billiard Room"
    LIBRARY = "Library"
    LOUNGE = "Lounge"
    HALL = "Hall"
    STUDY = "Study"


@dataclass(frozen=True)
class Card:
    """Represents a single card in the game."""
    category: Category
    name: str

    def __str__(self) -> str:
        return f"{self.name}"
