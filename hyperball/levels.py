"""
Handcrafted Campaign Trials, EA Free-Kick Stadium Challenges,
Pro Physics Lab Sandbox Setup, and Reactor Survival Spawner.
"""

from dataclasses import dataclass
import math
import random
from typing import List, Tuple
import pygame

from .config import ENV_PRESETS, SCREEN_H, SCREEN_W
from .environment import (
    BoostPad,
    BumperPin,
    GoalZone,
    GravityWell,
    PortalPair,
    StarOrb,
    TemperedGlass,
    VerletClothNet,
    WallSegment,
    WaterPool,
    WindZone,
)
from .physics import BallEntity, PhysicsWorld


@dataclass
class LevelMeta:
    index: int
    title_vn: str
    title_en: str
    hint_vn: str
    hint_en: str
    default_ball: str
    par_strokes: int
    rain: bool = False
    sky_top: Tuple[int, int, int] = (8, 13, 28)
    sky_bot: Tuple[int, int, int] = (18, 32, 58)


def add_arena_bounds(world: PhysicsWorld, floor_mat: str = "turf") -> None:
    world.walls.extend(
        [
            WallSegment(18, 738, SCREEN_W - 18, 738, 18, floor_mat),      # Floor
            WallSegment(18, 22, SCREEN_W - 18, 22, 14, "metal"),          # Ceiling
            WallSegment(18, 22, 18, 738, 16, "metal"),                    # Left wall
            WallSegment(SCREEN_W - 18, 22, SCREEN_W - 18, 738, 16, "metal"),  # Right wall
        ]
    )


def add_verlet_goal_right(world: PhysicsWorld, gx: float = 1185.0, gy: float = 456.0, gh: float = 276.0) -> None:
    gw = 136.0
    # Top aluminum crossbar ('post' material rings loudly when struck!)
    world.walls.append(WallSegment(gx - 6, gy, gx + gw + 4, gy, 11, "post"))
    # Back stanchion
    world.walls.append(WallSegment(gx + gw + 4, gy, gx + gw + 4, gy + gh, 12, "metal"))
    world.nets.append(VerletClothNet(gx, gy + 3, gw, gh - 4, cols=11, rows=14, pin_mode="goal_right"))
    world.goal = GoalZone(
        rect=pygame.Rect(int(gx + 16), int(gy + 12), int(gw - 18), int(gh - 16)),
        top_bin_rect=pygame.Rect(int(gx + 18), int(gy + 14), 68, 72),
    )


def add_verlet_goal_left(world: PhysicsWorld, gx: float = 42.0, gy: float = 466.0, gh: float = 266.0) -> None:
    gw = 132.0
    world.walls.append(WallSegment(gx - 4, gy, gx + gw + 6, gy, 11, "post"))
    world.walls.append(WallSegment(gx - 4, gy, gx - 4, gy + gh, 12, "metal"))
    world.nets.append(VerletClothNet(gx, gy + 3, gw, gh - 4, cols=11, rows=14, pin_mode="goal_left"))
    world.goal = GoalZone(
        rect=pygame.Rect(int(gx + 4), int(gy + 12), int(gw - 18), int(gh - 16)),
        top_bin_rect=pygame.Rect(int(gx + gw - 84), int(gy + 14), 68, 72),
    )


