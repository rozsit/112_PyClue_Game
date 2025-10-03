import pygame
from ..utils import render_text, resource_path
from .base import BaseScene
from .. import config

# Optional: Pillow for animated GIF support
try:
    from PIL import Image as _PILImage
except Exception:  # Pillow not available
    _PILImage = None


def _load_gif_frames(path: str):
    """Load an animated GIF into [(Surface, duration_ms), ...]. Returns [] if failed or Pillow missing."""
    frames = []
    if not path:
        return frames
    if _PILImage is None:
        return frames
    try:
        im = _PILImage.open(resource_path(path))
        while True:
            dur = im.info.get("duration", 40)  # ms
            fr = im.convert("RGBA")
            mode = fr.mode
            size = fr.size
            data = fr.tobytes()
            surf = pygame.image.frombuffer(data, size, mode)
            frames.append((surf.copy(), int(max(1, dur))))
            im.seek(im.tell() + 1)
    except EOFError:
        pass
    except Exception:
        frames = []
    return frames


class WinnerScene(BaseScene):
    """Winner screen with animated GIF as a *background* (zoomed ~1.5x), text on top."""

    BG_ZOOM = 0.7  # ~1.5x zoom on top of 'cover' scaling

    def __init__(self, app, winner_name: str):
        super().__init__(app)
        self.winner_name = winner_name

        # --- Animated content ---
        gif_path = getattr(config, "WINNER_GIF", "")
        self._gif_frames = _load_gif_frames(gif_path)
        self._gif_idx = 0
        self._gif_timer_ms = self._gif_frames[0][1] if self._gif_frames else 0

        # Static fallback if no GIF/Pillow
        self._fallback = None
        if not self._gif_frames:
            try:
                fallback_path = getattr(config, "WINNER_FALLBACK", "")
                if fallback_path:
                    self._fallback = pygame.image.load(resource_path(fallback_path)).convert_alpha()
            except Exception:
                self._fallback = None

        # Cache of scaled frames per window size: {(sw,sh): [Surface, ...]}
        self._scaled_cache = {}

    def _get_scaled_frames(self, sw: int, sh: int):
        """Return cached list of frames scaled to fill the screen (~1.5x 'cover')."""
        key = (sw, sh, len(self._gif_frames), self.BG_ZOOM)
        if key in self._scaled_cache:
            return self._scaled_cache[key]
        if not self._gif_frames:
            self._scaled_cache[key] = []
            return []

        # Base frame size
        base_w, base_h = self._gif_frames[0][0].get_size()
        if base_w == 0 or base_h == 0:
            self._scaled_cache[key] = []
            return []

        # 'Cover' scale to fill screen, then extra zoom
        cover_scale = max(sw / base_w, sh / base_h) * float(self.BG_ZOOM)
        tw, th = max(1, int(base_w * cover_scale)
                     ), max(1, int(base_h * cover_scale))

        scaled = []
        for surf, _dur in self._gif_frames:
            img = pygame.transform.smoothscale(surf, (tw, th))
            scaled.append(img)
        self._scaled_cache[key] = scaled
        return scaled

    def update(self, dt: float):
        # Advance animation
        if self._gif_frames:
            self._gif_timer_ms -= int(dt * 1000)
            while self._gif_timer_ms <= 0 and self._gif_frames:
                self._gif_idx = (self._gif_idx + 1) % len(self._gif_frames)
                self._gif_timer_ms += self._gif_frames[self._gif_idx][1]

    def _draw_bg_frame(self, screen: pygame.Surface):
        sw, sh = screen.get_size()
        if self._gif_frames:
            frames_scaled = self._get_scaled_frames(sw, sh)
            if frames_scaled:
                frame = frames_scaled[self._gif_idx % len(frames_scaled)]
                fw, fh = frame.get_size()
                # center; if bigger than screen, it will crop (desired)
                x = (sw - fw) // 2
                y = (sh - fh) // 2
                screen.blit(frame, (x, y))
                return
        # Fallback static
        if self._fallback:
            fb = self._fallback
            bw, bh = fb.get_size()
            cover_scale = max(sw / bw, sh / bh) * float(self.BG_ZOOM)
            tw, th = max(1, int(bw * cover_scale)
                         ), max(1, int(bh * cover_scale))
            img = pygame.transform.smoothscale(fb, (tw, th))
            x = (sw - tw) // 2
            y = (sh - th) // 2
            screen.blit(img, (x, y))
        else:
            # simple gradient-ish background
            screen.fill((8, 10, 16))

    def draw(self, screen):
        # Draw animated background first
        self._draw_bg_frame(screen)

        sw, sh = screen.get_size()

        # Overlay: subtle dark vignette to improve text readability
        overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 40))
        screen.blit(overlay, (0, 0))

        # Winner/title text slightly higher
        title = render_text("GAME OVER", font_size=46)
        winner = render_text(f"Winner: {self.winner_name}", font_size=36)
        hint = render_text(
            "Click or press any key to return to Main Menu", font_size=20)

        # Simple shadow by drawing twice (offset +1)
        def blit_text(surf, cx, cy):
            r = surf.get_rect(center=(cx, cy))
            # shadow
            s2 = surf.copy()
            s2.set_alpha(160)
            screen.blit(s2, (r.x+1, r.y+1))
            # main
            screen.blit(surf, r)

        # Positions
        blit_text(title,  sw // 2, sh // 2 - 150)
        blit_text(winner, sw // 2, sh // 2 - 95)
        blit_text(hint,   sw // 2, sh // 2 + 170)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
            from .main_menu import MainMenu
            self.app.change_scene(MainMenu)
