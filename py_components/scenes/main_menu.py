import sys
import pygame
from ..utils import render_text
from .. import config
from .base import BaseScene
from .player_setup import PlayerSetupScene

# ===== Footer credit (edit these to your liking) =====
AUTHOR_CREDIT = "Created by Tamas Rozsahegyi"
LICENSE_BLURB = "Code: Apache 2.0 • Assets: CC BY-NC 4.0"


class MainMenu(BaseScene):
    """Main menu scene for PyClue (image-based buttons + START_IMAGE)."""

    def __init__(self, app):
        super().__init__(app)
        self.title = render_text("PyClue", font_size=48)

        # Logical rects (we keep these as hitboxes & target sizes)
        self.btn_start = pygame.Rect(0, 0, 260, 64)
        self.btn_quit = pygame.Rect(0, 0, 260, 64)

        # Load button base image from config
        try:
            self.btn_img = pygame.image.load(config.IMG_BUTTON).convert_alpha()
        except Exception:
            # Fallback: small solid surface if asset missing
            self.btn_img = pygame.Surface((260, 64), pygame.SRCALPHA)
            self.btn_img.fill((70, 90, 120, 255))
            pygame.draw.rect(self.btn_img, (170, 180, 200),
                             self.btn_img.get_rect(), width=2, border_radius=12)

        # Optional: cache scaled versions per size to avoid re-scaling every frame
        self._btn_cache = {}  # (w,h) -> Surface

        # --- START IMAGE (from config.START_IMAGE) ---
        self._start_img_raw = None
        try:
            if hasattr(config, "START_IMAGE") and config.START_IMAGE:
                self._start_img_raw = pygame.image.load(
                    config.START_IMAGE).convert_alpha()
        except Exception:
            self._start_img_raw = None  # silent fallback if missing
        self._start_img_cache = {}  # (max_w, max_h) -> Surface

    def _get_btn_surface(self, size):
        """Return a button surface scaled to 'size' using cache."""
        if size in self._btn_cache:
            return self._btn_cache[size]
        w, h = size
        surf = pygame.transform.smoothscale(self.btn_img, (w, h))
        self._btn_cache[size] = surf
        return surf

    def _get_scaled_start_image(self, max_w, max_h):
        """Scale START_IMAGE to fit within (max_w, max_h) keeping aspect ratio; cache result."""
        if self._start_img_raw is None:
            return None
        key = (int(max_w), int(max_h))
        if key in self._start_img_cache:
            return self._start_img_cache[key]
        iw, ih = self._start_img_raw.get_size()
        if iw == 0 or ih == 0:
            return None
        scale = min(max_w / iw, max_h / ih)
        scale = max(0.01, min(1.0, scale))
        surf = pygame.transform.smoothscale(
            self._start_img_raw, (int(iw * scale), int(ih * scale)))
        self._start_img_cache[key] = surf
        return surf

    def _draw_img_button(self, screen, rect, label, hover=False):
        # Base image (scaled to rect.size)
        btn_surf = self._get_btn_surface(rect.size).copy()

        # Simple hover feedback: slight alpha overlay
        if hover:
            overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 35))  # light boost
            btn_surf.blit(overlay, (0, 0))

        # Blit button
        screen.blit(btn_surf, rect)

        # Label
        t = render_text(label, font_size=24)
        screen.blit(t, t.get_rect(center=rect.center))

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                pygame.event.post(pygame.event.Event(pygame.QUIT))
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_start.collidepoint(event.pos):
                self.app.change_scene(PlayerSetupScene)
            elif self.btn_quit.collidepoint(event.pos):
                pygame.event.post(pygame.event.Event(pygame.QUIT))

    def draw(self, screen):
        super().draw(screen)
        sw, sh = screen.get_size()

        # Title
        screen.blit(self.title, self.title.get_rect(center=(sw // 2, 110)))

        # Buttons layout
        self.btn_start.center = (sw // 2, 220)
        self.btn_quit.center = (sw // 2, 300)

        # Hover detection
        mx, my = pygame.mouse.get_pos()
        hover_start = self.btn_start.collidepoint((mx, my))
        hover_quit = self.btn_quit.collidepoint((mx, my))

        # Draw image buttons
        self._draw_img_button(screen, self.btn_start,
                              "Start Game", hover=hover_start)
        self._draw_img_button(screen, self.btn_quit,
                              "Quit",       hover=hover_quit)

        # Footer credit
        footer = render_text(
            f"{AUTHOR_CREDIT} — {LICENSE_BLURB}", font_size=16, color=(170, 175, 190))
        margin_x, margin_y = 10, 8
        screen.blit(footer, (margin_x, sh - footer.get_height() - margin_y))

        # START IMAGE (bottom-right, scaled)
        if self._start_img_raw is not None:
            max_w = sw * 0.45
            max_h = sh * 0.45
            img = self._get_scaled_start_image(max_w, max_h)
            if img is not None:
                iw, ih = img.get_size()
                pos_x = (sw - iw) // 2
                pos_y = sh - ih - footer.get_height() - 120
                screen.blit(img, (pos_x, pos_y))