CAMPAIGN_META: List[LevelMeta] = [
    LevelMeta(
        0,
        "MÀN 1: CÚ SÚT KHAI MẠC",
        "STAGE 1: THE MAGNUS KICKOFF",
        "Mẹo: Chỉnh Xoáy Lên (Phím E) rồi kéo chuột sút bổng qua hàng rào để bóng cắm thẳng vào góc chữ A!",
        "Tip: Add Topspin [E] and loft your shot over the defender wall so Magnus lift dips it under the crossbar!",
        "football",
        par_strokes=2,
        rain=True,
        sky_top=(7, 14, 30),
        sky_bot=(16, 36, 62),
    ),
    LevelMeta(
        1,
        "MÀN 2: PHÒNG THÍ NGHIỆM THỦY ĐỘNG",
        "STAGE 2: HYDRO-BUOYANCY LAB",
        "Mẹo: Đổi Bóng Bowling [5] để chìm phá kính lấy Sao đáy hồ, rồi đổi Bóng Bãi Biển [6] vọt lên khỏi mặt nước!",
        "Tip: Switch to Bowling [5] to sink & smash seabed glass, then Beach Ball [6] to rocket out of the water!",
        "beach",
        par_strokes=4,
        rain=False,
        sky_top=(6, 18, 34),
        sky_bot=(12, 46, 74),
    ),
    LevelMeta(
        2,
        "MÀN 3: TUYỆT KỸ XOÁY NGƯỢC",
        "STAGE 3: THE BACKSPIN VAULT",
        "Mẹo: Khung thành nằm khuất bên trái! Chỉnh tối đa Xoáy Ngược [Q] và ném xuống sàn gỗ bên phải để bóng giật lùi!",
        "Tip: The goal is tucked left! Crank Backspin [Q] and bounce onto the right hardwood deck to zip backward!",
        "basketball",
        par_strokes=2,
        sky_top=(20, 12, 26),
        sky_bot=(42, 24, 48),
    ),
    LevelMeta(
        3,
        "MÀN 4: HẺM NÚI GIÓ LỐC",
        "STAGE 4: MAGNUS GALE CANYON",
        "Mẹo: Luồng gió ngược cực mạnh ở giữa hẻm núi! Dùng bóng nặng hoặc sút xoáy cắt gió vượt qua vực laser!",
        "Tip: Fierce crosswinds guard the chasm! Cut through with high-spin aerodynamics or dense momentum!",
        "tennis",
        par_strokes=3,
        rain=True,
        sky_top=(10, 18, 28),
        sky_bot=(24, 48, 66),
    ),
    LevelMeta(
        4,
        "MÀN 5: LÒ RÈN HẤP DẪN KEPLER",
        "STAGE 5: KEPLER'S ORBITAL FORGE",
        "Mẹo: Môi trường Không Trọng Lực! Lợi dụng lực hút Hố Đen để uốn quỹ đạo qua Cổng Dịch Chuyển vào đích!",
        "Tip: Zero-G Space! Slingshot around the gravitational singularity and warp through the twin portals!",
        "plasma",
        par_strokes=2,
        sky_top=(5, 6, 18),
        sky_bot=(16, 12, 38),
    ),
    LevelMeta(
        5,
        "MÀN 6: ĐẠI SẢNH KÍNH CƯỜNG LỰC",
        "STAGE 6: SHATTERHOUSE CATHEDRAL",
        "Mẹo: Dùng Bowling [5] hoặc cú sút siêu tốc đâm xuyên chuỗi 5 lớp kính cường lực trong một pha liên hoàn!",
        "Tip: Unleash the 7.2kg Bowling Juggernaut [5] or high-velocity strikes to punch through 5 glass towers!",
        "bowling",
        par_strokes=3,
        sky_top=(12, 14, 30),
        sky_bot=(26, 34, 62),
    ),
    LevelMeta(
        6,
        "MÀN 7: ĐƯỜNG ỐNG THẠCH MỀM",
        "STAGE 7: BIO-SLIME COMPRESSION",
        "Mẹo: Khe hẹp chỉ rộng 44px! Dùng Bóng Thạch Soft-Body [7] hoặc Tennis [3] ép dẹp thân mình lách qua khe!",
        "Tip: 44px narrow chute! Use Soft-Body Jelly [7] to squish through tight glass conduits onto boost pads!",
        "jelly",
        par_strokes=4,
        sky_top=(6, 20, 22),
        sky_bot=(14, 44, 46),
    ),
    LevelMeta(
        7,
        "MÀN 8: CHUNG KẾT ĐẤU TRƯỜNG NGUYÊN TỐ",
        "STAGE 8: GRAND GAUNTLET OF KINETICA",
        "Mẹo: Kết hợp hồ nước, trường hấp dẫn, thủ môn máy di động và cú sút xoáy quyết định giành cúp GOTY!",
        "Tip: Master water buoyancy, orbital gravity, moving keeper piston & Verlet goal net in the ultimate trial!",
        "football",
        par_strokes=4,
        rain=True,
        sky_top=(12, 10, 28),
        sky_bot=(32, 22, 58),
    ),
]


