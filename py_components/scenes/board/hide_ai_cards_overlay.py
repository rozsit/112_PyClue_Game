
"""
Hide-AI-Cards Overlay — ensures only the Human player's hand is visible on the left panel.

Install:
1) Save as: py_components/scenes/board/hide_ai_cards_overlay.py
2) In py_components/scenes/board/scene.py (after imports), add:
       from .hide_ai_cards_overlay import enable_hide_ai_cards
       enable_hide_ai_cards()

Notes:
- Non-intrusive: wraps BoardScene.draw() and overlays the left panel after the original draw.
- If the current player is AI, the overlay replaces the left panel content with the Human player's cards.
- Text labels are in English (project requirement).
"""

def enable_hide_ai_cards():
    import pygame
    from . import scene as scene_mod
    BoardScene = scene_mod.BoardScene

    # Keep any previous draw wrapper chain
    _orig_draw = BoardScene.draw

    def _find_human(self):
        for i, pl in enumerate(self.gs.players):
            if getattr(pl, "is_human", False):
                return i, pl
        return None, None

    def _panel_rect(self, screen):
        # Try common attributes first
        for attr in ("sidebar_rect", "panel_rect", "left_panel_rect"):
            r = getattr(self, attr, None)
            if r:
                try:
                    # Ensure it's a pygame.Rect-like
                    w = r.width; h = r.height; x = r.x; y = r.y
                    return r
                except Exception:
                    pass
        # Fallback: assume a fixed-width left panel
        w = max(220, int(screen.get_width() * 0.22))
        return pygame.Rect(0, 0, w, screen.get_height())

    def _panel_bg_color(self):
        # Try to read UI style; else default
        for attr in ("sidebar_bg_color", "panel_bg_color"):
            col = getattr(self, attr, None)
            if isinstance(col, (tuple, list)) and len(col) >= 3:
                return tuple(col[:3])
        # Neutral dark
        return (28, 30, 34)

    def _panel_fg_color(self):
        return (235, 235, 235)

    def _draw_human_hand_overlay(self, screen):
        human_idx, human = _find_human(self)
        if human is None:
            return

        rect = _panel_rect(self, screen)
        bg = _panel_bg_color(self)
        fg = _panel_fg_color(self)

        # Clear/cover the panel area
        pygame.draw.rect(screen, bg, rect)

        # Title
        try:
            font_title = pygame.font.SysFont(None, 24)
            font = pygame.font.SysFont(None, 18)
        except Exception:
            font_title = font = None

        y = rect.y + 10
        x = rect.x + 12

        title = "Your cards"
        if font_title:
            screen.blit(font_title.render(title, True, fg), (x, y))
            y += 8 + font_title.get_height()
        else:
            # bare minimum fallback: draw a thin line
            y += 18

        # Draw card names (faces)
        hand = getattr(human, "hand", [])
        max_lines = max(4, (rect.height - (y + 10)) // 20)
        for i, card in enumerate(hand[:max_lines]):
            name = getattr(card, "name", str(card))
            if font:
                screen.blit(font.render(f"• {name}", True, fg), (x, y))
            y += 20

        # If we clipped, show count
        if len(hand) > max_lines and font:
            more = f"... and {len(hand) - max_lines} more"
            screen.blit(font.render(more, True, fg), (x, y))

    def draw(self, screen):
        # First do the normal drawing (which may have shown AI cards)
        _orig_draw(self, screen)

        # If current is AI, overlay panel with the Human's cards
        cur = self.gs.current_player()
        if not getattr(cur, "is_human", False):
            _draw_human_hand_overlay(self, screen)

    BoardScene.draw = draw
