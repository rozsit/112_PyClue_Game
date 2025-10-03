from .smart_ai_overlay import enable_smart_ai
import pygame
from ... import config
from ...assets import load_image
from ...utils import render_text
from ..base import BaseScene

from ...models import GameState, Category, Card, Suspect, Weapon, Room
from ...notes_panel import NotesPanel
from .ui.modals import SuggestionModal, AccusationModal, DisproveModal, HumanEliminatedModal
from .ui.hud import HUD
from ..winner import WinnerScene

from .grid import Grid
from .movement import MovementSystem, TurnPhase


class BoardScene(BaseScene):
    """Board scene with movement, suggestions/accusations, notes, HUD, AI, and human-elimination prompt.
    Layout reserves fixed gutters: left player panel (narrow) and right log panel (fixed width).
    Roll is available via a clickable ROLL button and the 'R' hotkey.
    """

    TOKEN_COLORS = [
        (240, 95, 95), (95, 165, 240), (95, 240, 150),
        (240, 210, 95), (210, 95, 240), (120, 240, 240),
    ]

    LEFT_PANEL_W = 220
    RIGHT_LOG_W = 460
    SIDE_GAP = 12

    def __init__(self, app, game_state: GameState | None = None):
        super().__init__(app)

        # Assets & UI header
        self.board_img = load_image(config.IMG_BOARD)
        self.title = render_text("BOARD", font_size=28)
        self.hint = render_text(
            "ESC: Back  |  N: Notes  |  G: Suggest  |  A: Accuse  |  R: Roll  |  P: Privacy  |  F11: Fullscreen",
            font_size=20
        )

        # Game state
        self.gs = game_state or GameState()
        if not self.gs.players:
            self.gs.setup_new_game(["Player 1", "CPU1", "CPU2"])
        self.gs.debug_lines.clear()

        # Grid & movement
        self.grid = Grid()
        self.mv = MovementSystem(self.grid)
        self.mv.spawn_players(len(self.gs.players))
        self.mv.new_turn(self.gs.current_idx)

        # Notes & modals & HUD
        self.notes = NotesPanel([p.name for p in self.gs.players])
        self.suggest_modal = SuggestionModal()
        self.accuse_modal = AccusationModal()
        self.disprove_modal = DisproveModal()
        self.hud = HUD(self.gs)

        # Suggest/Disprove handling
        self.pending_disprove_idx: int | None = None
        self.pending_options: list[str] = []

        # Privacy / pass overlay
        self.privacy_enabled = True
        self.awaiting_pass = False
        self.pass_to_name = ""

        # For log privacy
        self._last_suggester_human = False

        # Basic AI pacing
        self.ai_timer = 0.0
        self.ai_state = "idle"
        self.AI_THINK_TIME = 0.6
        self.AI_ACCUSATION_CHANCE = 0.05
        # AI movement pacing
        self.AI_MOVE_INTERVAL = 0.18
        self.ai_move_timer = 0.0
        # Anti-oscillation memory for AI
        self.AI_RECENT_LEN = 4
        # Smart AI memory
        self.ai_visited_rooms = {}
        self.ai_room_visits = {}
        self.ai_target_room = {}
        self.ai_recent_positions = {}  # pawn_idx -> deque of recent corridor positions

        # Auto-dismiss pass overlay for AI
        self.PASS_AUTO_FOR_AI = 0.6
        self.pass_auto_timer = 0.0

        # Human elimination handling
        self.human_idx = next((i for i, p in enumerate(
            self.gs.players) if getattr(p, "is_human", False)), None)
        self.human_elim_modal = HumanEliminatedModal()
        self.auto_play_to_end = False

        # UI: Roll button
        self.btn_roll = pygame.Rect(0, 0, 120, 40)
        self._last_roll: int | None = None  # display last roll in status for clarity

        self._ensure_board_music_started()

    # ---------- music helpers ----------

    def _ensure_board_music_started(self):
        """Start looping board music in a robust, idempotent way."""
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            path = getattr(config, "MUSIC_BOARD", None)
            if not path:
                return
            cur = getattr(self.app, "current_music_path", None)
            if not (cur == path and pygame.mixer.music.get_busy()):
                pygame.mixer.music.load(path)
                vol = getattr(config, "MUSIC_VOLUME_DEFAULT", 0.1)
                pygame.mixer.music.set_volume(vol)
                pygame.mixer.music.play(loops=-1, fade_ms=800)
                self.app.current_music_path = path
        except Exception:
            # Never crash on audio errors
            pass

    def _stop_board_music(self, fade_ms: int = 600):
        """Fade out and stop board music when leaving the scene."""
        try:
            import pygame
            if pygame.mixer.get_init() and pygame.mixer.music.get_busy():
                pygame.mixer.music.fadeout(fade_ms)
            self.app.current_music_path = None
        except Exception:
            pass

    # ---------- logging helpers ----------
    def _log(self, *lines: str):
        for ln in lines:
            self.gs.debug_lines.append(ln)
        if len(self.gs.debug_lines) > 400:
            self.gs.debug_lines[:] = self.gs.debug_lines[-400:]

    def _log_extend(self, lines: list[str]):
        for ln in lines:
            self.gs.debug_lines.append(ln)
        if len(self.gs.debug_lines) > 400:
            self.gs.debug_lines[:] = self.gs.debug_lines[-400:]

    # ---------- board scaling with reserved gutters ----------
    def _get_scaled_board(self, sw: int, sh: int) -> tuple[pygame.Surface, pygame.Rect]:
        left_gutter = config.BOARD_MARGIN + self.LEFT_PANEL_W + self.SIDE_GAP
        right_gutter = config.BOARD_MARGIN + self.RIGHT_LOG_W + self.SIDE_GAP
        free_w = max(100, sw - left_gutter - right_gutter)
        free_h = max(100, sh - (config.BOARD_TOP_UI + config.BOARD_MARGIN))

        bw, bh = self.board_img.get_size()
        scale = min(free_w / bw, free_h / bh)
        new_w = max(1, int(bw * scale))
        new_h = max(1, int(bh * scale))
        scaled = pygame.transform.smoothscale(self.board_img, (new_w, new_h))

        rect = scaled.get_rect()
        rect.left = left_gutter + (free_w - new_w) // 2
        rect.top = config.BOARD_TOP_UI
        return scaled, rect

    # ---------- turn / overlay helpers ----------
    def _start_pass_overlay_to_next(self):
        self.gs.next_player()
        self.mv.new_turn(self.gs.current_idx)
        self.pass_to_name = self.gs.current_player().name
        self.awaiting_pass = True
        self.pass_auto_timer = 0.0
        self._log(f"Turn ended. Next: {self.pass_to_name}")
        self.ai_state = "idle"
        self.ai_timer = 0.0

    def _end_if_winner(self, winner_name: str):
        self._stop_board_music()
        self.app.change_scene(WinnerScene, winner_name)

    # ---------- simple AI cards ----------
    def _ai_pick_random_cards(self):
        rng = self.gs.rng
        s = Card(Category.SUSPECT, rng.choice([v.value for v in Suspect]))
        w = Card(Category.WEAPON,  rng.choice([v.value for v in Weapon]))
        r = Card(Category.ROOM,    rng.choice([v.value for v in Room]))
        return s, w, r

    def _ai_try_suggestion(self):

        self._last_suggester_human = False
        # Must be in a room to suggest
        ps = self.mv.pawns[self.gs.current_idx]
        if not getattr(ps, "in_room", False) or not getattr(ps, "room_name", None):
            self._log(
                f"{self.gs.current_player().name} cannot suggest outside a room.")
            self._start_pass_overlay_to_next()
            return

        suspect, weapon, room = self.gs.ai_pick_suggestion(
            self.gs.current_idx, ps.room_name)
        disprover, shown, logs = self.gs.make_suggestion(
            suspect, weapon, room, viewer_idx=self.gs.current_idx)
        self._log_extend(logs)
        # Mark visit of current room (safety)
        try:
            ps = self.mv.pawns[self.gs.current_idx]
            if getattr(ps, "in_room", False) and getattr(ps, "room_name", None):
                self._ai_mark_room_visit(self.gs.current_idx, ps.room_name)
        except Exception:
            pass

        if disprover:
            if not disprover.is_human:
                self._log(f"{disprover.name} showed a card.")
                self._start_pass_overlay_to_next()
            else:
                idx = self.gs.players.index(disprover)
                opts_cards = self.gs.matching_cards_for_player(
                    idx, suspect, weapon, room)
                opts = [c.name for c in opts_cards]
                self.pending_disprove_idx = idx
                self.pending_options = opts
                self.disprove_modal.open_for(
                    opts,
                    (self.app.screen.get_width(), self.app.screen.get_height())
                )
        else:
            self._start_pass_overlay_to_next()
        return

    def _ai_try_accusation(self):
        # Decide based on current knowledge
        if not self.gs.ai_should_accuse(self.gs.current_idx, aggression=0.6):
            return
        suspect, weapon, room = self.gs.ai_pick_accusation(self.gs.current_idx)
        accuser = self.gs.current_player().name
        ok = self.gs.make_accusation(suspect, weapon, room)
        if ok:
            self._log(
                f"{accuser} accused correctly: {suspect}, {weapon}, {room}")
            self._end_if_winner(accuser)
        else:
            self._log(
                f"{accuser} accused wrongly: {suspect}, {weapon}, {room}")
            self.gs.eliminate_current_player()
            if self.human_idx is not None and self.gs.players[self.human_idx].eliminated:
                self.human_elim_modal.open(
                    (self.app.screen.get_width(), self.app.screen.get_height()))
                return
            if self.gs.only_one_active_left():
                winner = self.gs.winner_if_any()
                self._end_if_winner(winner.name if winner else "Unknown")
            else:
                self._start_pass_overlay_to_next()

    # ---------- roll action# ---------- roll action (shared by button and 'R' hotkey) ----------

    def _do_roll_if_allowed(self):
        cur = self.gs.current_player()
        if cur.is_human and not cur.eliminated:
            if self.mv.turn_phase == TurnPhase.ROLL or (self.mv.turn_phase == TurnPhase.ROOM and self.mv.steps_left == 0):
                self.mv.roll(self.gs.rng)
                self.mv.turn_phase = TurnPhase.MOVE
                self._last_roll = self.mv.steps_left
                self._log(f"{cur.name} rolled {self.mv.steps_left}.")
                return True
        return False

    # ---------- event handling ----------
    # ---------- AI helpers ----------
    # --- Smart AI helpers ---
    def _ai_mark_room_visit(self, pawn_idx: int, room_name: str):
        vs = self.ai_visited_rooms.get(pawn_idx)
        if vs is None:
            vs = set()
            self.ai_visited_rooms[pawn_idx] = vs
        vs.add(room_name)
        vc = self.ai_room_visits.get(pawn_idx)
        if vc is None:
            vc = {}
            self.ai_room_visits[pawn_idx] = vc
        vc[room_name] = vc.get(room_name, 0) + 1

    def _ai_choose_target_room(self, pawn_idx: int):
        # Decide which room to aim for: prefer unvisited, else least-visited; tie-breaker: closest
        all_room_names = list(self.grid.rooms.keys())
        visited = self.ai_visited_rooms.get(pawn_idx, set())
        pos = self.mv.pawns[pawn_idx].pos

        def room_dist(name: str):
            doors = self.grid.rooms[name].doors
            r0, c0 = pos
            return min(abs(r0-dr)+abs(c0-dc) for (dr, dc) in doors) if doors else 1e9

        unvisited = [r for r in all_room_names if r not in visited]
        if unvisited:
            target = min(unvisited, key=room_dist)
        else:
            counts = self.ai_room_visits.get(pawn_idx, {})
            target = min(all_room_names, key=lambda r: (
                counts.get(r, 0), room_dist(r)))
        self.ai_target_room[pawn_idx] = target
        return target

    def _astar_next_step_to_room_doors(self, start_rc, room_name: str, avoid: set | None = None, max_expansions: int = 6000):
        import heapq
        if avoid is None:
            avoid = set()
        rd = self.grid.rooms.get(room_name)
        if not rd or not rd.doors:
            return None
        targets = set(rd.doors)
        if start_rc in targets:
            return None
        blocked = {ps.pos for i, ps in self.mv.pawns.items() if i !=
                   self.gs.current_idx}

        def h(rc):
            r, c = rc
            return min(abs(r-dr)+abs(c-dc) for (dr, dc) in targets)

        g = {start_rc: 0}
        f = {start_rc: h(start_rc)}
        came = {start_rc: None}
        heap = [(f[start_rc], start_rc)]
        expansions = 0
        while heap and expansions < max_expansions:
            _, cur = heapq.heappop(heap)
            expansions += 1
            if cur in targets:
                path = []
                x = cur
                while x is not None:
                    path.append(x)
                    x = came[x]
                path.reverse()
                if len(path) >= 2:
                    nxt = path[1]
                    return (nxt[0]-start_rc[0], nxt[1]-start_rc[1])
                return None
            for nb in self.grid.neighbors4(*cur):
                if nb in blocked or nb in avoid:
                    continue
                if not self.grid.is_corridor(nb):
                    continue
                ng = g[cur] + 1
                if ng < g.get(nb, 1e18):
                    g[nb] = ng
                    came[nb] = cur
                    f[nb] = ng + h(nb)
                    heapq.heappush(heap, (f[nb], nb))
        return None

    # A* pathfinding to the nearest door with optional avoidance set (anti-oscillation)
    def _astar_next_step_to_nearest_door(self, start_rc, avoid: set | None = None, max_expansions: int = 5000):
        import heapq
        from math import inf
        if avoid is None:
            avoid = set()

        # Targets: all door cells
        targets = set()
        for name, rd in self.grid.rooms.items():
            for d in rd.doors:
                targets.add(d)
        if not targets:
            return None

        # If already on a target, nothing to do here
        if start_rc in targets:
            return None

        # Blocked cells: positions of other pawns
        blocked = {ps.pos for i, ps in self.mv.pawns.items() if i !=
                   self.gs.current_idx}

        def h(rc):
            # Admissible heuristic: min Manhattan distance to any door
            r, c = rc
            return min(abs(r-dr)+abs(c-dc) for (dr, dc) in targets)

        open_heap = []
        g = {start_rc: 0}
        f = {start_rc: h(start_rc)}
        came = {start_rc: None}
        heapq.heappush(open_heap, (f[start_rc], start_rc))
        expansions = 0

        while open_heap and expansions < max_expansions:
            _, cur = heapq.heappop(open_heap)
            expansions += 1

            if cur in targets:
                # reconstruct path
                path = []
                x = cur
                while x is not None:
                    path.append(x)
                    x = came[x]
                path.reverse()
                if len(path) >= 2:
                    nxt = path[1]
                    return (nxt[0]-start_rc[0], nxt[1]-start_rc[1])
                return None

            for nb in self.grid.neighbors4(*cur):
                if nb in blocked:
                    continue
                if nb in avoid:
                    continue
                if not self.grid.is_corridor(nb):
                    continue
                tentative = g[cur] + 1
                if tentative < g.get(nb, 1e18):
                    g[nb] = tentative
                    came[nb] = cur
                    f[nb] = tentative + h(nb)
                    heapq.heappush(open_heap, (f[nb], nb))

        return None

    # Pathfinding (BFS) to the nearest door from a corridor position, avoiding occupied cells
    def _bfs_next_step_to_nearest_door(self, start_rc):
        from collections import deque
        blocked = {ps.pos for i, ps in self.mv.pawns.items() if i !=
                   self.gs.current_idx}
        targets = set()
        for name, rd in self.grid.rooms.items():
            for d in rd.doors:
                targets.add(d)
        if start_rc in targets:
            return None
        q = deque([start_rc])
        prev = {start_rc: None}
        while q:
            cur = q.popleft()
            if cur in targets:
                path = []
                while cur is not None:
                    path.append(cur)
                    cur = prev[cur]
                path.reverse()
                if len(path) >= 2:
                    nxt = path[1]
                    return (nxt[0]-start_rc[0], nxt[1]-start_rc[1])
                return None
            for nb in self.grid.neighbors4(*cur):
                if nb in prev or nb in blocked:
                    continue
                if not self.grid.is_corridor(nb):
                    continue
                prev[nb] = cur
                q.append(nb)
        return None

    def _ai_roll_if_needed(self) -> bool:
        """Roll the dice for AI if allowed. Returns True if rolled."""
        if self.mv.turn_phase == TurnPhase.ROLL or (self.mv.turn_phase == TurnPhase.ROOM and self.mv.steps_left == 0):
            self.mv.roll(self.gs.rng)
            self.mv.turn_phase = TurnPhase.MOVE
            self._last_roll = self.mv.steps_left
            self._log(
                f"{self.gs.current_player().name} rolled {self.mv.steps_left}.")
            return True
        return False

    def _ai_move_one_step(self) -> bool:
        """AI step: head for target room (A*), opportunistically enter any adjacent door; record memory to avoid oscillation."""
        cur_idx = self.gs.current_idx
        ps = self.mv.pawns[cur_idx]

        if self.mv.turn_phase != TurnPhase.MOVE or self.mv.steps_left <= 0:
            return False

        rng = self.gs.rng

        # ---------- Case 1: Inside a room → choose exit side with nearest door ----------
        if getattr(ps, "in_room", False) and getattr(ps, "room_name", None):
            room = self.grid.rooms.get(ps.room_name)
            if room and getattr(room, "doors", None):
                r0, c0 = ps.pos
                rs = [rc[0] for rc in room.cells]
                cs = [rc[1] for rc in room.cells]
                min_r, max_r = min(rs), max(rs)
                min_c, max_c = min(cs), max(cs)

                def manhattan(a, b): return abs(a[0]-b[0]) + abs(a[1]-b[1])
                choices = []
                top = [(rr, cc) for (rr, cc) in room.doors if rr ==
                       min_r - 1 and min_c <= cc <= max_c]
                bot = [(rr, cc) for (rr, cc) in room.doors if rr ==
                       max_r + 1 and min_c <= cc <= max_c]
                left = [(rr, cc) for (rr, cc) in room.doors if cc ==
                        min_c - 1 and min_r <= rr <= max_r]
                right = [(rr, cc) for (rr, cc) in room.doors if cc ==
                         max_c + 1 and min_r <= rr <= max_r]
                if top:
                    choices.append(
                        ((-1, 0), min(manhattan((r0, c0), d) for d in top)))
                if bot:
                    choices.append(
                        ((1, 0), min(manhattan((r0, c0), d) for d in bot)))
                if left:
                    choices.append(
                        ((0, -1), min(manhattan((r0, c0), d) for d in left)))
                if right:
                    choices.append(
                        ((0, 1), min(manhattan((r0, c0), d) for d in right)))
                choices.sort(key=lambda x: x[1])
                for (dr, dc), _ in choices:
                    if self.mv.try_step(cur_idx, dr, dc):
                        self._log(
                            f"{self.gs.current_player().name} exited toward corridor.")
                        return True
            return False

        # ---------- Case 2: Corridor movement ----------
        # Ensure we have a target room
        tgt = self.ai_target_room.get(cur_idx)
        if not tgt:
            tgt = self._ai_choose_target_room(cur_idx)

        # Opportunistic: step into any adjacent door (prefer unvisited rooms, then target room)
        adj = []
        r, c = ps.pos
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if self.grid.is_in_bounds(nr, nc) and self.grid.is_door((nr, nc)):
                room_name = self.grid.door_room_name((nr, nc)) or ""
                adj.append(((dr, dc), room_name))
        if adj:
            visited = self.ai_visited_rooms.get(cur_idx, set())

            def sort_key(item):
                (drdc, rn) = item
                unvisited = rn not in visited
                is_target = (rn == tgt)
                # We want: unvisited first (True before False -> use negative), then target first
                return (0 if unvisited else 1, 0 if is_target else 1)
            adj.sort(key=sort_key)
            for (dr, dc), rn in adj:
                if self.mv.try_step(cur_idx, dr, dc):
                    ps2 = self.mv.pawns[cur_idx]
                    # Record anti-oscillation memory
                    try:
                        from collections import deque
                        dq = self.ai_recent_positions.get(cur_idx)
                        if dq is None:
                            dq = deque(maxlen=self.AI_RECENT_LEN)
                            self.ai_recent_positions[cur_idx] = dq
                        if self.grid.is_corridor(ps2.pos):
                            dq.append(ps2.pos)
                    except Exception:
                        pass
                    if getattr(ps2, "in_room", False):
                        self._log(
                            f"{self.gs.current_player().name} entered {ps2.room_name}.")
                        try:
                            self._ai_mark_room_visit(cur_idx, ps2.room_name)
                            self.ai_target_room[cur_idx] = None
                        except Exception:
                            pass
                    else:
                        self._log(
                            f"{self.gs.current_player().name} moved (adjacent door).")
                    return True

        # Plan with A*: avoid recent positions to reduce oscillation
        avoid = set()
        try:
            dq = self.ai_recent_positions.get(cur_idx)
            if dq:
                avoid.update(list(dq))
        except Exception:
            pass
        next_step = self._astar_next_step_to_room_doors(
            ps.pos, tgt, avoid=avoid)
        if next_step is None:
            # retry without avoidance
            next_step = self._astar_next_step_to_room_doors(
                ps.pos, tgt, avoid=set())

        if next_step is not None:
            dr, dc = next_step
            if self.mv.try_step(cur_idx, dr, dc):
                ps2 = self.mv.pawns[cur_idx]
                # record memory
                try:
                    from collections import deque
                    dq = self.ai_recent_positions.get(cur_idx)
                    if dq is None:
                        dq = deque(maxlen=self.AI_RECENT_LEN)
                        self.ai_recent_positions[cur_idx] = dq
                    if self.grid.is_corridor(ps2.pos):
                        dq.append(ps2.pos)
                except Exception:
                    pass
                if getattr(ps2, "in_room", False):
                    self._log(
                        f"{self.gs.current_player().name} entered {ps2.room_name}.")
                    try:
                        self._ai_mark_room_visit(cur_idx, ps2.room_name)
                        self.ai_target_room[cur_idx] = None
                    except Exception:
                        pass
                else:
                    self._log(f"{self.gs.current_player().name} moved.")
                return True

        # Fallbacks
        if hasattr(self, "_bfs_next_step_to_nearest_door"):
            step = self._bfs_next_step_to_nearest_door(ps.pos)
            if step is not None:
                dr, dc = step
                if self.mv.try_step(cur_idx, dr, dc):
                    ps2 = self.mv.pawns[cur_idx]
                    if getattr(ps2, "in_room", False):
                        self._log(
                            f"{self.gs.current_player().name} entered {ps2.room_name}.")
                        try:
                            self._ai_mark_room_visit(cur_idx, ps2.room_name)
                            self.ai_target_room[cur_idx] = None
                        except Exception:
                            pass
                    else:
                        self._log(
                            f"{self.gs.current_player().name} moved (BFS fallback).")
                    return True

        # Final random move
        dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        try:
            rng.shuffle(dirs)
        except AttributeError:
            import random
            random.shuffle(dirs)
        for dr, dc in dirs:
            if self.mv.try_step(cur_idx, dr, dc):
                ps2 = self.mv.pawns[cur_idx]
                if getattr(ps2, "in_room", False):
                    self._log(
                        f"{self.gs.current_player().name} entered {ps2.room_name}.")
                    try:
                        self._ai_mark_room_visit(cur_idx, ps2.room_name)
                        self.ai_target_room[cur_idx] = None
                    except Exception:
                        pass
                else:
                    self._log(f"{self.gs.current_player().name} moved.")
                return True
        return False

        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        rng = self.gs.rng

        def manhattan(a, b):
            return abs(a[0] - b[0]) + abs(a[1] - b[1])

        # Case 1: inside a room → choose exit side with nearest door
        if getattr(ps, "in_room", False) and getattr(ps, "room_name", None):
            room = self.grid.rooms.get(ps.room_name)
            if room and getattr(room, "doors", None):
                r0, c0 = ps.pos
                rs = [rc[0] for rc in room.cells]
                cs = [rc[1] for rc in room.cells]
                min_r, max_r = min(rs), max(rs)
                min_c, max_c = min(cs), max(cs)

                choices = []
                top = [(rr, cc) for (rr, cc) in room.doors if rr ==
                       min_r - 1 and min_c <= cc <= max_c]
                if top:
                    choices.append(
                        ((-1, 0), min(manhattan((r0, c0), d) for d in top)))
                bot = [(rr, cc) for (rr, cc) in room.doors if rr ==
                       max_r + 1 and min_c <= cc <= max_c]
                if bot:
                    choices.append(
                        ((1, 0), min(manhattan((r0, c0), d) for d in bot)))
                left = [(rr, cc) for (rr, cc) in room.doors if cc ==
                        min_c - 1 and min_r <= rr <= max_r]
                if left:
                    choices.append(
                        ((0, -1), min(manhattan((r0, c0), d) for d in left)))
                right = [(rr, cc) for (rr, cc) in room.doors if cc ==
                         max_c + 1 and min_r <= rr <= max_r]
                if right:
                    choices.append(
                        ((0, 1), min(manhattan((r0, c0), d) for d in right)))

                choices.sort(key=lambda x: x[1])
                for (dr, dc), _ in choices:
                    if self.mv.try_step(cur_idx, dr, dc):
                        return True
                return False

        # Case 2: corridor → pick nearest door and step greedily toward it
        all_doors = []
        for name, rd in self.grid.rooms.items():
            for d in rd.doors:
                all_doors.append(d)
        if not all_doors:
            # Fallback random step
            try:
                rng.shuffle(directions)
            except AttributeError:
                import random
                random.shuffle(directions)
            for dr, dc in directions:
                if self.mv.try_step(cur_idx, dr, dc):
                    return True
            return False

        r0, c0 = ps.pos
        target = min(all_doors, key=lambda d: manhattan((r0, c0), d))

        dirs = directions[:]
        dirs.sort(key=lambda d: manhattan((r0 + d[0], c0 + d[1]), target))

        for dr, dc in dirs:
            if self.mv.try_step(cur_idx, dr, dc):
                return True

        # Last resort random
        try:
            rng.shuffle(directions)
        except AttributeError:
            import random
            random.shuffle(directions)
        for dr, dc in directions:
            if self.mv.try_step(cur_idx, dr, dc):
                return True
        return False

    def handle_event(self, event):
        self.hud.handle_event(event)

        # Pass overlay swallows clicks
        if self.awaiting_pass and not (self.disprove_modal.visible or self.suggest_modal.visible or self.accuse_modal.visible or self.human_elim_modal.visible):
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.awaiting_pass = False
                self.ai_state = "idle"
                self.ai_timer = 0.0
            return

        # Human eliminated prompt
        if self.human_elim_modal.visible:
            res = self.human_elim_modal.handle_event(event)
            if res == "menu":
                from ..main_menu import MainMenu
                self.human_elim_modal.close()
                self._stop_board_music()
                self._stop_board_music()
                self.app.change_scene(MainMenu)
            elif res == "autoplay":
                self.human_elim_modal.close()
                self.auto_play_to_end = True
                self._start_pass_overlay_to_next()
            return

        # Notes swallow clicks
        if self.notes.visible and self.notes.handle_event(event):
            return

        # Mouse interactions (ROLL button)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if self.btn_roll.collidepoint(mx, my):
                self._do_roll_if_allowed()
                return

        # Keyboard
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                from ..main_menu import MainMenu
                self._stop_board_music()
                self.app.change_scene(MainMenu)

            elif event.key == pygame.K_n:
                self.notes.toggle(
                    (self.app.screen.get_width(), self.app.screen.get_height()))

            elif event.key == pygame.K_g:
                cur = self.gs.current_player()
                if cur.is_human and not cur.eliminated:
                    ps = self.mv.pawns[self.gs.current_idx]
                    if ps.in_room:
                        self.suggest_modal.open(
                            (self.app.screen.get_width(),
                             self.app.screen.get_height()),
                            current_room_name=ps.room_name or "Room"
                        )
                    else:
                        self._log(
                            "You must be in a room to make a suggestion.")

            elif event.key == pygame.K_a:
                cur = self.gs.current_player()
                if cur.is_human and not cur.eliminated:
                    self.accuse_modal.open(
                        (self.app.screen.get_width(), self.app.screen.get_height()))

            elif event.key == pygame.K_r:
                # Keep 'R' shortcut working as well
                self._do_roll_if_allowed()

            elif event.key == pygame.K_p:
                self.privacy_enabled = not self.privacy_enabled

            elif event.key == pygame.K_F11:
                self.app.toggle_fullscreen()

            elif event.key in (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT):
                # Movement with arrow keys
                dir_map = {
                    pygame.K_UP:    (-1, 0),
                    pygame.K_DOWN:  (1, 0),
                    pygame.K_LEFT:  (0, -1),
                    pygame.K_RIGHT: (0, 1),
                }
                cur = self.gs.current_player()
                if cur.is_human and not cur.eliminated:
                    dr, dc = dir_map[event.key]
                    moved = self.mv.try_step(self.gs.current_idx, dr, dc)
                    if moved:
                        ps = self.mv.pawns[self.gs.current_idx]
                        if ps.in_room:
                            self._log(f"{cur.name} entered {ps.room_name}.")
                        else:
                            self._log(f"{cur.name} moved.")
                            if self.mv.turn_phase != TurnPhase.MOVE or self.mv.steps_left == 0:
                                self._start_pass_overlay_to_next()
                return

        # Suggestion modal (Human)
        if self.suggest_modal.visible:
            res = self.suggest_modal.handle_event(event)
            if res == "ok":
                self._last_suggester_human = True
                suspect, weapon, room = self.suggest_modal.get_cards()
                disprover, shown, logs = self.gs.make_suggestion(
                    suspect, weapon, room, viewer_idx=self.gs.current_idx)
                self._log_extend(logs)
                self.suggest_modal.close()

                if disprover:
                    if not disprover.is_human:
                        if shown is not None:
                            self._log(
                                f"{disprover.name} showed a card: {shown.name}.")
                        else:
                            self._log(f"{disprover.name} showed a card.")
                        self._start_pass_overlay_to_next()
                    else:
                        idx = self.gs.players.index(disprover)
                        opts = [c.name for c in self.gs.matching_cards_for_player(
                            idx, suspect, weapon, room)]
                        self.pending_disprove_idx = idx
                        self.pending_options = opts
                        self.disprove_modal.open_for(
                            opts, (self.app.screen.get_width(),
                                   self.app.screen.get_height())
                        )
                else:
                    self._start_pass_overlay_to_next()
            elif res == "cancel":
                self.suggest_modal.close()
            return

        # Accusation modal (Human)
        if self.accuse_modal.visible:
            res = self.accuse_modal.handle_event(event)
            if res == "ok":
                suspect, weapon, room = self.accuse_modal.get_cards()
                ok = self.gs.make_accusation(suspect, weapon, room)
                accuser = self.gs.current_player().name
                if ok:
                    self._log(
                        f"{accuser} accused correctly: {suspect}, {weapon}, {room}")
                    self.accuse_modal.close()
                    self._end_if_winner(accuser)
                    return
                else:
                    self._log(f"{accuser} accused wrongly and is eliminated.")
                    self.gs.eliminate_current_player()
                    self.accuse_modal.close()
                    if self.human_idx is not None and self.gs.players[self.human_idx].eliminated:
                        self.human_elim_modal.open(
                            (self.app.screen.get_width(), self.app.screen.get_height()))
                        return
                    if self.gs.only_one_active_left():
                        winner = self.gs.winner_if_any()
                        self._end_if_winner(
                            winner.name if winner else "Unknown")
                        return
                    self._start_pass_overlay_to_next()
            elif res == "cancel":
                self.accuse_modal.close()
            return

        # Disprove modal (Human disprover)
        if self.disprove_modal.visible:
            res = self.disprove_modal.handle_event(event)
            if res == "show":
                chosen = self.disprove_modal.selected()
                pname = self.gs.players[self.pending_disprove_idx].name if self.pending_disprove_idx is not None else "Unknown"
                if not self._last_suggester_human:
                    # AI was the suggester; learn exactly which card human showed
                    try:
                        self.gs.record_card_seen(
                            viewer_idx=self.gs.current_idx, shower_idx=self.pending_disprove_idx, card=chosen)
                    except Exception:
                        pass
                if self._last_suggester_human:
                    self._log(f"{pname} showed a card: {chosen}.")
                else:
                    self._log(f"{pname} showed a card.")
                self.disprove_modal.close()
                self.pending_disprove_idx = None
                self.pending_options = []
                self._start_pass_overlay_to_next()
            elif res == "cancel":
                self.disprove_modal.close()
            return

    # ---------- update ----------
    # ---------- winner safety check ----------
    def _check_single_winner(self) -> bool:
        """
        If only one active (non-eliminated) player remains, end the game to Winner screen.
        Returns True if it triggered a transition.
        """
        try:
            if hasattr(self.gs, "only_one_active_left") and self.gs.only_one_active_left():
                winner_player = None
                if hasattr(self.gs, "winner_if_any"):
                    winner_player = self.gs.winner_if_any()
                if winner_player is None:
                    # Fallback: first non-eliminated player
                    for p in self.gs.players:
                        if not getattr(p, "eliminated", False):
                            winner_player = p
                            break
                name = winner_player.name if winner_player else "Winner"
                self._end_if_winner(name)
                return True
        except Exception:
            # Be conservative; if anything goes wrong, don't block the loop
            return False
        return False
    
    def update(self, dt: float):
        # Safety: immediately finish if only one active player remains
        if self._check_single_winner():
            return
        # Ensure board music is started (idempotent)
        self._ensure_board_music_started()
        # Auto-dismiss pass overlay if next is AI
        if self.awaiting_pass:
            if not self.gs.current_player().is_human:
                self.pass_auto_timer += dt
                if self.pass_auto_timer >= self.PASS_AUTO_FOR_AI:
                    self.awaiting_pass = False
                    self.ai_state = "idle"
                    self.ai_timer = 0.0
            if self.awaiting_pass:
                return

        # Block AI when UI is open
        if self.notes.visible or self.suggest_modal.visible or self.accuse_modal.visible or self.disprove_modal.visible or self.human_elim_modal.visible:
            return

        # If current is eliminated, pass on
        if self.gs.current_player().eliminated:
            self._start_pass_overlay_to_next()
            return

        # Basic AI loop
        cur = self.gs.current_player()
        if cur.is_human:
            if self.auto_play_to_end:
                self._start_pass_overlay_to_next()
            else:
                self.ai_state = "idle"
                self.ai_timer = 0.0
        else:
            if self.ai_state in ("idle", "post_action"):
                self.ai_state = "thinking"
                self.ai_timer = 0.0
                self.ai_move_timer = 0.0
                self._log(f"{cur.name} is thinking...")
            elif self.ai_state == "thinking":
                self.ai_timer += dt
                if self.ai_timer >= self.AI_THINK_TIME:
                    self.ai_timer = 0.0
                    # Try accusation first based on knowledge
                    self._ai_try_accusation()
                    if self.awaiting_pass or self.human_elim_modal.visible:
                        return
                    # Roll if needed
                    if self._ai_roll_if_needed():
                        self.ai_state = "post_action"
                    elif self.mv.turn_phase == TurnPhase.MOVE and self.mv.steps_left > 0:
                        self.ai_state = "moving"
                        self.ai_move_timer = 0.0
                    elif self.mv.turn_phase == TurnPhase.ROOM and self.mv.steps_left == 0:
                        self._ai_try_suggestion()
                        self.ai_state = "post_action"
                    else:
                        self._start_pass_overlay_to_next()
                        self.ai_state = "post_action"
            elif self.ai_state == "moving":
                self.ai_move_timer += dt
                if self.ai_move_timer >= self.AI_MOVE_INTERVAL:
                    self.ai_move_timer = 0.0
                    if not self._ai_move_one_step():
                        self._start_pass_overlay_to_next()
                        self.ai_state = "post_action"
                    elif self.mv.turn_phase != TurnPhase.MOVE or self.mv.steps_left == 0:
                        ps_now = self.mv.pawns[self.gs.current_idx]
                        if getattr(ps_now, "in_room", False):
                            self._ai_try_suggestion()
                        else:
                            self._start_pass_overlay_to_next()
                        self.ai_state = "post_action"

    # ---------- draw helpers ----------

    def _draw_button(self, screen: pygame.Surface, rect: pygame.Rect, label: str, enabled: bool = True):
        base = (100, 170, 120) if enabled else (85, 95, 100)
        border = (35, 37, 44)
        pygame.draw.rect(screen, base, rect, border_radius=10)
        pygame.draw.rect(screen, border, rect, width=2, border_radius=10)
        surf = render_text(label, font_size=20)
        screen.blit(surf, surf.get_rect(center=rect.center))

    def _draw_turn_status(self, screen: pygame.Surface, y_start: int) -> int:
        cur = self.gs.current_player()
        phase = getattr(self.mv, "turn_phase", "?")
        steps = getattr(self.mv, "steps_left", 0)
        extra = f"  |  last roll: {self._last_roll}" if self._last_roll is not None else ""
        txt = f"Turn: {cur.name}  |  Phase: {phase}  |  Steps left: {steps}{extra}"
        surf = render_text(txt, font_size=20, color=(220, 230, 245))
        sw, _ = screen.get_size()
        screen.blit(surf, surf.get_rect(center=(sw // 2, y_start)))
        y = y_start + 24

        if phase == TurnPhase.ROOM and steps == 0:
            hint = render_text(
                "Click ROLL (or press R) to exit room", font_size=18, color=(160, 210, 180))
            screen.blit(hint, hint.get_rect(center=(sw // 2, y)))
            y += 22
        elif phase == TurnPhase.ROLL:
            hint = render_text(
                "Click ROLL (or press R) to start moving", font_size=18, color=(160, 210, 180))
            screen.blit(hint, hint.get_rect(center=(sw // 2, y)))
            y += 22

        return y

    def _draw_move_highlights(self, screen: pygame.Surface, board_rect: pygame.Rect):
        cur_idx = self.gs.current_idx
        cur_p = self.gs.current_player()
        if cur_p.eliminated:
            return
        if self.mv.turn_phase != TurnPhase.MOVE or self.mv.steps_left <= 0:
            return
        reachable = self.mv.reachable_cells(cur_idx)
        if not reachable:
            return
        overlay = pygame.Surface((board_rect.w, board_rect.h), pygame.SRCALPHA)
        cw = board_rect.w / self.grid.cols
        ch = board_rect.h / self.grid.rows
        for (r, c) in reachable:
            rx = int(c * cw)
            ry = int(r * ch)
            overlay.fill((90, 200, 255, 90), (rx, ry, int(cw)+1, int(ch)+1))
            pygame.draw.rect(overlay, (140, 230, 255, 140),
                             pygame.Rect(rx, ry, int(cw)+1, int(ch)+1), 2)
        screen.blit(overlay, board_rect.topleft)

    def _draw_tokens(self, screen: pygame.Surface, board_rect: pygame.Rect):
        cw = board_rect.w / self.grid.cols
        ch = board_rect.h / self.grid.rows
        for idx, p in enumerate(self.gs.players):
            ps = self.mv.pawns.get(idx)
            if ps is None:
                continue
            r, c = ps.pos
            cx = board_rect.left + int((c + 0.5) * cw)
            cy = board_rect.top + int((r + 0.5) * ch)
            base = self.TOKEN_COLORS[idx % len(self.TOKEN_COLORS)]
            color = base if not p.eliminated else (
                base[0]//2, base[1]//2, base[2]//2)
            radius = max(6, int(min(cw, ch) * 0.35))
            pygame.draw.circle(screen, color, (cx, cy), radius)
            pygame.draw.circle(screen, (20, 22, 26), (cx, cy), radius, 2)
            if idx == self.gs.current_idx and not p.eliminated:
                pygame.draw.circle(screen, (255, 255, 255),
                                   (cx, cy), radius+3, 2)

    # ---------- draw ----------
    def draw(self, screen):
        super().draw(screen)
        sw, sh = screen.get_size()
        screen.blit(self.title, self.title.get_rect(center=(sw // 2, 28)))
        screen.blit(self.hint,  self.hint.get_rect(center=(sw // 2, 60)))

        # Turn status + small hint
        y_after_status = self._draw_turn_status(screen, y_start=84)

        # Scaled board centered between gutters (draw first)
        scaled_board, board_rect = self._get_scaled_board(sw, sh)
        screen.blit(scaled_board, board_rect.topleft)

        # Move highlights + tokens
        self._draw_move_highlights(screen, board_rect)
        self._draw_tokens(screen, board_rect)

        # ROLL button on top (visible & clickable)
        self.btn_roll.size = (120, 40)
        self.btn_roll.center = (sw // 2, y_after_status + 18)
        cur = self.gs.current_player()
        can_roll = cur.is_human and not cur.eliminated and (
            self.mv.turn_phase == TurnPhase.ROLL or (
                self.mv.turn_phase == TurnPhase.ROOM and self.mv.steps_left == 0)
        )
        self._draw_button(screen, self.btn_roll, "ROLL", enabled=can_roll)

        # HUD panels (force Human player's hand on the left panel)
        _panel_idx = self.human_idx if self.human_idx is not None else next(
            (i for i, p in enumerate(self.gs.players) if getattr(p, 'is_human', False)), None)
        if _panel_idx is not None:
            _old_idx = self.gs.current_idx
            try:
                self.gs.current_idx = _panel_idx
                self.hud.draw_players(screen, board_rect, self.privacy_enabled)
            finally:
                self.gs.current_idx = _old_idx
        else:
            self.hud.draw_players(screen, board_rect, self.privacy_enabled)
        self.hud.draw_log(screen)

        # Overlays & modals
        self.notes.draw(screen)
        if self.suggest_modal.visible:
            self.suggest_modal.draw(screen)
        if self.accuse_modal.visible:
            self.accuse_modal.draw(screen)
        if self.disprove_modal.visible and self.pending_disprove_idx is not None:
            self.disprove_modal.draw(
                screen, self.gs.players[self.pending_disprove_idx].name)
        if self.human_elim_modal.visible:
            self.human_elim_modal.draw(screen)

        # Pass-the-device overlay
        if self.awaiting_pass:
            overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 200))
            screen.blit(overlay, (0, 0))
            msg = render_text("PASS THE DEVICE", font_size=36)
            who = render_text(f"to: {self.pass_to_name}", font_size=30)
            hint_txt = "Click anywhere to continue" if self.gs.current_player(
            ).is_human else "Auto-continue…"
            hint = render_text(hint_txt, font_size=22)
            screen.blit(msg, msg.get_rect(center=(sw // 2, sh // 2 - 40)))
            screen.blit(who, who.get_rect(center=(sw // 2, sh // 2)))
            screen.blit(hint, hint.get_rect(center=(sw // 2, sh // 2 + 50)))


enable_smart_ai()