def build_campaign_stage(world: PhysicsWorld, stage_idx: int) -> Tuple[LevelMeta, Tuple[float, float]]:
    world.clear_all()
    meta = CAMPAIGN_META[stage_idx % len(CAMPAIGN_META)]
    world.gravity_m = 9.81
    world.air_density = 1.225
    world.global_wind_vx = 0.0
    world.global_wind_vy = 0.0

    spawn = (200.0, 695.0)

    if stage_idx == 0:
        add_arena_bounds(world, "turf")
        # Defender wall + shatterable upper target pane
        world.walls.append(WallSegment(690, 548, 690, 736, 18, "metal"))
        world.glasses.append(TemperedGlass(690, 415, 690, 536, 10, break_impulse=1.8))
        # Moving keeper drone in front of goal
        world.walls.append(WallSegment(1110, 555, 1110, 645, 16, "rubber", move_amp_y=72.0, move_freq=0.55))
        add_verlet_goal_right(world, 1185, 456, 276)
        world.orbs = [
            StarOrb(495, 475),
            StarOrb(755, 385),
            StarOrb(1035, 455),
        ]
        spawn = (210.0, 695.0)

    elif stage_idx == 1:
        # Hydro-Lab: Raised left & right platforms with deep water basin in middle
        world.walls.extend(
            [
                WallSegment(18, 22, SCREEN_W - 18, 22, 14, "metal"),
                WallSegment(18, 22, 18, 738, 16, "metal"),
                WallSegment(SCREEN_W - 18, 22, SCREEN_W - 18, 738, 16, "metal"),
                WallSegment(18, 520, 390, 520, 18, "turf"),
                WallSegment(390, 520, 390, 738, 16, "metal"),
                WallSegment(390, 738, 960, 738, 18, "metal"),
                WallSegment(960, 420, 960, 738, 16, "metal"),
                WallSegment(960, 738, SCREEN_W - 18, 738, 18, "turf"),
            ]
        )
        world.waters.append(WaterPool(398, 500, 554, 232, cols=68))
        # Submerged glass protecting deep-sea Star Orb!
        world.glasses.append(TemperedGlass(535, 622, 815, 622, 10, break_impulse=1.9))
        add_verlet_goal_right(world, 1185, 456, 276)
        world.orbs = [
            StarOrb(520, 445),
            StarOrb(675, 686),
            StarOrb(1035, 355),
        ]
        spawn = (190.0, 480.0)

    elif stage_idx == 2:
        # Backspin Vault: Launch from upper terrace, bounce on hardwood floor to zip LEFT into vault!
        add_arena_bounds(world, "wood")
        # Upper launch balcony & protective vault ceiling
        world.walls.append(WallSegment(18, 395, 595, 395, 18, "metal"))
        # Angled deflector preventing blind vertical drop
        world.walls.append(WallSegment(595, 395, 685, 455, 16, "metal"))
        add_verlet_goal_left(world, 42, 466, 266)
        world.orbs = [
            StarOrb(785, 350),
            StarOrb(960, 685),
            StarOrb(360, 665),
        ]
        spawn = (240.0, 355.0)

    elif stage_idx == 3:
        # Magnus Gale Canyon: Central hazard pit + strong upward/left crosswind
        world.walls.extend(
            [
                WallSegment(18, 22, SCREEN_W - 18, 22, 14, "metal"),
                WallSegment(18, 22, 18, 738, 16, "metal"),
                WallSegment(SCREEN_W - 18, 22, SCREEN_W - 18, 738, 16, "metal"),
                WallSegment(18, 580, 430, 580, 18, "turf"),
                WallSegment(430, 580, 430, 738, 16, "metal"),
                WallSegment(430, 738, 930, 738, 16, "hazard"),  # Laser abyss!
                WallSegment(930, 540, 930, 738, 16, "metal"),
                WallSegment(930, 540, SCREEN_W - 18, 540, 18, "turf"),
                # Mid-air splitter island
                WallSegment(635, 290, 745, 290, 14, "rubber"),
            ]
        )
        world.winds.append(WindZone(pygame.Rect(450, 90, 460, 620), wind_vx=-235.0, wind_vy=-310.0))
        world.boosts.append(BoostPad(955, 518, 95, 18, 340.0, -60.0))
        add_verlet_goal_right(world, 1185, 260, 274)
        world.orbs = [
            StarOrb(555, 420),
            StarOrb(690, 235),
            StarOrb(855, 385),
        ]
        spawn = (180.0, 540.0)

    elif stage_idx == 4:
        # Kepler's Orbital Forge: Zero-G!
        world.gravity_m = 0.0
        world.air_density = 0.06
        add_arena_bounds(world, "metal")
        world.wells.append(GravityWell(640, 390, strength=2.65, radius=38))
        world.wells.append(GravityWell(965, 250, strength=-1.45, radius=30))
        # Sealed goal chamber on bottom-right reachable via portal or curved orbit!
        world.walls.append(WallSegment(1040, 430, 1348, 430, 16, "metal"))
        world.glasses.append(TemperedGlass(1040, 430, 1040, 738, 10, break_impulse=2.6))
        world.portals.append(PortalPair(830, 165, 1125, 585, radius=30))
        add_verlet_goal_right(world, 1190, 456, 276)
        world.orbs = [
            StarOrb(640, 245),
            StarOrb(775, 420),
            StarOrb(830, 265),
        ]
        spawn = (175.0, 560.0)

    elif stage_idx == 5:
        # Shatterhouse Cathedral
        add_arena_bounds(world, "turf")
        world.boosts.append(BoostPad(330, 716, 125, 18, 620.0, -140.0))
        for i, gx in enumerate([520, 640, 760, 880, 1000]):
            world.glasses.append(TemperedGlass(gx, 380 - i * 18, gx, 734, 11, break_impulse=1.55))
        world.bumpers.extend([BumperPin(690, 250, 26, 780.0), BumperPin(920, 220, 26, 780.0)])
        add_verlet_goal_right(world, 1185, 456, 276)
        world.orbs = [
            StarOrb(580, 620),
            StarOrb(820, 560),
            StarOrb(1065, 510),
        ]
        spawn = (175.0, 695.0)

    elif stage_idx == 6:
        # Bio-Slime Compression Chutes (46px gap — Jelly soft-body squishes right through!)
        add_arena_bounds(world, "turf")
        # Upper deck -> narrow horizontal squeeze tunnel -> boost ramp -> goal!
        world.walls.extend(
            [
                WallSegment(18, 330, 780, 330, 16, "metal"),
                WallSegment(320, 268, 860, 268, 16, "metal"),  # 46px clear gap between 268+8 and 330-8!
                WallSegment(860, 268, 860, 560, 16, "metal"),
                WallSegment(520, 560, 1040, 560, 16, "rubber"),
            ]
        )
        world.boosts.append(BoostPad(355, 308, 120, 16, 520.0, 0.0))
        world.bumpers.append(BumperPin(965, 395, 25, 720.0))
        world.glasses.append(TemperedGlass(1040, 560, 1040, 736, 10, break_impulse=1.2))
        add_verlet_goal_right(world, 1185, 456, 276)
        world.orbs = [
            StarOrb(580, 299),
            StarOrb(795, 299),
            StarOrb(950, 665),
        ]
        spawn = (165.0, 290.0)

    else:
        # Stage 8: Grand Gauntlet of Kinetica
        world.walls.extend(
            [
                WallSegment(18, 22, SCREEN_W - 18, 22, 14, "metal"),
                WallSegment(18, 22, 18, 738, 16, "metal"),
                WallSegment(SCREEN_W - 18, 22, SCREEN_W - 18, 738, 16, "metal"),
                WallSegment(18, 560, 330, 560, 18, "turf"),
                WallSegment(330, 560, 330, 738, 16, "metal"),
                WallSegment(330, 738, 720, 738, 16, "metal"),
                WallSegment(720, 590, 720, 738, 16, "metal"),
                WallSegment(720, 738, SCREEN_W - 18, 738, 18, "turf"),
                # Moving Keeper Drone
                WallSegment(1105, 520, 1105, 625, 16, "rubber", move_amp_y=86.0, move_freq=0.72),
            ]
        )
        world.waters.append(WaterPool(338, 575, 374, 158, cols=48))
        world.wells.append(GravityWell(785, 310, strength=1.85, radius=32))
        world.winds.append(WindZone(pygame.Rect(880, 120, 210, 590), wind_vx=-140.0, wind_vy=-165.0))
        world.glasses.append(TemperedGlass(995, 430, 995, 734, 10, break_impulse=1.65))
        add_verlet_goal_right(world, 1185, 456, 276)
        world.orbs = [
            StarOrb(525, 515),
            StarOrb(785, 195),
            StarOrb(1045, 495),
        ]
        spawn = (165.0, 520.0)

    world.balls.append(BallEntity(spawn[0], spawn[1], meta.default_ball))
    return meta, spawn


