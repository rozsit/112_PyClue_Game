from py_components.utils import resource_path
import pygame
from pathlib import Path
from typing import Union


def _resolve_path(path: Union[str, Path]) -> Path:
    p = Path(path)
    if p.is_absolute():
        return p
    # project root next to 'assets/'
    project_root = Path(__file__).resolve().parents[1]
    return (project_root / p).resolve()


def load_image(path: Union[str, Path]) -> pygame.Surface:
    try:
        abs_path = _resolve_path(path)
        img = pygame.image.load(resource_path(str(abs_path))).convert_alpha()
        return img
    except Exception:
        # Fallback: in-memory red placeholder so the game keeps running without I/O.
        surf = pygame.Surface((96, 64), pygame.SRCALPHA)
        surf.fill((180, 50, 50, 220))
        # simple 'X' to spot missing assets quickly
        pygame.draw.line(surf, (240, 230, 230, 255), (8, 8),
                         (surf.get_width() - 8, surf.get_height() - 8), 4)
        pygame.draw.line(surf, (240, 230, 230, 255),
                         (surf.get_width() - 8, 8), (8, surf.get_height() - 8), 4)
        return surf