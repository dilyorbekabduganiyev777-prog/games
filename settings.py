"""Configuration constants, colors, and gameplay tuning for the 2D space arcade game."""

from __future__ import annotations

import os

# Window & Loop
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 650
FPS = 60
TITLE = "VOID DODGER // 2D Space Arcade"

# Persistence & Assets
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HIGHSCORE_FILE = os.path.join(BASE_DIR, "highscore.json")
BACKGROUND_IMAGE_FILE = os.path.join(BASE_DIR, "assets", "space_bg.jpg")

# Color Palette (Deep Space Neon Arcade)
COLOR_BG = (7, 10, 22)
COLOR_HUD_BG = (12, 18, 38, 210)
COLOR_HUD_BORDER = (56, 189, 248)

COLOR_WHITE = (240, 246, 255)
COLOR_MUTED = (148, 163, 184)
COLOR_CYAN = (34, 211, 238)
COLOR_BLUE = (59, 130, 246)
COLOR_GOLD = (250, 204, 21)
COLOR_ORANGE = (251, 146, 60)
COLOR_RED = (248, 113, 113)
COLOR_GREEN = (74, 222, 128)

# Ship Colors
COLOR_SHIP_BODY = (226, 232, 240)
COLOR_SHIP_WING = (56, 189, 248)
COLOR_SHIP_ACCENT = (14, 165, 233)
COLOR_SHIP_COCKPIT = (103, 232, 249)

# Player Settings
PLAYER_WIDTH = 46
PLAYER_HEIGHT = 48
PLAYER_SPEED = 420.0
PLAYER_BOTTOM_MARGIN = 38
PLAYER_HITBOX_RADIUS = 16.0

# Shield & Crystal Settings
CRYSTAL_BONUS_POINTS = 10
SHIELD_DURATION = 6.0
SHIELD_MAX_DURATION = 9.0
SHIELD_WARNING_TIME = 1.6
CRYSTAL_SPEED_MIN = 155.0
CRYSTAL_SPEED_MAX = 220.0
CRYSTAL_SPAWN_INTERVAL_MIN = 7.5
CRYSTAL_SPAWN_INTERVAL_MAX = 13.0
CRYSTAL_RADIUS = 15.0

# Asteroid Spawning & Difficulty Progression
ASTEROID_BASE_SPEED_MIN = 165.0
ASTEROID_BASE_SPEED_MAX = 265.0
ASTEROID_SPEED_GROWTH_PER_SEC = 5.5
ASTEROID_MAX_SPEED_CAP = 640.0

ASTEROID_SPAWN_START = 0.72
ASTEROID_SPAWN_MIN = 0.20
ASTEROID_SPAWN_DECAY_PER_SEC = 0.0085

ASTEROID_RADIUS_MIN = 16
ASTEROID_RADIUS_MAX = 40

# Parallax Starfield
STAR_LAYERS = (
    # (count, speed_min, speed_max, size_range, color_base)
    (55, 22.0, 42.0, (1, 1), (95, 115, 160)),
    (38, 60.0, 95.0, (1, 2), (165, 190, 235)),
    (22, 120.0, 175.0, (2, 3), (235, 245, 255)),
)
