"""
Global configuration, physical constants, ball material specifications,
environment presets, color palettes, and bilingual localization (VN / EN).
"""

from dataclasses import dataclass
from typing import Dict, Tuple

# Display & Simulation Timing
SCREEN_W = 1366
SCREEN_H = 768
TARGET_FPS = 60
PHYSICS_SUBSTEPS = 8
PIXELS_PER_METER = 85.0  # 85 px = 1.0 meter in physical simulation space

# Aesthetic AAA Palette (Cyber-Stadium Dark Glassmorphism)
COL_BG_TOP = (8, 12, 24)
COL_BG_BOT = (16, 24, 44)
COL_ACCENT = (0, 228, 255)
COL_ACCENT_ALT = (255, 70, 140)
COL_GOLD = (255, 206, 68)
COL_EMERALD = (46, 235, 155)
COL_DANGER = (255, 62, 85)
COL_TEXT = (240, 246, 255)
COL_TEXT_DIM = (148, 166, 196)
COL_PANEL = (14, 20, 36, 210)
COL_PANEL_BORDER = (64, 110, 175, 150)


@dataclass(frozen=True)
class BallSpec:
    key: str
    name_vn: str
    name_en: str
    desc_vn: str
    desc_en: str
    mass: float            # kg
    radius: int            # pixels
    restitution: float     # COR (e)
    friction: float        # Coulomb surface grip (mu)
    drag_coeff: float      # Aerodynamic drag Cd
    magnus_coeff: float    # Spin-lift curve factor
    softness: float        # Squash-and-stretch factor (0.0 stiff -> 1.0 squishy)
    is_softbody: bool      # True uses 24-node pressurized spring-ring physics
    glow_color: Tuple[int, int, int]
    trail_color: Tuple[int, int, int]
    pitch_mult: float      # Audio resonance frequency multiplier


