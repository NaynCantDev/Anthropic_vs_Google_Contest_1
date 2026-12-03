"""Application shell: window, main loop, scene stack and transitions."""
from __future__ import annotations

import math
import os
import sys
import time

import pygame

from . import config
from .render import assets
from .render.ui import ease_in_out, slant_poly


class Scene:
    music = None

    def __init__(self, app):
        self.app = app

    def enter(self):
        pass

    def exit(self):
        pass

    def handle(self, ev):
        pass

    def update(self, dt):
        pass

    def draw(self, surf):
        pass


class Transition:
    DURATION = 0.42

    def __init__(self, factory):
        self.factory = factory
        self.t = 0.0
        self.switched = False

    def progress(self):
        return self.t / self.DURATION

    def draw(self, surf):
        p = self.progress()
        # phase 0..1 cover, 1..2 reveal
        W, H = surf.get_size()
        bands = 7
        bh = H / bands
        for i in range(bands):
            delay = i * 0.06
            if p <= 1.0:
                k = ease_in_out((p - delay) / (1.0 - 0.36))
                x1 = -W * 0.2 + (W * 1.4) * k
                x0 = -W * 0.4
            else:
                k = ease_in_out((p - 1.0 - delay) / (1.0 - 0.36))
                x0 = -W * 0.4 + (W * 1.6) * k
                x1 = W * 1.2
            if x1 <= x0:
                continue
            y = i * bh
            pts = slant_poly((x0, y, x1 - x0, bh + 1), 40)
            pygame.draw.polygon(surf, config.INK, pts)
            edge = config.ACCENT if i % 2 == 0 else config.ACCENT2
            pygame.draw.line(surf, edge, pts[1], pts[2], 4)


class App:
    def __init__(self, headless=False):
        self.headless = headless
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        try:
            pygame.mixer.init(44100, -16, 2, 512)
        except Exception:
            pass
        pygame.display.set_caption(f"{config.TITLE} — {config.SUBTITLE}")
        flags = pygame.SCALED | pygame.RESIZABLE
        try:
            self.screen = pygame.display.set_mode((config.WIDTH, config.HEIGHT), flags, vsync=1)
        except Exception:
            self.screen = pygame.display.set_mode((config.WIDTH, config.HEIGHT), flags)
        assets.mark_display_ready()
        self._set_icon()
        from .save import Save
        if headless:
            # test harnesses must never touch the player's real progress
            import tempfile
            self.save = Save(os.path.join(tempfile.gettempdir(), "momentum_headless_save.json"))
        else:
            self.save = Save()
        self.settings = self.save.settings
        if self.settings.get("fullscreen") and not headless:
            try:
                pygame.display.toggle_fullscreen()
            except Exception:
                pass
        self.fonts = assets.Fonts()
        from .audio import Audio
        self.audio = Audio(self.settings)
        self.music = None
        self.cache = {}
        self.clock = pygame.time.Clock()
        self.scene = None
        self.transition = None
        self.running = True
        self.fps = 0.0
        self.time = 0.0
        self.shot_dir = os.path.join(config.SAVE_DIR, "screenshots")

    def _set_icon(self):
        icon = pygame.Surface((64, 64), pygame.SRCALPHA)
        pygame.draw.circle(icon, (226, 40, 66), (32, 32), 30)
        pygame.draw.circle(icon, (250, 244, 232), (32, 32), 30, 8)
        pygame.draw.circle(icon, (255, 255, 255), (22, 20), 6)
        pygame.display.set_icon(icon)

    # -------------------------------------------------------------- scenes
    def set_scene(self, scene):
        if self.scene is not None:
            self.scene.exit()
        self.scene = scene
        scene.enter()
        if scene.music and self.music:
            self.music.play(scene.music)

    def go(self, factory):
        """Switch scene through the animated wipe.  factory() builds the scene."""
        if self.transition is None:
            self.transition = Transition(factory)

    def background_for(self, world_index):
        key = ("bg", world_index)
        if key not in self.cache:
            from .render.background import Background
            self.cache[key] = Background(world_index)
        return self.cache[key]

    def skin(self, material, world_index=0, radius=20):
        from .render.assets import ball_skin
        th = config.WORLDS[world_index]
        env = dict(sky=th["sky"][2], ground=th["terrain_bottom"],
                   horizon=tuple(min(255, int(c * 1.25 + 30)) for c in th["sky"][2]))
        return ball_skin(material, radius, env=env, env_key=world_index)

    # -------------------------------------------------------------- loop
    def toggle_fullscreen(self):
        try:
            pygame.display.toggle_fullscreen()
            self.settings["fullscreen"] = not self.settings.get("fullscreen", False)
            self.save.write()
        except Exception:
            pass

    def screenshot(self):
        os.makedirs(self.shot_dir, exist_ok=True)
        path = os.path.join(self.shot_dir, time.strftime("momentum_%Y%m%d_%H%M%S.png"))
        pygame.image.save(self.screen, path)
        return path

    def quit(self):
        self.running = False

    def frame(self, dt):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_F11 or (ev.key == pygame.K_RETURN and ev.mod & pygame.KMOD_ALT):
                    self.toggle_fullscreen()
                    continue
                if ev.key == pygame.K_F12:
                    self.screenshot()
                    continue
                if ev.key == pygame.K_F3:
                    self.settings["show_fps"] = not self.settings.get("show_fps")
                    continue
            if self.transition is None or self.transition.progress() > 1.6:
                self.scene.handle(ev)
        if self.transition is not None:
            tr = self.transition
            tr.t += dt
            if not tr.switched and tr.progress() >= 1.0:
                tr.switched = True
                scene = tr.factory()
                self.set_scene(scene)
                dt = 1 / 60  # do not let loading time leak into the new scene
            if tr.progress() >= 2.0:
                self.transition = None
        if self.music:
            self.music.update(dt)
        self.scene.update(dt)
        self.scene.draw(self.screen)
        if self.transition is not None:
            self.transition.draw(self.screen)
        if self.settings.get("show_fps"):
            s = self.fonts.render(f"{self.fps:5.1f} FPS", 14, (180, 255, 180), mono=True)
            self.screen.blit(s, (config.WIDTH - s.get_width() - 8, config.HEIGHT - 20))

    def run(self, first_scene):
        self.set_scene(first_scene)
        while self.running:
            ms = self.clock.tick(config.FPS_CAP)
            dt = min(ms / 1000.0, 1 / 20)
            self.time += dt
            self.fps = self.clock.get_fps()
            self.frame(dt)
            pygame.display.flip()
        self.save.write()
        pygame.quit()


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    app = App()
    from .scenes.boot import BootScene
    target = None
    for a in argv:
        if a.startswith("--level="):
            target = a.split("=", 1)[1]
    app.run(BootScene(app, jump_to=target, lab="--lab" in argv))