def setup_stadium_challenge(world: PhysicsWorld, round_num: int) -> Tuple[float, float]:
    """Configures dynamic EA Sports Free-Kick Challenge setups."""
    world.clear_all()
    world.gravity_m = 9.81
    world.air_density = 1.225
    rng = random.Random(round_num * 131 + 7)
    world.global_wind_vx = rng.uniform(-190.0, 190.0) if round_num > 1 else 0.0
    world.global_wind_vy = rng.uniform(-45.0, 35.0) if round_num > 2 else 0.0

    add_arena_bounds(world, "turf")
    add_verlet_goal_right(world, 1185, 444, 288)

    spawn_x = float(rng.randint(155, 430)) if round_num > 1 else 235.0
    spawn_y = 704.0

    # Defensive mannequin wall scaled with round difficulty
    wall_x = spawn_x + rng.uniform(330.0, 440.0)
    wall_h = rng.uniform(155.0, 225.0)
    world.walls.append(WallSegment(wall_x, 736 - wall_h, wall_x, 736, 18, "metal"))

    # Moving goalkeeper drone from Round 2+
    if round_num >= 2:
        spd = min(1.15, 0.48 + round_num * 0.08)
        world.walls.append(WallSegment(1118, 535, 1118, 625, 16, "rubber", move_amp_y=84.0, move_freq=spd, move_phase=round_num))

    # Bonus breakable target pane in upper path
    if round_num % 2 == 0:
        world.glasses.append(TemperedGlass(wall_x, 340, wall_x, 490, 9, break_impulse=1.4))

    # Bonus skill rings
    world.orbs = [
        StarOrb((spawn_x + wall_x) * 0.5, 490.0),
        StarOrb(wall_x + 165.0, 415.0),
    ]

    world.balls.append(BallEntity(spawn_x, spawn_y, "football"))
    return spawn_x, spawn_y