BALL_SPECS: Dict[str, BallSpec] = {
    "football": BallSpec(
        key="football",
        name_vn="Bóng Đá Pro Match",
        name_en="Pro Match Football",
        desc_vn="Chuẩn FIFA 430g — Độ xoáy Magnus cực đại, sút phạt vòng cung hoàn hảo.",
        desc_en="430g match sphere — High Magnus curve lift for banana free-kicks.",
        mass=0.43,
        radius=25,
        restitution=0.82,
        friction=0.62,
        drag_coeff=0.24,
        magnus_coeff=0.00058,
        softness=0.45,
        is_softbody=False,
        glow_color=(70, 200, 255),
        trail_color=(0, 215, 255),
        pitch_mult=1.0,
    ),
    "basketball": BallSpec(
        key="basketball",
        name_vn="Bóng Rổ Street Pro",
        name_en="Street Basketball",
        desc_vn="Da sần 620g — Độ nảy cao, ma sát bám sàn cực mạnh, ăn xoáy ngược cực gắt.",
        desc_en="620g pebbled rubber — High bounce & intense surface spin bite.",
        mass=0.62,
        radius=27,
        restitution=0.87,
        friction=0.85,
        drag_coeff=0.26,
        magnus_coeff=0.00048,
        softness=0.40,
        is_softbody=False,
        glow_color=(255, 130, 40),
        trail_color=(255, 145, 50),
        pitch_mult=0.92,
    ),
    "tennis": BallSpec(
        key="tennis",
        name_vn="Bóng Tennis Grand Slam",
        name_en="Championship Tennis",
        desc_vn="Nỉ siêu nhẹ 58g — Cản gió lớn, cú đánh Topspin cắm xuống cực nhanh.",
        desc_en="58g fuzzy felt — Agile light sphere with wicked topspin dip.",
        mass=0.058,
        radius=17,
        restitution=0.79,
        friction=0.75,
        drag_coeff=0.52,
        magnus_coeff=0.00085,
        softness=0.52,
        is_softbody=False,
        glow_color=(200, 255, 50),
        trail_color=(210, 255, 65),
        pitch_mult=1.45,
    ),
    "billiard": BallSpec(
        key="billiard",
        name_vn="Bi-a Số 8 Phenolic",
        name_en="Phenolic #8 Billiard",
        desc_vn="Nhựa đặc 170g — Cứng tuyệt đối, truyền động lượng đàn hồi sắc lẹm.",
        desc_en="170g glossy resin — Ultra-crisp elastic collisions & low air drag.",
        mass=0.17,
        radius=19,
        restitution=0.93,
        friction=0.28,
        drag_coeff=0.12,
        magnus_coeff=0.00022,
        softness=0.08,
        is_softbody=False,
        glow_color=(180, 195, 255),
        trail_color=(220, 230, 255),
        pitch_mult=1.85,
    ),
    "bowling": BallSpec(
        key="bowling",
        name_vn="Bowling Hạng Nặng 7.2kg",
        name_en="16-lb Bowling Sphere",
        desc_vn="Quái vật 7.26kg — Xuyên phá mọi lớp kính cường lực, chìm sâu dưới nước.",
        desc_en="7.26kg juggernaut — Crushes tempered glass effortlessly & sinks fast.",
        mass=7.26,
        radius=30,
        restitution=0.42,
        friction=0.45,
        drag_coeff=0.08,
        magnus_coeff=0.00012,
        softness=0.04,
        is_softbody=False,
        glow_color=(255, 70, 110),
        trail_color=(255, 80, 120),
        pitch_mult=0.52,
    ),
    "beach": BallSpec(
        key="beach",
        name_vn="Bóng Bãi Biển Khí Động",
        name_en="Aero Beach Sphere",
        desc_vn="Siêu nhẹ 35g — Lơ lửng theo gió, nổi vọt cực mạnh khi chạm mặt nước.",
        desc_en="35g inflatable — Floats on gusts & launches skyward out of water.",
        mass=0.035,
        radius=31,
        restitution=0.86,
        friction=0.55,
        drag_coeff=0.95,
        magnus_coeff=0.00125,
        softness=0.72,
        is_softbody=False,
        glow_color=(255, 220, 90),
        trail_color=(255, 195, 110),
        pitch_mult=1.22,
    ),
    "jelly": BallSpec(
        key="jelly",
        name_vn="Bóng Thạch Mềm Soft-Body",
        name_en="Bio-Slime Soft-Body",
        desc_vn="Hệ 24 điểm lò xo áp suất khí thực — Biến dạng nhũn nhặn khi va đập!",
        desc_en="True 24-node pressurized spring mesh — Squishes, wobbles & oozes!",
        mass=0.48,
        radius=28,
        restitution=0.76,
        friction=0.78,
        drag_coeff=0.30,
        magnus_coeff=0.00042,
        softness=1.00,
        is_softbody=True,
        glow_color=(50, 255, 165),
        trail_color=(60, 255, 180),
        pitch_mult=0.78,
    ),
    "plasma": BallSpec(
        key="plasma",
        name_vn="Lõi Năng Lượng Plasma",
        name_en="Quantum Plasma Core",
        desc_vn="Siêu cầu phản trọng lực nhẹ — Phát sáng động, vận tốc siêu thanh.",
        desc_en="High-energy fusion orb — Low drag, intense restitution & neon wake.",
        mass=0.28,
        radius=23,
        restitution=0.96,
        friction=0.50,
        drag_coeff=0.10,
        magnus_coeff=0.00072,
        softness=0.35,
        is_softbody=False,
        glow_color=(210, 80, 255),
        trail_color=(230, 95, 255),
        pitch_mult=1.35,
    ),
}

BALL_ORDER = [
    "football",
    "basketball",
    "tennis",
    "billiard",
    "bowling",
    "beach",
    "jelly",
    "plasma",
]


@dataclass(frozen=True)
class EnvPreset:
    key: str
    name_vn: str
    name_en: str
    gravity: float      # m/s^2
    air_density: float  # kg/m^3
    sky_top: Tuple[int, int, int]
    sky_bot: Tuple[int, int, int]


ENV_PRESETS = [
    EnvPreset("earth", "Trái Đất (9.81 m/s²)", "Earth (9.81 m/s²)", 9.81, 1.225, (9, 14, 28), (18, 30, 54)),
    EnvPreset("moon", "Mặt Trăng (1.62 m/s²)", "Moon (1.62 m/s²)", 1.62, 0.02, (6, 8, 16), (22, 24, 36)),
    EnvPreset("mars", "Sao Hỏa (3.72 m/s²)", "Mars (3.72 m/s²)", 3.72, 0.18, (28, 12, 14), (58, 26, 20)),
    EnvPreset("jupiter", "Sao Mộc (24.79 m/s²)", "Jupiter (24.79 m/s²)", 24.79, 2.40, (24, 18, 32), (56, 36, 48)),
    EnvPreset("zerog", "Zero-G (0 m/s²)", "Zero-G Orbit (0 m/s²)", 0.0, 0.05, (4, 8, 20), (10, 20, 42)),
]


