import pygame
from .. import config


class BaseScene:
    """Concrete base class for scenes with a common background."""

    def __init__(self, app):
        self.app = app
        self.bg_color = config.DARK

    def handle_event(self, event: pygame.event.Event):
        pass

    def update(self, dt: float):
        pass

    def draw(self, screen: pygame.Surface):
        screen.fill(self.bg_color)
