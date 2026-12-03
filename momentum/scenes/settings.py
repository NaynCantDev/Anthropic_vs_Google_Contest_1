"""Settings: audio, camera, HUD, accessibility and progress."""
from __future__ import annotations

import pygame

from .. import config
from ..app import Scene
from ..render.ui import Button, Slider, Toggle, panel, text

W, H = config.WIDTH, config.HEIGHT


class SettingsScene(Scene):
    music = "menu"

    def __init__(self, app, back=None):
        super().__init__(app)
        self.back = back
        self.t = 0.0
        s = app.settings
        self.confirm_reset = False

        def setter(key):
            def f(v):
                s[key] = v
            return f

        x, w = W / 2 - 330, 660
        y = 140
        rows = []

        def add(widget):
            rows.append(widget)

        add(Slider((x, y, w, 46), "MASTER VOLUME", s["master"], setter("master")))
        add(Slider((x, y, w, 46), "MUSIC", s["music"], setter("music")))
        add(Slider((x, y, w, 46), "SOUND EFFECTS", s["sfx"], self._sfx))
        add(Slider((x, y, w, 46), "SCREEN SHAKE", s["shake"], setter("shake")))
        add(Slider((x, y, w, 46), "TRAJECTORY GUIDE", s["guide"], setter("guide"),
                   fmt=lambda v: "OFF" if v < 0.01 else f"{0.35 + 1.25 * v:.1f} s"))
        add(Toggle((x, y, w, 46), "TELEMETRY HUD", s["telemetry"], setter("telemetry")))
        add(Toggle((x, y, w, 46), "FULLSCREEN  (F11)", s["fullscreen"], self._fullscreen))
        add(Toggle((x, y, w, 46), "SHOW FPS  (F3)", s["show_fps"], setter("show_fps")))
        add(Toggle((x, y, w, 46), "UNLOCK ALL LEVELS", s["unlock_all"], setter("unlock_all"),
                   labels=("NO", "YES")))
        add(Button((x, y, w, 46), "RESET PROGRESS", self._reset, accent=config.DANGER, size=22))
        add(Button((x, y, w, 46), "BACK", self._back, accent=config.ACCENT, size=22))
        for i, r in enumerate(rows):
            r.rect.y = 120 + i * 52
        self.rows = rows
        self.focus = 0
        rows[0].focused = True

    def _sfx(self, v):
        self.app.settings["sfx"] = v
        self.app.audio.play("rubber", 0.7)

    def _fullscreen(self, v):
        self.app.toggle_fullscreen()

    def _reset(self):
        if not self.confirm_reset:
            self.confirm_reset = True
            self.rows[-2].label = "PRESS AGAIN TO CONFIRM RESET"
            return
        self.app.save.reset_progress()
        self.rows[-2].label = "PROGRESS RESET"
        self.confirm_reset = False

    def _back(self):
        self.app.save.write()
        self.app.audio.play("back", 0.6)
        if self.back:
            self.back()
        else:
            from .title import TitleScene
            app = self.app
            app.go(lambda: TitleScene(app))

    def handle(self, ev):
        rows = self.rows
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self._back()
                return
            if ev.key in (pygame.K_DOWN, pygame.K_s):
                self.focus = (self.focus + 1) % len(rows)
                self.app.audio.play("hover", 0.4)
            elif ev.key in (pygame.K_UP, pygame.K_w):
                self.focus = (self.focus - 1) % len(rows)
                self.app.audio.play("hover", 0.4)
            elif ev.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                r = rows[self.focus]
                d = -0.05 if ev.key in (pygame.K_LEFT, pygame.K_a) else 0.05
                if isinstance(r, Slider):
                    r.nudge(d)
                elif isinstance(r, Toggle):
                    r.flip()
            elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                r = rows[self.focus]
                if isinstance(r, Toggle):
                    r.flip()
                elif isinstance(r, Button):
                    self.app.audio.play("click", 0.7)
                    r.action()
        else:
            for i, r in enumerate(rows):
                if isinstance(r, Button):
                    if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and r.contains(ev.pos):
                        self.app.audio.play("click", 0.7)
                        r.action()
                        return
                elif r.handle(ev):
                    self.focus = i
                if ev.type == pygame.MOUSEMOTION and r.rect.collidepoint(ev.pos):
                    self.focus = i
        for i, r in enumerate(rows):
            r.focused = i == self.focus

    def update(self, dt):
        self.t += dt
        mp = pygame.mouse.get_pos()
        for r in self.rows:
            r.update(dt, mp)

    def draw(self, surf):
        bg = self.app.background_for(0)
        bg.draw(surf, self.t * 20, 300, 1400)
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((4, 6, 16, 170))
        surf.blit(dim, (0, 0))
        fonts = self.app.fonts
        text(surf, fonts, "SETTINGS", 48, (255, 255, 255), (W / 2, 40), "midtop", True)
        for r in self.rows:
            r.draw(surf, fonts)
        text(surf, fonts, "UP / DOWN: SELECT  ·  LEFT / RIGHT: ADJUST  ·  ENTER: TOGGLE  ·  ESC: BACK", 14,
             (150, 160, 190), (W / 2, H - 16), "midbottom", False)
