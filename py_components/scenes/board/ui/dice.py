import pygame
from ....utils import render_text


class DicePanel:
    """Simple dice UI: shows 'Roll (R)' when needed, then 'Steps: N'."""

    def __init__(self):
        self.rect = pygame.Rect(0, 0, 160, 52)

    def layout(self, top_center: tuple[int, int]):
        cx, y = top_center
        self.rect.center = (cx, y)

    def draw(self, screen, phase: str, steps_left: int):
        # background pill
        pygame.draw.rect(screen, (40, 44, 58), self.rect, border_radius=12)
        pygame.draw.rect(screen, (150, 160, 180), self.rect,
                         width=2, border_radius=12)

        if phase == "ROLL":
            label = "Roll (R)"
        elif phase == "MOVE":
            label = f"Steps: {steps_left}"
        elif phase == "ROOM":
            label = "In Room"
        else:
            label = "..."

        t = render_text(label, font_size=22)
        screen.blit(t, t.get_rect(center=self.rect.center))

    def handle_event(self, event):
        # (optional) click support; currently we roll via keyboard 'R'
        return False