def setup_sandbox_lab(world: PhysicsWorld, preset_idx: int = 0) -> Tuple[float, float]:
    world.clear_all()
    preset = ENV_PRESETS[preset_idx % len(ENV_PRESETS)]
    world.gravity_m = preset.gravity
    world.air_density = preset.air_density
    world.global_wind_vx = 0.0
    world.global_wind_vy = 0.0

    add_arena_bounds(world, "turf")
    # Default showcase lab playground: ramp, water basin, glass pane, bumper & Verlet goal net!
    world.walls.append(WallSegment(130, 560, 350, 650, 14, "wood"))
    world.waters.append(WaterPool(430, 620, 290, 112, cols=42))
    world.walls.append(WallSegment(424, 615, 424, 738, 12, "metal"))
    world.walls.append(WallSegment(726, 615, 726, 738, 12, "metal"))
    world.bumpers.append(BumperPin(580, 395, 25, 740.0))
    world.glasses.append(TemperedGlass(920, 520, 920, 735, 10, break_impulse=1.55))
    add_verlet_goal_right(world, 1185, 466, 266)

    spawn = (210.0, 490.0)
    world.balls.append(BallEntity(spawn[0], spawn[1], "football"))
    # Extra billiard & tennis companions for instant multi-ball collision fun
    world.balls.append(BallEntity(820.0, 695.0, "billiard"))
    world.balls.append(BallEntity(865.0, 695.0, "tennis"))
    return spawn


def setup_survival_arena(world: PhysicsWorld) -> Tuple[float, float]:
    world.clear_all()
    world.gravity_m = 9.2
    world.air_density = 1.1
    # Floor is a lethal plasma reactor hazard — stay airborne using bumpers, platforms & Bullet-Time!
    world.walls.extend(
        [
            WallSegment(18, 738, SCREEN_W - 18, 738, 20, "hazard"),
            WallSegment(18, 22, SCREEN_W - 18, 22, 14, "metal"),
            WallSegment(18, 22, 18, 738, 16, "rubber"),
            WallSegment(SCREEN_W - 18, 22, SCREEN_W - 18, 738, 16, "rubber"),
            # Safe central islands
            WallSegment(170, 585, 410, 585, 16, "turf"),
            WallSegment(956, 585, 1196, 585, 16, "turf"),
            WallSegment(555, 465, 811, 465, 16, "turf", move_amp_x=120.0, move_freq=0.38),
        ]
    )
    world.bumpers.extend(
        [
            BumperPin(465, 325, 26, 780.0),
            BumperPin(901, 325, 26, 780.0),
            BumperPin(683, 215, 28, 820.0),
        ]
    )
    world.portals.append(PortalPair(95, 650, 683, 105, radius=30))
    spawn = (290.0, 535.0)
    world.balls.append(BallEntity(spawn[0], spawn[1], "plasma"))
    spawn_survival_wave(world, 1)
    return spawn


def spawn_survival_wave(world: PhysicsWorld, wave: int) -> None:
    rng = random.Random()
    world.orbs = [o for o in world.orbs if not o.collected]
    for _ in range(4):
        ox = rng.uniform(140.0, SCREEN_W - 140.0)
        oy = rng.uniform(120.0, 510.0)
        world.orbs.append(StarOrb(ox, oy))

    active_glass = [g for g in world.glasses if not g.broken]
    if len(active_glass) < 4:
        for _ in range(2):
            gx = rng.uniform(220.0, SCREEN_W - 220.0)
            gy = rng.uniform(170.0, 420.0)
            ang = rng.uniform(-0.6, 0.6)
            dx, dy = math.cos(ang) * 55.0, math.sin(ang) * 55.0
            world.glasses.append(TemperedGlass(gx - dx, gy - dy, gx + dx, gy + dy, 10, break_impulse=1.1))
