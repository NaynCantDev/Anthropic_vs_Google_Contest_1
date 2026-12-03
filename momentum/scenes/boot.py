"""Boot / loading scene: builds every procedural asset behind an animated splash."""
from __future__ import annotations

import math

import pygame

from .. import config
from ..app import Scene
from ..physics import MATERIAL_ORDER
from ..render.ui import ease_out, text


class BootScene(Scene):
    def __init__(self, app, jump_to=None, lab=False):
        super().__init__(app)
        self.t = 0.0
        self.progress = 0.0
        self.jump_to = jump_to
        self.lab = lab
        self.tasks = self._tasks()
        self.done = False
        self.label = "WARMING UP"

    def _tasks(self):
        app = self.app
        steps = []

        def audio():
            self.label = "SYNTHESISING SOUND"
            app.audio.build()

        def music():
            from ..music import Music
            app.music = Music(app.settings)

        steps.append(audio)
        steps.append(music)
        for wi in range(len(config.WORLDS)):
            def bg(wi=wi):
                self.label = "PAINTING " + config.WORLDS[wi]["name"]
                app.background_for(wi)
            steps.append(bg)
        for m in MATERIAL_ORDER:
            def sk(m=m):
                self.label = "SHADING " + config.MATERIAL_UI[m]["label"] + " BALL"
                app.skin(m, 0)
            steps.append(sk)
        n = len(steps)
        for i, fn in enumerate(steps):
            yield
            fn()
            self.progress = (i + 1) / n

    def handle(self, ev):
        pass

    def update(self, dt):
        self.t += dt
        if not self.done:
            try:
                next(self.tasks)
            except StopIteration:
                self.done = True
                self.done_t = self.t
        if self.done and self.t - self.done_t > 0.5 and self.app.transition is None:
            self._continue()

    def _continue(self):
        app = self.app
        if self.lab:
            from .lab import LabScene
            app.go(lambda: LabScene(app))
            return
        if self.jump_to:
            from ..levels import index_of
            from .play import PlayScene
            idx = index_of(self.jump_to)
            if idx is not None:
                app.go(lambda: PlayScene(app, idx))
                return
        from .title import TitleScene
        app.go(lambda: TitleScene(app))

    def draw(self, surf):
        surf.fill(config.INK)
        W, H = surf.get_size()
        t = self.t
        fonts = self.app.fonts
        # bouncing ball logo animation
        cx = W / 2
        phase = (t * 1.6) % 1.0
        hgt = abs(math.sin(phase * math.pi)) * 70
        sq = max(0.0, 1 - hgt / 12) * 0.25
        by = H / 2 - 70 - hgt
        rx, ry = 22 * (1 + sq), 22 * (1 - sq)
        pygame.draw.ellipse(surf, (30, 34, 60), (cx - 30 + hgt * 0.1, H / 2 - 42, 60 - hgt * 0.2, 10))
        pygame.draw.ellipse(surf, (226, 40, 66), (cx - rx, by - ry + 22 * sq, rx * 2, ry * 2))
        pygame.draw.ellipse(surf, (255, 255, 255), (cx - rx * 0.45, by - ry * 0.6 + 22 * sq, rx * 0.5, ry * 0.4))
        a = int(255 * ease_out(t / 0.6))
        text(surf, fonts, config.TITLE, 64, (255, 255, 255), (cx, H / 2 + 10), "midtop", bold=True,
             alpha=a)
        text(surf, fonts, config.SUBTITLE, 18, config.ACCENT, (cx, H / 2 + 86), "midtop",
             alpha=a)
        # progress
        bw = 420
        x0 = cx - bw / 2
        y0 = H - 120
        pygame.draw.rect(surf, (30, 36, 62), (x0, y0, bw, 4))
        pygame.draw.rect(surf, config.ACCENT2, (x0, y0, bw * self.progress, 4))
        text(surf, fonts, self.label, 14, (140, 150, 190), (cx, y0 + 16), "midtop", shadow=False)
        text(surf, fonts, "100% procedural · no asset files · made with pygame", 13,
             (80, 90, 130), (cx, H - 40), "midtop", shadow=False)
