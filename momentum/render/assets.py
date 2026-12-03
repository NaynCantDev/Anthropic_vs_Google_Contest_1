"""Procedural art: fonts, glow sprites, noise textures and 3D-shaded ball skins.

Nothing is loaded from disk - every pixel is generated with numpy at start-up.
"""
from __future__ import annotations

import math

import numpy as np
import pygame

from .. import config

_display_ready = False


def mark_display_ready():
    global _display_ready
    _display_ready = True


def surf_from_rgba(arr: np.ndarray) -> pygame.Surface:
    """arr: (h, w, 4) uint8 -> per-pixel-alpha Surface."""
    h, w = arr.shape[:2]
    s = pygame.image.frombuffer(np.ascontiguousarray(arr).tobytes(), (w, h), "RGBA").copy()
    if _display_ready:
        s = s.convert_alpha()
    return s


def surf_from_rgb(arr: np.ndarray) -> pygame.Surface:
    h, w = arr.shape[:2]
    s = pygame.image.frombuffer(np.ascontiguousarray(arr).tobytes(), (w, h), "RGB").copy()
    if _display_ready:
        s = s.convert()
    return s


# --------------------------------------------------------------------------
# Fonts & text
# --------------------------------------------------------------------------
class Fonts:
    def __init__(self):
        self._cache = {}
        self._text = {}
        self.main = None
        self.mono = None
        for name in config.FONT_CANDIDATES:
            path = pygame.font.match_font(name)
            if path:
                self.main = path
                break
        for name in config.MONO_CANDIDATES:
            path = pygame.font.match_font(name)
            if path:
                self.mono = path
                break

    def get(self, size, bold=False, mono=False):
        key = (size, bold, mono)
        f = self._cache.get(key)
        if f is None:
            path = self.mono if mono else self.main
            try:
                f = pygame.font.Font(path, size)
            except Exception:
                f = pygame.font.Font(None, int(size * 1.3))
            if bold:
                f.set_bold(True)
            self._cache[key] = f
        return f

    def render(self, text, size, color=(255, 255, 255), bold=False, mono=False):
        key = (text, size, color, bold, mono)
        s = self._text.get(key)
        if s is None:
            if len(self._text) > 900:
                self._text.clear()
            s = self.get(size, bold, mono).render(str(text), True, color)
            self._text[key] = s
        return s


# --------------------------------------------------------------------------
# Glow sprites (additive light)
# --------------------------------------------------------------------------
_glow_base = None
_glow_cache = {}


def _make_glow_base(size=128):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2
    d = np.sqrt((x - c) ** 2 + (y - c) ** 2) / c
    f = np.clip(1.0 - d, 0, 1)
    return (f ** 2.2) * 0.85 + (np.clip(1 - d * 2.2, 0, 1) ** 2) * 0.15


def glow(radius, color, intensity=1.0):
    """Additive glow sprite (RGB, black = transparent under BLEND_ADD)."""
    global _glow_base
    radius = max(2, int(radius))
    key = (radius, color, round(intensity, 2))
    s = _glow_cache.get(key)
    if s is not None:
        return s
    if _glow_base is None:
        _glow_base = _make_glow_base()
    size = radius * 2
    base = _glow_base
    # resample base to size
    idx = (np.arange(size) * (base.shape[0] / size)).astype(int)
    f = base[idx][:, idx] * intensity
    arr = np.zeros((size, size, 3), np.float32)
    for i in range(3):
        arr[..., i] = f * color[i]
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    s = surf_from_rgb(arr)
    if len(_glow_cache) > 600:
        _glow_cache.clear()
    _glow_cache[key] = s
    return s


