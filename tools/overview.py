"""Render a top-down overview of every level (terrain + entities + markers)."""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((64, 64))
from momentum import config  # noqa: E402
from momentum.level import Level  # noqa: E402
from momentum.levels import LEVELS  # noqa: E402
from momentum.render import assets  # noqa: E402
from momentum.render.terrain import TILE, TerrainRenderer  # noqa: E402

assets.mark_display_ready()


def overview(data, path, extra=None):
    lv = Level(data)
    th = config.WORLDS[lv.world_index]
    tr = TerrainRenderer(lv, th)
    big = pygame.Surface((lv.w, lv.h))
    big.fill(th["sky"][1])
    for (tx, ty), t in tr.tiles.items():
        big.blit(t, (tx * TILE, ty * TILE))
    w = lv.world
    for wt in w.waters:
        s = pygame.Surface((wt.x1 - wt.x0, wt.bottom - wt.top), pygame.SRCALPHA)
        s.fill((40, 120, 220, 120))
        big.blit(s, (wt.x0, wt.top))
    for f in w.fans:
        pygame.draw.line(big, (120, 200, 255), (f.x, f.y), (f.x + f.dx * f.length, f.y + f.dy * f.length), 3)
        pygame.draw.rect(big, (120, 200, 255), (f.x - f.width / 2, f.y - 10, f.width, 10))
    for m in w.magnets:
        pygame.draw.circle(big, (255, 80, 80), (m.x, m.y), m.radius, 2)
        pygame.draw.circle(big, (255, 80, 80), (m.x, m.y), 28)
    for b in lv.bumpers:
        pygame.draw.circle(big, (255, 80, 220), (b.x, b.y), b.r)
    for p in lv.pads:
        pygame.draw.line(big, (255, 200, 60), p.a, p.b, 12)
    for b in lv.belts:
        pygame.draw.line(big, (255, 255, 0), b.a, b.b, 10)
    for br in lv.breakables:
        if br.kind == "glass":
            pygame.draw.line(big, (180, 230, 255), br.data[0], br.data[1], 12)
        else:
            x, y, s = br.data
            pygame.draw.rect(big, (170, 110, 60), (x - s / 2, y - s / 2, s, s))
    for mv in lv.movers:
        k = mv.kin
        pts = [k.to_world(*p) for p in mv.poly]
        pygame.draw.polygon(big, (200, 200, 220), pts)
        if mv.track:
            pygame.draw.lines(big, (200, 200, 220), False, mv.track, 2)
    for g in lv.gems:
        pygame.draw.circle(big, (90, 230, 255), (g.x, g.y), 14)
    gx, gy = data["goal"]
    pygame.draw.circle(big, (255, 200, 60), (gx, gy), 34, 6)
    sx, sy = data["start"]
    pygame.draw.circle(big, (255, 60, 80), (sx, sy), 20)
    if extra:
        extra(big)
    scale = min(1600 / lv.w, 900 / lv.h)
    out = pygame.transform.smoothscale(big, (int(lv.w * scale), int(lv.h * scale)))
    for x in range(0, lv.w, 500):
        pygame.draw.line(out, (255, 255, 255), (x * scale, 0), (x * scale, 8))
    pygame.image.save(out, path)


if __name__ == "__main__":
    os.makedirs("shots", exist_ok=True)
    ids = sys.argv[1:] or [d["id"] for d in LEVELS]
    for d in LEVELS:
        if d["id"] in ids:
            overview(d, f"shots/ov_{d['id']}.png")
            print("ok", d["id"])
