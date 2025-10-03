import pygame
from .. import config
from ..utils import render_text
from .base import BaseScene
from .board.scene import BoardScene  # board scene import (refactor után)

MIN_PLAYERS = 3
MAX_PLAYERS = 6

# Typography & layout tuning
TITLE_FONT = 40
HEADER_FONT = 24
ROW_FONT = 22
BTN_FONT = 24
SMALL_FONT = 18

NAME_MAX_LEN = 18


class PlayerRow:
    """A single player row with index, editable name, and type toggle (Human/AI).
    Enforces single-human rule via callbacks to the parent scene.
    """
    HEIGHT = 54

    def __init__(self, idx: int, name: str, is_human: bool, on_type_toggle):
        self.idx = idx
        self.name = name
        self.is_human = is_human
        self.on_type_toggle = on_type_toggle
        # layout rects (computed in scene)
        self.rect = pygame.Rect(0, 0, 0, PlayerRow.HEIGHT)
        self.name_rect = pygame.Rect(0, 0, 0, PlayerRow.HEIGHT - 12)
        self.btn_type = pygame.Rect(0, 0, 140, PlayerRow.HEIGHT - 10)

    def set_rects(self, x, y, w):
        self.rect = pygame.Rect(x, y, w, PlayerRow.HEIGHT)
        # index area ~ 56px, name area flexible, type button fixed at right
        self.btn_type = pygame.Rect(
            self.rect.right - 160, y + 5, 140, PlayerRow.HEIGHT - 10)
        self.name_rect = pygame.Rect(
            self.rect.x + 74, y + 6, self.rect.w - 74 - 12 - self.btn_type.w - 16, PlayerRow.HEIGHT - 12)

    def draw(self, screen, single_human_allowed: bool, is_editing: bool, caret_visible: bool):
        # background
        pygame.draw.rect(screen, (40, 40, 52), self.rect, border_radius=10)

        # index
        idx_s = render_text(f"#{self.idx+1}", font_size=ROW_FONT)
        screen.blit(idx_s, (self.rect.x + 12, self.rect.y +
                    (self.rect.h - idx_s.get_height()) // 2))

        # name box (editable)
        # background for name field
        pygame.draw.rect(screen, (58, 58, 74), self.name_rect, border_radius=8)
        border_col = (120, 140, 180) if is_editing else (88, 88, 108)
        pygame.draw.rect(screen, border_col, self.name_rect,
                         width=2, border_radius=8)

        # name text
        name_txt = self.name if self.name else "Player name"
        name_color = (230, 230, 240) if self.name else (170, 170, 190)
        text_surf = render_text(name_txt, font_size=ROW_FONT, color=name_color)
        text_rect = text_surf.get_rect()
        text_rect.midleft = (self.name_rect.x + 10, self.name_rect.centery)
        screen.blit(text_surf, text_rect)

        # caret (blink) if editing
        if is_editing and caret_visible:
            caret_x = text_rect.right + 2
            caret_y1 = self.name_rect.y + 8
            caret_y2 = self.name_rect.bottom - 8
            pygame.draw.line(screen, (230, 230, 250),
                             (caret_x, caret_y1), (caret_x, caret_y2), 2)

        # type button
        pygame.draw.rect(screen, (68, 68, 88), self.btn_type, border_radius=10)
        label = "Human" if self.is_human else "AI"
        color = (240, 240, 250)
        if not self.is_human and not single_human_allowed:
            # cannot switch to Human now -> dim label to indicate disabled
            color = (160, 160, 175)
        txt = render_text(label, font_size=ROW_FONT, color=color)
        screen.blit(txt, txt.get_rect(center=self.btn_type.center))

    def handle_event(self, event, single_human_allowed: bool):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_type.collidepoint(event.pos):
                # If trying to switch to Human while not allowed, ignore
                if not self.is_human and not single_human_allowed:
                    return
                # Toggle
                self.is_human = not self.is_human
                self.on_type_toggle(self.idx, self.is_human)

    def name_hit(self, pos) -> bool:
        return self.name_rect.collidepoint(pos)


class PlayerSetupScene(BaseScene):
    """Player setup with +/- players, editable names, and enforcing at most one Human."""

    def __init__(self, app):
        super().__init__(app)
        self.title = render_text("PLAYER SETUP", font_size=TITLE_FONT)
        self.rows: list[PlayerRow] = []

        # default 3 players: 1 Human + 2 AI
        defaults = [("Player 1", True), ("CPU1", False), ("CPU2", False)]
        for i, (n, ih) in enumerate(defaults):
            self.rows.append(PlayerRow(i, n, ih, self._on_type_toggle))

        # Header minus/plus controls
        self.btn_minus = pygame.Rect(0, 0, 50, 44)
        self.btn_plus = pygame.Rect(0, 0, 50, 44)

        # Start button
        self.btn_start = pygame.Rect(0, 0, 220, 58)

        # Small info/toast message (e.g., constraint violations)
        self.toast_msg: str | None = None
        self.toast_timer: float = 0.0  # seconds

        # Name editing state
        self.editing_idx: int | None = None
        self.caret_timer: float = 0.0
        self.caret_visible: bool = True

    # ------------ helpers ------------
    def _has_human(self) -> bool:
        return any(r.is_human for r in self.rows)

    def _count_humans(self) -> int:
        return sum(1 for r in self.rows if r.is_human)

    def _single_human_can_be_added(self) -> bool:
        """True if we can turn an AI row into Human (i.e., currently no Human)."""
        return not self._has_human()

    def _next_cpu_name(self) -> str:
        """Return a unique CPU name like CPU1..CPU6 that isn't used yet."""
        used = set(r.name for r in self.rows)
        n = 1
        while True:
            cand = f"CPU{n}"
            if cand not in used:
                return cand
            n += 1

    def _renumber_rows(self):
        for i, r in enumerate(self.rows):
            r.idx = i

    def _add_player(self):
        if len(self.rows) >= MAX_PLAYERS:
            self._show_toast(f"Maximum {MAX_PLAYERS} players.")
            return
        name = self._next_cpu_name()
        self.rows.append(PlayerRow(len(self.rows), name,
                         False, self._on_type_toggle))
        self.editing_idx = None  # end editing if any

    def _remove_player(self):
        if len(self.rows) <= MIN_PLAYERS:
            self._show_toast(f"At least {MIN_PLAYERS} players required.")
            return
        # Prefer removing the LAST AI row to keep single Human intact.
        last_ai_idx = None
        for i in range(len(self.rows) - 1, -1, -1):
            if not self.rows[i].is_human:
                last_ai_idx = i
                break
        if last_ai_idx is None:
            self._show_toast("At least one Human must remain.")
            return
        # If removing the one being edited, cancel editing
        if self.editing_idx == last_ai_idx:
            self.editing_idx = None
        self.rows.pop(last_ai_idx)
        self._renumber_rows()

    def _gather_players_for_game(self):
        # Return list of (name, is_human)
        return [(r.name if r.name.strip() else f"Player {i+1}", r.is_human) for i, r in enumerate(self.rows)]

    def _on_type_toggle(self, idx: int, is_human: bool):
        # nothing else to do; single-human rule enforced at click time
        pass

    def _show_toast(self, msg: str, secs: float = 2.0):
        self.toast_msg = msg
        self.toast_timer = secs

    def _begin_editing(self, idx: int):
        self.editing_idx = idx
        self.caret_timer = 0.0
        self.caret_visible = True

    def _end_editing(self):
        self.editing_idx = None

    # ------------ event/draw/update ------------
    def handle_event(self, event):
        # Escape -> back to main menu OR exit editing
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.editing_idx is not None:
                self._end_editing()
            else:
                from .main_menu import MainMenu
                self.app.change_scene(MainMenu)
            return

        # Keyboard for name editing
        if event.type == pygame.KEYDOWN and self.editing_idx is not None:
            row = self.rows[self.editing_idx]
            # Commit name with Enter
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._end_editing()
                return
            # Backspace
            if event.key == pygame.K_BACKSPACE:
                if row.name:
                    row.name = row.name[:-1]
                return
            # Allow a simple charset: letters, digits, space, hyphen, underscore, dot
            ch = event.unicode
            if ch and len(row.name) < NAME_MAX_LEN:
                if ch.isalnum() or ch in " -_.":
                    row.name += ch
            return  # don't fall through

        # Keyboard +/- support (if active)
        if event.type == pygame.KEYDOWN:
            # '=' on many layouts is '+'
            if event.key in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS):
                self._add_player()
            elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self._remove_player()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # Header minus/plus
            if self.btn_minus.collidepoint(event.pos):
                self._remove_player()
                return
            if self.btn_plus.collidepoint(event.pos):
                self._add_player()
                return

            # Start button
            if self.btn_start.collidepoint(event.pos):
                from ..models.game_state import GameState
                # Safety: ensure at least one Human exists; ha nincs, az első sort humanra váltjuk.
                if self._count_humans() == 0:
                    self.rows[0].is_human = True
                # End editing if needed
                self._end_editing()
                gs = GameState()
                gs.setup_new_game(self._gather_players_for_game())
                self.app.change_scene(BoardScene, gs)
                return

            # Click on a row? route to row; also start editing if name area clicked
            can_add_human = self._single_human_can_be_added()
            for i, r in enumerate(self.rows):
                if r.name_hit(event.pos):
                    self._begin_editing(i)
                    return
                r.handle_event(event, single_human_allowed=(
                    can_add_human or r.is_human))

        # Other mouse buttons don't matter here

    def update(self, dt: float):
        # Toast countdown
        if self.toast_msg:
            self.toast_timer -= dt
            if self.toast_timer <= 0:
                self.toast_msg = None
                self.toast_timer = 0.0
        # Caret blink
        if self.editing_idx is not None:
            self.caret_timer += dt
            if self.caret_timer >= 0.5:
                self.caret_timer = 0.0
                self.caret_visible = not self.caret_visible
        else:
            self.caret_visible = False

    def draw(self, screen):
        super().draw(screen)
        sw, sh = screen.get_size()
        # Title
        title_s = render_text("PLAYER SETUP", font_size=TITLE_FONT)
        screen.blit(title_s, title_s.get_rect(center=(sw//2, 64)))

        # Header: "-  Players: N  +"
        header_y = 112
        players_label = render_text(
            f"Players: {len(self.rows)}", font_size=HEADER_FONT)
        # layout buttons near the label
        total_w = players_label.get_width() + 50 + 50 + 28  # minus + gaps + plus
        base_x = (sw - total_w) // 2
        self.btn_minus = pygame.Rect(base_x, header_y - 12, 50, 44)
        label_x = self.btn_minus.right + 14
        self.btn_plus = pygame.Rect(
            label_x + players_label.get_width() + 14, header_y - 12, 50, 44)

        # Draw minus
        pygame.draw.rect(screen, (70, 70, 92),
                         self.btn_minus, border_radius=10)
        screen.blit(render_text("-", font_size=BTN_FONT),
                    render_text("-", font_size=BTN_FONT).get_rect(center=self.btn_minus.center))
        # Draw label
        screen.blit(players_label, (label_x, header_y))
        # Draw plus
        pygame.draw.rect(screen, (70, 70, 92), self.btn_plus, border_radius=10)
        screen.blit(render_text("+", font_size=BTN_FONT),
                    render_text("+", font_size=BTN_FONT).get_rect(center=self.btn_plus.center))

        # Optional toast message under the header
        if self.toast_msg:
            t = render_text(self.toast_msg, font_size=SMALL_FONT,
                            color=(220, 180, 120))
            screen.blit(t, t.get_rect(center=(sw//2, header_y + 38)))

        # layout rows
        rows_w = min(860, sw - 80)
        x = (sw - rows_w) // 2
        y = 168
        # If many rows, slightly tighten vertical gap
        gap = 12 if len(self.rows) <= 4 else 8

        can_add_human = self._single_human_can_be_added()
        for i, r in enumerate(self.rows):
            r.set_rects(x, y, rows_w)
            r.draw(
                screen,
                single_human_allowed=(can_add_human or r.is_human),
                is_editing=(self.editing_idx == i),
                caret_visible=self.caret_visible,
            )
            y += PlayerRow.HEIGHT + gap

        # start button
        self.btn_start.center = (sw//2, y + 44)
        pygame.draw.rect(screen, (80, 150, 90),
                         self.btn_start, border_radius=14)
        screen.blit(render_text("Start Game", font_size=BTN_FONT),
                    render_text("Start Game", font_size=BTN_FONT).get_rect(center=self.btn_start.center))
