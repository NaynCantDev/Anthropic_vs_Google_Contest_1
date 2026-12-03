"""How to play: controls, materials and the physics behind them."""
from __future__ import annotations

import math

import pygame

from .. import config
from ..app import Scene
from ..physics import MATERIAL_ORDER, MATERIALS
from ..render.assets import blit_glow
from ..render.ui import keycap, panel, text

W, H = config.WIDTH, config.HEIGHT

CONTROLS = [
    (["DRAG"], "Pull back anywhere and release to launch"),
    (["WHEEL", "Q", "E"], "Add topspin / backspin before the shot"),
    (["1", "2", "3", "4"], "Switch material (even mid-flight)"),
    (["A", "D"], "Nudge: roll the ball / spin it in the air"),
    (["SPACE"], "Hold to fast-forward while the ball moves"),
    (["TAB"], "Hold to view the level map"),
    (["R"], "Restart level"),
    (["ESC"], "Pause"),
]

FACTS = [
    "Friction acts at the contact point: a sliding ball spins up until it rolls "
    "at exactly 5/7 of its speed.",
    "Spin bends the flight through the Magnus force and changes how the ball kicks off the ground.",
    "Buoyancy uses the true submerged volume of a sphere — light balls float, steel sinks.",
    "Shallow, fast hits on water skip like a stone.",
    "Air drag is computed against moving air, so fans and wind push light balls hardest.",
]


class HowToScene(Scene):
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.t = 0.0

    def handle(self, ev):
        if (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_ESCAPE, pygame.K_RETURN,
                                                     pygame.K_SPACE, pygame.K_BACKSPACE)) or \
                (ev.type == pygame.MOUSEBUTTONDOWN and ev.button in (1, 3)):
            from .title import TitleScene
            app = self.app
            app.audio.play("back", 0.6)
            app.go(lambda: TitleScene(app))

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        bg = self.app.background_for(0)
        bg.draw(surf, self.t * 20, 300, 1400)
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((4, 6, 16, 185))
        surf.blit(dim, (0, 0))
        fonts = self.app.fonts
        text(surf, fonts, "HOW TO PLAY", 46, (255, 255, 255), (W / 2, 24), "midtop", True)
        text(surf, fonts, "Get the ball into the portal in as few strokes as possible. "
                          "Collect gems. Beat par for medals.", 17, (200, 210, 235), (W / 2, 82),
             "midtop", False)
        # controls
        x0, y0 = 60, 130
        panel(surf, (x0 - 20, y0 - 14, 560, 400), (8, 10, 24), 200, skew=16, accent=config.ACCENT)
        text(surf, fonts, "CONTROLS", 22, config.ACCENT, (x0 + 10, y0), bold=True)
        y = y0 + 44
        for keys, desc in CONTROLS:
            x = x0 + 10
            for k in keys:
                r = keycap(surf, fonts, k, x, y, 14)
                x = r.right + 6
            text(surf, fonts, desc, 16, (225, 232, 250), (x0 + 210, y + 12), "midleft", False)
            y += 42
        # materials
        x1 = 640
        panel(surf, (x1, y0 - 14, 600, 400), (8, 10, 24), 200, skew=16, accent=config.ACCENT2)
        text(surf, fonts, "MATERIALS", 22, config.ACCENT2, (x1 + 40, y0), bold=True)
        for i, m in enumerate(MATERIAL_ORDER):
            ui = config.MATERIAL_UI[m]
            mat = MATERIALS[m]
            cy = y0 + 70 + i * 84
            skin = self.app.skin(m, 0)
            img = skin.frame(self.t * (2 + i))
            blit_glow(surf, x1 + 70, cy, 40, ui["glow"], 0.35)
            surf.blit(img, img.get_rect(center=(x1 + 70, cy)))
            text(surf, fonts, ui["label"], 22, ui["color"], (x1 + 110, cy - 26), bold=True)
            text(surf, fonts, ui["blurb"], 15, (220, 228, 250), (x1 + 110, cy + 2), shadow=False)
            stats = f"mass {mat.mass:g}x   bounce e={mat.restitution:.2f}   grip μ={mat.friction:.2f}   " \
                    f"density {mat.sg:g}× water"
            text(surf, fonts, stats, 13, (140, 150, 185), (x1 + 110, cy + 24), shadow=False, mono=True)
        # physics facts
        y = 560
        text(surf, fonts, "THE SCIENCE", 18, (255, 140, 220), (60, y - 10), bold=True)
        k = int(self.t / 4.5) % len(FACTS)
        fade = min(1.0, (self.t % 4.5) / 0.4, (4.5 - self.t % 4.5) / 0.4)
        text(surf, fonts, FACTS[k], 18, (230, 236, 255), (60, y + 20), alpha=int(255 * fade))
        for i in range(len(FACTS)):
            pygame.draw.circle(surf, (255, 140, 220) if i == k else (70, 76, 100),
                               (66 + i * 16, y + 62), 4)
        a = int(150 + 100 * math.sin(self.t * 4))
        text(surf, fonts, "CLICK OR PRESS ESC TO RETURN", 14, (a, a, a), (W / 2, H - 20), "midbottom",
             False)
