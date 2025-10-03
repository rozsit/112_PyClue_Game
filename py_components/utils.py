from pathlib import Path
import sys
import os
import pygame
from . import config

# Utility helpers.



def resource_path(*parts: str) -> str:
    """
    Resolve asset path in both dev and PyInstaller (frozen) modes.
    Usage: resource_path("assets", "images", "start.png") or resource_path("assets/images/start.png").
    """
    if hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        here = Path(__file__).resolve()
        base = here
        for pth in [here] + list(here.parents):
            if (pth / "assets").exists():
                base = pth
                break
        else:
            base = here.parents[1] if len(here.parents) > 1 else here.parent
    rel = Path(*parts)
    return str((base / rel).resolve())

def ensure_dir(path: str) -> None:
    """Create directory if it does not exist."""
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


def render_text(text, font_size=36, color=config.LIGHT, bold=False):
    """Quick text surface renderer using pygame's default font."""
    font = pygame.font.SysFont(None, font_size, bold=bold)
    surf = font.render(text, True, color)
    return surf


def install_asset_hooks() -> None:
    """
    Patch pygame loaders to automatically pass through resource_path for string paths.
    Must be called before the first image/sound load.
    """
    import pygame  # local import to avoid side effects if pygame missing at import time
    # Image load
    if getattr(pygame.image.load, "__name__", "") != "image_load_wrapped":
        _orig_image_load = pygame.image.load
        def image_load_wrapped(path, *args, **kwargs):
            if isinstance(path, str):
                path = resource_path(path)
            return _orig_image_load(path, *args, **kwargs)
        pygame.image.load = image_load_wrapped  # type: ignore[assignment]

    # Sound load (class wrapper)
    if getattr(pygame.mixer.Sound, "__name__", "") != "Sound_wrapped":
        _OrigSound = pygame.mixer.Sound
        def Sound_wrapped(path, *args, **kwargs):
            if isinstance(path, str):
                path = resource_path(path)
            return _OrigSound(path, *args, **kwargs)
        pygame.mixer.Sound = Sound_wrapped
    # Wrap mixer.music.load
    if getattr(pygame.mixer.music.load, "__name__", "") != "music_load_wrapped":
        _music_load = pygame.mixer.music.load
        def music_load_wrapped(path, *args, **kwargs):
            if isinstance(path, str):
                path = resource_path(path)
            return _music_load(path, *args, **kwargs)
        music_load_wrapped.__name__ = "music_load_wrapped"
        pygame.mixer.music.load = music_load_wrapped  # type: ignore
  # type: ignore[assignment]



def ensure_audio() -> bool:
    """
    Initialize pygame.mixer with sane defaults and Windows-friendly fallbacks.
    Returns True if initialized, False otherwise.
    """
    import os, pygame, time
    drivers = [os.environ.get("SDL_AUDIODRIVER"), "directsound", "winmm", "dsound"]
    # Try multiple buffer sizes to avoid crackling / init failures
    bufs = [512, 1024, 2048]
    for drv in drivers:
        if drv:
            os.environ["SDL_AUDIODRIVER"] = drv
        try:
            # Pre-init then init is the most reliable sequence
            for buf in bufs:
                try:
                    pygame.mixer.pre_init(44100, -16, 2, buf)
                    if not pygame.get_init():
                        pygame.init()
                    if not pygame.mixer.get_init():
                        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=buf)
                    if pygame.mixer.get_init():
                        return True
                except Exception:
                    # Try next buffer size
                    continue
        except Exception:
            # Try next driver
            continue
    return bool(pygame.mixer.get_init())



def load_gif_frames(path: str, convert_alpha: bool = True):
    """
    Load an animated GIF into a list of (Surface, duration_ms).
    Requires Pillow (installed).
    """
    from PIL import Image
    import pygame
    p = resource_path(path)
    im = Image.open(p)
    frames = []
    try:
        while True:
            frame = im.convert("RGBA")
            mode, size, data = frame.mode, frame.size, frame.tobytes()
            surf = pygame.image.fromstring(data, size, mode)
            if convert_alpha:
                surf = surf.convert_alpha()
            duration = im.info.get("duration", 100)  # default 100ms
            frames.append((surf, duration))
            im.seek(im.tell() + 1)
    except EOFError:
        pass
    return frames

