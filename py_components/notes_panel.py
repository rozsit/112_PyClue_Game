import pygame
from . import config
from .utils import render_text
from .ui_widgets import TriCheckbox, TriState
from .models import Suspect, Weapon, Room

# ===== Baseline tunables (logical sizes) =====
# These represent the "ideal" sizes; we scale them dynamically to fit the window.

# Checkbox & spacing (baseline)
CELL_SIZE_BASE = 22       # checkbox width/height
CELL_GAP_BASE = 30        # horizontal gap between player columns
ROW_VSPACE_BASE = 10      # vertical gap between rows

# Typography (baseline)
LABEL_FONT_BASE = 22      # card row label font
HEAD_FONT_BASE = 24       # section header font ("SUSPECTS", ...)
PLAYERS_FONT_BASE = 20    # player header font (above the checkboxes)
TITLE_FONT_BASE = 22      # panel title font ("NOTES")

# Panel metrics (baseline)
PANEL_PAD_BASE = 16       # inner padding inside the panel
COL_GAP_BASE = 52         # gap between the two big columns (left/right)
LABEL_COL_PAD_BASE = 38   # gap between the label column and the first checkbox

# Panel sizing as a fraction of the screen (target size BEFORE any safety clamping)
PANEL_W_FRACTION = 0.60
PANEL_H_FRACTION = 0.66

# Horizontal placement of the panel:
# - Instead of centering at screen middle (0.50), we nudge it to the left.
PANEL_CENTER_X_FRACTION = 0.37

# Safety margins to keep the panel fully on screen
SCREEN_EDGE_MARGIN = 8

# Scaling bounds (prevent text from becoming too tiny or too huge)
SCALE_MIN = 0.50
SCALE_MAX = 1.00


