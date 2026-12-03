"""Fuzz every level: random shots, material switches, pause, capture, replay."""
import os
import random
import sys
import time
import traceback

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame  # noqa: E402

from shot import make_app, run_frames  # noqa: E402
from momentum.levels import LEVELS  # noqa: E402
from momentum.physics import MATERIAL_ORDER  # noqa: E402
from momentum.scenes.play import PlayScene  # noqa: E402


def post(ev_type, **kw):
    pygame.event.post(pygame.event.Event(ev_type, **kw))


def main():
    random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    app = make_app()
    worst = 0.0
    for idx, d in enumerate(LEVELS):
        try:
            sc = PlayScene(app, idx)
            app.set_scene(sc)
            run_frames(app, 3)
            post(pygame.MOUSEBUTTONDOWN, button=1, pos=(600, 300))
            run_frames(app, 2)
            assert sc.state == "play", sc.state
            for shot in range(6):
                for _ in range(600):
                    if sc.is_ready() or sc.state != "play":
                        break
                    app.frame(1 / 60)
                if sc.state == "results":
                    break
                if random.random() < 0.5:
                    k = random.choice(range(4))
                    post(pygame.KEYDOWN, key=pygame.K_1 + k, mod=0, unicode=str(k + 1), scancode=0)
                    run_frames(app, 1)
                ax, ay = 640, 360
                ang = random.uniform(0, 6.283)
                pw = random.uniform(40, 240)
                import math
                post(pygame.MOUSEBUTTONDOWN, button=1, pos=(ax, ay))
                run_frames(app, 1)
                post(pygame.MOUSEMOTION, pos=(int(ax - math.cos(ang) * pw), int(ay - math.sin(ang) * pw)),
                     rel=(0, 0), buttons=(1, 0, 0))
                post(pygame.MOUSEWHEEL, x=0, y=1)
                post(pygame.MOUSEBUTTONDOWN, button=4, pos=(ax, ay))
                run_frames(app, 2)
                t0 = time.time()
                app.frame(1 / 60)
                worst = max(worst, time.time() - t0)
                post(pygame.MOUSEBUTTONUP, button=1, pos=(int(ax - math.cos(ang) * pw), int(ay - math.sin(ang) * pw)))
                run_frames(app, 2)
            # pause / unpause
            post(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="", scancode=0)
            run_frames(app, 3)
            assert sc.paused
            post(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="", scancode=0)
            run_frames(app, 3)
            # force a capture -> results -> replay
            if sc.state in ("play", "dead"):
                if sc.state == "dead":
                    run_frames(app, 80)
                g = sc.level.goal
                sc.ball.x, sc.ball.y = g.x - 60, g.y
                sc.ball.vx, sc.ball.vy = 300, 0
                sc.ball.stuck = None
                run_frames(app, 30)
            for _ in range(240):
                if sc.state == "results":
                    break
                app.frame(1 / 60)
            assert sc.state == "results", sc.state
            run_frames(app, 90)
            sc._start_replay()
            run_frames(app, 60)
            pygame.image.save(app.screen, f"shots/fuzz_{d['id']}.png")
            sc._end_replay()
            run_frames(app, 5)
            print("ok", d["id"], "strokes", sc.strokes)
        except Exception:
            print("FAIL", d["id"])
            traceback.print_exc()
    print("worst aim frame ms", round(worst * 1000, 1))


if __name__ == "__main__":
    main()