STRINGS = {
    "VN": {
        "subtitle": "SIÊU MÔ PHỎNG VẬT LÝ ĐỘNG LỰC HỌC THẾ HỆ MỚI",
        "mode_campaign": "CHIẾN DỊCH ODYSSEY",
        "mode_campaign_sub": "8 màn chơi giải đố & kỹ thuật vật lý chuẩn GOTY",
        "mode_stadium": "SÂN VẬN ĐỘNG EA ARENA",
        "mode_stadium_sub": "Sút phạt hàng rào xoáy Magnus, lưới vải Verlet & Replay chậm",
        "mode_sandbox": "PHÒNG THÍ NGHIỆM VẬT LÝ",
        "mode_sandbox_sub": "Tự do dựng cảnh, đo sóng năng lượng, 8 chất liệu bóng & hành tinh",
        "mode_survival": "LÒ PHẢN ỨNG VÔ TẬN",
        "mode_survival_sub": "Arcade tốc độ cao: Bullet-Time liên hoàn phá kính săn kỷ lục",
        "controls_hint": "Kéo Chuột Trái: Sút/Bắn | Chuột Phải: Bullet-Time | A/D/W: Lăn & Nhảy | Q/E/Lăn Chuột: Xoáy | 1-8: Đổi Bóng | R: Đặt Lại | F: Xem Replay | Tab: Đồ Thị Vật Lý",
        "spin_pad": "ĐIỂM CHẠM XOÁY 3D",
        "telemetry": "ĐỒ THỊ ĐỘNG LỰC HỌC THỜI GIAN THỰC",
        "goal": "VÀOOOOO!! SIÊU PHẨM!",
        "stage_clear": "HOÀN THÀNH MÀN CHƠI!",
        "next_stage": "Màn Tiếp Theo [Enter / Space]",
        "retry": "Chơi Lại [R]",
        "menu": "Về Menu [Esc]",
        "replay_active": "[REC] PHÁT LẠI CHẬM 0.45x (NHẤN F HOẶC SPACE ĐỂ THOÁT)",
        "press_replay": "Nhấn [F] để xem Pha Quay Chậm!",
    },
    "EN": {
        "subtitle": "NEXT-GEN KINETIC & AERODYNAMIC SPHERE SIMULATION",
        "mode_campaign": "ODYSSEY CAMPAIGN",
        "mode_campaign_sub": "8 handcrafted physics trials & kinetic spectacles",
        "mode_stadium": "EA FREE-KICK ARENA",
        "mode_stadium_sub": "Magnus curve shots, Verlet goal net, defender wall & slow-mo replay",
        "mode_sandbox": "PRO PHYSICS LAB",
        "mode_sandbox_sub": "Spawn objects, live energy oscilloscopes, 8 balls & planet gravity",
        "mode_survival": "REACTOR OVERDRIVE",
        "mode_survival_sub": "High-octane Bullet-Time glass-shattering combo survival",
        "controls_hint": "Left-Drag: Flick/Shoot | Right-Click: Bullet-Time | A/D/W: Roll & Hop | Q/E/Wheel: Spin | 1-8: Ball Type | R: Reset | F: Instant Replay | Tab: Telemetry",
        "spin_pad": "3D SPIN STRIKE PAD",
        "telemetry": "LIVE KINETIC TELEMETRY",
        "goal": "GOOOOOAL!! TOP BIN SCREAMER!",
        "stage_clear": "TRIAL COMPLETE!",
        "next_stage": "Next Stage [Enter / Space]",
        "retry": "Retry [R]",
        "menu": "Main Menu [Esc]",
        "replay_active": "[REC] INSTANT REPLAY 0.45x (PRESS F OR SPACE TO EXIT)",
        "press_replay": "Press [F] for Instant Action Replay!",
    },
}
