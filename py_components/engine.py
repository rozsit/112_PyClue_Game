import pygame
from . import config
import sys


def maximize_on_windows():
    if sys.platform.startswith("win"):
        try:
            import ctypes
            hwnd = pygame.display.get_wm_info().get("window")
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
        except Exception:
            pass


class Scene:
    """Base scene interface."""

    def __init__(self, app: "GameApp"):
        self.app = app

    def handle_event(self, event: pygame.event.Event):
        pass

    def update(self, dt: float):
        pass

    def draw(self, screen: pygame.Surface):
        pass


class GameApp:
    """Main game application with scene management and window/fullscreen handling."""

    def __init__(self, initial_scene_cls):
        pygame.display.set_caption(config.WINDOW_TITLE)

        # Initial flags / sizes
        self.windowed_size = (config.WINDOW_WIDTH, config.WINDOW_HEIGHT)
        self.is_fullscreen = bool(config.START_FULLSCREEN)

        # Create initial window
        if self.is_fullscreen:
            # IMPORTANT: do not combine with SCALED when using (0,0)
            self.flags = pygame.FULLSCREEN
            self.screen = pygame.display.set_mode((0, 0), self.flags)
        else:
            self.flags = pygame.RESIZABLE if config.WINDOW_RESIZABLE else 0
            self.screen = pygame.display.set_mode(
                self.windowed_size, self.flags)
            maximize_on_windows()

        self.clock = pygame.time.Clock()
        self.is_running = True
        self._scene = None
        self.change_scene(initial_scene_cls)

    def change_scene(self, scene_cls, *args, **kwargs):
        """Instantiate a scene, passing any extra args/kwargs to its constructor."""
        self._scene = scene_cls(self, *args, **kwargs)

    def quit(self):
        self.is_running = False

    # ---- Window / fullscreen helpers ----
    def _apply_resize(self, w: int, h: int):
        """Apply a window resize in windowed mode, enforcing minimum size."""
        w = max(w, config.WINDOW_MIN_WIDTH)
        h = max(h, config.WINDOW_MIN_HEIGHT)
        self.windowed_size = (w, h)
        flags = pygame.RESIZABLE if config.WINDOW_RESIZABLE else 0
        self.flags = flags
        self.screen = pygame.display.set_mode((w, h), flags)

    def toggle_fullscreen(self):
        """Toggle between windowed and fullscreen."""
        if self.is_fullscreen:
            # Back to windowed
            self.is_fullscreen = False
            flags = pygame.RESIZABLE if config.WINDOW_RESIZABLE else 0
            self.flags = flags
            self.screen = pygame.display.set_mode(self.windowed_size, flags)
        else:
            # Enter fullscreen (no SCALED to avoid 0-sized error)
            self.is_fullscreen = True
            self.flags = pygame.FULLSCREEN
            self.screen = pygame.display.set_mode((0, 0), self.flags)

    def run(self):
        while self.is_running:
            dt = self.clock.tick(config.FPS) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.quit()

                elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                    # Global fullscreen toggle
                    self.toggle_fullscreen()

                elif event.type == pygame.VIDEORESIZE and config.WINDOW_RESIZABLE and not self.is_fullscreen:
                    # Only meaningful in windowed mode
                    self._apply_resize(event.w, event.h)

                else:
                    if self._scene:
                        self._scene.handle_event(event)

            if self._scene:
                self._scene.update(dt)
                self._scene.draw(self.screen)

            pygame.display.flip()
