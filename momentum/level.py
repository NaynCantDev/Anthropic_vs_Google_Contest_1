"""Level construction: turns level data into a physics world + game entities."""
from __future__ import annotations

import math

from . import physics as P


class Gem:
    def __init__(self, x, y, index):
        self.x, self.y, self.index = x, y, index
        self.collected = False
        self.time = -1.0
        self.phase = index * 1.7


class Goal:
    RADIUS = 34.0

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.attractor = P.Attractor(x, y, 170.0, 1500.0, damping=3.5)
        self.captured = False
        self.spin = 0.0


class Bumper:
    def __init__(self, x, y, r):
        self.x, self.y, self.r = x, y, r
        self.flash = 0.0
        self.shape = None


class Pad:
    def __init__(self, a, b):
        self.a, self.b = a, b
        self.flash = 0.0
        self.shape = None


class Belt:
    def __init__(self, a, b, speed):
        self.a, self.b, self.speed = a, b, speed


class Spikes:
    def __init__(self, a, b):
        self.a, self.b = a, b


class Mover:
    def __init__(self, poly, kin, surface, track=None):
        self.poly = poly          # local polygon points
        self.kin = kin
        self.surface = surface
        self.track = track        # list of world points (for drawing rails)


class Hint:
    def __init__(self, x, y, text, icon=None):
        self.x, self.y, self.text, self.icon = x, y, text, icon


def _motion(spec):
    kind = spec[0]
    if kind == "path":
        pts, speed = spec[1], spec[2]
        pause = spec[3] if len(spec) > 3 else 0.6
        return P.PathMotion(pts, speed, pause)
    if kind == "sine":
        _, x, y, ax, ay, period = spec[:6]
        phase = spec[6] if len(spec) > 6 else 0.0
        return P.SineMotion(x, y, ax, ay, period, phase)
    if kind == "spin":
        _, x, y, speed = spec[:4]
        a0 = spec[4] if len(spec) > 4 else 0.0
        return P.SineMotion(x, y, 0, 0, 1.0, 0.0, spin=speed, angle=a0)
    raise ValueError(kind)