class NotesPanel:
    """
    Clue-style notes sheet with tri-state checkboxes.

    Dynamic sizing:
      - On every draw and event handling, the panel recomputes its geometry from the current screen size.
      - If there isn't enough space, the whole layout (fonts, cells, gaps) scales down proportionally.
    """

    def __init__(self, player_names):
        # Keep player order stable across the sheet
        self.player_names = list(player_names)

        # Visible state & geometry
        self.visible = False
        self.panel_rect = pygame.Rect(0, 0, 0, 0)
        self.inner_rect = pygame.Rect(0, 0, 0, 0)

        # Sections content (values are strings to render)
        self.left_sections = [
            ("SUSPECTS", [s.value for s in Suspect]),
            ("WEAPONS",  [w.value for w in Weapon]),
        ]
        self.right_sections = [
            ("ROOMS",    [r.value for r in Room]),
        ]

        # Map (card_label, player_name) -> TriCheckbox (logical instances; rects set per-frame)
        self.cells: dict[tuple[str, str], TriCheckbox] = {}
        self._build_cells()

        # Cached layout for the current frame (recomputed each call)
        self._layout = None

    # ---------- public controls ----------
    def toggle(self, screen_size):
        if self.visible:
            self.visible = False
        else:
            self.open(screen_size)

    def open(self, screen_size):
        """Show panel and compute initial geometry."""
        self.visible = True
        self._update_layout(screen_size)

    def close(self):
        self.visible = False

    # ---------- internal helpers ----------
    def _build_cells(self):
        """Create TriCheckbox instances for each (card, player) pair with default BLANK state."""
        for _, group in (self.left_sections + self.right_sections):
            for card in group:
                for pname in self.player_names:
                    # Initial rect is a dummy; real rect is set every frame in _update_layout().
                    self.cells[(card, pname)] = TriCheckbox(pygame.Rect(
                        0, 0, CELL_SIZE_BASE, CELL_SIZE_BASE), TriState.BLANK)

    # ---- Layout + scaling ----
    def _compute_panel_rects(self, screen_size):
        """Compute self.panel_rect and self.inner_rect from screen size and fractions, with clamping."""
        sw, sh = screen_size
        target_w = int(sw * PANEL_W_FRACTION)
        target_h = int(sh * PANEL_H_FRACTION)

        panel = pygame.Rect(0, 0, target_w, target_h)
        center_x = int(sw * PANEL_CENTER_X_FRACTION)
        panel.center = (center_x, sh // 2)

        # Clamp into screen bounds
        if panel.left < SCREEN_EDGE_MARGIN:
            panel.left = SCREEN_EDGE_MARGIN
        if panel.right > sw - SCREEN_EDGE_MARGIN:
            panel.right = sw - SCREEN_EDGE_MARGIN
        if panel.top < SCREEN_EDGE_MARGIN:
            panel.top = SCREEN_EDGE_MARGIN
        if panel.bottom > sh - SCREEN_EDGE_MARGIN:
            panel.bottom = sh - SCREEN_EDGE_MARGIN

        # inner uses baseline; we scale later
        inner = panel.inflate(-2 * PANEL_PAD_BASE, -2 * PANEL_PAD_BASE)
        return panel, inner

    def _measure_text_height(self, text: str, font_size: int) -> int:
        """Measure rendered text height for accurate row metrics."""
        return render_text(text, font_size=font_size).get_height()

    def _estimate_required_inner_size(self, scale: float):
        """
        Estimate the required *inner* width and height for the left+right columns
        using the given scale for fonts/cells/gaps. This helps us decide if we must scale down.
        """
        # Scale baseline metrics
        cell_size = max(8, int(round(CELL_SIZE_BASE * scale)))
        cell_gap = max(4, int(round(CELL_GAP_BASE * scale)))
        row_vspace = max(0, int(round(ROW_VSPACE_BASE * scale)))

        label_font = max(10, int(round(LABEL_FONT_BASE * scale)))
        head_font = max(10, int(round(HEAD_FONT_BASE * scale)))
        players_font = max(10, int(round(PLAYERS_FONT_BASE * scale)))

        col_gap = max(8, int(round(COL_GAP_BASE * scale)))
        label_col_pad = max(4, int(round(LABEL_COL_PAD_BASE * scale)))

        # Label column width estimation per side
        def label_col_width(sections):
            max_w = 0
            # Consider both titles and labels (conservative)
            for title, items in sections:
                max_w = max(max_w, render_text(
                    title, font_size=head_font).get_width())
                for it in items:
                    max_w = max(max_w, render_text(
                        it, font_size=label_font).get_width())
            return max_w + label_col_pad

        label_w_left = label_col_width(self.left_sections)
        label_w_right = label_col_width(self.right_sections)

        # Horizontal requirement: for each side, label width + N * (cell_size + cell_gap) - last gap removed
        n_players = len(self.player_names)
        players_band = 0
        if n_players > 0:
            players_band = n_players * cell_size + (n_players - 1) * cell_gap

        req_w_left = label_w_left + players_band
        req_w_right = label_w_right + players_band
        req_w_total = req_w_left + col_gap + req_w_right

        # Vertical requirement: player headers + sections
        header_h = players_font + 16  # after player header, we leave +16

        def side_req_height(sections):
            y = header_h
            for title, items in sections:
                y += self._measure_text_height(title, head_font) + 6
                for it in items:
                    row_h = max(
                        cell_size, self._measure_text_height(it, label_font))
                    y += row_h + row_vspace
                y += 8  # small space after each section
            return y

        req_h_left = side_req_height(self.left_sections)
        req_h_right = side_req_height(self.right_sections)
        req_h_total = max(req_h_left, req_h_right)

        return req_w_total, req_h_total

    def _update_layout(self, screen_size):
        """
        Recompute panel rects, choose a scale that fits the inner area,
        recompute all positions, and update checkbox rects.
        """
        # Compute outer panel and an initial inner rect (we'll recompute inner after scaling pad)
        self.panel_rect, _ = self._compute_panel_rects(screen_size)

        # We will iterate scale from 1.0 downwards to find a fit, but clamp within [SCALE_MIN, SCALE_MAX].
        # Start optimistic at SCALE_MAX (<=1.0), then adjust if needed based on required size vs available size.
        sw, sh = screen_size
        target_w = int(sw * PANEL_W_FRACTION)
        target_h = int(sh * PANEL_H_FRACTION)

        # After clamping, recompute inner width/height based on scaled padding
        # We'll estimate scale -> compute required inner -> compare to available inner -> adjust scale
        scale = SCALE_MAX

        # Helper to compute available inner width/height for a given scale (because padding scales)
        def inner_wh_for(scale_val: float):
            pad = max(4, int(round(PANEL_PAD_BASE * scale_val)))
            panel = pygame.Rect(self.panel_rect)  # copy
            inner = panel.inflate(-2 * pad, -2 * pad)
            return inner.w, inner.h, pad, inner

        # Try to find a scale that makes required size fit in available inner
        # We do up to a few iterations to converge.
        for _ in range(4):
            avail_w, avail_h, pad, inner_rect = inner_wh_for(scale)
            req_w, req_h = self._estimate_required_inner_size(scale)
            fit_w = avail_w / req_w if req_w > 0 else 1.0
            fit_h = avail_h / req_h if req_h > 0 else 1.0
            fit = min(fit_w, fit_h, 1.0)
            new_scale = max(SCALE_MIN, min(SCALE_MAX, scale * fit))
            if abs(new_scale - scale) < 0.02:
                # close enough
                scale = new_scale
                self.inner_rect = inner_rect
                break
            scale = new_scale
            self.inner_rect = inner_rect
        else:
            # ensure inner_rect set
            _, _, _, inner_rect = inner_wh_for(scale)
            self.inner_rect = inner_rect

        # Now compute all scaled metrics using the final scale
        cell_size = max(8, int(round(CELL_SIZE_BASE * scale)))
        cell_gap = max(4, int(round(CELL_GAP_BASE * scale)))
        row_vspace = max(0, int(round(ROW_VSPACE_BASE * scale)))

        label_font = max(10, int(round(LABEL_FONT_BASE * scale)))
        head_font = max(10, int(round(HEAD_FONT_BASE * scale)))
        players_font = max(10, int(round(PLAYERS_FONT_BASE * scale)))
        title_font = max(10, int(round(TITLE_FONT_BASE * scale)))

        pad = max(4, int(round(PANEL_PAD_BASE * scale)))
        col_gap = max(8, int(round(COL_GAP_BASE * scale)))
        label_col_pad = max(4, int(round(LABEL_COL_PAD_BASE * scale)))

        # Recompute panel inner rect using scaled pad (to keep drawing consistent with measurements)
        self.inner_rect = self.panel_rect.inflate(-2 * pad, -2 * pad)

        # Compute per-side rectangles inside inner_rect
        ir = self.inner_rect
        half_w = (ir.w - col_gap) // 2
        left_rect = pygame.Rect(ir.x, ir.y + int(36 * scale),
                                # leave space for title
                                half_w, ir.h - int(36 * scale))
        right_rect = pygame.Rect(
            ir.x + half_w + col_gap, ir.y + int(36 * scale), half_w, ir.h - int(36 * scale))

        # Compute label column widths at final font sizes
        def label_col_width(sections):
            max_w = 0
            for title, items in sections:
                max_w = max(max_w, render_text(
                    title, font_size=head_font).get_width())
                for it in items:
                    max_w = max(max_w, render_text(
                        it, font_size=label_font).get_width())
            return max_w + label_col_pad

        label_w_left = label_col_width(self.left_sections)
        label_w_right = label_col_width(self.right_sections)

        # Compute checkbox column x positions (absolute screen coordinates)
        def player_cols(side_rect, label_w):
            xs = []
            x = side_rect.x + label_w
            for _ in self.player_names:
                xs.append(x)
                x += cell_size + cell_gap
            return xs

        left_cols = player_cols(left_rect, label_w_left)
        right_cols = player_cols(right_rect, label_w_right)

        # Player header baseline Y per-side
        header_base_y_left = left_rect.y
        header_base_y_right = right_rect.y
        headers_advance = players_font + 16

        # Store everything for draw & events
        self._layout = {
            "scale": scale,
            "pad": pad,
            "cell_size": cell_size,
            "cell_gap": cell_gap,
            "row_vspace": row_vspace,
            "label_font": label_font,
            "head_font": head_font,
            "players_font": players_font,
            "title_font": title_font,
            "col_gap": col_gap,
            "label_col_pad": label_col_pad,
            "left_rect": left_rect,
            "right_rect": right_rect,
            "label_w_left": label_w_left,
            "label_w_right": label_w_right,
            "left_cols": left_cols,
            "right_cols": right_cols,
            "header_base_y_left": header_base_y_left,
            "header_base_y_right": header_base_y_right,
            "headers_advance": headers_advance,
        }

        # Finally, update checkbox rects so hitboxes match the rendered positions
        self._update_checkbox_rects()

    def _update_checkbox_rects(self):
        """Update TriCheckbox rectangles based on the current _layout; must be called after _update_layout()."""
        L = self._layout
        if L is None:
            return

        def update_side(sections, side: str):
            if side == "left":
                side_rect = L["left_rect"]
                cols = L["left_cols"]
                y = L["header_base_y_left"] + L["headers_advance"]
            else:
                side_rect = L["right_rect"]
                cols = L["right_cols"]
                y = L["header_base_y_right"] + L["headers_advance"]

            for title, items in sections:
                # section header
                y += render_text(title,
                                 font_size=L["head_font"]).get_height() + 6

                for card in items:
                    # row height = max(cell, label height)
                    row_h = max(L["cell_size"], render_text(
                        card, font_size=L["label_font"]).get_height())
                    # checkboxes
                    for i, pname in enumerate(self.player_names):
                        cx = cols[i]
                        cy = y
                        cell = self.cells[(card, pname)]
                        cell.set_rect(pygame.Rect(
                            cx, cy, L["cell_size"], L["cell_size"]))
                    y += row_h + L["row_vspace"]

                y += 8  # small space after each section

        update_side(self.left_sections, "left")
        update_side(self.right_sections, "right")

    def _draw_player_headers(self, screen, side: str):
        """Draw player names above the checkbox grid on each side."""
        L = self._layout
        if side == "left":
            side_rect = L["left_rect"]
            cols = L["left_cols"]
            base_y = L["header_base_y_left"]
        else:
            side_rect = L["right_rect"]
            cols = L["right_cols"]
            base_y = L["header_base_y_right"]

        for pname, cx in zip(self.player_names, cols):
            label = render_text(
                pname, font_size=L["players_font"], color=(210, 210, 225))
            label_rect = label.get_rect(midbottom=(
                cx + L["cell_size"] // 2, base_y + L["players_font"] + 8))
            screen.blit(label, label_rect)

    def _draw_sections(self, screen):
        """Draw left and right sections with labels and checkboxes."""
        L = self._layout

        def draw_side(sections, side: str):
            if side == "left":
                side_rect = L["left_rect"]
                label_w = L["label_w_left"]
                cols = L["left_cols"]
                y = L["header_base_y_left"] + L["headers_advance"]
            else:
                side_rect = L["right_rect"]
                label_w = L["label_w_right"]
                cols = L["right_cols"]
                y = L["header_base_y_right"] + L["headers_advance"]

            # Section header + items
            for title, items in sections:
                head = render_text(
                    title, font_size=L["head_font"], color=(235, 235, 245))
                screen.blit(head, (side_rect.x, y))
                y += head.get_height() + 6

                for card in items:
                    lbl = render_text(card, font_size=L["label_font"])
                    # Align baseline with checkbox row
                    screen.blit(
                        lbl, (side_rect.x, y + (max(L["cell_size"], lbl.get_height()) - lbl.get_height()) // 2))

                    # Checkboxes for each player
                    for i, pname in enumerate(self.player_names):
                        cx = cols[i]
                        cy = y
                        # Rects were already set in _update_checkbox_rects(); just draw.
                        self.cells[(card, pname)].draw(screen)

                    y += max(L["cell_size"], lbl.get_height()) + \
                        L["row_vspace"]

                y += 8  # small space after each section

        # Player headers first
        self._draw_player_headers(screen, "left")
        self._draw_player_headers(screen, "right")

        # Then sections + checkboxes
        draw_side(self.left_sections, "left")
        draw_side(self.right_sections, "right")

    # ---------- event / draw ----------
    def handle_event(self, event) -> bool:
        """Return True if Notes consumed the event."""
        if not self.visible:
            return False

        # Ensure layout & checkbox rects are up-to-date for current screen size
        # We need a surface size; use the display surface.
        screen = pygame.display.get_surface()
        if screen is None:
            return False
        self._update_layout(screen.get_size())

        # Only handle mouse clicks inside the panel; ignore outside to allow scene interaction.
        if event.type == pygame.MOUSEBUTTONDOWN:
            if not self.panel_rect.collidepoint(event.pos):
                return False

        # Dispatch to checkboxes; stop on first state change
        for _, cell in self.cells.items():
            if cell.handle_event(event):
                return True

        return False

    def draw(self, screen: pygame.Surface):
        if not self.visible:
            return

        # Recompute layout for current screen size (keeps it responsive even when window changes)
        self._update_layout(screen.get_size())
        L = self._layout

        # Backdrop (slight dim so board/log remain readable through the panel)
        sw, sh = screen.get_size()
        dim = pygame.Surface((sw, sh), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 90))
        screen.blit(dim, (0, 0))

        # Panel
        pygame.draw.rect(screen, (46, 50, 62),
                         self.panel_rect, border_radius=14)
        pygame.draw.rect(screen, (145, 145, 165),
                         self.panel_rect, width=2, border_radius=14)

        # Title
        title = render_text("NOTES", font_size=L["title_font"])
        screen.blit(title, title.get_rect(
            midtop=(self.panel_rect.centerx, self.panel_rect.top + int(8 * L["scale"]))))

        # Inner content
        self._draw_sections(screen)

    # ---------- iteration helper (optional) ----------
    def _iter_cells(self):
        for key, cell in self.cells.items():
            yield key, cell
