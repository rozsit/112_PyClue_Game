import pygame
from . import config
from .utils import render_text


class Button:
    """Simple rectangular button with a label drawn on top."""

    def __init__(self, rect: pygame.Rect, label: str, font_size=28):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.font_size = font_size
        self.hover = False
        self.enabled = True

    def draw(self, screen: pygame.Surface):
        base = (80, 110, 150) if self.enabled else (70, 70, 80)
        hover = (100, 150, 200)
        color = hover if self.hover and self.enabled else base
        pygame.draw.rect(screen, color, self.rect, border_radius=12)
        pygame.draw.rect(screen, (255, 255, 255, 50),
                         self.rect, width=2, border_radius=12)
        txt = render_text(self.label, font_size=self.font_size)
        screen.blit(txt, txt.get_rect(center=self.rect.center))

    def handle_event(self, event):
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                return True
        return False


class TextInput:
    """Very minimal text input for player names."""

    def __init__(self, rect: pygame.Rect, text: str = "", maxlen: int = 16):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.focus = False
        self.maxlen = maxlen

    def draw(self, screen: pygame.Surface):
        # box
        pygame.draw.rect(screen, (50, 50, 60), self.rect, border_radius=8)
        pygame.draw.rect(screen, (180, 180, 200) if self.focus else (120, 120, 140),
                         self.rect, width=2, border_radius=8)
        # text
        shown = self.text + ("|" if self.focus else "")
        txt = render_text(shown, font_size=22)
        pad = 8
        screen.blit(txt, (self.rect.x + pad, self.rect.y +
                    (self.rect.h - txt.get_height()) // 2))

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.focus = self.rect.collidepoint(event.pos)
        if self.focus and event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.key == pygame.K_RETURN:
                self.focus = False
            else:
                if event.unicode and len(self.text) < self.maxlen:
                    # basic charset filter
                    if 32 <= ord(event.unicode) <= 126:
                        self.text += event.unicode


class Toggle:
    """Simple two-state toggle (Human / AI)."""

    def __init__(self, rect: pygame.Rect, value: bool = True):
        self.rect = pygame.Rect(rect)
        self.value = value  # True = Human, False = AI
        self.hover = False

    def draw(self, screen: pygame.Surface):
        bg = (55, 55, 65)
        on = (90, 180, 120)
        off = (180, 90, 90)
        pygame.draw.rect(screen, bg, self.rect, border_radius=12)
        inner = self.rect.inflate(-6, -6)
        pygame.draw.rect(screen, on if self.value else off,
                         inner, border_radius=10)
        label = "Human" if self.value else "AI"
        txt = render_text(label, font_size=20)
        screen.blit(txt, txt.get_rect(center=self.rect.center))

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.value = not self.value
                return True
        return False
