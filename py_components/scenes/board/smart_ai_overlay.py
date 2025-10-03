
"""
Smart AI Overlay v4 — Cluedo (pygame)
[See docstring in previous cell for details.]
"""
from __future__ import annotations


def enable_smart_ai():
    from . import scene as scene_mod
    BoardScene = scene_mod.BoardScene
    TurnPhase = scene_mod.TurnPhase

    _orig_init = BoardScene.__init__

    def __init__(self, *args, **kwargs):
        _orig_init(self, *args, **kwargs)
        if not hasattr(self, "AI_MOVE_INTERVAL"):
            self.AI_MOVE_INTERVAL = 0.18
        if not hasattr(self, "ai_move_timer"):
            self.ai_move_timer = 0.0
        if not hasattr(self, "AI_RECENT_LEN"):
            self.AI_RECENT_LEN = 6
        if not hasattr(self, "ai_recent_positions"):
            self.ai_recent_positions = {}
        if not hasattr(self, "ai_visited_rooms"):
            self.ai_visited_rooms = {}
        if not hasattr(self, "ai_room_visits"):
            self.ai_room_visits = {}
        if not hasattr(self, "ai_target_room"):
            self.ai_target_room = {}
        if not hasattr(self, "AI_RECENT_ROOMS_LEN"):
            self.AI_RECENT_ROOMS_LEN = 3
        if not hasattr(self, "ai_recent_rooms"):
            self.ai_recent_rooms = {}
        if not hasattr(self, "AI_ROOM_REVISIT_COOLDOWN"):
            self.AI_ROOM_REVISIT_COOLDOWN = 4
        if not hasattr(self, "ai_room_cooldown"):
            self.ai_room_cooldown = {}
        if not hasattr(self, "ai_last_exited_room"):
            self.ai_last_exited_room = {}
        if not hasattr(self, "AI_POST_EXIT_STEPS"):
            self.AI_POST_EXIT_STEPS = 2
        if not hasattr(self, "ai_post_exit_steps_left"):
            self.ai_post_exit_steps_left = {}
        if not hasattr(self, "ai_tour_order"):
            self.ai_tour_order = {}
        if not hasattr(self, "ai_tour_cursor"):
            self.ai_tour_cursor = {}
    BoardScene.__init__ = __init__

    if hasattr(BoardScene, "draw"):
        _orig_draw = BoardScene.draw

        def draw(self, screen):
            ap = getattr(self, "awaiting_pass", False)
            try:
                if getattr(self.disprove_modal, "visible", False) or \
                   getattr(self.suggest_modal, "visible", False) or \
                   getattr(self.accuse_modal, "visible", False) or \
                   (getattr(self, "human_elim_modal", None) and getattr(self.human_elim_modal, "visible", False)):
                    self.awaiting_pass = False
                return _orig_draw(self, screen)
            finally:
                self.awaiting_pass = ap
        BoardScene.draw = draw

    if hasattr(BoardScene, "_start_pass_overlay_to_next"):
        _orig_pass = BoardScene._start_pass_overlay_to_next

        def _start_pass_overlay_to_next(self, *a, **k):
            old_idx = self.gs.current_idx
            res = _orig_pass(self, *a, **k)
            _ai_cooldown_tick(self, old_idx)
            return res
        BoardScene._start_pass_overlay_to_next = _start_pass_overlay_to_next

    def _ai_cooldown_tick(self, pawn_idx):
        cd = self.ai_room_cooldown.get(pawn_idx)
        if not cd:
            return
        to_del = []
        for rn, v in list(cd.items()):
            nv = max(0, v-1)
            cd[rn] = nv
            if nv == 0:
                to_del.append(rn)
        for rn in to_del:
            del cd[rn]

    def _ai_set_cooldown(self, pawn_idx, room_name, turns):
        cd = self.ai_room_cooldown.get(pawn_idx)
        if cd is None:
            cd = {}
            self.ai_room_cooldown[pawn_idx] = cd
        cd[room_name] = max(cd.get(room_name, 0), turns)

    def _ai_room_on_cooldown(self, pawn_idx, room_name):
        return self.ai_room_cooldown.get(pawn_idx, {}).get(room_name, 0) > 0

    def _ai_mark_room_visit(self, pawn_idx, room_name):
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
        try:
            from collections import deque
            dq = self.ai_recent_rooms.get(pawn_idx)
            if dq is None:
                dq = deque(maxlen=self.AI_RECENT_ROOMS_LEN)
                self.ai_recent_rooms[pawn_idx] = dq
            dq.append(room_name)
        except Exception:
            pass
        _ai_set_cooldown(self, pawn_idx, room_name,
                         self.AI_ROOM_REVISIT_COOLDOWN)

    def _room_distance_from_pos(self, pos, room_name):
        rd = self.grid.rooms.get(room_name)
        if not rd or not getattr(rd, "doors", None):
            return 10**9
        r0, c0 = pos
        return min(abs(r0-dr)+abs(c0-dc) for (dr, dc) in rd.doors)

    def _ai_loop_detector(self, pawn_idx):
        dq = list(self.ai_recent_rooms.get(pawn_idx, []))
        if len(dq) < 4:
            return
        A, B = dq[-1], dq[-2]
        if len(set([A, B])) == 2 and dq[-3] == A and dq[-4] == B:
            _ai_set_cooldown(self, pawn_idx, A,
                             self.AI_ROOM_REVISIT_COOLDOWN + 2)
            _ai_set_cooldown(self, pawn_idx, B,
                             self.AI_ROOM_REVISIT_COOLDOWN + 2)
            self.ai_target_room[pawn_idx] = None

    def _ai_get_tour_order(self, pawn_idx):
        order = self.ai_tour_order.get(pawn_idx)
        if order is None:
            names = list(self.grid.rooms.keys())
            try:
                self.gs.rng.shuffle(names)
            except Exception:
                import random
                random.shuffle(names)
            self.ai_tour_order[pawn_idx] = names
            self.ai_tour_cursor[pawn_idx] = 0
            order = names
        return order

    def _ai_choose_target_room(self, pawn_idx):
        pos = self.mv.pawns[pawn_idx].pos
        visited = self.ai_visited_rooms.get(pawn_idx, set())
        recent = set(self.ai_recent_rooms.get(pawn_idx, []))
        cooldown = self.ai_room_cooldown.get(pawn_idx, {})
        order = _ai_get_tour_order(self, pawn_idx)

        for i in range(len(order)):
            rn = order[(self.ai_tour_cursor[pawn_idx] + i) % len(order)]
            if rn not in visited and rn not in recent and cooldown.get(rn, 0) == 0:
                self.ai_tour_cursor[pawn_idx] = (
                    self.ai_tour_cursor[pawn_idx] + i + 1) % len(order)
                self.ai_target_room[pawn_idx] = rn
                return rn

        unvisited = [r for r in self.grid.rooms.keys() if r not in visited]
        pool = [r for r in unvisited if r not in recent and cooldown.get(r, 0) == 0] or \
               [r for r in unvisited if r not in recent] or unvisited
        if pool:
            rn = min(pool, key=lambda x: _room_distance_from_pos(self, pos, x))
            self.ai_target_room[pawn_idx] = rn
            return rn

        counts = self.ai_room_visits.get(pawn_idx, {})
        rooms = list(self.grid.rooms.keys())
        rooms.sort(key=lambda x: (counts.get(x, 0), x in recent, cooldown.get(
            x, 0) > 0, -_room_distance_from_pos(self, pos, x)))
        rn = rooms[0]
        self.ai_target_room[pawn_idx] = rn
        return rn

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
                x = cur
                while x is not None:
                    path.append(x)
                    x = prev[x]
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

    def _astar_next_step_to_room_doors(self, start_rc, room_name, avoid=None, max_expansions=8000):
        import heapq
        if avoid is None:
            avoid = set()
        rd = self.grid.rooms.get(room_name)
        if not rd or not getattr(rd, "doors", None):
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

    def _ai_try_suggestion(self):
        self._last_suggester_human = False
        ps = self.mv.pawns[self.gs.current_idx]
        if not getattr(ps, "in_room", False) or not getattr(ps, "room_name", None):
            self._log(
                f"{self.gs.current_player().name} cannot suggest outside a room.")
            self._start_pass_overlay_to_next()
            return
        rng = self.gs.rng
        suspect = scene_mod.Card(scene_mod.Category.SUSPECT, rng.choice(
            [v.value for v in scene_mod.Suspect]))
        weapon = scene_mod.Card(scene_mod.Category.WEAPON,  rng.choice(
            [v.value for v in scene_mod.Weapon]))
        room = scene_mod.Card(scene_mod.Category.ROOM,    ps.room_name)
        disprover, shown, logs = self.gs.make_suggestion(suspect, weapon, room)
        self._log_extend(logs)
        try:
            _ai_mark_room_visit(self, self.gs.current_idx, ps.room_name)
            _ai_loop_detector(self, self.gs.current_idx)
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
                    opts, (self.app.screen.get_width(), self.app.screen.get_height()))
        else:
            self._start_pass_overlay_to_next()
        return

    def _ai_move_one_step(self):
        cur_idx = self.gs.current_idx
        ps = self.mv.pawns[cur_idx]
        if self.mv.turn_phase != TurnPhase.MOVE or self.mv.steps_left <= 0:
            return False

        # Inside room → choose exit that approaches target
        if getattr(ps, "in_room", False) and getattr(ps, "room_name", None):
            tgt = self.ai_target_room.get(
                cur_idx) or _ai_choose_target_room(self, cur_idx)
            room = self.grid.rooms.get(ps.room_name)
            if room and getattr(room, "doors", None):
                r0, c0 = ps.pos
                rs = [rc[0] for rc in room.cells]
                cs = [rc[1] for rc in room.cells]
                min_r, max_r = min(rs), max(rs)
                min_c, max_c = min(cs), max(cs)
                def dist_to_target_from(
                    door_pos): return _room_distance_from_pos(self, door_pos, tgt)
                top = [(rr, cc) for (rr, cc) in room.doors if rr ==
                       min_r - 1 and min_c <= cc <= max_c]
                bot = [(rr, cc) for (rr, cc) in room.doors if rr ==
                       max_r + 1 and min_c <= cc <= max_c]
                left = [(rr, cc) for (rr, cc) in room.doors if cc ==
                        min_c - 1 and min_r <= rr <= max_r]
                right = [(rr, cc) for (rr, cc) in room.doors if cc ==
                         max_c + 1 and min_r <= rr <= max_r]
                choices = []
                if top:
                    choices.append(
                        ((-1, 0), min(dist_to_target_from(d) for d in top)))
                if bot:
                    choices.append(
                        ((1, 0), min(dist_to_target_from(d) for d in bot)))
                if left:
                    choices.append(
                        ((0, -1), min(dist_to_target_from(d) for d in left)))
                if right:
                    choices.append(
                        ((0, 1), min(dist_to_target_from(d) for d in right)))
                choices.sort(key=lambda x: x[1])
                for (dr, dc), _ in choices:
                    orig_room = ps.room_name
                    if self.mv.try_step(cur_idx, dr, dc):
                        ps2 = self.mv.pawns[cur_idx]
                        if not getattr(ps2, "in_room", False):
                            self.ai_last_exited_room[cur_idx] = orig_room
                            self.ai_post_exit_steps_left[cur_idx] = self.AI_POST_EXIT_STEPS
                            self._log(
                                f"{self.gs.current_player().name} exited toward corridor.")
                        else:
                            self._log(
                                f"{self.gs.current_player().name} moved inside room.")
                        return True
            return False

        # Corridor
        tgt = self.ai_target_room.get(
            cur_idx) or _ai_choose_target_room(self, cur_idx)
        steps_left = self.ai_post_exit_steps_left.get(cur_idx, 0)

        # Adjacent doors with filtering
        adj = []
        r, c = ps.pos
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r+dr, c+dc
            if self.grid.is_in_bounds(nr, nc) and self.grid.is_door((nr, nc)):
                rn = self.grid.door_room_name((nr, nc)) or ""
                adj.append(((dr, dc), rn))

        if adj:
            visited = self.ai_visited_rooms.get(cur_idx, set())
            recent = set(self.ai_recent_rooms.get(cur_idx, []))
            last_exited = self.ai_last_exited_room.get(cur_idx)

            def door_allowed(rn):
                if steps_left > 0 and (rn in recent or rn == last_exited):
                    return (rn == tgt) and (not _ai_room_on_cooldown(self, cur_idx, rn))
                return not _ai_room_on_cooldown(self, cur_idx, rn)

            adj = [x for x in adj if door_allowed(x[1])]

            if adj:
                def pref(item):
                    (_, rn) = item
                    return (
                        0 if (rn not in visited and rn not in recent and not _ai_room_on_cooldown(
                            self, cur_idx, rn)) else 1,
                        0 if rn == tgt else 1,
                        0 if rn not in recent else 1,
                        0 if rn != last_exited else 1,
                    )
                adj.sort(key=pref)
                for (dr, dc), rn in adj:
                    if self.mv.try_step(cur_idx, dr, dc):
                        ps2 = self.mv.pawns[cur_idx]
                        try:
                            from collections import deque
                            dq = self.ai_recent_positions.get(cur_idx)
                            if dq is None:
                                dq = deque(maxlen=self.AI_RECENT_LEN)
                                self.ai_recent_positions[cur_idx] = dq
                            if self.grid.is_corridor(ps2.pos):
                                dq.append(ps2.pos)
                                if self.ai_post_exit_steps_left.get(cur_idx, 0) > 0:
                                    self.ai_post_exit_steps_left[cur_idx] -= 1
                        except Exception:
                            pass
                        if getattr(ps2, "in_room", False):
                            self._log(
                                f"{self.gs.current_player().name} entered {ps2.room_name}.")
                            try:
                                _ai_mark_room_visit(
                                    self, cur_idx, ps2.room_name)
                                _ai_loop_detector(self, cur_idx)
                                self.ai_target_room[cur_idx] = None
                                self.ai_post_exit_steps_left[cur_idx] = 0
                            except Exception:
                                pass
                        else:
                            self._log(
                                f"{self.gs.current_player().name} moved (adjacent door).")
                        return True

        # A*
        avoid = set()
        try:
            dq = self.ai_recent_positions.get(cur_idx)
            if dq:
                avoid.update(list(dq))
        except Exception:
            pass
        step = _astar_next_step_to_room_doors(self, ps.pos, tgt, avoid=avoid)
        if step is None:
            step = _astar_next_step_to_room_doors(
                self, ps.pos, tgt, avoid=set())
        if step is not None:
            dr, dc = step
            if self.mv.try_step(cur_idx, dr, dc):
                ps2 = self.mv.pawns[cur_idx]
                try:
                    from collections import deque
                    dq = self.ai_recent_positions.get(cur_idx)
                    if dq is None:
                        dq = deque(maxlen=self.AI_RECENT_LEN)
                        self.ai_recent_positions[cur_idx] = dq
                    if self.grid.is_corridor(ps2.pos):
                        dq.append(ps2.pos)
                        if self.ai_post_exit_steps_left.get(cur_idx, 0) > 0:
                            self.ai_post_exit_steps_left[cur_idx] -= 1
                except Exception:
                    pass
                if getattr(ps2, "in_room", False):
                    self._log(
                        f"{self.gs.current_player().name} entered {ps2.room_name}.")
                    try:
                        _ai_mark_room_visit(self, cur_idx, ps2.room_name)
                        _ai_loop_detector(self, cur_idx)
                        self.ai_target_room[cur_idx] = None
                        self.ai_post_exit_steps_left[cur_idx] = 0
                    except Exception:
                        pass
                else:
                    self._log(f"{self.gs.current_player().name} moved.")
                return True

        # BFS
        if hasattr(self, "_bfs_next_step_to_nearest_door"):
            step = _bfs_next_step_to_nearest_door(self, ps.pos)
            if step is not None:
                dr, dc = step
                if self.mv.try_step(cur_idx, dr, dc):
                    ps2 = self.mv.pawns[cur_idx]
                    if getattr(ps2, "in_room", False):
                        self._log(
                            f"{self.gs.current_player().name} entered {ps2.room_name}.")
                        try:
                            _ai_mark_room_visit(self, cur_idx, ps2.room_name)
                            _ai_loop_detector(self, cur_idx)
                            self.ai_target_room[cur_idx] = None
                            self.ai_post_exit_steps_left[cur_idx] = 0
                        except Exception:
                            pass
                    else:
                        if self.ai_post_exit_steps_left.get(cur_idx, 0) > 0:
                            self.ai_post_exit_steps_left[cur_idx] -= 1
                        self._log(
                            f"{self.gs.current_player().name} moved (BFS fallback).")
                    return True

        # Random
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            if self.mv.try_step(cur_idx, dr, dc):
                ps2 = self.mv.pawns[cur_idx]
                if getattr(ps2, "in_room", False):
                    self._log(
                        f"{self.gs.current_player().name} entered {ps2.room_name}.")
                    try:
                        _ai_mark_room_visit(self, cur_idx, ps2.room_name)
                        _ai_loop_detector(self, cur_idx)
                        self.ai_target_room[cur_idx] = None
                        self.ai_post_exit_steps_left[cur_idx] = 0
                    except Exception:
                        pass
                else:
                    if self.ai_post_exit_steps_left.get(cur_idx, 0) > 0:
                        self.ai_post_exit_steps_left[cur_idx] -= 1
                    self._log(f"{self.gs.current_player().name} moved.")
                return True
        return False

    # bind
    BoardScene._ai_cooldown_tick = _ai_cooldown_tick
    BoardScene._ai_set_cooldown = _ai_set_cooldown
    BoardScene._ai_room_on_cooldown = _ai_room_on_cooldown
    BoardScene._ai_mark_room_visit = _ai_mark_room_visit
    BoardScene._room_distance_from_pos = _room_distance_from_pos
    BoardScene._ai_loop_detector = _ai_loop_detector
    BoardScene._ai_get_tour_order = _ai_get_tour_order
    BoardScene._ai_choose_target_room = _ai_choose_target_room
    BoardScene._bfs_next_step_to_nearest_door = _bfs_next_step_to_nearest_door
    BoardScene._astar_next_step_to_room_doors = _astar_next_step_to_room_doors
    BoardScene._ai_try_suggestion = _ai_try_suggestion
    BoardScene._ai_move_one_step = _ai_move_one_step
