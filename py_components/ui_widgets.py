import pygame
from enum import Enum
from .utils import render_text

# =======================
# Modal base + UI widgets
# =======================


class ModalBase:
    """Base class for centered modals with a translucent backdrop and a rounded panel."""
    # Tunables
    DIM_ALPHA = 110            # lowered to make the background more visible under modals
    PANEL_BG = (48, 52, 66)    # panel fill color
    PANEL_BORDER = (150, 150, 170)
    PANEL_RADIUS = 14
    PANEL_BORDER_W = 2

    def __init__(self, size=(600, 360)):
        self.size = size
        self.visible = False
        self.panel_rect = pygame.Rect(0, 0, *size)

    def open(self, screen_size):
        sw, sh = screen_size
        self.panel_rect = pygame.Rect(0, 0, self.size[0], self.size[1])
        self.panel_rect.center = (sw // 2, sh // 2)
        self.visible = True

    def close(self):
        self.visible = False

    def draw_backdrop(self, screen: pygame.Surface):
        """Dim the background slightly — more transparent so the board/log stays readable."""
        sw, sh = screen.get_size()
        dim = pygame.Surface((sw, sh), flags=pygame.SRCALPHA)
        dim.fill((0, 0, 0, self.DIM_ALPHA))
        screen.blit(dim, (0, 0))

    def draw_panel(self, screen: pygame.Surface, title: str | None = None):
        pygame.draw.rect(screen, self.PANEL_BG, self.panel_rect,
                         border_radius=self.PANEL_RADIUS)
        pygame.draw.rect(screen, self.PANEL_BORDER, self.panel_rect,
                         width=self.PANEL_BORDER_W, border_radius=self.PANEL_RADIUS)
        if title:
            title_s = render_text(title, font_size=26)
            title_r = title_s.get_rect(
                midtop=(self.panel_rect.centerx, self.panel_rect.top + 16))
            screen.blit(title_s, title_r)

    # subclasses should implement: draw(screen), handle_event(event)


class CycleSelector:
    """Left/Right cycling selector with an optional title."""

    def __init__(self, rect: pygame.Rect, items: list[str], title: str | None = None, font_size=20):
        self.rect = rect.copy()
        self.items = items[:]
        self.title = title
        self.font_size = font_size
        self.idx = 0

        # Arrow hit areas (may be overridden by caller)
        self.left_rect = pygame.Rect(self.rect.x, self.rect.y, 40, self.rect.h)
        self.right_rect = pygame.Rect(
            self.rect.right - 40, self.rect.y, 40, self.rect.h)

    def value(self) -> str:
        if not self.items:
            return ""
        return self.items[self.idx % len(self.items)]

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.left_rect.collidepoint(event.pos):
                if self.items:
                    self.idx = (self.idx - 1) % len(self.items)
            elif self.right_rect.collidepoint(event.pos):
                if self.items:
                    self.idx = (self.idx + 1) % len(self.items)

    def draw(self, screen: pygame.Surface):
        # Title (above)
        if self.title:
            t = render_text(self.title, font_size=self.font_size)
            screen.blit(t, (self.rect.x, self.rect.y - self.font_size - 6))

        # Base box
        pygame.draw.rect(screen, (58, 58, 74), self.rect, border_radius=10)
        pygame.draw.rect(screen, (120, 120, 140), self.rect,
                         width=2, border_radius=10)

        # Arrows
        left = render_text("<", font_size=self.font_size + 6)
        right = render_text(">", font_size=self.font_size + 6)
        # Default arrows if caller hasn't set custom rects
        if self.left_rect is None:
            self.left_rect = pygame.Rect(
                self.rect.x, self.rect.y, 40, self.rect.h)
        if self.right_rect is None:
            self.right_rect = pygame.Rect(
                self.rect.right - 40, self.rect.y, 40, self.rect.h)

        screen.blit(left, left.get_rect(
            center=(self.left_rect.centerx, self.rect.centery)))
        screen.blit(right, right.get_rect(
            center=(self.right_rect.centerx, self.rect.centery)))

        # Current value
        val = render_text(self.value(), font_size=self.font_size + 2)
        screen.blit(val, val.get_rect(center=self.rect.center))


# =======================
# Notes panel widgets
# =======================

class TriState(Enum):
    BLANK = 0   # unchecked/unknown
    NO = 1      # X
    YES = 2     # ✓
    UNKNOWN = BLANK


class TriCheckbox:
    """A tri-state checkbox used by the Notes panel.

    Behavior:
      - Left click cycles BLANK -> NO (X) -> YES (✓) -> BLANK ...
      - Right click cycles backwards.
    """

    def __init__(self, rect: pygame.Rect, state: TriState = TriState.BLANK):
        self.rect = rect.copy()
        self.state = state
        # Cached inner rect for drawing
        self.inner = self.rect.inflate(-6, -6)

    def set_rect(self, rect: pygame.Rect):
        self.rect = rect.copy()
        self.inner = self.rect.inflate(-6, -6)

    def set_state(self, state: TriState):
        self.state = state

    def get_state(self) -> TriState:
        return self.state

    def cycle(self, reverse: bool = False):
        order = [TriState.BLANK, TriState.NO, TriState.YES]
        idx = order.index(self.state)
        if reverse:
            idx = (idx - 1) % len(order)
        else:
            idx = (idx + 1) % len(order)
        self.state = order[idx]

    def handle_event(self, event) -> bool:
        """Return True if the state changed."""
        if event.type == pygame.MOUSEBUTTONDOWN and self.rect.collidepoint(event.pos):
            if event.button == 1:      # left
                self.cycle(False)
                return True
            elif event.button == 3:    # right
                self.cycle(True)
                return True
        return False

    def draw(self, screen: pygame.Surface):
        # Base box
        pygame.draw.rect(screen, (70, 72, 86), self.rect, border_radius=6)
        pygame.draw.rect(screen, (130, 132, 150), self.rect,
                         width=2, border_radius=6)

        # Fill based on state
        if self.state == TriState.NO:
            # draw an X
            pygame.draw.line(screen, (210, 90, 90), (self.inner.left,
                             self.inner.top), (self.inner.right, self.inner.bottom), 3)
            pygame.draw.line(screen, (210, 90, 90), (self.inner.right,
                             self.inner.top), (self.inner.left, self.inner.bottom), 3)
        elif self.state == TriState.YES:
            # draw a check mark
            x1, y1 = self.inner.left + 2, self.inner.centery
            x2, y2 = self.inner.left + \
                int(self.inner.w * 0.35), self.inner.bottom - 2
            x3, y3 = self.inner.right - 2, self.inner.top + 2
            pygame.draw.lines(screen, (100, 200, 120), False, [
                              (x1, y1), (x2, y2), (x3, y3)], 3)
        # BLANK: nothing inside
