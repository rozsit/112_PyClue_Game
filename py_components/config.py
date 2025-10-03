# Global configuration and constants for the game.

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
WINDOW_TITLE = "PyClue (Python / Pygame)"

FPS = 60

# Colors (RGB)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
DARK = (25, 25, 30)
LIGHT = (230, 230, 240)
PRIMARY = (70, 130, 180)     # steel blue
ACCENT = (200, 90, 80)

# Assets
ASSETS_DIR = "assets"
IMAGES_DIR = f"{ASSETS_DIR}/images"
ANIMS_DIR = f"{ASSETS_DIR}/animations"
FONTS_DIR = f"{ASSETS_DIR}/fonts"

# Music
MUSIC_DIR = f"{ASSETS_DIR}/music"
MUSIC_BOARD = f"{MUSIC_DIR}/board_loop.ogg"
MUSIC_VOLUME_DEFAULT = 0.07

# Asset filenames
IMG_BUTTON = f"{IMAGES_DIR}/button.png"
IMG_BOARD = f"{IMAGES_DIR}/board.png"
START_IMAGE = f"{IMAGES_DIR}/start.jpg"
WINNER_GIF = f"{ANIMS_DIR}/winner_fireworks.gif"
WINNER_FALLBACK = f"{ANIMS_DIR}/winner_fireworks.png"


# Window behaviour
WINDOW_RESIZABLE = True
WINDOW_MIN_WIDTH = 1024
WINDOW_MIN_HEIGHT = 640

# Fullscreen config
# Start windowed; F11 toggles fullscreen on/off.
START_FULLSCREEN = False
# keep False to avoid 0-sized SCALED errors on some systems
FULLSCREEN_USE_SCALED = False

# Layout for board scaling
BOARD_MARGIN = 32          # margin on the sides
BOARD_TOP_UI = 120         # reserved vertical space at top for title/hints
