"""Headless harness: run a level with scripted shots and save screenshots."""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from momentum.app import App  # noqa: E402


def make_app():
    app = App(headless=True)
    app.audio.build()
    return app


def run_frames(app, n, dt=1 / 60):
    for _ in range(n):
        app.frame(dt)


def shoot(scene, vx, vy, spin=0.0):
    b = scene.ball
    b.vx, b.vy, b.w = vx, vy, spin
    b.stuck = None
    scene.strokes += 1
    scene.last_shot = (b.x, b.y, b.mat.key)
    scene.frames = []
    scene.rec_events = []
    scene.shot_stats = scene._new_shot_stats()


if __name__ == "__main__":
    from momentum.scenes.play import PlayScene
    app = make_app()
    idx = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    scene = PlayScene(app, idx)
    app.set_scene(scene)
    run_frames(app, 10)
    pygame.image.save(app.screen, "shots/intro.png")
    scene._start_play()
    run_frames(app, 30)
    pygame.image.save(app.screen, "shots/play0.png")
    scene.aim = {"start": (640, 360), "cur": (480, 440)}
    run_frames(app, 2)
    pygame.image.save(app.screen, "shots/aim.png")
    scene._release_aim()
    run_frames(app, 40)
    pygame.image.save(app.screen, "shots/flight.png")
    run_frames(app, 200)
    pygame.image.save(app.screen, "shots/after.png")