def blit_glow(target, x, y, radius, color, intensity=1.0):
    g = glow(radius, color, intensity)
    target.blit(g, (int(x) - g.get_width() // 2, int(y) - g.get_height() // 2),
                special_flags=pygame.BLEND_ADD)


# --------------------------------------------------------------------------
# Noise
# --------------------------------------------------------------------------
def tileable_noise(size=256, octaves=5, seed=1, base_cells=4):
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size), np.float32)
    amp, total = 1.0, 0.0
    cells = base_cells
    for _ in range(octaves):
        grid = rng.random((cells, cells)).astype(np.float32)
        coords = np.arange(size) * cells / size
        i0 = np.floor(coords).astype(int)
        t = coords - i0
        t = t * t * (3 - 2 * t)
        i1 = (i0 + 1) % cells
        i0 = i0 % cells
        rows0 = grid[i0]           # (size, cells)
        rows1 = grid[i1]
        a = rows0[:, i0] * (1 - t)[None, :] + rows0[:, i1] * t[None, :]
        b = rows1[:, i0] * (1 - t)[None, :] + rows1[:, i1] * t[None, :]
        layer = a * (1 - t)[:, None] + b * t[:, None]
        out += layer * amp
        total += amp
        amp *= 0.5
        cells *= 2
    return out / total


_noise_surf = {}


def noise_texture(size=256, lo=200, hi=255, seed=3, octaves=5, base_cells=4):
    key = (size, lo, hi, seed, octaves, base_cells)
    s = _noise_surf.get(key)
    if s is None:
        n = tileable_noise(size, octaves, seed, base_cells)
        n = (n - n.min()) / max(1e-6, n.max() - n.min())
        v = (lo + (hi - lo) * n).astype(np.uint8)
        arr = np.dstack([v, v, v])
        s = surf_from_rgb(arr)
        _noise_surf[key] = s
    return s


# --------------------------------------------------------------------------
# Gradients & vignette
# --------------------------------------------------------------------------
def vertical_gradient(w, h, stops):
    """stops: list of (pos 0..1, (r,g,b))"""
    ys = np.linspace(0, 1, h, dtype=np.float32)
    col = np.zeros((h, 3), np.float32)
    for c in range(3):
        col[:, c] = np.interp(ys, [p for p, _ in stops], [rgb[c] for _, rgb in stops])
    arr = np.repeat(col[:, None, :], w, axis=1)
    return surf_from_rgb(np.clip(arr, 0, 255).astype(np.uint8))


