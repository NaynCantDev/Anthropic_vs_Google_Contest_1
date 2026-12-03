"""Smoke test: instantiate every scene, run frames, save screenshots."""
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from momentum.app import App  # noqa: E402


def main():
    app = App(headless=True)
    from momentum.scenes.boot import BootScene
    boot = BootScene(app)
    app.set_scene(boot)
    t = time.time()
    while not boot.done:
        app.frame(1 / 60)
    print("boot", round(time.time() - t, 2))
    from momentum.scenes.title import TitleScene
    from momentum.scenes.select import SelectScene
    from momentum.scenes.settings import SettingsScene
    from momentum.scenes.howto import HowToScene
    from momentum.scenes.lab import LabScene
    os.makedirs("shots", exist_ok=True)
    for name, factory in [("title", TitleScene), ("select", SelectScene),
                          ("settings", SettingsScene), ("howto", HowToScene), ("lab", LabScene)]:
        t = time.time()
        sc = factory(app)
        app.set_scene(sc)
        if name == "lab":
            for i in range(10):
                sc._add_ball(200 + i * 90, 100, 100, 0, None, None)
        for _ in range(120):
            app.frame(1 / 60)
        t1 = time.time()
        for _ in range(60):
            app.frame(1 / 60)
        ms = (time.time() - t1) / 60 * 1000
        pygame.image.save(app.screen, f"shots/{name}.png")
        print(name, "build+run", round(t1 - t, 2), "s;", round(ms, 1), "ms/frame")


if __name__ == "__main__":
    main()
