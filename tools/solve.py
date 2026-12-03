"""Automatic level verifier.

Beam-searches shot sequences with the real physics engine to prove every
level can be finished, and reports the fewest strokes found versus par.

usage: python tools/solve.py [level ids...]
"""
import math
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from momentum.level import Goal, Level  # noqa: E402
from momentum.levels import LEVELS  # noqa: E402
from momentum.physics import MATERIALS, Ball  # noqa: E402

DT = 1.0 / 120.0
MAX_SPEED = 1450.0
ANGLES = 24
POWERS = (0.25, 0.42, 0.6, 0.8, 1.0)
CELL = 140.0
BEAM = 16


class State:
    __slots__ = ("x", "y", "mat", "t", "ghost", "stuck", "path", "gems")

    def __init__(self, x, y, mat, t, ghost, stuck, path, gems):
        self.x, self.y, self.mat, self.t = x, y, mat, t
        self.ghost, self.stuck, self.path, self.gems = ghost, stuck, path, gems


def simulate(level, st, mat, vx, vy, w, max_time=9.0):
    world = level.world
    b = Ball(st.x, st.y, mat)
    b.vx, b.vy, b.w = vx, vy, w
    ghost = set(st.ghost)
    g = level.goal
    t = st.t
    still = 0.0
    elapsed = 0.0
    gems = set(st.gems)
    while elapsed < max_time:
        t += DT
        elapsed += DT
        for k in world.kinematics:
            k.update(t, DT)
        world.time = t
        world.step_ball(b, DT, ghost)
        for gem in level.gems:
            if gem.index not in gems and (gem.x - b.x) ** 2 + (gem.y - b.y) ** 2 < (b.r + 16) ** 2:
                gems.add(gem.index)
        if not b.alive or b.y > world.kill_y:
            return "dead", b, t, ghost, gems
        if (g.x - b.x) ** 2 + (g.y - b.y) ** 2 < Goal.RADIUS ** 2:
            return "goal", b, t, ghost, gems
        if b.stuck is not None:
            return "rest", b, t, ghost, gems
        sp = math.hypot(b.vx, b.vy)
        lim = 160.0 if b.water_frac > 0 else 40.0
        if sp < lim:
            still += DT
            if still > (0.6 if b.water_frac > 0 else 0.25):
                return "rest", b, t, ghost, gems
        else:
            still = 0.0
    return "timeout", b, t, ghost, gems


def solve(level_id, max_depth=None, verbose=False):
    data = next(d for d in LEVELS if d["id"] == level_id)
    level = Level(data)
    level.world.record_events = False
    par = data["par"]
    max_depth = max_depth or par + 2
    sx, sy = data["start"]
    root = State(sx, sy, level.start_material, 0.0, frozenset(), False, [], frozenset())
    frontier = [root]
    gx, gy = data["goal"]
    best = None
    t0 = time.time()
    sims = 0
    for depth in range(1, max_depth + 1):
        children = {}
        for st in frontier:
            for mat in level.materials:
                for ai in range(ANGLES):
                    a = math.tau * ai / ANGLES
                    ux, uy = math.cos(a), math.sin(a)
                    for p in POWERS:
                        sp = p * MAX_SPEED
                        res, b, t, ghost, gems = simulate(level, st, mat, ux * sp, uy * sp, 0.0)
                        sims += 1
                        shot = (mat, round(math.degrees(a)), p)
                        if res == "goal":
                            cand = (depth, len(gems), st.path + [shot])
                            if best is None or cand[0] < best[0] or (cand[0] == best[0] and
                                                                      cand[1] > best[1]):
                                best = cand
                            continue
                        if res != "rest":
                            continue
                        key = (int(b.x // CELL), int(b.y // CELL))
                        d = math.hypot(gx - b.x, gy - b.y)
                        cur = children.get(key)
                        if cur is None or d < cur[0]:
                            children[key] = (d, State(b.x, b.y, mat, t, frozenset(ghost),
                                                      b.stuck is not None, st.path + [shot],
                                                      frozenset(gems)))
        if best is not None:
            break
        ranked = sorted(children.values(), key=lambda c: c[0])
        frontier = [c[1] for c in ranked[:BEAM]]
        if verbose:
            print(f"  {level_id} depth {depth}: {len(children)} cells, closest "
                  f"{ranked[0][0]:.0f}px" if ranked else f"  {level_id} depth {depth}: none")
        if not frontier:
            break
    return level_id, par, best, sims, time.time() - t0


def _run(lid):
    return solve(lid, verbose=True)


if __name__ == "__main__":
    ids = sys.argv[1:] or [d["id"] for d in LEVELS]
    with Pool(min(len(ids), os.cpu_count() or 4)) as pool:
        for lid, par, best, sims, dt in pool.imap_unordered(_run, ids):
            if best:
                print(f"{lid}: SOLVED in {best[0]} (par {par}), gems {best[1]}, "
                      f"{sims} sims, {dt:.0f}s  path={best[2]}")
            else:
                print(f"{lid}: NOT SOLVED within par+2 ({sims} sims, {dt:.0f}s)")
