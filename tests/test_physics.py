"""Physics validation: the engine is checked against closed-form mechanics."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from momentum.physics import (GRAVITY, Ball, Breakable, Water, World,  # noqa: E402
                              simulate_preview)

DT = 1.0 / 120.0


def flat_world(surface="rock", width=20000):
    w = World(width, 4000)
    w.add_segment(-1000, 1000, width, 1000, surface)
    return w


def run(world, seconds):
    for _ in range(int(seconds / DT)):
        world.step(DT)


class Bounce(unittest.TestCase):
    def test_rebound_height_matches_restitution(self):
        w = flat_world()
        b = Ball(500, 1000 - 20 - 300, "steel")  # steel: negligible drag
        w.balls.append(b)
        peak, falling, bounced = None, True, False
        for _ in range(int(3 / DT)):
            w.step(DT)
            if b.vy < 0:
                bounced = True
            if bounced and b.vy > 0 and peak is None:
                peak = 1000 - 20 - b.y
        e = b.mat.restitution * 1.0
        self.assertIsNotNone(peak)
        self.assertAlmostEqual(peak / 300.0, e * e, delta=0.03)

    def test_comes_to_rest_without_jitter(self):
        w = flat_world()
        b = Ball(500, 600, "rubber")
        w.balls.append(b)
        run(w, 10)
        self.assertLess(b.speed(), 1.0)
        self.assertAlmostEqual(b.y, 980.0, delta=0.6)


class Friction(unittest.TestCase):
    def test_sliding_ball_settles_into_rolling_at_five_sevenths(self):
        w = flat_world("metal")
        b = Ball(0, 980, "steel")
        b.mat = type(b.mat)(**{**{k: getattr(b.mat, k) for k in (
            "key", "mass", "restitution", "friction", "tangential", "inertia", "drag",
            "magnus", "spin_damp", "sg", "water_lin", "water_quad")}, "roll": 0.0, "drag": 0.0})
        b.vx = 600.0
        w.balls.append(b)
        run(w, 2.0)
        self.assertAlmostEqual(b.vx, 600.0 * 5.0 / 7.0, delta=6.0)
        self.assertAlmostEqual(b.w * b.r, b.vx, delta=3.0)   # rolling without slip

    def test_rolling_down_incline_acceleration(self):
        ang = math.radians(20)
        w = World(20000, 20000)
        L = 8000
        w.add_segment(0, 0, L * math.cos(ang), L * math.sin(ang), "rock")
        nx, ny = math.sin(ang), -math.cos(ang)
        b = Ball(100 * math.cos(ang) + nx * 20, 100 * math.sin(ang) + ny * 20, "steel")
        w.balls.append(b)
        run(w, 0.25)
        v0 = b.speed()
        run(w, 1.0)
        acc = b.speed() - v0
        expected = GRAVITY * math.sin(ang) / (1 + 0.4)
        self.assertAlmostEqual(acc, expected, delta=expected * 0.04)

    def test_ice_keeps_sliding(self):
        w = flat_world("ice")
        b = Ball(0, 980, "rubber")
        b.vx = 600.0
        w.balls.append(b)
        run(w, 0.5)
        self.assertGreater(b.vx - b.w * b.r, 100.0)   # still slipping on ice


class Robustness(unittest.TestCase):
    def test_no_tunnelling_through_thin_wall(self):
        w = World(4000, 4000)
        w.gy = 0.0
        w.add_segment(1000, 0, 1000, 2000, "rock")
        b = Ball(500, 1000, "steel")
        b.vx = 9000.0
        w.balls.append(b)
        run(w, 0.5)
        self.assertLess(b.x, 1000.0)

    def test_preview_matches_real_simulation(self):
        w = flat_world()
        b = Ball(100, 900, "rubber")
        b.vx, b.vy, b.w = 700.0, -600.0, 12.0
        pts, hit, _ = simulate_preview(w, b, duration=2.0, dt=DT, max_points=500)
        w.balls.append(b)
        for i in range(len(pts) - 1):
            w.step(DT)
        self.assertAlmostEqual(pts[-1][0], b.x, delta=0.5)
        self.assertAlmostEqual(pts[-1][1], b.y, delta=0.5)
        self.assertIsNotNone(hit)


class Fluids(unittest.TestCase):
    def test_buoyancy_equilibrium(self):
        w = World(4000, 4000)
        w.waters.append(Water(0, 4000, 1000, 3000))
        b = Ball(2000, 900, "rubber")
        w.balls.append(b)
        run(w, 8)
        r = b.r
        depth = b.y + r - 1000
        frac = depth * depth * (3 * r - depth) / (4 * r ** 3)
        self.assertAlmostEqual(frac, b.mat.sg, delta=0.03)

    def test_steel_sinks(self):
        w = World(4000, 4000)
        w.waters.append(Water(0, 4000, 1000, 3000))
        b = Ball(2000, 900, "steel")
        w.balls.append(b)
        run(w, 2)
        self.assertGreater(b.y, 1200)

    def test_magnus_topspin_dips(self):
        def flight(spin):
            w = World(40000, 40000)
            b = Ball(0, 0, "rubber")
            b.vx, b.vy, b.w = 1200.0, -300.0, spin
            w.balls.append(b)
            run(w, 0.8)
            return b.y
        self.assertGreater(flight(40.0), flight(0.0) + 15)    # topspin drops sooner
        self.assertLess(flight(-40.0), flight(0.0) - 15)      # backspin floats


class Materials(unittest.TestCase):
    def _glass(self, material):
        w = World(4000, 4000)
        w.gy = 0
        g = Breakable("glass", 230.0)
        w.add_segment(1000, 800, 1000, 1200, "glass", radius=4, owner=g)
        b = Ball(800, 1000, material)
        b.vx = 900.0
        w.balls.append(b)
        run(w, 0.6)
        return g, b

    def test_steel_breaks_glass_rubber_does_not(self):
        g, b = self._glass("steel")
        self.assertTrue(g.broken)
        self.assertGreater(b.x, 1000)
        g, b = self._glass("rubber")
        self.assertFalse(g.broken)
        self.assertLess(b.x, 1000)

    def test_gel_sticks_to_ceiling(self):
        w = World(4000, 4000)
        w.add_segment(0, 500, 4000, 500, "rock")
        b = Ball(1000, 700, "gel")
        b.vy = -800.0
        w.balls.append(b)
        run(w, 1.5)
        self.assertIsNotNone(b.stuck)
        self.assertAlmostEqual(b.y, 520.0, delta=1.0)


if __name__ == "__main__":
    unittest.main()
