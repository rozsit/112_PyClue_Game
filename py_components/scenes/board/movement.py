
from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple, Dict, Optional, List, Set, Deque
from collections import deque
from .grid import Grid, CellType

class TurnPhase:
    ROLL = "ROLL"
    MOVE = "MOVE"
    ROOM = "ROOM"
    END  = "END"

@dataclass
class PawnState:
    pos: Tuple[int, int]
    in_room: bool = False
    room_name: Optional[str] = None

class MovementSystem:
    """Encapsulates movement, steps, entering/exiting rooms, and reachable highlighting."""
    def __init__(self, grid: Grid):
        self.grid = grid
        self.turn_phase: str = TurnPhase.ROLL
        self.steps_left: int = 0
        self.pawns: Dict[int, PawnState] = {}

    def spawn_players(self, num_players: int):
        spawns = [
            (1, 2), (2, 1), (1, self.grid.cols - 3), (2, self.grid.cols - 2),
            (self.grid.rows - 3, 1), (self.grid.rows - 2, 2),
            (self.grid.rows - 3, self.grid.cols - 2), (self.grid.rows - 2, self.grid.cols - 3)
        ]
        spawns = [rc for rc in spawns if self.grid.cells[rc[0]][rc[1]] in (CellType.FLOOR, CellType.DOOR)]
        from random import shuffle
        shuffle(spawns)
        used = set()
        for i in range(num_players):
            rc = spawns[i % len(spawns)]
            k = 0
            while rc in used:
                k += 1
                rc = spawns[(i + k) % len(spawns)]
            used.add(rc)
            self.pawns[i] = PawnState(pos=rc, in_room=False, room_name=None)

    def new_turn(self, current_player_idx: int):
        ps = self.pawns[current_player_idx]
        self.turn_phase = TurnPhase.ROOM if ps.in_room else TurnPhase.ROLL
        self.steps_left = 0

    def roll(self, rng):
        from random import randint
        self.steps_left = rng.randint(1, 6) if hasattr(rng, "randint") else randint(1, 6)

    def try_step(self, player_idx: int, dr: int, dc: int) -> bool:
        ps = self.pawns[player_idx]
        if ps.in_room:
            if self.steps_left <= 0:
                return False
            rd = self.grid.rooms.get(ps.room_name or "", None)
            if not rd:
                return False
            min_r, max_r, min_c, max_c = self._bounds(rd.cells)
            target_door: Optional[Tuple[int, int]] = None
            if dr < 0 and dc == 0:
                for (rr, cc) in rd.doors:
                    if rr == min_r - 1 and min_c <= cc <= max_c:
                        target_door = (rr, cc); break
            elif dr > 0 and dc == 0:
                for (rr, cc) in rd.doors:
                    if rr == max_r + 1 and min_c <= cc <= max_c:
                        target_door = (rr, cc); break
            elif dc < 0 and dr == 0:
                for (rr, cc) in rd.doors:
                    if cc == min_c - 1 and min_r <= rr <= max_r:
                        target_door = (rr, cc); break
            elif dc > 0 and dr == 0:
                for (rr, cc) in rd.doors:
                    if cc == max_c + 1 and min_r <= rr <= max_r:
                        target_door = (rr, cc); break
            if target_door is None:
                return False
            ps.pos = target_door
            ps.in_room = False
            ps.room_name = None
            self.steps_left = max(0, self.steps_left - 1)
            self.turn_phase = TurnPhase.MOVE if self.steps_left > 0 else TurnPhase.END
            return True

        r, c = ps.pos
        nr, nc = r + dr, c + dc
        if not self.grid.is_in_bounds(nr, nc):
            return False
        t = self.grid.cells[nr][nc]
        if t == CellType.FLOOR or t == CellType.DOOR:
            ps.pos = (nr, nc)
            self.steps_left = max(0, self.steps_left - 1)
            if t == CellType.DOOR:
                room_name = self.grid.door_room_name((nr, nc))
                if room_name:
                    ps.in_room = True
                    ps.room_name = room_name
                    ps.pos = self.grid.rooms[room_name].cells[0]
                    self.turn_phase = TurnPhase.ROOM
                    self.steps_left = 0
                else:
                    self.turn_phase = TurnPhase.MOVE if self.steps_left > 0 else TurnPhase.END
            else:
                self.turn_phase = TurnPhase.MOVE if self.steps_left > 0 else TurnPhase.END
            return True
        return False

    def reachable_cells(self, player_idx: int) -> Set[Tuple[int, int]]:
        ps = self.pawns[player_idx]
        steps = self.steps_left
        if steps <= 0:
            return set()
        if ps.in_room:
            rd = self.grid.rooms.get(ps.room_name or "", None)
            if not rd:
                return set()
            starts = list(rd.doors)
        else:
            starts = [ps.pos]
        seen: Dict[Tuple[int,int], int] = {}
        q: Deque[Tuple[int,int,int]] = deque()
        for s in starts:
            q.append((s[0], s[1], 1 if ps.in_room else 0))
            seen[s] = 1 if ps.in_room else 0
        reachable: Set[Tuple[int,int]] = set()
        while q:
            r, c, d = q.popleft()
            if d > steps: 
                continue
            if self.grid.cells[r][c] in (CellType.FLOOR, CellType.DOOR):
                reachable.add((r, c))
            for rr, cc in self.grid.neighbors4(r, c):
                if self.grid.cells[rr][cc] in (CellType.FLOOR, CellType.DOOR):
                    nd = d + 1
                    if (rr, cc) not in seen or nd < seen[(rr, cc)]:
                        seen[(rr, cc)] = nd
                        q.append((rr, cc, nd))
        return reachable

    @staticmethod
    def _bounds(cells: List[Tuple[int, int]]) -> Tuple[int, int, int, int]:
        rs = [r for r, _ in cells]
        cs = [c for _, c in cells]
        return min(rs), max(rs), min(cs), max(cs)
