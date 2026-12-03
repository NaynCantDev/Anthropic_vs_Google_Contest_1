"""Global constants and art direction for MOMENTUM."""
from __future__ import annotations

import os

TITLE = "MOMENTUM"
SUBTITLE = "A BALL PHYSICS ODYSSEY"
VERSION = "1.0.0"

WIDTH, HEIGHT = 1280, 720
FPS_CAP = 144
PHYS_HZ = 120
PHYS_DT = 1.0 / PHYS_HZ

PPM = 100.0            # pixels per metre (used for real-world telemetry)
BALL_RADIUS = 20.0

SAVE_DIR = os.path.join(os.path.expanduser("~"), ".momentum_ball")
CACHE_DIR = os.path.join(SAVE_DIR, "cache")

FONT_CANDIDATES = ("bahnschrift", "dinpro", "segoeui", "roboto", "helvetica", "arial")
MONO_CANDIDATES = ("consolas", "cascadiamono", "dejavusansmono", "couriernew")

# Palette -------------------------------------------------------------------
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
INK = (10, 12, 22)
ACCENT = (255, 196, 64)        # brand gold
ACCENT2 = (64, 220, 255)       # brand cyan
DANGER = (255, 72, 96)
GOOD = (96, 255, 160)

MATERIAL_UI = {
    "rubber": dict(color=(238, 60, 82), glow=(255, 90, 110), label="RUBBER",
                   blurb="Lively bounce, grippy spin. The all-rounder."),
    "steel": dict(color=(196, 206, 222), glow=(170, 200, 255), label="STEEL",
                  blurb="7.8x mass. Smashes glass, sinks, loves magnets."),
    "beach": dict(color=(255, 214, 84), glow=(255, 230, 140), label="AERO",
                  blurb="Air-filled. Rides fans, floats, curves wildly."),
    "gel": dict(color=(120, 255, 140), glow=(120, 255, 170), label="GEL",
                blurb="Dead bounce. Sticks to any surface it touches."),
}

# Each world has its own mood: sky, terrain, rim light, particles, music.
WORLDS = [
    dict(
        key="grounds", name="PROVING GROUNDS", tagline="Every legend starts with a bounce.",
        sky=[(6, 8, 22), (18, 26, 58), (44, 58, 112)],
        haze=(60, 90, 170), sun=(120, 200, 255),
        terrain_top=(58, 70, 104), terrain_bottom=(16, 19, 34),
        rim=(110, 235, 255), outline=(8, 10, 20), accent=(90, 225, 255),
        particles="dust", lighting=0, music="grounds",
    ),
    dict(
        key="glacier", name="GLACIER RUN", tagline="Cold surfaces. Hot takes on friction.",
        sky=[(64, 92, 160), (150, 178, 226), (236, 214, 232)],
        haze=(200, 220, 255), sun=(255, 236, 220),
        terrain_top=(214, 232, 248), terrain_bottom=(92, 120, 168),
        rim=(255, 255, 255), outline=(40, 60, 100), accent=(140, 220, 255),
        particles="snow", lighting=0, music="glacier",
    ),
    dict(
        key="dunes", name="DUNE SEA", tagline="Wind, sand and a very patient sun.",
        sky=[(42, 18, 66), (196, 72, 92), (255, 176, 96)],
        haze=(255, 150, 110), sun=(255, 220, 140),
        terrain_top=(214, 150, 96), terrain_bottom=(96, 46, 52),
        rim=(255, 226, 160), outline=(54, 22, 34), accent=(255, 170, 80),
        particles="sand", lighting=0, music="dunes",
    ),
    dict(
        key="core", name="NEON CORE", tagline="Where momentum becomes art.",
        sky=[(4, 2, 12), (22, 6, 42), (60, 12, 84)],
        haze=(200, 40, 200), sun=(255, 60, 220),
        terrain_top=(40, 26, 70), terrain_bottom=(10, 6, 20),
        rim=(255, 70, 230), outline=(6, 2, 12), accent=(255, 80, 230),
        particles="embers", lighting=1, music="core",
    ),
]
