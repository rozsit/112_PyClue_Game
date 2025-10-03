from py_components.scenes.main_menu import MainMenu
from py_components.engine import GameApp
import pygame
from py_components.utils import ensure_audio, install_asset_hooks

ensure_audio()
install_asset_hooks()


def main():
    if not pygame.get_init():
        pygame.init()
    app = GameApp(MainMenu)
    app.run()


if __name__ == "__main__":
    main()
