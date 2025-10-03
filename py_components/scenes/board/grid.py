from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Dict, Optional


class CellType:
    WALL = 0     # not walkable
    FLOOR = 1    # corridor / walkable
    DOOR = 2     # door cell (also walkable)
    ROOM = 3     # room interior (not walkable from corridor)


@dataclass(frozen=True)
class RoomDef:
    name: str
    cells: List[Tuple[int, int]]
    doors: List[Tuple[int, int]]
    secret_to: Optional[str] = None


class Grid:
    """17x17 abstract grid matching the 9-room layout image."""

    def __init__(self, rows: int = 17, cols: int = 17):
        self.rows = rows
        self.cols = cols
        self.cells: List[List[int]] = [
            [CellType.WALL for _ in range(cols)] for _ in range(rows)
        ]
        self.rooms: Dict[str, RoomDef] = {}
        self._build_layout()

    # ---------- layout ----------
    def _build_layout(self) -> None:
        """Build the 17x17 grid to match the provided reference image.

        Legend:
            FLOOR (green)  : walkable corridors (outer 2-cell frame + 2 horizontal bands)
            WALL  (black)  : not walkable / void
            ROOM  (brown)  : room interior (not walkable from corridor)
            DOOR  (white)  : door cell on corridor row, aligned to room edge (1 per room)
        """
        R, C = self.rows, self.cols

        # Reset to WALL
        self.cells = [[CellType.WALL for _ in range(C)] for _ in range(R)]
        self.rooms.clear()

        def fill_rect(r1: int, r2: int, c1: int, c2: int, t: int) -> None:
            """Inclusive rectangle fill: rows r1..r2, cols c1..c2."""
            r1 = max(0, r1); r2 = min(R - 1, r2)
            c1 = max(0, c1); c2 = min(C - 1, c2)
            for r in range(r1, r2 + 1):
                for c in range(c1, c2 + 1):
                    self.cells[r][c] = t

        def add_room(name: str, rr: Tuple[int, int], cc: Tuple[int, int], doors: List[Tuple[int, int]]) -> None:
            """Create a rectangular room and register it with its doors."""
            r0, r1 = rr
            c0, c1 = cc
            # Fill room cells
            room_cells: List[Tuple[int, int]] = []
            for r in range(r0, r1 + 1):
                for c in range(c0, c1 + 1):
                    self.cells[r][c] = CellType.ROOM
                    room_cells.append((r, c))
            # Place doors
            for (dr, dc) in doors:
                if 0 <= dr < R and 0 <= dc < C:
                    self.cells[dr][dc] = CellType.DOOR
            # Register
            self.rooms[name] = RoomDef(name=name, cells=room_cells, doors=doors)

        # --- 1) Outer corridor frame (2 cells thick) ---
        # top & bottom
        fill_rect(0, 1, 0, C - 1, CellType.FLOOR)
        fill_rect(R - 2, R - 1, 0, C - 1, CellType.FLOOR)
        # left & right
        fill_rect(0, R - 1, 0, 1, CellType.FLOOR)
        fill_rect(0, R - 1, C - 2, C - 1, CellType.FLOOR)

        # --- 2) Horizontal corridor bands between room rows (2 cells thick) ---
        # between top & middle rooms, and between middle & bottom rooms
        fill_rect(5, 6, 2, 14, CellType.FLOOR)
        fill_rect(10, 11, 2, 14, CellType.FLOOR)

        # --- 3) Rooms (each 3x3), arranged in a 3x3 grid ---
        # Column blocks for rooms
        col_blocks = {
            "left":  (2, 4),
            "mid":   (7, 9),
            "right": (12, 14),
        }
        # Row blocks for rooms
        row_blocks = {
            "top":    (2, 4),
            "middle": (7, 9),
            "bottom": (12, 14),
        }

        # Doors (one per room) facing the horizontal corridor bands
        doors = {
            "Study":        [(5, 3)],
            "Hall":         [(5, 8)],
            "Lounge":       [(5, 13)],
            "Library":      [(6, 3)],
            "Billiard Room":[(6, 8)],
            "Dining Room":  [(6, 13)],
            "Conservatory": [(11, 3)],
            "Ballroom":     [(11, 8)],
            "Kitchen":      [(11, 13)],
        }

        # Top row
        add_room("Study",        row_blocks["top"],    col_blocks["left"],  doors["Study"])
        add_room("Hall",         row_blocks["top"],    col_blocks["mid"],   doors["Hall"])
        add_room("Lounge",       row_blocks["top"],    col_blocks["right"], doors["Lounge"])

        # Middle row
        add_room("Library",      row_blocks["middle"], col_blocks["left"],  doors["Library"])
        add_room("Billiard Room",row_blocks["middle"], col_blocks["mid"],   doors["Billiard Room"])
        add_room("Dining Room",  row_blocks["middle"], col_blocks["right"], doors["Dining Room"])

        # Bottom row
        add_room("Conservatory", row_blocks["bottom"], col_blocks["left"],  doors["Conservatory"])
        add_room("Ballroom",     row_blocks["bottom"], col_blocks["mid"],   doors["Ballroom"])
        add_room("Kitchen",      row_blocks["bottom"], col_blocks["right"], doors["Kitchen"])

        # Vertical gaps remain WALL to match the reference image.

    # ---------- queries ----------
    def is_in_bounds(self, r: int, c: int) -> bool:
        return 0 <= r < self.rows and 0 <= c < self.cols

    def cell(self, rc: Tuple[int, int]) -> int:
        r, c = rc
        return self.cells[r][c]

    def neighbors4(self, r: int, c: int):
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            rr, cc = r + dr, c + dc
            if self.is_in_bounds(rr, cc):
                yield rr, cc

    def is_corridor(self, rc: Tuple[int, int]) -> bool:
        return self.cell(rc) in (CellType.FLOOR, CellType.DOOR)

    def is_door(self, rc: Tuple[int, int]) -> bool:
        return self.cell(rc) == CellType.DOOR

    def is_room_cell(self, rc: Tuple[int, int]) -> bool:
        return self.cell(rc) == CellType.ROOM

    def door_room_name(self, rc: Tuple[int, int]) -> Optional[str]:
        for name, rd in self.rooms.items():
            if rc in rd.doors:
                return name
        return None

    def find_room_of_cell(self, rc: Tuple[int, int]) -> Optional[str]:
        for name, rd in self.rooms.items():
            if rc in rd.cells:
                return name
        return None

    # ---------- rendering helper ----------
    def cell_center_in_rect(self, board_rect, r: int, c: int) -> tuple[int, int]:
        cw = board_rect.w / self.cols
        ch = board_rect.h / self.rows
        x = board_rect.left + int((c + 0.5) * cw)
        y = board_rect.top + int((r + 0.5) * ch)
        return x, y
