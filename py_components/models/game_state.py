from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Union
import random
from .cards import Card, Category, Suspect, Weapon, Room
from .deck import Deck, Envelope
from .player import Player


@dataclass
class GameState:
    players: List[Player] = field(default_factory=list)
    envelope: Optional[Envelope] = None
    current_idx: int = 0
    rng: random.Random = field(default_factory=random.Random)
    debug_lines: List[str] = field(default_factory=list, repr=False)
    # --- AI knowledge (per-AI viewer) ---
    ai_seen: dict[int, set[str]] = field(default_factory=dict, repr=False)
    ai_not_holders: dict[int, dict[int, set[str]]] = field(
        default_factory=dict, repr=False)
    seen_by: dict[str, set[int]] = field(default_factory=dict, repr=False)

    def setup_new_game(self, players: Union[List[str], List[Tuple[str, bool]]]):
        """Create deck, envelope, deal, and init players.
        Accepts either a list of names or a list of (name, is_human) tuples.
        Ensures all players are reset (hands cleared, not eliminated).
        """
        self.players.clear()
        if players and isinstance(players[0], tuple):
            self.players = [Player(name=n, is_human=ih)
                            for (n, ih) in players]  # type: ignore
        else:
            self.players = [Player(name=n, is_human=True)
                            for n in players]  # type: ignore

        deck = Deck(self.rng)
        self.envelope, pile = deck.create_envelope_and_deal_pile()
        hands = Deck.deal_to_players(pile, len(self.players))
        for p, h in zip(self.players, hands):
            p.hand.clear()
            p.receive_cards(h)
            p.eliminated = False
        self.current_idx = 0
        self.debug_lines.clear()
        # --- AI memory init: each AI knows its own hand ---
        try:
            for i, pl in enumerate(self.players):
                if getattr(pl, "is_human", False):
                    continue
                self._ensure_ai_structs(i)
                for c in getattr(pl, "hand", []):
                    nm = getattr(c, "name", str(c))
                    self.ai_seen[i].add(nm)
                    self.seen_by.setdefault(nm, set()).add(i)
                    for j in range(len(self.players)):
                        if j != i:
                            self.ai_not_holders[i][j].add(nm)
        except Exception:
            pass
    

    # ----- AI knowledge helpers -----

    def _ensure_ai_structs(self, viewer_idx: int):
        if viewer_idx not in self.ai_seen:
            self.ai_seen[viewer_idx] = set()
        if viewer_idx not in self.ai_not_holders:
            self.ai_not_holders[viewer_idx] = {}
        nh = self.ai_not_holders[viewer_idx]
        for i in range(len(self.players)):
            if i not in nh:
                nh[i] = set()

    def record_pass(self, viewer_idx: int, passer_idx: int, suspect: Card, weapon: Card, room: Card):
        if viewer_idx is None or not (0 <= viewer_idx < len(self.players)):
            return
        if self.players[viewer_idx].is_human:
            return
        self._ensure_ai_structs(viewer_idx)
        nh = self.ai_not_holders[viewer_idx]
        for nm in (getattr(suspect, 'name', str(suspect)), getattr(weapon, 'name', str(weapon)), getattr(room, 'name', str(room))):
            nh[passer_idx].add(nm)

    def record_card_seen(self, viewer_idx: int, shower_idx: int, card):
        if viewer_idx is None or not (0 <= viewer_idx < len(self.players)):
            return
        if self.players[viewer_idx].is_human:
            return
        self._ensure_ai_structs(viewer_idx)
        name = getattr(card, 'name', str(card))
        self.ai_seen[viewer_idx].add(name)
        self.seen_by.setdefault(name, set()).add(viewer_idx)
        nh = self.ai_not_holders[viewer_idx]
        for i in range(len(self.players)):
            if i != shower_idx:
                nh[i].add(name)

    def _ai_choose_disprove_card(self, viewer_idx, shower_idx: int, options):
        def cname(c): return getattr(c, 'name', str(c))
        if viewer_idx is not None and 0 <= viewer_idx < len(self.players):
            seen = self.ai_seen.get(viewer_idx, set())
            already = [c for c in options if cname(c) in seen]
            if already:
                already.sort(key=lambda c: -
                             len(self.seen_by.get(cname(c), set())))
                return already[0]
        options_sorted = sorted(
            options, key=lambda c: -len(self.seen_by.get(cname(c), set())))
        return options_sorted[0] if options_sorted else options[0]

    def ai_pick_suggestion(self, ai_idx: int, current_room_name: str):
        self._ensure_ai_structs(ai_idx)
        ai = self.players[ai_idx]
        my_hand = {c.name for c in ai.hand}
        seen = self.ai_seen.get(ai_idx, set())

        suspects = [s.value for s in Suspect]
        weapons = [w.value for w in Weapon]

        cand_s = [s for s in suspects if s not in my_hand] or suspects[:]
        cand_w = [w for w in weapons if w not in my_hand] or weapons[:]

        nh = self.ai_not_holders.get(ai_idx, {})

        def could_hold(player_idx: int, card_name: str) -> bool:
            if player_idx == ai_idx:
                return False
            if self.players[player_idx].eliminated:
                return False
            return card_name not in nh.get(player_idx, set())

        n = len(self.players)

        def earliest_disprover_distance(card1: str, card2: str, room_name: str) -> int:
            for step in range(1, n):
                j = (ai_idx + step) % n
                if self.players[j].eliminated:
                    continue
                if could_hold(j, card1) or could_hold(j, card2) or could_hold(j, room_name):
                    return step
            return n

        best = None
        best_score = -1e9
        rng = self.rng
        for s in cand_s:
            for w in cand_w:
                dist = earliest_disprover_distance(s, w, current_room_name)
                unseen_bonus = (20 if s not in seen else 0) + \
                    (20 if w not in seen else 0)
                score = (100 - dist*10) + unseen_bonus + rng.random()*0.01
                if score > best_score:
                    best_score = score
                    best = (s, w)
        sname, wname = best if best else (cand_s[0], cand_w[0])
        return Card(Category.SUSPECT, sname), Card(Category.WEAPON, wname), Card(Category.ROOM, current_room_name)

    # ----- Turn helpers -----
    def current_player(self) -> Player:
        return self.players[self.current_idx]

    def _advance_index(self, idx: int) -> int:
        return (idx + 1) % len(self.players)

    def next_player(self):
        """Advance to the next NON-eliminated player."""
        if not self.players:
            return
        idx = self._advance_index(self.current_idx)
        for _ in range(len(self.players)):
            if not self.players[idx].eliminated:
                self.current_idx = idx
                return
            idx = self._advance_index(idx)
        self.current_idx = idx  # fallback

    def active_players(self) -> List[Player]:
        return [p for p in self.players if not p.eliminated]

    def only_one_active_left(self) -> bool:
        return len(self.active_players()) <= 1

    def winner_if_any(self) -> Optional[Player]:
        active = self.active_players()
        if len(active) == 1:
            return active[0]
        return None

    # ----- Suggestion / Disprove -----
    def matching_cards_for_player(self, player_idx: int, suspect: Card, weapon: Card, room: Card) -> List[Card]:
        p = self.players[player_idx]
        return [c for c in p.hand if c == suspect or c == weapon or c == room]

    def make_suggestion(self, suspect: Card, weapon: Card, room: Card, viewer_idx: Optional[int] = None):
        """Clockwise disprove search starting after the suggester.
        NOTE: Eliminated players do NOT disprove anymore.
        """
        logs: List[str] = []
        n = len(self.players)
        suggester_idx = self.current_idx
        if viewer_idx is None:
            viewer_idx = suggester_idx
        logs.append(
            f"Suggestion by {self.players[suggester_idx].name}: {suspect}, {weapon}, {room}")
        for step in range(1, n):
            i = (suggester_idx + step) % n
            p = self.players[i]
            if p.eliminated:
                continue  # skip eliminated players
            opts = self.matching_cards_for_player(i, suspect, weapon, room)
            if opts:
                if not p.is_human:
                    card = self._ai_choose_disprove_card(viewer_idx, i, opts)
                else:
                    card = None
                logs.append(
                    f"{p.name} can disprove and shows a card (secret).")
                if card is not None and viewer_idx is not None and not self.players[viewer_idx].is_human:
                    self.record_card_seen(viewer_idx, i, card)
                return p, card, logs
            else:
                logs.append(f"{p.name} cannot disprove.")
                if viewer_idx is not None and not self.players[viewer_idx].is_human:
                    self.record_pass(viewer_idx, i, suspect, weapon, room)
        logs.append("No one could disprove the suggestion.")
        return None, None, logs

    # ----- Accusation / Elimination / Win state -----
    def make_accusation(self, suspect: Card, weapon: Card, room: Card) -> bool:
        assert self.envelope is not None
        return (self.envelope.suspect == suspect and
                self.envelope.weapon == weapon and
                self.envelope.room == room)

    def redistribute_hand(self, from_idx: int):
        """Secretly redistribute the eliminated Human's cards to active CPUs (round-robin).
        If no eligible CPU targets exist, do nothing.
        """
        if from_idx < 0 or from_idx >= len(self.players):
            return
        giver = self.players[from_idx]
        if not giver.hand:
            return
        # Eligible targets: non-eliminated CPUs
        targets_idx = [i for i, p in enumerate(self.players) if i != from_idx and (
            not p.is_human) and (not p.eliminated)]
        if not targets_idx:
            return

        cards = giver.hand[:]
        self.rng.shuffle(cards)
        # Round-robin distribute
        t = 0
        for c in cards:
            self.players[targets_idx[t]].hand.append(c)
            t = (t + 1) % len(targets_idx)
        giver.hand.clear()

    def eliminate_current_player(self, redistribute_on_human: bool = True):
        """Mark the current player as eliminated. If Human and redistribute_on_human,
        their cards are redistributed to active CPUs.
        """
        p = self.players[self.current_idx]
        p.eliminated = True
        if redistribute_on_human and p.is_human:
            self.redistribute_hand(self.current_idx)

    # ===== AI Deduction (aggressive accuse) =====

    def _card_name(self, c):
        return getattr(c, 'name', str(c))

    def _possible_holders(self, viewer_idx: int, card_name: str) -> set[int]:
        self._ensure_ai_structs(viewer_idx)
        nh = self.ai_not_holders[viewer_idx]
        poss = set()
        for i, p in enumerate(self.players):
            if p.eliminated:
                continue
            if card_name not in nh.get(i, set()):
                poss.add(i)
        return poss

    def envelope_candidates(self, viewer_idx: int) -> dict[str, list[str]]:
        self._ensure_ai_structs(viewer_idx)
        me = self.players[viewer_idx]
        my_hand = {self._card_name(c) for c in getattr(me, 'hand', [])}
        suspects = [v.value for v in Suspect]
        weapons = [v.value for v in Weapon]
        rooms = [v.value for v in Room]

        out = {"suspect": [], "weapon": [], "room": []}
        for nm in suspects:
            if nm in my_hand:
                continue
            if len(self._possible_holders(viewer_idx, nm) - {viewer_idx}) == 0:
                out["suspect"].append(nm)
        for nm in weapons:
            if nm in my_hand:
                continue
            if len(self._possible_holders(viewer_idx, nm) - {viewer_idx}) == 0:
                out["weapon"].append(nm)
        for nm in rooms:
            if nm in my_hand:
                continue
            if len(self._possible_holders(viewer_idx, nm) - {viewer_idx}) == 0:
                out["room"].append(nm)
        return out

    def ai_pick_accusation(self, ai_idx: int) -> Tuple[Card, Card, Card]:
        self._ensure_ai_structs(ai_idx)
        me = self.players[ai_idx]
        my_hand = {self._card_name(c) for c in getattr(me, 'hand', [])}
        suspects = [v.value for v in Suspect if v.value not in my_hand]
        weapons = [v.value for v in Weapon if v.value not in my_hand]
        rooms = [v.value for v in Room if v.value not in my_hand]

        def rank(cands):
            return sorted(cands, key=lambda nm: (len(self._possible_holders(ai_idx, nm) - {ai_idx}), nm))

        s_best = rank(suspects)[0]
        w_best = rank(weapons)[0]
        r_best = rank(rooms)[0]
        return Card(Category.SUSPECT, s_best), Card(Category.WEAPON, w_best), Card(Category.ROOM, r_best)

    def ai_should_accuse(self, ai_idx: int, aggression: float = 0.65) -> bool:
        cands = self.envelope_candidates(ai_idx)
        singles = sum(1 for k in ("suspect", "weapon", "room")
                      if len(cands[k]) == 1)
        sizes = [len(cands[k]) if len(cands[k]) >
                 0 else 9 for k in ("suspect", "weapon", "room")]
        if singles == 3:
            return True
        if singles == 2 and min(sizes) <= 2 and aggression >= 0.6:
            return True
        if singles >= 1 and max(sizes) <= 2 and aggression >= 0.85:
            return True
        return False


