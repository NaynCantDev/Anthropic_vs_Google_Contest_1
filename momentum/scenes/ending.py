"""Campaign complete: a celebration made of the thing the game is about."""
from __future__ import annotations

import math
import random

import pygame

from .. import config
from ..app import Scene
from ..levels import LEVELS
from ..physics import MATERIAL_ORDER, Ball, World
from ..render.assets import blit_glow, draw_ball
from ..render.particles import Particles
from ..render.ui import ease_out, star_icon, text

W, H = config.WIDTH, config.HEIGHT

CREDITS = [
    "MOMENTUM",
    "design · physics · code · art · audio",
    "built from scratch in Python + pygame",
    "every sound synthesised, every pixel generated",
    "",
    "thanks for playing",
]


class EndingScene(Scene):
    music = "core"

    def __init__(self, app):
        super().__init__(app)
        self.t = 0.0
        self.world = World(W, H)
        self.world.ball_collisions = True
        self.world.add_segment(-100, H - 4, W + 100, H - 4, "rock")
        self.world.add_segment(0, -2000, 0, H, "rock")
        self.world.add_segment(W, -2000, W, H, "rock")
        self.parts = Particles()
        self.spawn_t = 0.0
        self.accum = 0.0
        save = app.save
        self.stars = sum(save.medals(d["id"], d["par"], len(d.get("gems", []))) for d in LEVELS)
        self.strokes = sum((save.best(d["id"]) or {}).get("strokes", 0) for d in LEVELS)
        self.par = sum(d["par"] for d in LEVELS)
        self.gems = sum((save.best(d["id"]) or {}).get("gems", 0) for d in LEVELS)
        self.gem_total = sum(len(d.get("gems", [])) for d in LEVELS)

    def handle(self, ev):
        if self.t > 2.0 and ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            from .title import TitleScene
            app = self.app
            app.go(lambda: TitleScene(app))

    def update(self, dt):
        self.t += dt
        self.spawn_t -= dt
        if self.spawn_t <= 0 and len(self.world.balls) < 40:
            b = Ball(random.uniform(60, W - 60), -40, random.choice(MATERIAL_ORDER), 20)
            b.vx = random.uniform(-200, 200)
            b.w = random.uniform(-20, 20)
            self.world.balls.append(b)
            self.spawn_t = 0.18
        self.accum += dt
        while self.accum >= config.PHYS_DT:
            self.accum -= config.PHYS_DT
            self.world.step(config.PHYS_DT)
        for ev in self.world.events:
            if ev["type"] == "impact" and ev["speed"] > 250:
                self.app.audio.impact(ev["ball"].mat.key, ev["speed"] * 0.5, (ev["x"] / W - 0.5))
        self.world.events.clear()
        for b in self.world.balls:
            b.update_squash(dt)
        if random.random() < 0.05:
            self.parts.confetti(random.uniform(200, W - 200), H * 0.3, 30)
        self.parts.update(dt)

    def draw(self, surf):
        bg = self.app.background_for(3)
        bg.update(0.016)
        bg.draw(surf, self.t * 40, 400, 1400)
        for b in self.world.balls:
            skin = self.app.skin(b.mat.key, 3)
            blit_glow(surf, b.x, b.y, 44, config.MATERIAL_UI[b.mat.key]["glow"], 0.25)
            draw_ball(surf, skin, b.x, b.y, b.angle, b.sq, b.sq_nx, b.sq_ny)
        self.parts.draw(surf, 0, 0)
        fonts = self.app.fonts
        k = ease_out(self.t / 1.2)
        text(surf, fonts, "CAMPAIGN COMPLETE", 64, config.ACCENT, (W / 2, 70 + (1 - k) * -60),
             "midtop", True, alpha=int(255 * k))
        y = 170
        star_icon(surf, W / 2 - 90, y + 20, 18)
        text(surf, fonts, f"{self.stars} / {len(LEVELS) * 3} STARS", 30, (255, 255, 255),
             (W / 2 - 64, y + 20), "midleft", True)
        text(surf, fonts, f"BEST TOTAL  {self.strokes} STROKES  (PAR {self.par})   ·   "
                          f"GEMS {self.gems} / {self.gem_total}", 18, (210, 220, 245),
             (W / 2, y + 60), "midtop", True)
        for i, line in enumerate(CREDITS):
            a = max(0.0, min(1.0, (self.t - 1.5 - i * 0.4) / 0.6))
            if a > 0:
                text(surf, fonts, line, 30 if i == 0 else 18,
                     (255, 255, 255) if i == 0 else (190, 200, 230), (W / 2, 300 + i * 34),
                     "midtop", True, alpha=int(255 * a))
        if self.t > 2.0:
            a = int(150 + 100 * math.sin(self.t * 4))
            text(surf, fonts, "PRESS ANY KEY", 14, (a, a, a), (W / 2, 520), "midtop", False)
