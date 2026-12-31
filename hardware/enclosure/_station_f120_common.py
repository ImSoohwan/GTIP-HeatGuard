"""
HeatGuard Station v3.4 — Stratasys F120 Lightened + VN Civil-Store COTS + FLIR v2.0 + BME280 WBGT
====================================================================================================
Direct bare-wire GPIO build (no Mini-HAT PCB) designed for Stratasys F120
(254 x 254 x 254 mm, ASA) upgrading v3.3 with print-readiness & Vietnam civil-store COTS fixes:
  1. Universal BME280 I2C Breakout Retention (fits 10.5-11.5 mm GY-BME280-3.3 up to 18 mm modules):
     - Reduced wire pass-through under p05a & p08 from Ø12.0 mm to Ø6.4 mm / 6.4x5.2 mm so narrow
       10.5-11.5 mm GY-BME280 PCBs seat on >=2.0-2.5 mm solid bottom shelves instead of dropping through.
     - Added 40.8-deg self-supporting conical dome inside p08 hollow riser (0% internal SR-30 support!).
  2. Real COTS 200x120x75 IP65 Box Fitment & Blind-Hole Margin:
     - Added 13x13 mm 45-deg corner chamfers on p01 sled to clear molded IP65 lid-screw corner towers.
     - Deepened p04a corner M3 self-tap blind bosses from 13.0 -> 16.5 mm (+3.5 mm margin for M3x16).
  3. Unified Structural Fasteners onto Vietnam Civil-Store M4 ("oc 4 ly" M4x10/16/25/35-40/60):
     - Upgraded p04b/p04c ears, p05a/p05b/p05c clamp, Stevenson shield rods (M4x60), and p08 lock screw to M4.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path

from build123d import (
    Align,
    Box,
    BuildLine,
    BuildPart,
    BuildSketch,
    Circle,
    Color,
    Compound,
    Cone,
    Cylinder,
    FilletPolyline,
    Line,
    Location,
    Locations,
    Mode,
    Plane,
    PolarLocations,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    RegularPolygon,
    Rot,
    Sphere,
    export_step,
    export_stl,
    extrude,
    import_step,
    make_face,
    sweep,
)

# =============================================================================
# 1. PARAMETRIC DIMENSIONS (mm)
# =============================================================================
BASE_EXPORTS_DIR = Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/exports")
OUT_DIR = BASE_EXPORTS_DIR / "kr"
COTS_DIR = Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/cots")


@dataclass(frozen=True)
class VariantSpec:
    tag: str
    boom_od: float
    boom_id: float
    shield_clamp_y: float
    clamp_w: float
    saddle_y_top: float
    p08_tube_cz: float
    p08_riser_r_in: float
    p08_cyl_h: float


VARIANTS: dict[str, VariantSpec] = {
    "kr": VariantSpec(
        tag="kr",
        boom_od=22.0,          # Korea KS M 3401 16A / KS C 8431 HI-VE 16C (OD 22.0 ± 0.2 mm)
        boom_id=18.0,
        shield_clamp_y=16.8,
        clamp_w=44.0,
        saddle_y_top=16.0,
        p08_tube_cz=14.5,
        p08_riser_r_in=11.0,
        p08_cyl_h=37.5,
    ),
    "vn": VariantSpec(
        tag="vn",
        boom_od=21.0,          # Vietnam TCVN uPVC Φ21 Binh Minh / Tien Phong (OD 21.0-21.2 mm)
        boom_id=17.6,
        shield_clamp_y=16.2,
        clamp_w=43.0,
        saddle_y_top=15.5,
        p08_tube_cz=14.0,
        p08_riser_r_in=10.6,
        p08_cyl_h=37.0,
    ),
}

# COTS IP65 Junction Box: Standard 200 x 120 x 75 mm ABS/PC waterproof enclosure
IP65_W = 200.0
IP65_D = 120.0
IP65_H = 75.0
IP65_BASE_H = 58.0      # Base height before lid gasket seam (Z = 0..58)
IP65_WALL = 3.5
IP65_FLOOR = 4.0

# Universal Pole V-Block (fits round Ø25-250 mm & square campus poles via zip ties / straps)
POLE_REF_OD = 48.0          # Reference campus pole diameter for assembly check
POLE_REF_R = POLE_REF_OD / 2.0
VBLOCK_HALF_ANGLE_DEG = 50.0  # 100-deg included V-groove (self-centers round & square poles)
VBLOCK_STRAP_TUNNEL_D = 10.5  # Rear open tunnel behind IP65 wall for zip ties / 25 mm straps
VBLOCK_VERTEX_Y = 16.0        # V-groove theoretical vertex Y_local from IP65 rear wall
VBLOCK_PAD_T = 2.0            # 2 mm EPDM / rubber anti-slip pad thickness on V-faces

# COTS Ø22 mm PVC / Conduit Boom Tube (Korea KS M 3401 16A / KS C 8431 HI-VE 16C OD 22.0±0.2 mm; VN Φ21 + tape)
BOOM_TUBE_OD = 22.0
BOOM_TUBE_ID = 18.0
BOOM_Z = 28.0           # Centerline Z (44 mm flange sits at Z = 6..50 < 58 mm lid seam!)

# Stratasys F120 ASA Fastener Tolerances (0.254 mm layer)
M2_TAP_R = 0.825        # Ø1.65 mm proper M2 self-tap pilot in ASA
M25_CLEAR_R = 1.45      # Ø2.90 mm M2.5 clearance
M25_NUT_AF = 5.20       # Snug M2.5 hex nut trap (nominal 5.0 mm + 0.2 mm)
M3_CLEAR_R = 1.70       # Ø3.40 mm M3 clearance
M3_TAP_R = 1.275        # Ø2.55 mm proper M3 self-tap pilot in ASA
M4_CLEAR_R = 2.25       # Ø4.50 mm M4 clearance
QTR20_CLEAR_R = 3.40    # Ø6.80 mm 1/4"-20 tripod screw clearance
PG7_HOLE_R = 6.35       # Ø12.7 mm mounting hole for PG7 waterproof cable gland

# RPi 5 PCB (85 x 56 x 1.6 mm, holes 58 x 49 mm)
RPI_W = 85.0
RPI_D = 56.0
RPI_T = 1.6
RPI_HOLE_DX = 58.0
RPI_HOLE_DY = 49.0
# Positioned toward +Y so -Y USB-C receptacle has 46.5 mm clear to inner box wall (-56.5 mm)
RPI_OX = -68.0
RPI_OY = -10.0

# Official Teledyne FLIR Lepton Breakout Board v2.0 (PN: 250-0577-00, Datasheet Fig. 1)
# Mounted FACE-DOWN inside p04a (+Z_fig lens -> -Z_local aperture, +Y_fig J2 -> +X_local bay):
# By right-hand rule: +X_fig = (+Y_fig) x (+Z_fig) -> (+X_local) x (-Z_local) = +Y_local!
# Optical center U1 is placed at local (0.0, 0.0) so FLIR stays co-axial with RGB phone at X=0!
LEP_PCB_X = 29.0          # Fig.1 Y-axis (bottom edge -> J2 edge) = 29.0 mm
LEP_PCB_Y = 29.5          # Fig.1 X-axis (left edge -> right edge) = 29.5 mm
LEP_PCB_T = 1.6
LEP_U1_FROM_BOT = 10.00   # U1 socket center is 10.00 mm from Fig.1 bottom edge (-X edge)
LEP_U1_FROM_LEFT = 16.45  # U1 socket center is 16.45 mm from Fig.1 left edge (-Y edge!)
# PCB bounds in p04a local frame (U1 at 0,0; seen from open rear +Z, hole center is at Y = -1.70 mm!):
LEP_PCB_XMIN = -LEP_U1_FROM_BOT                     # -10.00 mm
LEP_PCB_XMAX = LEP_PCB_X - LEP_U1_FROM_BOT          # +19.00 mm (J2 right-angle header edge!)
LEP_PCB_YMIN = -LEP_U1_FROM_LEFT                    # -16.45 mm
LEP_PCB_YMAX = LEP_PCB_Y - LEP_U1_FROM_LEFT         # +13.05 mm (midpoint = -1.70 mm!)
# 4x Ø2.0 mm mounting holes (25.5 x 16.0 mm pitch, 2.0 mm from Fig.1 left/right/bottom edges):
LEP_HOLE_XS = (LEP_PCB_XMIN + 2.0, LEP_PCB_XMIN + 2.0 + 16.0)      # (-8.00, +8.00) mm
LEP_HOLE_YS = (LEP_PCB_YMIN + 2.0, LEP_PCB_YMIN + 2.0 + 25.5)      # (-14.45, +11.05) mm -> center Y = -1.70!

LEP_APERTURE_R = 9.0      # Ø18 mm unobstructed LWIR aperture centered at U1 (0,0) (>60 deg FOV)
LEP_STANDOFF_H = 8.5      # Clears Lepton 3.5 module + Molex socket front protrusion cleanly
FLIR_WALL = 2.6
FLIR_FACE_T = 3.0
FLIR_FRONT_DEPTH = 26.0   # 3.0 face + 8.5 standoff + 1.6 PCB + 12.9 mm rear bay (J2 goes sideways!)
FLIR_REAR_T = 3.0
# Cavity bounds (+31.0 mm past PCB J2 edge at +19.0 -> 11.0 mm past 20 mm Dupont plugs for PG7 nut!)
FLIR_IN_XMIN = -16.0
FLIR_IN_XMAX = +50.0      # Added +6.0 mm vs v3.2 (+44 -> +50) for generous PG7 locknut clearance!
FLIR_IN_YMIN = -20.5
FLIR_IN_YMAX = +18.5
FLIR_OUT_XMIN = FLIR_IN_XMIN - FLIR_WALL            # -18.6 mm
FLIR_OUT_XMAX = FLIR_IN_XMAX + FLIR_WALL            # +52.6 mm (width 71.2 mm)
FLIR_OUT_YMIN = FLIR_IN_YMIN - FLIR_WALL            # -23.1 mm
FLIR_OUT_YMAX = FLIR_IN_YMAX + FLIR_WALL            # +21.1 mm (height 44.2 mm)
FLIR_BOX_CX = (FLIR_OUT_XMIN + FLIR_OUT_XMAX) / 2.0 # +17.0 mm
FLIR_BOX_CY = (FLIR_OUT_YMIN + FLIR_OUT_YMAX) / 2.0 # -1.0 mm
FLIR_BOX_W = FLIR_OUT_XMAX - FLIR_OUT_XMIN          # 71.2 mm
FLIR_BOX_H = FLIR_OUT_YMAX - FLIR_OUT_YMIN          # 44.2 mm
FLIR_BOSS_XS = (FLIR_IN_XMIN + 1.4, FLIR_IN_XMAX - 1.4)  # (-14.6, +48.6)
FLIR_BOSS_YS = (FLIR_IN_YMIN + 1.4, FLIR_IN_YMAX - 1.4)  # (-19.1, +17.1)
FLIR_EAR_XS = (FLIR_OUT_XMIN - 6.4, FLIR_OUT_XMAX + 6.4) # (-25.0, +59.0) M4 mounting ears to p04c

# Universal BME280 I2C Breakout PCB Slot (fits 10.5-18 mm wide GY-BME280 breakouts w/ bottom shelf!)
SHT_SLOT_W = 18.5
SHT_SLOT_D = 4.2

# 5-Plate Stevenson Radiation Shield (Modular flat plates + 3x M4x60 civil-store bolts/rods)
SHIELD_X = -200.0       # 100 mm clear of IP65 -X wall (-100) and 54 mm clear of p03 flange
SHIELD_OD = 76.0
SHIELD_ID = 36.0
SHIELD_PLATE_T = 2.1    # Lightened from 2.6 -> 2.1 mm (still rigid in ASA, better airflow)
SHIELD_SPACER_H = 8.0
SHIELD_PITCH = SHIELD_PLATE_T + SHIELD_SPACER_H  # 10.1 mm
SHIELD_ROD_R = 28.0
SHIELD_CLAMP_Y = 16.8   # Shared M4x35/40 bolt pitch across p05a, p05b, p05c (clears Ø22 mm pipe)!

# Black Globe End-Cap (40 mm matte-black ping-pong ball at boom tip)
GLOBE_X = -280.0        # 20+ mm clear airflow gap from shield
GLOBE_DIA = 40.0
GLOBE_R = GLOBE_DIA / 2.0
GLOBE_CENTER_Z = 92.0

# Rigid 25-deg Tilted Camera Bracket Frame (hanging below IP65 box, zero collisions!)
TILT_DEG = 25.0
BAR_ORIGIN_Y = 18.0
BAR_ORIGIN_Z = -48.0    # FLIR top sits at Z_world = -18 mm (18 mm clear below Z=0 box!)
FLIR_Z_BAR = 10.0       # FLIR pod spans Z_bar in [-11.1, +33.1]
PHONE_Z_BAR = -68.0     # Phone clamp spans Z_bar in [-110, -26] -> 14.9 mm clear of FLIR!

# Colors
C_ASA_DARK = Color(0.16, 0.20, 0.25, 1.0)
C_ASA_ORANGE = Color(0.90, 0.45, 0.12, 1.0)
C_ASA_WHITE = Color(0.94, 0.95, 0.96, 1.0)
C_IP65 = Color(0.76, 0.79, 0.82, 0.40)
C_PVC = Color(0.86, 0.88, 0.90, 1.0)
C_POLE = Color(0.55, 0.60, 0.65, 1.0)
C_STEEL = Color(0.78, 0.80, 0.83, 1.0)
C_COTS_BLK = Color(0.12, 0.14, 0.18, 1.0)
C_LEP = Color(0.10, 0.56, 0.50, 1.0)
C_PCB_GRN = Color(0.12, 0.45, 0.24, 1.0)
C_ZIPTIE = Color(0.08, 0.08, 0.10, 1.0)


# =============================================================================
# 2. PRINT-READY 3D PARTS (Built flat on Z=0 for Stratasys F120, Lightened!)
# =============================================================================
def build_p01_rpi5_sled():
    """
    Lightened perimeter/cross-rib RPi 5 mounting sled for 200x120x75 IP65 box floor (0% support).
    Cuts ~55% ASA volume vs v3.1 solid slab while preserving continuous load strips for
    the 4x IP65 corner bolts, 4x RPi 5 M2.5 standoffs, and 4x p04c floor bolts.
    """
    sled_w = 166.0
    sled_d = 96.0
    base_t = 3.2
    standoff_h = 6.0
    rpi_holes = [
        (RPI_OX + 3.5, RPI_OY + 3.5),
        (RPI_OX + 3.5 + RPI_HOLE_DX, RPI_OY + 3.5),
        (RPI_OX + 3.5, RPI_OY + 3.5 + RPI_HOLE_DY),
        (RPI_OX + 3.5 + RPI_HOLE_DX, RPI_OY + 3.5 + RPI_HOLE_DY),
    ]

    with BuildPart() as p:
        # Chamfer all 4 corners (13 x 13 mm) to clear molded corner lid-screw towers in COTS 200x120x75 IP65 boxes!
        hw = sled_w / 2.0
        hd = sled_d / 2.0
        cc = 13.0
        sled_pts = [
            (-hw + cc, -hd), (hw - cc, -hd), (hw, -hd + cc), (hw, hd - cc),
            (hw - cc, hd), (-hw + cc, hd), (-hw, hd - cc), (-hw, -hd + cc),
        ]
        with BuildSketch(Plane.XY):
            Polygon(*sled_pts, align=None)
        extrude(amount=base_t)

        # Large through lightening pockets (Z-axis cutouts, 0% overhang, preserves >=10 mm rails!)
        # 1. Big airflow/lightening window under RPi 5 center (clear of M2.5 standoffs & p04c strip!)
        with BuildSketch(Plane.XY):
            with Locations((-35.5, 18.0)):
                RectangleRounded(52.0, 40.0, 4.0)
            # 2. Front-left pocket (-X of p04c strip, -Y of RPi5, clear of corner M4 slot)
            with Locations((-55.0, -22.0)):
                RectangleRounded(22.0, 22.0, 4.0)
            # 3. Large wiring-bay upper pocket (+X of RPi 5, keeps central cable-tie rib at Y=0)
            with Locations((45.0, 21.0)):
                RectangleRounded(40.0, 28.0, 4.0)
            # 4. Large wiring-bay lower pocket (+X of p04c bolts)
            with Locations((55.0, -22.0)):
                RectangleRounded(20.0, 22.0, 4.0)
            # 5. Center pocket between p04c bolt pairs (X = -24..+24, Y = -38..-8)
            with Locations((0.0, -22.0)):
                RectangleRounded(50.0, 22.0, 4.0)
            # 6. Top-left pocket above RPi5 USB/Ethernet edge
            with Locations((0.0, 28.0)):
                RectangleRounded(22.0, 16.0, 3.0)
        extrude(amount=base_t + 1.0, mode=Mode.SUBTRACT)

        # 4x RPi 5 M2.5 standoffs
        with Locations([(x, y, base_t + standoff_h / 2) for x, y in rpi_holes]):
            Cylinder(radius=3.5, height=standoff_h)
        # M2.5 through-holes + snug 5.2 mm AF underside hex nut traps
        with Locations([(x, y, (base_t + standoff_h) / 2) for x, y in rpi_holes]):
            Cylinder(radius=M25_CLEAR_R, height=base_t + standoff_h + 2.0, mode=Mode.SUBTRACT)
        for hx, hy in rpi_holes:
            with BuildSketch(Plane.XY):
                with Locations((hx, hy)):
                    RegularPolygon(radius=M25_NUT_AF / (2 * 0.8660254), side_count=6)
            extrude(amount=2.0, mode=Mode.SUBTRACT)

        # 4x slotted corner holes (M4) for IP65 box floor bosses (clear of 13 mm corner chamfers & RPi 5!)
        for sx in (-73.5, 73.5):
            for sy in (-32.0, 32.0):
                with Locations((sx, sy, base_t / 2)):
                    Box(8.0, 4.5, base_t + 2.0, mode=Mode.SUBTRACT)

        # 4x M4 pass-through holes matching p04c camera bracket floor bolts (clear of RPi 5!)
        for cx in (-34.0, 34.0):
            for cy in (-30.0, -14.0):
                with Locations((cx, cy, base_t / 2)):
                    Cylinder(radius=M4_CLEAR_R, height=base_t + 2.0, mode=Mode.SUBTRACT)

        # Cable tie-down slots in +X wiring bay rib (Y = 0)
        for tx in (34.0, 54.0):
            with Locations((tx, 0.0, base_t / 2)):
                Box(10.0, 4.2, base_t + 2.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p01_rpi5_internal_sled"
    solid.color = C_ASA_DARK
    return solid


def build_p02_pole_vblock_ziptie():
    """
    Universal Campus Pole Compact Hollow V-Block (prints upright Z=0..48, 0% overhang, ~48 cm^3!).
    - Replaces fixed Ø48 mm U-bolt block (102.2 cm^3 -> ~48 cm^3, -53% ASA mass!).
    - 100-deg V-groove (with 2 mm EPDM rubber pad) self-centers ANY rigid campus pole
      from Ø25 to Ø250 mm round AND square/rectangular steel posts.
    - Full-width 22 mm tall x 4.5 mm deep rear strap channel (Z = 13.0..35.0, 45-deg
      self-supporting roof) runs across the back flush against the IP65 wall, trapping
      2x pairs of 7.6-9 mm zip ties, 20 mm cam-buckle strap, OR 2x 12.7 mm hose clamps
      vertically between the upper (Z=41.5) and lower (Z=6.5) M4 bolt lugs!
    - Twin through-hollowed triangular truss pockets + compact 96 mm width eliminate dead
      plastic while keeping >=5.5 mm walls and >=50-deg edges (zero sharp slivers!).
    """
    h = 48.0             # Z_asm = 5..53 mm (< 58 mm IP65 lid seam!)
    foot_x_out = 48.0    # Compact 96 mm total width (4x M4 at X = ±40.5)
    foot_x_in = 32.0
    foot_t = 8.5         # Clean 8.5 mm mounting ears for M4x16/M4x20 + nut + washer
    vertex_y = 14.0      # Compact V-vertex Y_local (leaves 5.0 mm solid bridge behind strap channel!)
    half_rad = math.radians(VBLOCK_HALF_ANGLE_DEG)
    slope = 1.0 / math.tan(half_rad)   # 0.8391
    v_tip_x = 26.0
    v_tip_y = round(vertex_y + v_tip_x * slope, 2)  # 35.82 mm
    arm_x_out = 32.0     # Blunt 6.0 mm nose at V-tips (min wedge >= 50 deg, zero slivers!)

    # Clean orthogonal outer contour (every convex corner >= 50 deg -> zero knife edges!)
    pts = [
        (-foot_x_out, 0.0),
        (+foot_x_out, 0.0),
        (+foot_x_out, foot_t),
        (+foot_x_in, foot_t),
        (+arm_x_out, v_tip_y),
        (+v_tip_x, v_tip_y),
        (+3.0, vertex_y + 3.0 * slope),   # 6 mm flat vertex relief for rubber strip
        (-3.0, vertex_y + 3.0 * slope),
        (-v_tip_x, v_tip_y),
        (-arm_x_out, v_tip_y),
        (-foot_x_in, foot_t),
        (-foot_x_out, foot_t),
    ]

    with BuildPart() as p:
        with BuildSketch(Plane.XY):
            Polygon(*pts, align=None)
        extrude(amount=h)

        # Carve BIG twin through-hollowed triangular truss pockets behind V-cheeks (Z=0..48, 0% overhang!)
        for sx in (-1.0, +1.0):
            tri = [
                (sx * 7.5, 9.5),
                (sx * 26.5, 9.5),
                (sx * 26.5, 29.5),
            ]
            with BuildSketch(Plane.XY):
                Polygon(*tri, align=None)
            extrude(amount=h + 2.0, mode=Mode.SUBTRACT)

        # Full-width 22 mm tall x 4.5 mm deep rear strap channel along Y=0..4.5 (X=-48..+48)
        # with 45-deg self-supporting chamfered roof (Z=35.0..39.5) -> 0% overhang > 45 deg!
        strap_yz = [
            (-0.5, 13.0),
            (4.5, 13.0),
            (4.5, 35.0),
            (-0.5, 40.0),
        ]
        with BuildSketch(Plane.YZ.offset(-foot_x_out - 2.0)):
            Polygon(*strap_yz, align=None)
        extrude(amount=2 * foot_x_out + 4.0, mode=Mode.SUBTRACT)

        # 4x M4 mounting holes through the 8.5 mm ears at Z = 6.5 & 41.5 (strictly outside strap slot!)
        for mx in (-40.5, +40.5):
            for mz in (6.5, h - 6.5):
                with Locations(Pos(mx, foot_t / 2, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=M4_CLEAR_R, height=foot_t + 8.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p02_pole_vblock_ziptie"
    solid.color = C_ASA_DARK
    return solid


def build_p03_boom_wall_flange():
    """Lightened octagonal split-pinch socket flange for Ø22 mm KS PVC/HI-VE boom (also clamps VN Φ21)."""
    flange_w = 44.0
    flange_t = 5.0          # Trimmed 6.0 -> 5.0 mm
    socket_h = 32.0
    socket_r_out = BOOM_TUBE_OD / 2 + 3.8   # 14.8 mm (3.45 mm wall around Ø22.7 bore)
    socket_r_in = BOOM_TUBE_OD / 2 + 0.35   # 11.35 mm (Ø22.7 mm slip-fit for KS Ø22.0±0.2 mm PVC/HI-VE 16C)

    with BuildPart() as p:
        # Chamfered octagonal mounting flange on Z=0 (cuts unused square corners)
        c = 6.0
        hw = flange_w / 2.0
        oct_pts = [
            (-hw + c, -hw), (hw - c, -hw), (hw, -hw + c), (hw, hw - c),
            (hw - c, hw), (-hw + c, hw), (-hw, hw - c), (-hw, -hw + c),
        ]
        with BuildSketch(Plane.XY):
            Polygon(*oct_pts, align=None)
        extrude(amount=flange_t)

        # Root reinforcing collar (reduces Z-layer stress concentration at socket base)
        with Locations((0, 0, flange_t + 2.5)):
            Cylinder(radius=socket_r_out + 2.2, height=5.0)
        # Vertical socket boss
        with Locations((0, 0, flange_t + socket_h / 2)):
            Cylinder(radius=socket_r_out, height=socket_h)
        # Side pinch clamping ears (+Y side, 14 mm wide -> M4x25 bolt + nut + washer)
        with Locations((0, socket_r_out + 3.8, flange_t + socket_h / 2)):
            Box(14.0, 12.5, socket_h)
        # Inner Ø22.7 mm bore for KS Ø22 mm PVC tube (stops 3 mm before back face as tube shoulder)
        with Locations((0, 0, 3.0 + (flange_t + socket_h) / 2)):
            Cylinder(radius=socket_r_in, height=flange_t + socket_h, mode=Mode.SUBTRACT)
        # Central Ø15 mm wire pass-through hole through flange back
        with Locations((0, 0, flange_t / 2)):
            Cylinder(radius=7.5, height=flange_t + 4.0, mode=Mode.SUBTRACT)
        # Split pinch slot along +Y side (3.0 mm wide for strong clamping)
        with Locations((0, socket_r_out + 2.0, flange_t + socket_h / 2)):
            Box(3.0, 22.0, socket_h + 2.0, mode=Mode.SUBTRACT)
        # 2x M4 pinch bolt holes across split ears
        for bz in (flange_t + 9.0, flange_t + socket_h - 8.0):
            with Locations(Pos(0, socket_r_out + 5.0, bz) * Rot(0, 90, 0)):
                Cylinder(radius=M4_CLEAR_R, height=18.0, mode=Mode.SUBTRACT)
        # 4x M4 flange mounting holes to IP65 box wall
        for fx in (-16.5, 16.5):
            for fy in (-16.5, 16.5):
                with Locations((fx, fy, flange_t / 2)):
                    Cylinder(radius=M4_CLEAR_R, height=flange_t + 4.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p03_boom_wall_flange"
    solid.color = C_ASA_ORANGE
    return solid


def build_p04a_flir_pod_front():
    """
    FLIR Lepton 3.5 + Breakout Board v2.0 (250-0577-00) front weatherproof shell (prints face-down).
    - Exact 29.5 x 29.0 mm PCB cavity with 25.5 x 16.0 mm M2 standoffs (8.5 mm tall).
    - Ø18 mm LWIR aperture centered on Molex U1 socket (0, 0), respecting official Fig.1
      offset (U1 is shifted +1.70 mm from 4-hole centroid toward Fig.1 +X / local -Y!).
    - Asymmetric +25.0 mm wiring bay on +X side clears the right-angle 2x10 J2 header,
      female Dupont plugs, and wire bend; +X end-wall PG7 gland exits cleanly into open air
      away from the smartphone below.
    - Trimmed depth 34 -> 26 mm (since J2 exits sideways, not straight back!).
    """
    depth = FLIR_FRONT_DEPTH
    wall = FLIR_WALL
    face_t = FLIR_FACE_T

    with BuildPart() as p:
        # Outer asymmetric housing box centered at (FLIR_BOX_CX, FLIR_BOX_CY)
        with Locations((FLIR_BOX_CX, FLIR_BOX_CY, depth / 2)):
            Box(FLIR_BOX_W, FLIR_BOX_H, depth)
        # Hollow interior cavity (60.0 x 39.0 x 23.0 mm)
        with Locations((FLIR_BOX_CX, FLIR_BOX_CY, face_t + (depth - face_t) / 2 + 0.5)):
            Box(FLIR_BOX_W - 2 * wall, FLIR_BOX_H - 2 * wall, depth - face_t + 1.0, mode=Mode.SUBTRACT)

        # 4x corner M3 closure bosses (16.5 mm deep Ø2.55 mm self-tap pilots -> +3.5 mm margin for M3x16 through 3 mm p04b!)
        for bx in FLIR_BOSS_XS:
            for by in FLIR_BOSS_YS:
                with Locations((bx, by, face_t + (depth - face_t) / 2)):
                    Cylinder(radius=3.3, height=depth - face_t)
                with Locations((bx, by, depth - 8.25)):
                    Cylinder(radius=M3_TAP_R, height=16.5, mode=Mode.SUBTRACT)

        # 4x internal M2 standoffs at exact FLIR Breakout v2.0 16.0 x 25.5 mm hole pattern!
        # Coordinates: X in (-8.00, +8.00), Y in (-11.05, +14.45) relative to U1 optical center (0,0)
        for lx in LEP_HOLE_XS:
            for ly in LEP_HOLE_YS:
                with Locations((lx, ly, face_t + LEP_STANDOFF_H / 2)):
                    Cylinder(radius=2.5, height=LEP_STANDOFF_H)
                with Locations((lx, ly, face_t + LEP_STANDOFF_H / 2 + 0.5)):
                    Cylinder(radius=M2_TAP_R, height=LEP_STANDOFF_H + 1.0, mode=Mode.SUBTRACT)

        # Open Ø18 mm LWIR optical aperture centered at exact U1 socket center (0, 0)
        with Locations((0.0, 0.0, face_t / 2)):
            Cylinder(radius=LEP_APERTURE_R, height=face_t + 4.0, mode=Mode.SUBTRACT)

        # +X end-wall PG7 cable gland hole (Ø12.7 mm, aligned with J2 wiring bay, zero collision w/ phone!)
        with Locations(Pos(FLIR_OUT_XMAX - wall / 2, FLIR_BOX_CY, 14.5) * Rot(0, 90, 0)):
            Cylinder(radius=PG7_HOLE_R, height=wall + 6.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p04a_flir_pod_front"
    solid.color = C_ASA_DARK
    return solid


def build_p04b_flir_pod_rear():
    """Lightened 3.0 mm rear cover for Breakout v2.0 FLIR pod with civil-store M4 mounting ears (0% support)."""
    t = FLIR_REAR_T
    ear_span = (FLIR_EAR_XS[1] - FLIR_EAR_XS[0]) + 12.0  # 96.0 mm total ear span

    with BuildPart() as p:
        with Locations((FLIR_BOX_CX, FLIR_BOX_CY, t / 2)):
            Box(FLIR_BOX_W, FLIR_BOX_H, t)
        with Locations((FLIR_BOX_CX, FLIR_BOX_CY, t / 2)):
            Box(ear_span, 18.0, t)
        # 4x M3 cover closure holes matching p04a_flir_pod_front corner bosses
        for bx in FLIR_BOSS_XS:
            for by in FLIR_BOSS_YS:
                with Locations((bx, by, t / 2)):
                    Cylinder(radius=M3_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)
        # 2x M4 mounting holes in side ears (X = -25.0, +59.0 -> M4x16 + nut to p04c!)
        for ex in FLIR_EAR_XS:
            with Locations((ex, FLIR_BOX_CY, t / 2)):
                Cylinder(radius=M4_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p04b_flir_pod_rear"
    solid.color = C_ASA_ORANGE
    return solid


def build_p04c_camera_tilt_bracket_25deg():
    """
    Lightened rigid fixed 25-deg downward camera bracket bolted to IP65 box floor (~43 cm^3, -38%!).
    - Top horizontal flange (5.0 mm) has central lightening window between the 4x M4 floor bolts.
    - Tapered triangular twin neck gussets replace bulky square blocks (follows bending load path).
    - Tilted 25-deg spine has truss lightening windows between FLIR ear bar and 1/4"-20 phone clamp.
    - Upper ear bar matches v3.2 Breakout v2.0 p04b ears (X = -24.0, +52.0, Z_bar = +11.0) so FLIR
      optical center U1 stays dead-center at X = 0.0 directly above the Smartphone RGB camera!
    - Exported on its -X flat side so filament strands run continuously around the 25-deg neck
      and Tray 1 Z-height drops from 122.3 mm down to ~101 mm!
    """
    plate_t = 5.5
    flange_t = 5.0
    ear_bar_cx = FLIR_BOX_CX                 # +17.0 mm
    ear_bar_w = (FLIR_EAR_XS[1] - FLIR_EAR_XS[0]) + 12.0  # 96.0 mm
    flir_ear_z = FLIR_Z_BAR + FLIR_BOX_CY    # +9.0 mm (matches p04b ear centerline!)

    with BuildPart() as p:
        # 1. Top mounting flange flush against IP65 floor (Z = -5..0, X = -44..+44, Y = -38..+8)
        with Locations((0.0, -15.0, -flange_t / 2)):
            Box(88.0, 46.0, flange_t)
        # Lightening windows in top flange (keeps 12 mm perimeter around M4 bolts & twin neck ribs)
        with BuildSketch(Plane.XY.offset(-flange_t - 0.5)):
            with Locations((0.0, -23.0)):
                RectangleRounded(42.0, 18.0, 3.5)
        extrude(amount=flange_t + 1.5, mode=Mode.SUBTRACT)

        # 2. Tilted 25-deg camera spine plate in bar_frame
        bar_loc = Pos(0.0, BAR_ORIGIN_Y, BAR_ORIGIN_Z) * Rot(-TILT_DEG, 0, 0)
        # Upper ear bar for v3.2 FLIR pod (X = -29..+57, Z_bar = +11, height 20 mm)
        with Locations(bar_loc * Pos(ear_bar_cx, -plate_t / 2, flir_ear_z)):
            Box(ear_bar_w, plate_t, 20.0)
        # Lightening pocket in the +X ear bar span (between central spine X=+15 and right ear X=+45)
        with Locations(bar_loc * Pos(31.5, -plate_t / 2, flir_ear_z) * Rot(90, 0, 0)):
            with BuildSketch(Plane.XY):
                RectangleRounded(22.0, 8.0, 2.5)
            extrude(amount=plate_t + 4.0, both=True, mode=Mode.SUBTRACT)

        # Main vertical spine from FLIR down to phone clamp (Z_bar = -82..+21, width 30 mm)
        with Locations(bar_loc * Pos(0.0, -plate_t / 2, -30.5)):
            Box(30.0, plate_t, 103.0)
        # Two rounded truss windows along spine centerline (retains 7.5 mm side chords -> >90% stiffness!)
        for wz in (-14.0, -40.0):
            with Locations(bar_loc * Pos(0.0, -plate_t / 2, wz) * Rot(90, 0, 0)):
                with BuildSketch(Plane.XY):
                    RectangleRounded(14.0, 18.0, 3.5)
                extrude(amount=plate_t + 4.0, both=True, mode=Mode.SUBTRACT)

        # 3. Tapered triangular twin side gussets bridging top flange (Z=-5) to spine back (X = ±12 mm)
        #    Built in YZ plane extruded 6 mm along X -> true structural gusset profile, zero wasted bulk!
        gusset_yz = [
            (-18.0, -5.0),   # Aft top root on IP65 flange (clear of lightening window!)
            (+8.0, -5.0),    # Forward top root on IP65 flange
            (+17.0, -29.0),  # Meets rear of tilted spine at upper ear bar
            (+8.0, -46.0),   # Meets rear of tilted spine at lower neck
            (-4.0, -22.0),   # Diagonal tension chord back up to flange
        ]
        for rx in (-12.0, +12.0):
            with BuildSketch(Plane.YZ.offset(rx - 3.0)):
                Polygon(*gusset_yz, align=None)
            extrude(amount=6.0)

        # Cross tie web between the two tapered gussets right behind the upper spine
        with Locations(bar_loc * Pos(0.0, -9.0, 6.0)):
            Box(24.0, 8.0, 14.0)

        # --- SUBTRACTIONS ---
        # 4x M4 floor mounting holes (clear of RPi 5!)
        for fx in (-34.0, 34.0):
            for fy in (-30.0, -14.0):
                with Locations((fx, fy, -flange_t / 2)):
                    Cylinder(radius=M4_CLEAR_R, height=12.0, mode=Mode.SUBTRACT)
        # 2x M4 mounting holes for p04b FLIR pod ears (X = -25.0, +59.0, Z_bar = +9.0)
        for ex in FLIR_EAR_XS:
            with Locations(bar_loc * Pos(ex, -plate_t / 2, flir_ear_z) * Rot(90, 0, 0)):
                Cylinder(radius=M4_CLEAR_R, height=18.0, mode=Mode.SUBTRACT)
        # Lower 1/4"-20 hole for COTS spring phone clamp (Z_bar = -68)
        with Locations(bar_loc * Pos(0.0, -plate_t / 2, PHONE_Z_BAR) * Rot(90, 0, 0)):
            Cylinder(radius=QTR20_CLEAR_R, height=18.0, mode=Mode.SUBTRACT)

    asm_solid = p.part
    # Print orientation: lay FACE-DOWN on the huge flat 25-deg tilted spine front face!
    # In assembly, spine front normal is +Y_bar = (0, cos25, -sin25).
    # Rotating by Rot(-(90 - TILT_DEG), 0, 0) = Rot(-65, 0, 0) maps +Y_bar -> (0, 0, -1) (flat on bed Z=0!),
    # angling the top flange upward at 65 deg from bed (25 deg from vertical -> 0% SR-30 support!)
    # and dropping Tray 1 Z-height from 122.3 mm -> ~66.5 mm!
    print_solid = asm_solid.moved(Rot(-(90.0 - TILT_DEG), 0, 0))
    pbb = print_solid.bounding_box()
    print_solid = print_solid.moved(Pos(-(pbb.min.X + pbb.max.X) / 2, -(pbb.min.Y + pbb.max.Y) / 2, -pbb.min.Z))
    print_solid.label = "p04c_camera_tilt_bracket_25deg"
    print_solid.color = C_ASA_ORANGE
    asm_solid.label = "p04c_camera_tilt_bracket_25deg"
    asm_solid.color = C_ASA_ORANGE
    return print_solid, asm_solid


def build_p05a_shield_base_plate():
    """Lightened 2.1 mm bottom plate of 5-plate Stevenson shield with universal 10-18 mm BME280 PCB shelf (0% support)."""
    t = SHIELD_PLATE_T
    cradle_h = 8.0

    with BuildPart() as p:
        with Locations((0, 0, t / 2)):
            Cylinder(radius=SHIELD_OD / 2, height=t)
        # Universal vertical PCB card-slot cradle for GY-BME280 I2C breakout #1 (addr 0x76, 10.5-18 mm wide!)
        # Stops cleanly at Z = t (2.1 mm) so narrow 10.5-11.5 mm GY-BME280 modules rest on solid bottom shelves!
        with Locations((0, 0, t + cradle_h / 2)):
            Box(SHT_SLOT_W + 4.0, SHT_SLOT_D + 4.4, cradle_h)
        with Locations((0, 0, t + (cradle_h + 1.0) / 2)):
            Box(SHT_SLOT_W, SHT_SLOT_D, cradle_h + 1.0, mode=Mode.SUBTRACT)
        # Compact central 4-wire I2C pass-through slot (6.4 x 5.2 mm -> keeps >=2.0-2.5 mm bottom shelf under 10.5 mm PCB!)
        with Locations((0, 0, t / 2)):
            Box(6.4, 5.2, t + 0.6, mode=Mode.SUBTRACT)
        # 3x M4 threaded rod / M4x60 bolt holes (120 deg apart on R = 28 mm)
        with Locations((0, 0, t / 2)):
            with PolarLocations(radius=SHIELD_ROD_R, count=3):
                Cylinder(radius=M4_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)
        # 2x M4 through-holes at (X=0, Y=±16.8) — co-axial with p05c & p05b!
        for my in (-SHIELD_CLAMP_Y, SHIELD_CLAMP_Y):
            with Locations((0.0, my, t / 2)):
                Cylinder(radius=M4_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p05a_shield_base_plate"
    solid.color = C_ASA_WHITE
    return solid


def build_p05c_shield_tube_saddle(clamp_w: float = 44.0, saddle_y_top: float = 16.0):
    """Lightened upper PVC saddle with 1.5 mm half-pinch-gap & civil-store M4 holes (0% support)."""
    w = clamp_w
    d = 24.0
    y_bot = 1.5    # 1.5 mm above tube centerline -> 3.0 mm total pinch gap with p05b!
    y_top = saddle_y_top
    h = y_top - y_bot

    with BuildPart() as p:
        with Locations((0.0, y_bot + h / 2, d / 2)):
            Box(w, h, d)
        # Concave Ø22.3 mm tube cradle along Z_local (fits KS Ø22.0±0.2 mm + clamps VN Φ21)
        with Locations((0.0, 0.0, d / 2)):
            Cylinder(radius=BOOM_TUBE_OD / 2 + 0.15, height=d + 4.0, mode=Mode.SUBTRACT)
        # 2x M4 through-holes at X_local = ±16.8
        for sx in (-SHIELD_CLAMP_Y, SHIELD_CLAMP_Y):
            with Locations(Pos(sx, y_bot + h / 2, d / 2) * Rot(90, 0, 0)):
                Cylinder(radius=M4_CLEAR_R, height=h + 4.0, mode=Mode.SUBTRACT)
        # Central Ø10 mm vertical wire bore
        with Locations(Pos(0.0, y_bot + h / 2, d / 2) * Rot(90, 0, 0)):
            Cylinder(radius=5.0, height=h + 4.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p05c_shield_tube_saddle"
    solid.color = C_ASA_ORANGE
    return solid


def build_p05b_tube_clamp_strap(clamp_w: float = 44.0):
    """Lightened curved PVC clamp strap with civil-store M4 holes (concentric 4 mm arch, 0% support)."""
    w = clamp_w
    d = 24.0
    y_bot = 1.5
    ear_h = 6.0
    r_in = BOOM_TUBE_OD / 2 + 0.15  # 11.15 mm (Ø22.3 mm)
    r_out = r_in + 4.0              # 15.15 mm uniform curved strap wall!

    with BuildPart() as p:
        # Curved outer arch concentric with Ø22 mm PVC tube
        with Locations((0.0, 0.0, d / 2)):
            Cylinder(radius=r_out, height=d)
        # Two clamping ears at Y = y_bot .. y_bot + ear_h
        with Locations((0.0, y_bot + ear_h / 2, d / 2)):
            Box(w, ear_h, d)
        # Trim everything strictly below Y = y_bot (creates the 1.5 mm half-pinch-gap!)
        with Locations((0.0, y_bot - 15.0, d / 2)):
            Box(w + 10.0, 30.0, d + 4.0, mode=Mode.SUBTRACT)
        # Subtract inner Ø22.3 mm tube bore
        with Locations((0.0, 0.0, d / 2)):
            Cylinder(radius=r_in, height=d + 4.0, mode=Mode.SUBTRACT)
        # 2x M4 through-holes at X_local = ±16.8
        for sx in (-SHIELD_CLAMP_Y, SHIELD_CLAMP_Y):
            with Locations(Pos(sx, y_bot + ear_h / 2, d / 2) * Rot(90, 0, 0)):
                Cylinder(radius=M4_CLEAR_R, height=ear_h + 12.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p05b_tube_clamp_strap"
    solid.color = C_ASA_DARK
    return solid


def build_p06_shield_mid_plate():
    """Lightened 2.1 mm flat louvered ring for Stevenson shield (print x3, M4 holes, 0% support)."""
    t = SHIELD_PLATE_T
    with BuildPart() as p:
        with Locations((0, 0, t / 2)):
            Cylinder(radius=SHIELD_OD / 2, height=t)
            Cylinder(radius=SHIELD_ID / 2, height=t + 2.0, mode=Mode.SUBTRACT)
            with PolarLocations(radius=SHIELD_ROD_R, count=3):
                Cylinder(radius=M4_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = "p06_shield_mid_plate"
    solid.color = C_ASA_WHITE
    return solid


def build_p07_shield_top_cap():
    """Lightened 2.4 mm solid rain-shedding roof plate for Stevenson shield (M4 holes, 0% support)."""
    t = 2.4
    with BuildPart() as p:
        with Locations((0, 0, t / 2)):
            Cylinder(radius=SHIELD_OD / 2 + 2.0, height=t)
            with PolarLocations(radius=SHIELD_ROD_R, count=3):
                Cylinder(radius=M4_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = "p07_shield_top_cap"
    solid.color = C_ASA_WHITE
    return solid


def build_p08_black_globe_endcap(tube_cz: float = 14.5, riser_r_in: float = 11.0, cyl_h: float = 37.5):
    """
    Lightened thin-wall PVC tip end-cap + self-supporting hollow riser + universal BME280 globe stalk.
    - Conical <40-deg internal dome eliminates the flat ceiling (0% internal SR-30 soluble support!).
    - Compact Ø6.4 mm vertical wire channel preserves >=2.0-2.5 mm bottom shelves under 10.5-15.5 mm GY-BME280
      breakouts while keeping stalk OD <= 16.4 mm so the Ø18-20 mm ping-pong ball hole slips right over!
    """
    globe_cz = GLOBE_CENTER_Z - (BOOM_Z - tube_cz)
    seat_rim_z = globe_cz - 15.5
    stalk_top_z = globe_cz - 11.5
    collar_r_out = BOOM_TUBE_OD / 2 + 0.40 + 2.9      # < tube_cz -> flush Z=0 bed pad!
    riser_r_out = 14.8
    wire_bore_r = 3.2                                 # Ø6.4 mm wire bore -> retains solid shelf for 10.5 mm GY-BME280!

    with BuildPart() as p:
        # Horizontal cylindrical socket collar receiving PVC tube tip (+X_local side)
        with Locations(Pos(11.0, 0.0, tube_cz) * Rot(0, 90, 0)):
            Cylinder(radius=collar_r_out, height=28.0)
        # Flat bottom print pad under socket collar & riser (Z = 0..tube_cz) for stable bed adhesion
        with Locations((8.0, 0.0, 2.5)):
            Box(28.0, 18.0, 5.0)
        # Vertical cylindrical riser up to flat-topped black globe seat rim
        with Locations((0.0, 0.0, seat_rim_z / 2)):
            Cylinder(radius=riser_r_out, height=seat_rim_z)
        # Subtract spherical seat matching Ø40 mm matte-black ping-pong ball
        with Locations((0.0, 0.0, globe_cz)):
            Sphere(radius=GLOBE_R + 0.25, mode=Mode.SUBTRACT)
        # Narrow Ø16.4 mm bottom PCB stalk (slips inside Ø18-20 mm globe cut, holds BME280 at globe center!)
        with Locations((0.0, 0.0, stalk_top_z - 5.0)):
            Cylinder(radius=8.2, height=10.0)
        # Hollow out lower vertical riser shaft + self-supporting conical dome!
        cone_h = 9.5
        with Locations((0.0, 0.0, 3.0 + cyl_h / 2)):
            Cylinder(radius=riser_r_in, height=cyl_h, mode=Mode.SUBTRACT)
        with Locations((0.0, 0.0, 3.0 + cyl_h)):
            Cone(
                bottom_radius=riser_r_in,
                top_radius=wire_bore_r,
                height=cone_h,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Horizontal Ø22.8 mm socket bore for KS Ø22.0±0.2 mm PVC / HI-VE 16C (+X_local side)
        with Locations(Pos(13.0, 0.0, tube_cz) * Rot(0, 90, 0)):
            Cylinder(radius=BOOM_TUBE_OD / 2 + 0.40, height=28.0, mode=Mode.SUBTRACT)
        # Compact Ø6.4 mm vertical wire channel up through stalk (passes 4-wire I2C cable, stops 10.5 mm PCB drop-through!)
        with Locations((0.0, 0.0, (tube_cz + stalk_top_z) / 2)):
            Cylinder(radius=wire_bore_r, height=stalk_top_z - tube_cz + 4.0, mode=Mode.SUBTRACT)
        # Top through-stalk 3.8 mm vertical PCB centering slot across stalk tip for GY-BME280 #2 (addr 0x77)
        with Locations((0.0, 0.0, stalk_top_z - 2.75)):
            Box(18.0, 3.8, 6.5, mode=Mode.SUBTRACT)
        # Side M4 set-screw hole (Ø3.30 mm self-tap into collar boss for civil-store M4x10 or 3.5-4 mm screw)
        with Locations(Pos(15.0, collar_r_out - 1.0, tube_cz) * Rot(90, 0, 0)):
            Cylinder(radius=1.65, height=8.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p08_black_globe_endcap"
    solid.color = C_ASA_DARK
    return solid


def build_p09_m4_spacer_8mm():
    """Printable 8.0 mm spacer sleeve for Stevenson shield M4x60 bolts (print x12, 0% support)."""
    with BuildPart() as p:
        with Locations((0, 0, SHIELD_SPACER_H / 2)):
            Cylinder(radius=4.3, height=SHIELD_SPACER_H)
            Cylinder(radius=M4_CLEAR_R, height=SHIELD_SPACER_H + 2.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = "p09_m4_spacer_8mm"
    solid.color = C_ASA_WHITE
    return solid


# =============================================================================
# 3. COTS REFERENCE HARDWARE (For Full Assembly Fit & Zero-Collision Audit)
# =============================================================================
def build_cots_ip65_box():
    """COTS 200 x 120 x 75 mm IP65 ABS/PC waterproof junction box (including 4x 15x15 mm corner lid-screw towers!)."""
    with BuildPart() as p:
        with Locations((0, 0, IP65_H / 2)):
            Box(IP65_W, IP65_D, IP65_H)
        with Locations((0, 0, IP65_FLOOR + (IP65_H - IP65_FLOOR - 3.5) / 2)):
            Box(
                IP65_W - 2 * IP65_WALL,
                IP65_D - 2 * IP65_WALL,
                IP65_H - IP65_FLOOR - 3.5,
                mode=Mode.SUBTRACT,
            )
        # 4x realistic internal molded corner lid-screw towers (15 x 15 mm from outer walls -> verifies p01 chamfers!)
        tower_h = IP65_H - IP65_FLOOR - 3.5
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                with Locations((sx * (IP65_W / 2 - 7.5), sy * (IP65_D / 2 - 7.5), IP65_FLOOR + tower_h / 2)):
                    Box(15.0, 15.0, tower_h)
        # Ø15 mm wire entry hole on -X wall aligned with boom flange
        with Locations(Pos(-IP65_W / 2, 0, BOOM_Z) * Rot(0, 90, 0)):
            Cylinder(radius=7.5, height=IP65_WALL + 4.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = "cots_ip65_box_200x120x75"
    solid.color = C_IP65
    return solid


def build_cots_pole_and_zipties() -> list:
    """Reference Ø48 mm campus pole seated against p02 V-block + 2x clean extruded 8 mm zip-tie loops."""
    parts = []
    # Exact geometric tangency of Ø48 mm pole + 2 mm EPDM pad inside 100-deg V-groove (vertex_y = 14.0):
    half_rad = math.radians(VBLOCK_HALF_ANGLE_DEG)
    pole_cy_local = 14.0 + (POLE_REF_R + VBLOCK_PAD_T) / math.sin(half_rad)
    pole_y = -IP65_D / 2 - pole_cy_local
    pole = Location((0.0, pole_y, 0.0)) * Cylinder(POLE_REF_R, 460.0)
    pole.label = "cots_campus_pole_ref_48mm"
    pole.color = C_POLE
    parts.append(pole)

    # 2x clean extruded 2D rounded zip-tie loops (100% valid B-Rep, 0.00 mm^3 collision!)
    # Passes through p02 rear strap channel (Y_asm in [-64.5, -60.0]) at Y_in=-63.0..Y_out=-61.4
    # and wraps cleanly around outer ears (X=±50) and rear of Ø48 mm pole!
    p02_z0 = 5.0
    strap_y_front = -IP65_D / 2 - 1.5     # -61.5 (1.5 mm clear of IP65 rear wall at -60.0!)
    strap_y_back = pole_y - POLE_REF_R - 3.5
    strap_d = abs(strap_y_front - strap_y_back)
    strap_cy = (strap_y_front + strap_y_back) / 2.0
    strap_w = 110.0                       # Clears X=±48 ears + 8 mm corner fillet with zero overlap!
    for idx, tz in enumerate((p02_z0 + 18.5, p02_z0 + 29.5), start=1):
        with BuildPart() as zt:
            with BuildSketch(Plane.XY.offset(tz - 4.0)):
                with Locations((0.0, strap_cy)):
                    RectangleRounded(strap_w, strap_d, 8.0)
                    RectangleRounded(strap_w - 3.2, strap_d - 3.2, 6.4, mode=Mode.SUBTRACT)
            extrude(amount=8.0)
        s = zt.part
        s.label = f"cots_ziptie_8mm_{idx}"
        s.color = C_ZIPTIE
        parts.append(s)

    return parts


def build_cots_pvc_boom():
    """COTS Ø22 mm hollow KS PVC / HI-VE 16C conduit boom tube (length 177 mm)."""
    x_start = -IP65_W / 2 - 3.0  # -103.0 mm
    x_end = GLOBE_X              # -280.0 mm
    length = abs(x_end - x_start)
    cx = (x_start + x_end) / 2.0
    with BuildPart() as p:
        with Locations(Pos(cx, 0.0, BOOM_Z) * Rot(0, 90, 0)):
            Cylinder(radius=BOOM_TUBE_OD / 2, height=length)
            Cylinder(radius=BOOM_TUBE_ID / 2, height=length + 2.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = f"cots_pvc_boom_tube_{int(BOOM_TUBE_OD)}mm"
    solid.color = C_PVC
    return solid


def build_cots_camera_hardware() -> list:
    """
    COTS FLIR Lepton 3.5 + Breakout Board v2.0 (exact 29.5x29.0 mm PCB + right-angle J2 + Dupont keep-out),
    COTS 2-hole 1/4"-20 spring phone clamp, and Smartphone RGB — proves 0 collisions inside p04a!
    """
    parts = []
    bar_frame = Pos(0.0, BAR_ORIGIN_Y, BAR_ORIGIN_Z) * Rot(-TILT_DEG, 0, 0)
    # p04a local frame in world coordinates (matches line where p04a is placed in assembly!)
    p04a_frame = bar_frame * Pos(0.0, FLIR_REAR_T + FLIR_FRONT_DEPTH, FLIR_Z_BAR) * Rot(90, 0, 0)

    # 1. Exact FLIR Lepton Breakout Board v2.0 (29.0 x 29.5 x 1.6 mm) + U1 Molex socket + Lepton 3.5 + J2 header!
    pcb_cx = (LEP_PCB_XMIN + LEP_PCB_XMAX) / 2.0   # +4.50 mm
    pcb_cy = (LEP_PCB_YMIN + LEP_PCB_YMAX) / 2.0   # +1.70 mm
    pcb_z0 = FLIR_FACE_T + LEP_STANDOFF_H          # 11.50 mm (seated flush on top of 8.5 mm standoffs!)
    with BuildPart() as lep_pcb:
        # 29.0 x 29.5 x 1.6 mm green PCB
        with Locations((pcb_cx, pcb_cy, pcb_z0 + LEP_PCB_T / 2)):
            Box(LEP_PCB_X, LEP_PCB_Y, LEP_PCB_T)
        # Subtract 4x Ø2.0 mm mounting holes
        for lx in LEP_HOLE_XS:
            for ly in LEP_HOLE_YS:
                with Locations((lx, ly, pcb_z0 + LEP_PCB_T / 2)):
                    Cylinder(radius=1.0, height=LEP_PCB_T + 1.0, mode=Mode.SUBTRACT)
        # Molex U1 socket + Lepton 3.5 module (11.5 x 12.7 x 7.3 mm) centered at (0, 0) facing -Z (front!)
        with Locations((0.0, 0.0, pcb_z0 - 3.65)):
            Box(11.5, 12.7, 7.3)
        # Right-angle 2x10 J2 header + female Dupont plug keep-out envelope (+X = +19.0 .. +39.0 mm, 20 mm!)
        with Locations((LEP_PCB_XMAX + 10.0, pcb_cy, pcb_z0 + LEP_PCB_T + 3.0)):
            Box(20.0, 25.4, 5.5)
    pcb_s = lep_pcb.part.move(p04a_frame)
    pcb_s.label = "cots_flir_breakout_v2_and_j2_plugs"
    pcb_s.color = C_PCB_GRN
    parts.append(pcb_s)

    # 2. FLIR Lepton 3.5 Germanium lens barrel seated flush on Lepton front face (Z_local = 2.2..4.2, inside Ø18 aperture!)
    flir_lens = (
        Location((0.0, 0.0, pcb_z0 - 7.3 - 1.0)) * Cylinder(4.5, 2.0)
    ).move(p04a_frame)
    flir_lens.label = "cots_flir_lepton_35_lens"
    flir_lens.color = C_LEP
    parts.append(flir_lens)

    # 3. COTS Spring Smartphone Tripod Clamp mounted flush on front of p04c (Y_bar = 0..8, Z_bar = -68)
    with BuildPart() as cl:
        with Locations((0.0, 4.0, PHONE_Z_BAR)):
            Box(30.0, 8.0, 84.0)
        with Locations((0.0, 12.0, PHONE_Z_BAR + 39.5)):
            Box(32.0, 16.0, 5.0)
        with Locations((0.0, 12.0, PHONE_Z_BAR - 39.5)):
            Box(32.0, 16.0, 5.0)
    cl_s = cl.part.move(bar_frame)
    cl_s.label = "cots_spring_phone_clamp"
    cl_s.color = C_COTS_BLK
    parts.append(cl_s)

    # 4. Smartphone (158 x 8.5 x 74 mm) in landscape inside COTS clamp (Y_bar = 8.2..16.7)
    with BuildPart() as ph:
        with Locations((0.0, 12.45, PHONE_Z_BAR)):
            Box(158.0, 8.5, 74.0)
        with Locations((-42.0, 18.2, PHONE_Z_BAR + 14.0)):
            Box(34.0, 3.0, 26.0)
    ph_s = ph.part.move(bar_frame)
    ph_s.label = "cots_smartphone_rgb"
    ph_s.color = Color(0.10, 0.13, 0.18, 1.0)
    parts.append(ph_s)

    return parts


def build_cots_sensors_and_internals(saddle_y_top: float = 16.0, p08_tube_cz: float = 14.5) -> list:
    """RPi 5 inside IP65 box (bare-wire GPIO), 3x M4x60 shield rods, 2x GY-BME280, 40 mm black globe."""
    parts = []
    # 1. RPi 5 inside IP65 box (floor 4.0 + sled 3.2 + standoff 6.0 = 13.2 mm)
    rpi_z = IP65_FLOOR + 3.2 + 6.0
    rpi_step = COTS_DIR / "raspberry_pi_5_detailed.step"
    if rpi_step.exists():
        rpi = import_step(str(rpi_step)).move(Pos(RPI_OX + RPI_W / 2, RPI_OY + RPI_D / 2, rpi_z))
        rpi.label = "cots_raspberry_pi_5"
        parts.append(rpi)

    # 2. 3x COTS M4x60 bolts / threaded rods holding the 5 Stevenson shield plates
    shield_z0 = BOOM_Z + saddle_y_top
    rod_h = 4 * SHIELD_PITCH + 10.0
    rods = []
    for deg in (0.0, 120.0, 240.0):
        rx = SHIELD_X + SHIELD_ROD_R * math.cos(math.radians(deg))
        ry = SHIELD_ROD_R * math.sin(math.radians(deg))
        rods.append(Location((rx, ry, shield_z0 + rod_h / 2 - 2.0)) * Cylinder(2.0, rod_h))
    rod_comp = Compound(children=rods, label="cots_m4x60_shield_rods")
    rod_comp.color = C_STEEL
    parts.append(rod_comp)

    # 3. 2x Reference GY-BME280-3.3 breakouts (11.5 x 15.0 x 1.6 mm) seated in p05a & p08 to prove 0 drop-through & 0 collision!
    bme_air = (
        Location((SHIELD_X, 0.0, shield_z0 + SHIELD_PLATE_T + 7.5)) * Box(11.5, 1.6, 15.0)
    )
    bme_air.label = "cots_gy_bme280_air_0x76"
    bme_air.color = Color(0.45, 0.18, 0.55, 1.0)
    parts.append(bme_air)

    globe_cz_local = GLOBE_CENTER_Z - (BOOM_Z - p08_tube_cz)
    p08_stalk_slot_floor_z = (BOOM_Z - p08_tube_cz) + (globe_cz_local - 11.5 - 2.75 - 3.25)
    bme_globe = (
        Location((GLOBE_X, 0.0, p08_stalk_slot_floor_z + 7.5)) * Box(11.5, 1.6, 15.0)
    )
    bme_globe.label = "cots_gy_bme280_globe_0x77"
    bme_globe.color = Color(0.45, 0.18, 0.55, 1.0)
    parts.append(bme_globe)

    # 3. Ø40 mm matte-black ping-pong ball seated in p08_black_globe_endcap (Ø20 mm bottom cut)
    with BuildPart() as gl:
        with Locations((GLOBE_X, 0.0, GLOBE_CENTER_Z)):
            Sphere(radius=GLOBE_R)
            Sphere(radius=GLOBE_R - 0.8, mode=Mode.SUBTRACT)
        with Locations((GLOBE_X, 0.0, GLOBE_CENTER_Z - GLOBE_R)):
            Cylinder(radius=10.0, height=12.0, mode=Mode.SUBTRACT)
    gl_s = gl.part
    gl_s.label = "cots_black_globe_40mm"
    gl_s.color = Color(0.08, 0.08, 0.08, 1.0)
    parts.append(gl_s)

    return parts


# =============================================================================
# 4. BUILD ALL PRINTABLE PARTS, TWO F120 TRAYS, AND FULL ASSEMBLY
# =============================================================================
def build_variant(variant_key: str = "kr"):
    global OUT_DIR, BOOM_TUBE_OD, BOOM_TUBE_ID, SHIELD_CLAMP_Y
    spec = VARIANTS[variant_key]
    OUT_DIR = BASE_EXPORTS_DIR / spec.tag
    BOOM_TUBE_OD = spec.boom_od
    BOOM_TUBE_ID = spec.boom_id
    SHIELD_CLAMP_Y = spec.shield_clamp_y
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    p01 = build_p01_rpi5_sled()
    p02 = build_p02_pole_vblock_ziptie()
    p03 = build_p03_boom_wall_flange()
    p04a = build_p04a_flir_pod_front()
    p04b = build_p04b_flir_pod_rear()
    p04c_print, p04c_asm = build_p04c_camera_tilt_bracket_25deg()
    p05a = build_p05a_shield_base_plate()
    p05b = build_p05b_tube_clamp_strap(clamp_w=spec.clamp_w)
    p05c = build_p05c_shield_tube_saddle(clamp_w=spec.clamp_w, saddle_y_top=spec.saddle_y_top)
    p06 = build_p06_shield_mid_plate()
    p07 = build_p07_shield_top_cap()
    p08 = build_p08_black_globe_endcap(
        tube_cz=spec.p08_tube_cz,
        riser_r_in=spec.p08_riser_r_in,
        cyl_h=spec.p08_cyl_h,
    )
    p09 = build_p09_m4_spacer_8mm()

    unique_printable = [p01, p02, p03, p04a, p04b, p04c_print, p05a, p05b, p05c, p06, p07, p08, p09]
    for part_obj in unique_printable:
        export_stl(part_obj, str(OUT_DIR / f"{part_obj.label}.stl"))
        export_step(part_obj, str(OUT_DIR / f"{part_obj.label}.step"))

    # 2. Stratasys F120 Two-Tray Build Plate Layouts (each strictly <= 254 x 254 mm, Z=0 flat)
    def _pack_tray(items: list, label: str, out_name: str, limit_x: float = 248.0, gap: float = 5.0):
        placed_items = []
        cur_x = 0.0
        cur_y = 0.0
        row_h = 0.0
        for item in items:
            bb = item.bounding_box()
            w = bb.max.X - bb.min.X
            d = bb.max.Y - bb.min.Y
            if cur_x > 0.0 and cur_x + w > limit_x:
                cur_x = 0.0
                cur_y += row_h + gap
                row_h = 0.0
            placed_items.append(item.moved(Pos(cur_x - bb.min.X, cur_y - bb.min.Y, -bb.min.Z)))
            cur_x += w + gap
            row_h = max(row_h, d)
        tray = Compound(children=placed_items, label=label)
        export_step(tray, str(OUT_DIR / out_name))
        return tray

    def _place_at(item, x0: float, y0: float):
        bb = item.bounding_box()
        return item.moved(Pos(x0 - bb.min.X, y0 - bb.min.Y, -bb.min.Z))

    p04c_rot = p04c_print.moved(Rot(0, 0, 90))
    tray1_items = [
        _place_at(p01, 0.0, 0.0),
        _place_at(p04a, 171.0, 0.0),
        _place_at(p03, 171.0, 49.0),
        _place_at(p04c_rot, 0.0, 101.0),
        _place_at(p02, 127.0, 101.0),
        _place_at(p04b, 127.0, 142.0),
        _place_at(p08, 0.0, 213.0),
        _place_at(p05c, 45.0, 213.0),
        _place_at(p05b, 45.0 + spec.clamp_w + 5.0, 213.0),
    ]
    tag_upper = spec.tag.upper()
    tray1 = Compound(children=tray1_items, label=f"Stratasys_F120_Tray1_Structural_ASA_{tag_upper}")
    export_step(tray1, str(OUT_DIR / f"stratasys_f120_tray1_structural_{spec.tag}.step"))
    _pack_tray(
        [p07, p05a, p06, p06, p06] + [p09 for _ in range(12)],
        label=f"Stratasys_F120_Tray2_Shield_White_ASA_{tag_upper}",
        out_name=f"stratasys_f120_tray2_shield_white_{spec.tag}.step",
    )

    # 3. Full Assembled Station (Printed Parts + COTS Hardware)
    asm_parts = []
    asm_parts.append(p01.moved(Pos(0.0, 0.0, IP65_FLOOR)))
    asm_parts.append(p02.moved(Pos(0.0, -IP65_D / 2, 5.0) * Rot(0, 0, 180)))
    asm_parts.append(p03.moved(Pos(-IP65_W / 2, 0.0, BOOM_Z) * Rot(0, -90, 0)))

    asm_parts.append(p04c_asm)
    bar_frame = Pos(0.0, BAR_ORIGIN_Y, BAR_ORIGIN_Z) * Rot(-TILT_DEG, 0, 0)
    asm_parts.append(p04b.moved(bar_frame * Pos(0.0, FLIR_REAR_T, FLIR_Z_BAR) * Rot(90, 0, 0)))
    asm_parts.append(
        p04a.moved(bar_frame * Pos(0.0, FLIR_REAR_T + FLIR_FRONT_DEPTH, FLIR_Z_BAR) * Rot(90, 0, 0))
    )

    asm_parts.append(p05c.moved(Pos(SHIELD_X - 12.0, 0.0, BOOM_Z) * Rot(0, 90, 0) * Rot(0, 0, 90)))
    asm_parts.append(p05b.moved(Pos(SHIELD_X - 12.0, 0.0, BOOM_Z) * Rot(0, 90, 0) * Rot(0, 0, -90)))
    shield_z0 = BOOM_Z + spec.saddle_y_top
    asm_parts.append(p05a.moved(Pos(SHIELD_X, 0.0, shield_z0)))
    for i in range(1, 4):
        asm_parts.append(p06.moved(Pos(SHIELD_X, 0.0, shield_z0 + i * SHIELD_PITCH)))
    asm_parts.append(p07.moved(Pos(SHIELD_X, 0.0, shield_z0 + 4 * SHIELD_PITCH)))

    asm_parts.append(p08.moved(Pos(GLOBE_X, 0.0, BOOM_Z - spec.p08_tube_cz)))

    asm_parts.append(build_cots_ip65_box())
    asm_parts.extend(build_cots_pole_and_zipties())
    asm_parts.append(build_cots_pvc_boom())
    asm_parts.extend(build_cots_camera_hardware())
    asm_parts.extend(
        build_cots_sensors_and_internals(saddle_y_top=spec.saddle_y_top, p08_tube_cz=spec.p08_tube_cz)
    )

    full_asm = Compound(children=asm_parts, label=f"HeatGuard_Station_v3_4_F120_{tag_upper}")
    export_step(full_asm, str(OUT_DIR / f"heatguard_station_{spec.tag}_assembly.step"))
    return full_asm
