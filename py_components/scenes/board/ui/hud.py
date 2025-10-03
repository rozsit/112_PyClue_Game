
import pygame
from ....utils import render_text
from .... import config


class HUD:
    """Left player list (with privacy) and right log panel (scrollable with scrollbar)."""

    def __init__(self, game_state):
        self.gs = game_state
        # Number of lines scrolled up from the bottom (0 = stick to latest)
        self.log_scroll = 0

    # ---------- optional event hook (call from scene.handle_event) ----------
    def handle_event(self, event):
        # Mouse wheel scroll
        if event.type == pygame.MOUSEWHEEL:
            # In pygame: event.y > 0 means scroll up. Scrolling up should move to OLDER lines,
            # i.e., increase self.log_scroll.
            self.log_scroll = max(0, self.log_scroll + event.y)

        # Keyboard scroll
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_PAGEUP:
                self.log_scroll += 5
            elif event.key == pygame.K_PAGEDOWN:
                self.log_scroll = max(0, self.log_scroll - 5)
            elif event.key == pygame.K_HOME:
                # jump to top (oldest)
                self.log_scroll = 10**9
            elif event.key == pygame.K_END:
                # jump to bottom (newest)
                self.log_scroll = 0

    def draw_players(self, screen, board_rect, privacy_enabled: bool):
        sw, sh = screen.get_size()
        x_left, y0 = config.BOARD_MARGIN, board_rect.bottom + 10
        if y0 > sh - 160:
            y0 = config.BOARD_TOP_UI + 8

        current_idx = self.gs.current_idx
        for idx, p in enumerate(self.gs.players):
            is_turn = (idx == current_idx and not p.eliminated)

            # Header line: Name + (Human/AI)
            hdr_text = f"{'[TURN] ' if is_turn else ''}{p.name} ({'Human' if p.is_human else 'AI'})"
            hdr_col = (255, 255, 255) if is_turn else (
                (200, 200, 210) if not p.eliminated else (170, 170, 180))
            hdr = render_text(hdr_text, font_size=24, color=hdr_col)
            screen.blit(hdr, (x_left, y0))

            y = y0 + 24

            # Eliminated label
            if p.eliminated:
                elim = render_text("Eliminated", font_size=22, color=(210, 120, 120))
                screen.blit(elim, (x_left + 18, y))
                y += 20

            # Hand lines (respect privacy)
            if privacy_enabled:
                if idx == current_idx and not p.eliminated:
                    for c in sorted(p.hand, key=lambda cc: (cc.category.value, cc.name)):
                        screen.blit(render_text(f"- {c.name}", font_size=22), (x_left, y))
                        y += 20
                else:
                    screen.blit(render_text("• Hand hidden (privacy on)",
                                            font_size=22, color=(160, 160, 180)), (x_left, y))
                    y += 20
            else:
                for c in sorted(p.hand, key=lambda cc: (cc.category.value, cc.name)):
                    col = (170, 170, 180) if p.eliminated else (230, 230, 240)
                    screen.blit(render_text(f"- {c.name}", font_size=22, color=col), (x_left, y))
                    y += 20

            y0 = y + 8  # space before next player block

    def draw_log(self, screen, x_right=None, height=None):
        """Draw a dynamic-height log panel using all available vertical space (scrollable + scrollbar)."""
        sw, sh = screen.get_size()

        # Compute dynamic height if not provided
        if height is None:
            height = max(160, sh - config.BOARD_TOP_UI - config.BOARD_MARGIN)

        log_w = 460
        log_x = sw - (log_w + config.BOARD_MARGIN) if x_right is None else x_right - log_w
        log_y = config.BOARD_TOP_UI

        panel_rect = pygame.Rect(log_x - 16, log_y - 12, log_w + 32, height)

        # Panel background
        pygame.draw.rect(screen, (30, 30, 36), panel_rect, border_radius=10)
        pygame.draw.rect(screen, (150, 150, 170), panel_rect, width=2, border_radius=10)

        # Header
        screen.blit(render_text("Log:", font_size=22), (log_x, log_y))
        log_y += 26

        # How many lines fit?
        line_h = 20  # approx for font_size=20 lines
        avail_lines = max(1, (height - 26 - 12) // line_h)

        # Compute slice based on scroll (from bottom)
        total = len(self.gs.debug_lines)
        # clamp scroll to what makes sense given total and available lines
        max_scroll = max(0, total - avail_lines)
        if self.log_scroll > max_scroll:
            self.log_scroll = max_scroll

        if self.log_scroll == 0:
            # Always show the latest lines at the bottom
            start = max(0, total - avail_lines)
            to_show = self.gs.debug_lines[start:total]
        else:
            bottom_index = max(0, total - int(self.log_scroll))
            start = max(0, bottom_index - avail_lines)
            to_show = self.gs.debug_lines[start:bottom_index]

        # Determine the human player's name to highlight (if any)
        human_name = ""
        for p in self.gs.players:
            if getattr(p, "is_human", False):
                human_name = p.name or ""
                break

        # Draw lines with human-name highlight
        draw_y = log_y
        for line in to_show:
            self._draw_line_with_human_highlight(screen, line, (log_x, draw_y), human_name)
            draw_y += line_h

        # ---------- Scrollbar on the right side of the panel ----------
        # Track
        track_x = panel_rect.right - 10  # inside the panel border
        track_y = panel_rect.top + 26    # start below header
        track_h = height - 26 - 12       # panel height minus header/padding
        track_w = 6

        # Draw track
        pygame.draw.rect(screen, (60, 64, 76), (track_x, track_y, track_w, track_h), border_radius=3)

        # Thumb size proportional to visible fraction
        if total <= 0:
            visible_frac = 1.0
        else:
            visible_frac = min(1.0, avail_lines / total)

        min_thumb = 24  # minimum visual size
        thumb_h = max(min_thumb, int(track_h * visible_frac))

        # Map scroll to thumb position:
        # - scroll=0 (newest) -> thumb at VERY BOTTOM
        # - scroll=max_scroll (oldest) -> thumb at VERY TOP
        if max_scroll > 0:
            pos_frac = 1.0 - (self.log_scroll / max_scroll)
        else:
            pos_frac = 1.0  # bottom
        thumb_y = int(track_y + (track_h - thumb_h) * pos_frac)

        # Clamp to track
        thumb_y = max(track_y, min(track_y + track_h - thumb_h, thumb_y))

        # Draw thumb
        thumb_rect = pygame.Rect(track_x, thumb_y, track_w, thumb_h)
        pygame.draw.rect(screen, (140, 150, 170), thumb_rect, border_radius=3)
        pygame.draw.rect(screen, (25, 27, 32), thumb_rect, width=1, border_radius=3)

        # Optional textual indicator at bottom-right (e.g., "120/350")
        if total > 0:
            last_idx_shown = start + len(to_show) if self.log_scroll != 0 else total
            counter = render_text(f"{last_idx_shown}/{total}", font_size=14, color=(170, 175, 190))
            screen.blit(counter, (panel_rect.right - counter.get_width() - 6, panel_rect.bottom - counter.get_height() - 4))

    # ---------- internal helper (only affects log drawing) ----------
    def _draw_line_with_human_highlight(self, screen: pygame.Surface, text: str, pos: tuple[int, int], human_name: str):
        """Draw a single log line; if the human name appears, draw that substring with a highlight color."""
        x, y = pos
        base_color = (225, 230, 240)
        human_color = (57, 227, 122)
        font_size = 20

        if human_name and human_name in text:
            # Split by each occurrence of the human name
            parts = []
            start = 0
            n = len(human_name)
            while True:
                idx = text.find(human_name, start)
                if idx == -1:
                    parts.append((text[start:], False))
                    break
                if idx > start:
                    parts.append((text[start:idx], False))
                parts.append((human_name, True))
                start = idx + n

            cursor_x = x
            for seg, is_human in parts:
                if not seg:
                    continue
                color = human_color if is_human else base_color
                surf = render_text(seg, font_size=font_size, color=color)
                screen.blit(surf, (cursor_x, y))
                cursor_x += surf.get_width()
        else:
            surf = render_text(text, font_size=font_size, color=base_color)
            screen.blit(surf, (x, y))