def vignette(w, h, strength=0.55, color=(0, 0, 0)):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (x - w / 2) / (w / 2)
    ny = (y - h / 2) / (h / 2)
    d = np.sqrt(nx * nx * 0.85 + ny * ny * 1.1)
    a = np.clip((d - 0.55) / 0.9, 0, 1) ** 1.6 * 255 * strength
    arr = np.zeros((h, w, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = color
    arr[..., 3] = a.astype(np.uint8)
    return surf_from_rgba(arr)


# --------------------------------------------------------------------------
# Ball skins: true per-pixel sphere shading, pattern rotates with the ball.
# --------------------------------------------------------------------------
def _norm(v):
    v = np.asarray(v, np.float32)
    return v / np.linalg.norm(v)


class BallSkin:
    def __init__(self, material, radius=20, frames=96, env=None, ss=3):
        self.material = material
        self.radius = radius
        self.size = int(radius * 2 + 4)
        self.nframes = frames
        self.env = env or dict(sky=(120, 160, 230), ground=(30, 34, 52), horizon=(230, 240, 255))
        self.frames = self._build(ss)

    def frame(self, angle):
        i = int(round(angle / math.tau * self.nframes)) % self.nframes
        return self.frames[i]

    # -- generation -----------------------------------------------------------
    def _build(self, ss):
        S = self.size * ss
        r = self.radius * ss
        c = (S - 1) / 2.0
        yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
        x = (xx - c) / r
        y = (yy - c) / r
        d2 = x * x + y * y
        inside = d2 <= 1.0
        # analytic edge coverage at supersample level
        dist = np.sqrt(d2) * r
        cover = np.clip(r - dist + 0.5, 0, 1)
        z = np.sqrt(np.clip(1.0 - d2, 0, 1))
        L = _norm((-0.45, -0.68, 0.6))
        H = _norm(L + np.array((0, 0, 1), np.float32))
        ndl = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
        ndh = np.clip(x * H[0] + y * H[1] + z * H[2], 0, 1)
        rim = (1.0 - z) ** 2.6
        mat = self.material
        # lighting does not rotate with the ball: precompute it once
        d3 = ndl[..., None]
        if mat == "steel":
            shade = 0.62 + 0.5 * d3
            add = (ndh ** 90)[..., None] * 255 * 1.4 + (ndh ** 12)[..., None] * 60 +                 rim[..., None] * np.array((150, 180, 230)) * 0.35
        elif mat == "gel":
            shade = 0.55 + 0.6 * d3
            add = (ndh ** 70)[..., None] * 255 * 1.3 + (ndh ** 10)[..., None] * 40 +                 rim[..., None] * np.array((190, 255, 200)) * 0.55
        elif mat == "beach":
            shade = 0.42 + 0.72 * d3
            add = (ndh ** 40)[..., None] * 255 * 0.75 + rim[..., None] * np.array((255, 240, 200)) * 0.25
        else:
            shade = 0.34 + 0.8 * d3
            add = (ndh ** 55)[..., None] * 255 * 0.95 + (ndh ** 8)[..., None] * 25 +                 rim[..., None] * np.array((255, 160, 180)) * 0.3
        shade = shade.astype(np.float32)
        add = add.astype(np.float32)
        frames = []
        for k in range(self.nframes):
            th = math.tau * k / self.nframes
            ct, st = math.cos(th), math.sin(th)
            lx = x * ct + y * st
            ly = -x * st + y * ct
            rgb, alpha, emissive = self._albedo(mat, lx, ly, z, x, y)
            col = rgb * shade + add
            col += emissive
            a = alpha * cover * inside
            col = np.clip(col, 0, 255)
            # premultiplied box downsample
            pm = col * a[..., None]
            h = S // ss
            pm = pm.reshape(h, ss, h, ss, 3).mean(axis=(1, 3))
            am = a.reshape(h, ss, h, ss).mean(axis=(1, 3))
            rgb_out = pm / np.maximum(am[..., None], 1e-5)
            out = np.zeros((h, h, 4), np.uint8)
            out[..., :3] = np.clip(rgb_out, 0, 255).astype(np.uint8)
            out[..., 3] = np.clip(am * 255, 0, 255).astype(np.uint8)
            frames.append(surf_from_rgba(out))
        return frames

    def _albedo(self, mat, lx, ly, z, sx, sy):
        shp = lx.shape
        one = np.ones(shp, np.float32)
        emissive = 0.0
        if mat == "rubber":
            base = np.array((226, 40, 66), np.float32)
            rgb = np.empty(shp + (3,), np.float32)
            rgb[:] = base
            a = _norm((0.92, 0.18, 0.34))
            band = np.abs(lx * a[0] + ly * a[1] + z * a[2])
            rgb[band < 0.2] = (28, 30, 52)
            rgb[band < 0.165] = (250, 244, 232)
            b = _norm((-0.25, 0.9, 0.36))
            pin = np.abs(lx * b[0] + ly * b[1] + z * b[2])
            m = (pin < 0.055) & (band >= 0.2)
            rgb[m] = (255, 196, 64)
            # small emblem dot
            e = (lx - 0.38) ** 2 + (ly + 0.42) ** 2 < 0.018
            rgb[e & (band >= 0.2)] = (255, 236, 200)
            return rgb, one, emissive
        if mat == "steel":
            # reflection of the environment (does not rotate with the ball)
            ry = 2 * z * sy
            rx = 2 * z * sx
            sky = np.array(self.env["sky"], np.float32)
            ground = np.array(self.env["ground"], np.float32)
            hor = np.array(self.env["horizon"], np.float32)
            t = np.clip(-ry * 1.3, 0, 1)[..., None]
            up = hor * (1 - t) + sky * t
            g = np.clip(ry * 1.6, 0, 1)[..., None]
            down = hor * 0.55 * (1 - g) + ground * g
            rgb = np.where((ry < 0)[..., None], up, down)
            rgb = rgb * (0.88 + 0.12 * np.cos(rx * 3.0))[..., None]
            # engraved grooves rotate with the ball
            a = _norm((1.0, 0.0, 0.42))
            band = np.abs(lx * a[0] + ly * a[1] + z * a[2])
            groove = (band < 0.05)
            rgb[groove] *= 0.45
            b = _norm((0.0, 1.0, 0.42))
            band2 = np.abs(lx * b[0] + ly * b[1] + z * b[2])
            rgb[(band2 < 0.035)] *= 0.55
            rivet = (lx - 0.45) ** 2 + (ly - 0.45) ** 2 < 0.012
            rgb[rivet] = rgb[rivet] * 0.5 + 60
            return rgb, one, emissive
        if mat == "beach":
            cols = np.array([(240, 66, 74), (252, 250, 244), (52, 128, 238),
                             (255, 208, 56), (252, 250, 244), (64, 196, 118)], np.float32)
            ang = np.arctan2(ly, lx)
            idx = ((ang + math.pi) / math.tau * 6).astype(int) % 6
            rgb = cols[idx]
            rr = lx * lx + ly * ly
            rgb[rr < 0.05] = (252, 250, 244)
            ring = (rr >= 0.05) & (rr < 0.075)
            rgb[ring] = (220, 220, 214)
            return rgb, one, emissive
        # gel
        base = np.array((90, 230, 110), np.float32)
        rr = lx * lx + ly * ly
        core = np.clip(1.0 - rr, 0, 1)[..., None]
        rgb = base * (0.75 + 0.25 * core) + np.array((10, 40, 20)) * core
        alpha = 0.78 + 0.2 * (1 - z)
        for bx, by, br in ((0.35, -0.2, 0.11), (-0.3, 0.35, 0.08), (0.1, 0.5, 0.06),
                           (-0.45, -0.3, 0.05), (0.5, 0.35, 0.045)):
            dd = (lx - bx) ** 2 + (ly - by) ** 2
            bub = dd < br * br
            rgb[bub] = rgb[bub] * 0.55 + np.array((120, 255, 160)) * 0.45
            hl = ((lx - bx + br * 0.35) ** 2 + (ly - by + br * 0.35) ** 2) < (br * 0.35) ** 2
            rgb[hl] = (230, 255, 236)
        return rgb, alpha.astype(np.float32), emissive


_skins = {}


def ball_skin(material, radius=20, env=None, env_key=None, frames=96):
    key = (material, int(radius), env_key if material == "steel" else None)
    s = _skins.get(key)
    if s is None:
        n = frames if int(radius) == 20 else 48
        s = BallSkin(material, int(radius), frames=n, env=env, ss=3 if radius <= 24 else 2)
        _skins[key] = s
    return s


def draw_ball(target, skin, sx, sy, angle, squash=0.0, snx=0.0, sny=-1.0, stretch=0.0,
              svx=0.0, svy=0.0):
    """Blit a rotating ball with optional squash (along contact normal) or
    stretch (along velocity)."""
    img = skin.frame(angle)
    if abs(squash) > 0.012:
        ang = math.degrees(math.atan2(sny, snx))
        k_n = 1.0 - squash
        k_t = 1.0 / max(0.55, k_n) ** 0.5
        rot = pygame.transform.rotate(img, ang)
        w, h = rot.get_size()
        rot = pygame.transform.smoothscale(rot, (max(2, int(w * k_n)), max(2, int(h * k_t))))
        img = pygame.transform.rotate(rot, -ang)
        # keep the flattened side pinned to the surface
        off = skin.radius * squash
        sx -= snx * off
        sy -= sny * off
    elif stretch > 0.02:
        ang = math.degrees(math.atan2(svy, svx))
        rot = pygame.transform.rotate(img, ang)
        w, h = rot.get_size()
        rot = pygame.transform.smoothscale(rot, (int(w * (1 + stretch)), max(2, int(h / (1 + stretch * 0.6)))))
        img = pygame.transform.rotate(rot, -ang)
    target.blit(img, (int(sx - img.get_width() / 2), int(sy - img.get_height() / 2)))
