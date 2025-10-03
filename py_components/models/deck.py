import random
from dataclasses import dataclass
from typing import List, Tuple
from .cards import Category, Card, Suspect, Weapon, Room


@dataclass
class Envelope:
    """Holds the hidden solution: one Suspect, one Weapon, one Room."""
    suspect: Card
    weapon: Card
    room: Card


class Deck:
    """Builds and manages the full deck (minus the envelope)."""

    def __init__(self, rng: random.Random | None = None):
        self.rng = rng or random.Random()
        self.cards: List[Card] = []
        self._build_deck()

    def _build_deck(self):
        # Build cards from enums.
        for s in Suspect:
            self.cards.append(Card(Category.SUSPECT, s.value))
        for w in Weapon:
            self.cards.append(Card(Category.WEAPON, w.value))
        for r in Room:
            self.cards.append(Card(Category.ROOM, r.value))

    def create_envelope_and_deal_pile(self) -> Tuple[Envelope, List[Card]]:
        """Randomly select 1 card from each category for the envelope, return envelope + remaining pile."""
        # Separate by category
        suspects = [c for c in self.cards if c.category == Category.SUSPECT]
        weapons = [c for c in self.cards if c.category == Category.WEAPON]
        rooms = [c for c in self.cards if c.category == Category.ROOM]

        self.rng.shuffle(suspects)
        self.rng.shuffle(weapons)
        self.rng.shuffle(rooms)

        env = Envelope(suspect=suspects.pop(),
                       weapon=weapons.pop(), room=rooms.pop())

        # Remaining pile
        pile = suspects + weapons + rooms
        self.rng.shuffle(pile)
        return env, pile

    @staticmethod
    def deal_to_players(pile: List[Card], num_players: int) -> List[List[Card]]:
        """Deal cards to players in round-robin fashion."""
        hands = [[] for _ in range(num_players)]
        for i, card in enumerate(pile):
            hands[i % num_players].append(card)
        return hands