class Level:
    def __init__(self, data):
        self.data = data
        self.id = data["id"]
        self.name = data["name"]
        self.world_index = data["world"]
        self.par = data["par"]
        self.w, self.h = data["size"]
        self.start = data["start"]
        self.materials = data.get("materials", ["rubber"])
        self.start_material = data.get("start_material", self.materials[0])
        world = self.world = P.World(self.w, self.h)
        world.wind = data.get("wind", 0.0)
        world.kill_y = self.h + 200
        # bounds: side walls and ceiling keep the ball inside the level
        walls = []
        for (ax, ay, bx, by) in ((0, -4000, 0, self.h + 600), (self.w, -4000, self.w, self.h + 600)):
            walls.append(P.Segment(ax, ay, bx, by, "rock"))
        world.bounds_walls = walls

        self.polys = []
        for surf, pts in data.get("terrain", []):
            world.add_poly(pts, surf, closed=True)
            self.polys.append((surf, pts))
        self.lines = []
        for spec in data.get("lines", []):
            surf, pts = spec[0], spec[1]
            rad = spec[2] if len(spec) > 2 else 6.0
            world.add_poly(pts, surf, closed=False, radius=rad)
            self.lines.append((surf, pts, rad))

        self.gems = [Gem(x, y, i) for i, (x, y) in enumerate(data.get("gems", []))]
        gx, gy = data["goal"]
        self.goal = Goal(gx, gy)
        world.attractors.append(self.goal.attractor)

        for (x0, x1, top, bottom) in data.get("water", []):
            world.waters.append(P.Water(x0, x1, top, bottom))
        for spec in data.get("fans", []):
            world.fans.append(P.Fan(*spec))
        for spec in data.get("magnets", []):
            mg = P.Magnet(*spec)
            world.magnets.append(mg)
            world.add_circle(mg.x, mg.y, 28.0, "metal")

        self.bumpers = []
        for (x, y, r) in data.get("bumpers", []):
            bm = Bumper(x, y, r)
            bm.shape = world.add_circle(x, y, r, "bumper", owner=bm)
            self.bumpers.append(bm)
        self.pads = []
        for (a, b) in data.get("pads", []):
            pd = Pad(a, b)
            pd.shape = world.add_segment(a[0], a[1], b[0], b[1], "bouncy", radius=7, owner=pd)
            self.pads.append(pd)
        self.belts = []
        for (a, b, speed) in data.get("belts", []):
            world.add_segment(a[0], a[1], b[0], b[1], "belt", radius=7, belt=speed)
            self.belts.append(Belt(a, b, speed))
        self.spikes = []
        for (a, b) in data.get("spikes", []):
            world.add_segment(a[0], a[1], b[0], b[1], "hazard", radius=9)
            self.spikes.append(Spikes(a, b))
        self.hazard_zones = []
        for (x0, y0, x1, y1) in data.get("lava", []):
            world.add_segment(x0, y0, x1, y0, "hazard", radius=4)
            self.hazard_zones.append((x0, y0, x1, y1))

        self.breakables = []
        for (a, b) in data.get("glass", []):
            br = P.Breakable("glass", 230.0)
            br.data = (a, b)
            world.add_segment(a[0], a[1], b[0], b[1], "glass", radius=6, owner=br)
            self.breakables.append(br)
        for (x, y, size) in data.get("crates", []):
            br = P.Breakable("crate", 300.0)
            br.data = (x, y, size)
            hs = size / 2
            pts = [(x - hs, y - hs), (x + hs, y - hs), (x + hs, y + hs), (x - hs, y + hs)]
            world.add_poly(pts, "wood", closed=True, owner=br, radius=1.0)
            self.breakables.append(br)

        self.movers = []
        for spec in data.get("movers", []):
            poly = spec["poly"]
            surf = spec.get("surface", "metal")
            local = []
            n = len(poly)
            for i in range(n):
                (ax, ay), (bx, by) = poly[i], poly[(i + 1) % n]
                local.append(("seg", ax, ay, bx, by, 1.5))
            mv = Mover(poly, None, surf, spec.get("track"))
            kin = P.Kinematic(local, _motion(spec["motion"]), surf, owner=mv)
            mv.kin = kin
            world.add_kinematic(kin)
            self.movers.append(mv)

        self.hints = [Hint(*h) for h in data.get("hints", [])]
        self.ground_ref = data.get("ground_ref", self.h)

    # ----------------------------------------------------------------------
    def bounds_for_camera(self):
        return 0, 0, self.w, self.h


def rect_poly(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def ground_poly(top_pts, bottom):
    """Polygon from a left->right top contour down to `bottom`."""
    pts = list(top_pts)
    pts.append((top_pts[-1][0], bottom))
    pts.append((top_pts[0][0], bottom))
    return pts


def arc(cx, cy, r, a0, a1, steps=12):
    """Points on an arc, angles in degrees (screen coords, y down)."""
    out = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        out.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return out


def bevel(pts, amount=10):
    """Chamfer every corner of a closed polygon for a friendlier silhouette."""
    out = []
    n = len(pts)
    for i in range(n):
        px, py = pts[i - 1]
        cx, cy = pts[i]
        nx, ny = pts[(i + 1) % n]
        d1 = math.hypot(cx - px, cy - py)
        d2 = math.hypot(nx - cx, ny - cy)
        a = min(amount, d1 * 0.4, d2 * 0.4)
        if a < 1:
            out.append((cx, cy))
            continue
        out.append((cx + (px - cx) / d1 * a, cy + (py - cy) / d1 * a))
        out.append((cx + (nx - cx) / d2 * a, cy + (ny - cy) / d2 * a))
    return out
