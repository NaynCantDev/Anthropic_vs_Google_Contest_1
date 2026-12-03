"""Capture the screenshots used by README.md into docs/screenshots/."""
import math
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame  # noqa: E402

from shot import make_app, run_frames  # noqa: E402
from momentum.physics import MATERIAL_ORDER  # noqa: E402
from momentum.scenes import play as play_mod  # noqa: E402
from momentum.scenes.play import PlayScene  # noqa: E402

OUT = os.path.join(ROOT, "docs", "screenshots")

# name, level index, material, angle (deg, y-down), power, spin level, frames to capture
SHOTS = [
    ("aim", 0, "rubber", 320, 0.86, 1, []),
    ("glacier", 4, "rubber", 315, 1.0, 0, [40, 70, 100]),
    ("dunes", 6, "rubber", 15, 1.0, 0, [30, 55, 80]),
    ("neon", 10, "rubber", 300, 1.0, 0, [30, 50, 70]),
    ("finale", 11, "rubber", 300, 1.0, 0, [30, 50, 70]),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    app = make_app()
    only = set(sys.argv[1:])
    for name, idx, mat, ang, power, spin, frames in SHOTS:
        if only and name not in only:
            continue
        sc = PlayScene(app, idx)
        app.set_scene(sc)
        sc._start_play()
        run_frames(app, 60)
        sc._switch_material(MATERIAL_ORDER.index(mat))
        sc.spin_level = spin
        run_frames(app, 20)
        a = math.radians(ang)
        d = power * play_mod.MAX_DRAG
        start = (640, 360)
        sc.aim = {"start": start, "cur": (start[0] - math.cos(a) * d, start[1] - math.sin(a) * d)}
        run_frames(app, 3)
        if not frames:
            pygame.image.save(app.screen, os.path.join(OUT, f"{name}.png"))
            print("saved", name)
            continue
        sc._release_aim()
        done = 0
        for f in frames:
            run_frames(app, f - done)
            done = f
            pygame.image.save(app.screen, os.path.join(OUT, f"{name}_{f}.png"))
            print("saved", name, f)


if __name__ == "__main__":
    main()
