from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional
from .cards import Card


@dataclass
class Player:
    """Represents a player (human or AI)."""
    name: str
    is_human: bool = True
    hand: List[Card] = field(default_factory=list)
    eliminated: bool = False  # NEW: cannot take turns, but can still disprove

    def receive_cards(self, cards: List[Card]):
        self.hand.extend(cards)

    def disprove(self, suspect: Card, weapon: Card, room: Card) -> Optional[Card]:
        """Return one matching card if available; else None.
        Selection logic for AI/Human UI is handled elsewhere; here we return the first match for logic tests.
        """
        matches = [c for c in self.hand if c ==
                   suspect or c == weapon or c == room]
        return matches[0] if matches else None
