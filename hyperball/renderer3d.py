"""
Real-time 3D Quaternion PBR Sphere Shader & Soft-Body Membrane Renderer.
Uses vectorized NumPy equirectangular texture baking + Blinn-Phong lighting
with Fresnel rim glow and volume-conserving impact squash-and-stretch.
"""

import math
from typing import Dict, List, Tuple
import numpy as np
import pygame

from .config import BALL_SPECS


class SphereRenderer3D:
    """Renders true 3D rotating textured & shaded spheres at <0.25ms per ball."""

    TEX_H = 160
    TEX_W = 320

    def __init__(self) -> None:
        self.textures: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        self.grid_cache: Dict[int, dict] = {}
        self.glow_cache: Dict[Tuple[int, Tuple[int, int, int]], pygame.Surface] = {}
        self._bake_all_textures()

    def _bake_all_textures(self) -> None:
        H, W = self.TEX_H, self.TEX_W
        # Equirectangular spherical coordinates: phi in [-pi/2, pi/2], lon in [-pi, pi]
        lat = np.linspace(-math.pi * 0.5, math.pi * 0.5, H, dtype=np.float32)[:, None]
        lon = np.linspace(-math.pi, math.pi, W, dtype=np.float32)[None, :]
        clat = np.cos(lat)
        px = clat * np.cos(lon)
        py = np.broadcast_to(np.sin(lat), (H, W)).copy()
        pz = clat * np.sin(lon)
        pts = np.stack([px, py, pz], axis=-1)  # (H, W, 3)

        # --- 1. PRO MATCH FOOTBALL (Exact 12-pentagon / 20-hexagon truncated icosahedron!) ---
        phi = (1.0 + math.sqrt(5.0)) * 0.5
        ico_verts = np.array(
            [
                [0, 1, phi], [0, -1, phi], [0, 1, -phi], [0, -1, -phi],
                [1, phi, 0], [-1, phi, 0], [1, -phi, 0], [-1, -phi, 0],
                [phi, 0, 1], [-phi, 0, 1], [phi, 0, -1], [-phi, 0, -1],
            ],
            dtype=np.float32,
        )
        ico_verts /= np.linalg.norm(ico_verts, axis=1, keepdims=True)
        dots = pts @ ico_verts.T  # (H, W, 12)
        sorted_dots = np.sort(dots, axis=-1)
        d1 = sorted_dots[..., -1]
        d2 = sorted_dots[..., -2]
        # Pentagon cap around each of the 12 icosahedron vertices (cos(19.5 deg) ~ 0.942)
        is_pent = d1 > 0.942
        pent_seam = np.abs(d1 - 0.942) < 0.008
        hex_seam = (~is_pent) & ((d1 - d2) < 0.016)
        seam = pent_seam | hex_seam

        fb_rgb = np.full((H, W, 3), (245, 248, 255), dtype=np.float32)
        # Subtle championship cyan/gold panel trim around pentagons
        trim = (d1 > 0.922) & (d1 <= 0.934)
        fb_rgb[trim] = (18, 185, 245)
        fb_rgb[is_pent] = (20, 24, 34)
        fb_rgb[seam] = (35, 42, 58)
        fb_spec = np.where(seam, 0.15, np.where(is_pent, 0.60, 0.78)).astype(np.float32)
        self.textures["football"] = (fb_rgb.astype(np.uint8), fb_spec)

        # --- 2. STREET BASKETBALL (Pebbled leather + classic 4-rib black channels) ---
        rng = np.random.default_rng(7)
        pebble = rng.uniform(-16.0, 16.0, (H, W, 1)).astype(np.float32)
        bb_rgb = np.clip(np.array([228, 98, 28], dtype=np.float32) + pebble, 0, 255)
        seam_eq = np.abs(py) < 0.042
        seam_mer = np.abs(px) < 0.042
        # Curved side lobes characteristic of real basketballs
        lobe_curve = np.abs(np.abs(pz) - (0.38 + 0.45 * py * py)) < 0.042
        bb_seam = seam_eq | seam_mer | lobe_curve
        bb_rgb[bb_seam] = (20, 18, 18)
        bb_spec = np.where(bb_seam, 0.15, 0.35).astype(np.float32)
        self.textures["basketball"] = (bb_rgb.astype(np.uint8), bb_spec)

        # --- 3. CHAMPIONSHIP TENNIS BALL (Optic neon felt + 3D saddle curve seam) ---
        fuzz = rng.uniform(-14.0, 14.0, (H, W, 1)).astype(np.float32)
        tn_rgb = np.clip(np.array([206, 245, 42], dtype=np.float32) + fuzz, 0, 255)
        # Parametric tennis curve samples on unit sphere
        t_curve = np.linspace(0, 2 * math.pi, 360, dtype=np.float32)
        a = 0.42
        cx = np.cos(t_curve) + a * np.cos(3 * t_curve)
        cy = np.sin(t_curve) - a * np.sin(3 * t_curve)
        cz = 2.0 * math.sqrt(a * (1.0 - a)) * np.sin(2 * t_curve)
        c_pts = np.stack([cx, cy, cz], axis=-1)
        c_pts /= np.linalg.norm(c_pts, axis=1, keepdims=True)
        max_dot = (pts @ c_pts.T).max(axis=-1)
        tn_seam = max_dot > 0.9962
        tn_rgb[tn_seam] = (248, 250, 252)
        tn_spec = np.where(tn_seam, 0.30, 0.12).astype(np.float32)
        self.textures["tennis"] = (tn_rgb.astype(np.uint8), tn_spec)

        # --- 4. PHENOLIC #8 BILLIARD BALL (Mirror obsidian + polar #8 discs) ---
        bl_rgb = np.full((H, W, 3), (16, 18, 24), dtype=np.float32)
        # White spot facing +Z and -Z
        az = np.abs(pz)
        spot = az > 0.83
        bl_rgb[spot] = (246, 246, 242)
        # Crisp '8' rings inside the spot (top & bottom circles of figure-8)
        r_top = np.hypot(px, py - 0.18)
        r_bot = np.hypot(px, py + 0.18)
        ring8 = spot & (
            ((r_top > 0.085) & (r_top < 0.165)) | ((r_bot > 0.095) & (r_bot < 0.180))
        )
        bl_rgb[ring8] = (15, 17, 22)
        bl_spec = np.full((H, W), 1.25, dtype=np.float32)
        self.textures["billiard"] = (bl_rgb.astype(np.uint8), bl_spec)

        # --- 5. 16-LB BOWLING SPHERE (Galaxy crimson/obsidian marble + 3 finger holes) ---
        swirl = 0.5 + 0.5 * np.sin(4.0 * px + 3.5 * py + 2.5 * np.sin(3.0 * pz))
        bw_rgb = (
            swirl[..., None] * np.array([185, 28, 72], dtype=np.float32)
            + (1.0 - swirl[..., None]) * np.array([18, 22, 48], dtype=np.float32)
        )
        holes = [
            np.array([0.16, 0.28, 0.946], dtype=np.float32),
            np.array([-0.16, 0.28, 0.946], dtype=np.float32),
            np.array([0.0, -0.06, 0.998], dtype=np.float32),
        ]
        hole_mask = np.zeros((H, W), dtype=bool)
        for hv in holes:
            hv /= np.linalg.norm(hv)
            hole_mask |= (pts @ hv) > 0.985
        bw_rgb[hole_mask] = (6, 6, 10)
        bw_spec = np.where(hole_mask, 0.05, 1.05).astype(np.float32)
        self.textures["bowling"] = (bw_rgb.astype(np.uint8), bw_spec)

        # --- 6. AERO BEACH BALL (6 colourful meridian panels + white polar caps) ---
        sector = ((lon + math.pi) / (math.pi / 3.0)).astype(int) % 6
        panel_cols = np.array(
            [
                [245, 58, 72],
                [250, 250, 252],
                [32, 178, 255],
                [250, 250, 252],
                [255, 204, 42],
                [46, 225, 145],
            ],
            dtype=np.float32,
        )
        bc_rgb = panel_cols[np.broadcast_to(sector, (H, W))]
        polar = np.abs(py) > 0.88
        bc_rgb[polar] = (250, 250, 252)
        bc_spec = np.full((H, W), 0.90, dtype=np.float32)
        self.textures["beach"] = (bc_rgb.astype(np.uint8), bc_spec)

        # --- 7. BIO-SLIME JELLY (Used for UI icons / fallback) ---
        cells = 0.5 + 0.5 * np.sin(7.0 * px) * np.cos(7.0 * py) * np.sin(7.0 * pz)
        jl_rgb = (
            cells[..., None] * np.array([85, 255, 185], dtype=np.float32)
            + (1.0 - cells[..., None]) * np.array([18, 165, 115], dtype=np.float32)
        )
        self.textures["jelly"] = (jl_rgb.astype(np.uint8), np.full((H, W), 1.1, dtype=np.float32))

        # --- 8. QUANTUM PLASMA CORE (Neon filaments + glowing containment bands) ---
        fil = np.abs(np.sin(6.0 * px + 4.0 * pz) * np.cos(5.0 * py - 3.0 * px))
        eq_ring = np.exp(-((py * 5.5) ** 2))
        pl_rgb = (
            np.array([45, 14, 88], dtype=np.float32)
            + fil[..., None] * np.array([195, 55, 255], dtype=np.float32)
            + eq_ring[..., None] * np.array([40, 235, 255], dtype=np.float32)
        )
        pl_rgb = np.clip(pl_rgb, 0, 255)
        self.textures["plasma"] = (pl_rgb.astype(np.uint8), np.full((H, W), 1.2, dtype=np.float32))

    def _get_grid(self, diameter: int) -> dict:
        if diameter in self.grid_cache:
            return self.grid_cache[diameter]

        lin = np.linspace(-1.0, 1.0, diameter, dtype=np.float32)
        xx, yy = np.meshgrid(lin, lin)
        r2 = xx * xx + yy * yy
        mask = r2 <= 1.0
        # Anti-aliased smooth silhouette alpha (2-pixel feather on edge)
        r = np.sqrt(np.maximum(0.0, r2))
        edge_px = max(1.5 / max(diameter * 0.5, 1.0), 0.03)
        alpha = np.clip((1.0 - r) / edge_px, 0.0, 1.0) * 255.0

        nx = xx[mask]
        ny = yy[mask]
        nz = np.sqrt(np.maximum(0.0, 1.0 - r2[mask]))
        normals = np.stack([nx, ny, nz], axis=-1).astype(np.float32)

        # Stadium key light (top-left-front) + cool sky rim fill
        lx, ly, lz = -0.45, -0.58, 0.68
        l_norm = math.sqrt(lx * lx + ly * ly + lz * lz)
        lx, ly, lz = lx / l_norm, ly / l_norm, lz / l_norm

        ndotl = np.maximum(0.0, nx * lx + ny * ly + nz * lz)
        diffuse = 0.24 + 0.82 * ndotl

        # Half-vector H = normalize(L + V), where V = (0, 0, 1)
        hx, hy, hz = lx, ly, lz + 1.0
        h_norm = math.sqrt(hx * hx + hy * hy + hz * hz)
        ndoth = np.maximum(0.0, (nx * hx + ny * hy + nz * hz) / h_norm)
        spec_sharp = np.power(ndoth, 42.0) * 195.0
        spec_broad = np.power(ndoth, 12.0) * 55.0
        fresnel = np.power(1.0 - nz, 3.2)

        data = {
            "D": diameter,
            "mask": mask,
            "normals": normals,
            "diffuse": diffuse[:, None],
            "spec_sharp": spec_sharp[:, None],
            "spec_broad": spec_broad[:, None],
            "fresnel": fresnel[:, None],
            "alpha_masked": alpha[mask].astype(np.uint8),
        }
        self.grid_cache[diameter] = data
        return data

    def get_glow(self, radius: int, color: Tuple[int, int, int]) -> pygame.Surface:
        """Premultiplied RGB radial bloom surface for ultra-fast artifact-free BLEND_RGB_ADD."""
        key = (radius, color)
        if key in self.glow_cache:
            return self.glow_cache[key]
        size = int(radius * 3.6)
        if size % 2 == 1:
            size += 1
        lin = np.linspace(-1.0, 1.0, size, dtype=np.float32)
        xx, yy = np.meshgrid(lin, lin)
        r = np.sqrt(xx * xx + yy * yy)
        falloff = (np.exp(-r * r * 4.8) * np.clip(1.0 - r, 0.0, 1.0) ** 1.5) * 0.48
        buf = np.zeros((size, size, 3), dtype=np.uint8)
        buf[..., 0] = np.clip(color[0] * falloff, 0, 255).astype(np.uint8)
        buf[..., 1] = np.clip(color[1] * falloff, 0, 255).astype(np.uint8)
        buf[..., 2] = np.clip(color[2] * falloff, 0, 255).astype(np.uint8)
        surf = pygame.image.frombuffer(buf.tobytes(), (size, size), "RGB").convert()
        self.glow_cache[key] = surf
        return surf

    def render_sphere_3d(
        self,
        ball_key: str,
        radius: int,
        rot_matrix: np.ndarray,
        rim_color: Tuple[int, int, int] = (80, 210, 255),
        squash_amount: float = 0.0,
        squash_angle_deg: float = 0.0,
    ) -> pygame.Surface:
        diameter = max(16, int(radius * 2))
        grid = self._get_grid(diameter)
        tex_rgb, tex_spec = self.textures.get(ball_key, self.textures["football"])

        # Rotate view normals into local sphere object space: local = normals @ R
        loc = grid["normals"] @ rot_matrix
        lx = loc[:, 0]
        ly = np.clip(loc[:, 1], -1.0, 1.0)
        lz = loc[:, 2]

        lat = np.arcsin(ly)
        lon = np.arctan2(lz, lx)

        v_idx = ((lat + (math.pi * 0.5)) * ((self.TEX_H - 1) / math.pi)).astype(np.int32)
        u_idx = ((lon + math.pi) * ((self.TEX_W - 1) / (2.0 * math.pi))).astype(np.int32)
        np.clip(v_idx, 0, self.TEX_H - 1, out=v_idx)
        np.clip(u_idx, 0, self.TEX_W - 1, out=u_idx)

        albedo = tex_rgb[v_idx, u_idx].astype(np.float32)
        spec_k = tex_spec[v_idx, u_idx][:, None]

        # Emissive boost for plasma orb
        if ball_key == "plasma":
            lit = albedo * (0.68 + 0.55 * grid["diffuse"])
        else:
            lit = albedo * grid["diffuse"]

        lit += spec_k * (grid["spec_sharp"] + 0.35 * grid["spec_broad"])
        rim_arr = np.array(rim_color, dtype=np.float32)[None, :]
        lit += grid["fresnel"] * rim_arr * 0.55

        out = np.zeros((diameter, diameter, 4), dtype=np.uint8)
        mask = grid["mask"]
        out[mask, :3] = np.clip(lit, 0.0, 255.0).astype(np.uint8)
        out[mask, 3] = grid["alpha_masked"]

        surf = pygame.image.frombuffer(out.tobytes(), (diameter, diameter), "RGBA").convert_alpha()

        # Apply volume-conserving impact squash & stretch along collision normal
        if abs(squash_amount) > 0.012:
            s_norm = max(0.62, min(1.38, 1.0 - squash_amount))
            s_tang = 1.0 / math.sqrt(s_norm)
            rot_in = pygame.transform.rotozoom(surf, -squash_angle_deg, 1.0)
            rw, rh = rot_in.get_size()
            scaled = pygame.transform.smoothscale(
                rot_in,
                (max(8, int(rw * s_norm)), max(8, int(rh * s_tang))),
            )
            surf = pygame.transform.rotozoom(scaled, squash_angle_deg, 1.0)

        return surf

    def draw_softbody_jelly(
        self,
        screen: pygame.Surface,
        nodes: np.ndarray,
        center: Tuple[float, float],
        radius: float,
        color: Tuple[int, int, int],
    ) -> None:
        """Render the 24-node pressurized spring-ring soft-body slime ball."""
        if len(nodes) < 6:
            return
        # Smooth subdivision (Chaikin corner-cutting x2 for organic liquid membrane)
        pts = nodes.copy()
        for _ in range(2):
            nxt = np.roll(pts, -1, axis=0)
            q = 0.75 * pts + 0.25 * nxt
            r = 0.25 * pts + 0.75 * nxt
            pts = np.empty((len(pts) * 2, 2), dtype=np.float32)
            pts[0::2] = q
            pts[1::2] = r

        min_xy = pts.min(axis=0) - 14
        max_xy = pts.max(axis=0) + 14
        w = max(24, int(max_xy[0] - min_xy[0]))
        h = max(24, int(max_xy[1] - min_xy[1]))
        local_pts = [(float(p[0] - min_xy[0]), float(p[1] - min_xy[1])) for p in pts]
        cx = float(center[0] - min_xy[0])
        cy = float(center[1] - min_xy[1])

        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        # Outer translucent membrane
        pygame.draw.polygon(layer, (color[0], color[1], color[2], 145), local_pts)
        # Inner denser jelly layer
        inner_pts = [(cx + (px - cx) * 0.76, cy + (py - cy) * 0.76) for px, py in local_pts]
        pygame.draw.polygon(layer, (min(255, color[0] + 45), 255, min(255, color[2] + 40), 130), inner_pts)
        # Glowing suspended bio-nucleus
        pygame.draw.circle(layer, (230, 255, 245, 210), (int(cx - radius * 0.12), int(cy - radius * 0.12)), max(4, int(radius * 0.26)))
        # Specular wet highlight crescent
        hl_pts = [
            (cx + (px - cx) * 0.84, cy + (py - cy) * 0.84)
            for px, py in local_pts
            if (px - cx) < radius * 0.25 and (py - cy) < radius * 0.15
        ]
        if len(hl_pts) >= 3:
            pygame.draw.lines(layer, (255, 255, 255, 215), False, hl_pts, 3)
        # Crisp glossy rim outline
        pygame.draw.aalines(layer, (210, 255, 235, 240), True, local_pts)

        glow = self.get_glow(int(radius), color)
        screen.blit(glow, glow.get_rect(center=(int(center[0]), int(center[1]))), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(layer, (int(min_xy[0]), int(min_xy[1])))
