"""
HeatGuard Station v3.1 — Stratasys F120 Printable + Max-COTS Pole-Mount Edition
===============================================================================
Direct bare-wire GPIO build (no Mini-HAT PCB) designed for Stratasys F120
(254 x 254 x 254 mm, ASA) after resolving all v3.0 independent audit blockers:
  - Upgraded COTS IP65 box to 200 x 120 x 75 mm (46.5 mm USB-C plug clearance +
    2x internal air volume for RPi 5 thermal margin).
  - Rear pole adapter (p02) adds an 18 mm open standoff air-gap behind IP65 box
    so M6 U-bolt washers & nuts tighten cleanly outside the box without drilling
    U-bolt holes into the IP65 enclosure (and boosts rear cooling).
  - Fixed 25-deg rigid camera bracket (p04c) replaces drooping mini ball-head,
    bolted to IP65 floor outside RPi 5 footprint (Y = -30, -14 mm).
  - FLIR pod (p04a + p04b) deepened to 38 mm (21.4 mm clear behind Breakout v2.0
    for 2x10 header + wiring) with rear PG7 gland hole for round shielded Cat5e.
  - Stevenson shield clamp (p05a + p05b + p05c) shares one aligned M3x40 bolt
    axis (Y = ±15.5 mm) with a 3.0 mm real pinch gap on Ø21 mm PVC.
  - Black globe end-cap (p08) has Ø21.8 mm PVC bore, Ø12 mm wire channel, narrow
    stalk suspending AM2302 #2 open in air at exact globe center (Ø20 mm ball cut).
  - Corrected F120 ASA self-tap pilot holes (M2 Ø1.65, M3 Ø2.55) and M2.5 nut traps.
"""

from __future__ import annotations

import math
from pathlib import Path

from build123d import (
    Box,
    BuildLine,
    BuildPart,
    BuildSketch,
    Circle,
    Color,
    Compound,
    Cylinder,
    FilletPolyline,
    Location,
    Locations,
    Mode,
    Plane,
    PolarLocations,
    Pos,
    RegularPolygon,
    Rot,
    Sphere,
    export_step,
    export_stl,
    extrude,
    import_step,
    sweep,
)

# =============================================================================
# 1. PARAMETRIC DIMENSIONS (mm)
# =============================================================================
OUT_DIR = Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/exports_v3_f120")
COTS_DIR = Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/cots")

# COTS IP65 Junction Box: Standard 200 x 120 x 75 mm ABS/PC waterproof enclosure
IP65_W = 200.0
IP65_D = 120.0
IP65_H = 75.0
IP65_BASE_H = 58.0      # Base height before lid gasket seam (Z = 0..58)
IP65_WALL = 3.5
IP65_FLOOR = 4.0

# COTS Ø48 mm Vertical Pole & M6 U-Bolt (DN40)
POLE_OD = 48.0
POLE_R = POLE_OD / 2.0
UBOLT_PITCH_X = 56.0    # M6 U-bolt leg center-to-center for Ø48 mm pipe
UBOLT_PITCH_Z = 34.0    # Vertical spacing between upper & lower U-bolt
UBOLT_HOLE_R = 3.4      # Ø6.8 mm clearance for M6 U-bolt (change to 4.5 for M8)
POLE_STANDOFF_GAP = 18.0  # Open air gap behind IP65 rear wall for M6 U-bolt nuts + cooling

# COTS Ø21 mm PVC Conduit Boom Tube (TCVN 8491 OD 21.0-21.3 mm, ID ~17 mm)
BOOM_TUBE_OD = 21.0
BOOM_TUBE_ID = 17.0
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

# FLIR Lepton 3.5 + Breakout Board v2.0 (25.5 x 29.0 x 1.6 mm)
LEP_HOLE_DX = 20.5
LEP_HOLE_DY = 24.0
LEP_APERTURE_R = 8.0    # Ø16 mm unobstructed LWIR window (>60 deg FOV)
LEP_STANDOFF_H = 7.5
FLIR_POD_W = 44.0
FLIR_POD_H = 44.0
FLIR_FRONT_DEPTH = 34.0  # 3.5 face + 7.5 standoff + 1.6 PCB + 21.4 mm rear wiring bay!
FLIR_REAR_T = 4.0

# AM2302 (DHT22) Sensor Body (15.1 x 7.7 x 25.1 mm + F120 clearance)
SENSOR_W = 15.6
SENSOR_D = 8.4

# 5-Plate Stevenson Radiation Shield (Modular flat plates + 3x M3x60 rods)
SHIELD_X = -200.0       # 100 mm clear of IP65 -X wall (-100) and 54 mm clear of p03 flange
SHIELD_OD = 76.0
SHIELD_ID = 36.0
SHIELD_PLATE_T = 2.6
SHIELD_SPACER_H = 8.0
SHIELD_PITCH = SHIELD_PLATE_T + SHIELD_SPACER_H  # 10.6 mm
SHIELD_ROD_R = 28.0
SHIELD_CLAMP_Y = 15.5   # Shared M3x40 bolt pitch across p05a, p05b, p05c!

# Black Globe End-Cap (40 mm matte-black ping-pong ball at boom tip)
GLOBE_X = -280.0        # 20+ mm clear airflow gap from shield (-200 - 40 = -240 vs -280 + 20 = -260)
GLOBE_DIA = 40.0
GLOBE_R = GLOBE_DIA / 2.0
GLOBE_CENTER_Z = 92.0

# Rigid 25-deg Tilted Camera Bracket Frame (hanging below IP65 box, zero collisions!)
TILT_DEG = 25.0
BAR_ORIGIN_Y = 18.0
BAR_ORIGIN_Z = -48.0    # FLIR top sits at Z_world = -19 mm (19 mm clear below Z=0 box!)
FLIR_Z_BAR = 10.0       # FLIR pod spans Z_bar in [-12, +32]
PHONE_Z_BAR = -68.0     # Phone clamp spans Z_bar in [-110, -26] -> 14 mm clear of FLIR!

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


# =============================================================================
# 2. PRINT-READY 3D PARTS (Built flat on Z=0 for Stratasys F120)
# =============================================================================
def build_p01_rpi5_sled():
    """Internal RPi 5 mounting sled for 200x120x75 IP65 box floor (0% support)."""
    sled_w = 166.0
    sled_d = 96.0
    base_t = 3.5
    standoff_h = 6.0
    rpi_holes = [
        (RPI_OX + 3.5, RPI_OY + 3.5),
        (RPI_OX + 3.5 + RPI_HOLE_DX, RPI_OY + 3.5),
        (RPI_OX + 3.5, RPI_OY + 3.5 + RPI_HOLE_DY),
        (RPI_OX + 3.5 + RPI_HOLE_DX, RPI_OY + 3.5 + RPI_HOLE_DY),
    ]

    with BuildPart() as p:
        with Locations((0, 0, base_t / 2)):
            Box(sled_w, sled_d, base_t)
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
        # 4x slotted corner holes (M4) for IP65 box floor bosses
        for sx in (-72.0, 72.0):
            for sy in (-38.0, 38.0):
                with Locations((sx, sy, base_t / 2)):
                    Box(10.0, 4.5, base_t + 2.0, mode=Mode.SUBTRACT)
        # 4x M4 pass-through holes matching p04c camera bracket floor bolts (clear of RPi 5!)
        for cx in (-34.0, 34.0):
            for cy in (-30.0, -14.0):
                with Locations((cx, cy, base_t / 2)):
                    Cylinder(radius=M4_CLEAR_R, height=base_t + 2.0, mode=Mode.SUBTRACT)
        # Airflow cutout under RPi 5 CPU
        with Locations((RPI_OX + RPI_W / 2, RPI_OY + RPI_D / 2, base_t / 2)):
            Box(36.0, 28.0, base_t + 2.0, mode=Mode.SUBTRACT)
        # Cable tie-down slots in +X wiring bay (Wago 221-415 & shielded cable strain relief)
        for ty in (-24.0, 0.0, 24.0):
            with Locations((52.0, ty, base_t / 2)):
                Box(4.5, 10.0, base_t + 2.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p01_rpi5_internal_sled"
    solid.color = C_ASA_DARK
    return solid


def build_p02_pole_ubolt_adapter():
    """
    Rear Ø48 mm pole saddle + 18 mm open standoff rails (prints upright Z=0..50, 0% overhang!).
    - Standoff rails (X = ±45 mm, Y_local = 0..18) create an 18 mm open air gap behind the
      IP65 rear wall so M6 U-bolt washers & nuts tighten cleanly OUTSIDE the IP65 box!
    - Height = 50 mm (Z_asm = 4..54 mm < 58 mm lid seam -> lid opens without unbolting).
    """
    w = 104.0
    h = 50.0          # Extruded vertically along Z_local (print axis!)
    saddle_t = 18.0   # Main saddle block Y_local = 18..36
    rail_w = 14.0     # Left & right standoff rails at X = ±45 mm (inner edge ±38, clear of ±28 U-bolt!)
    pole_cy = POLE_STANDOFF_GAP + 10.0 + POLE_R  # 18 + 10 + 24 = 52.0 mm (min wall = 10 mm)

    with BuildPart() as p:
        # Main saddle plate (Y_local = 18..36)
        with Locations((0.0, POLE_STANDOFF_GAP + saddle_t / 2, h / 2)):
            Box(w, saddle_t, h)
        # Two vertical standoff rails bridging Y_local = 0..18 to IP65 rear wall
        for rx in (-(w / 2 - rail_w / 2), +(w / 2 - rail_w / 2)):
            with Locations((rx, POLE_STANDOFF_GAP / 2, h / 2)):
                Box(rail_w, POLE_STANDOFF_GAP, h)
        # Concave Ø48.6 mm pole cradle along Z_local (vertical in both print & assembly!)
        with Locations((0.0, pole_cy, h / 2)):
            Cylinder(radius=POLE_R + 0.3, height=h + 4.0, mode=Mode.SUBTRACT)
        # 4x M6 U-bolt through-holes through saddle plate (X = ±28, Z_local = 8, 42)
        for ux in (-UBOLT_PITCH_X / 2, UBOLT_PITCH_X / 2):
            for uz in (h / 2 - UBOLT_PITCH_Z / 2, h / 2 + UBOLT_PITCH_Z / 2):
                with Locations(Pos(ux, POLE_STANDOFF_GAP + saddle_t / 2, uz) * Rot(90, 0, 0)):
                    Cylinder(radius=UBOLT_HOLE_R, height=saddle_t + 6.0, mode=Mode.SUBTRACT)
        # 4x M4 DIN 912 SHCS mounting holes through standoff rails to IP65 rear wall
        for mx in (-45.0, 45.0):
            for mz in (11.0, h - 11.0):
                with Locations(Pos(mx, (POLE_STANDOFF_GAP + saddle_t) / 2, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=M4_CLEAR_R, height=POLE_STANDOFF_GAP + saddle_t + 6.0, mode=Mode.SUBTRACT)
                # Rear counterbore Ø8.4 mm for M4x30 DIN 912 socket head cap screw
                with Locations(Pos(mx, POLE_STANDOFF_GAP + saddle_t - 3.5, mz) * Rot(90, 0, 0)):
                    Cylinder(radius=4.2, height=8.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p02_pole_ubolt_adapter"
    solid.color = C_ASA_DARK
    return solid


def build_p03_boom_wall_flange():
    """Split-pinch socket flange bolted to IP65 -X wall holding Ø21 mm PVC boom (with gusset)."""
    flange_w = 44.0
    flange_t = 6.0
    socket_h = 34.0
    socket_r_out = BOOM_TUBE_OD / 2 + 5.0   # 15.5 mm
    socket_r_in = BOOM_TUBE_OD / 2 + 0.30   # 10.80 mm (snug slip-fit for 21.0-21.3 mm uPVC)

    with BuildPart() as p:
        # Flat square mounting flange on Z=0
        with Locations((0, 0, flange_t / 2)):
            Box(flange_w, flange_w, flange_t)
        # Root reinforcing collar (reduces Z-layer stress concentration at socket base)
        with Locations((0, 0, flange_t + 3.0)):
            Cylinder(radius=socket_r_out + 2.5, height=6.0)
        # Vertical socket boss
        with Locations((0, 0, flange_t + socket_h / 2)):
            Cylinder(radius=socket_r_out, height=socket_h)
        # Side pinch clamping ears (+Y side, 15 mm wide -> M4x25 bolt + nut + washer)
        with Locations((0, socket_r_out + 4.0, flange_t + socket_h / 2)):
            Box(15.0, 14.0, socket_h)
        # Inner Ø21.6 mm bore for PVC tube (stops 3 mm before back face as tube shoulder)
        with Locations((0, 0, 3.0 + (flange_t + socket_h) / 2)):
            Cylinder(radius=socket_r_in, height=flange_t + socket_h, mode=Mode.SUBTRACT)
        # Central Ø15 mm wire pass-through hole through flange back
        with Locations((0, 0, flange_t / 2)):
            Cylinder(radius=7.5, height=flange_t + 4.0, mode=Mode.SUBTRACT)
        # Split pinch slot along +Y side (3.0 mm wide for strong clamping)
        with Locations((0, socket_r_out + 2.0, flange_t + socket_h / 2)):
            Box(3.0, 24.0, socket_h + 2.0, mode=Mode.SUBTRACT)
        # 2x M4 pinch bolt holes across split ears (use M4x25!)
        for bz in (flange_t + 10.0, flange_t + socket_h - 8.0):
            with Locations(Pos(0, socket_r_out + 5.5, bz) * Rot(0, 90, 0)):
                Cylinder(radius=M4_CLEAR_R, height=20.0, mode=Mode.SUBTRACT)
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
    """Deep (34 mm) weatherproof front shell for FLIR Lepton 3.5 + Breakout v2.0 (prints face-down)."""
    w = FLIR_POD_W
    h = FLIR_POD_H
    depth = FLIR_FRONT_DEPTH
    wall = 3.0
    face_t = 3.5

    with BuildPart() as p:
        with Locations((0, 0, depth / 2)):
            Box(w, h, depth)
        # Deep hollow cavity (30.5 mm internal -> 21.4 mm clear behind Breakout v2.0 PCB!)
        with Locations((0, 0, face_t + (depth - face_t) / 2 + 0.5)):
            Box(w - 2 * wall, h - 2 * wall, depth - face_t + 1.0, mode=Mode.SUBTRACT)
        # 4x corner M3 bosses with 14.0 mm deep pilot holes (accepts M3x16 through 4 mm p04b cleanly!)
        for bx in (-17.5, 17.5):
            for by in (-17.5, 17.5):
                with Locations((bx, by, face_t + (depth - face_t) / 2)):
                    Cylinder(radius=3.5, height=depth - face_t)
                with Locations((bx, by, depth - 7.0)):
                    Cylinder(radius=M3_TAP_R, height=14.0, mode=Mode.SUBTRACT)
        # 4x internal vertical M2 standoffs (proper Ø1.65 mm self-tap pilot for M2x8)
        for lx in (-LEP_HOLE_DX / 2, LEP_HOLE_DX / 2):
            for ly in (-LEP_HOLE_DY / 2, LEP_HOLE_DY / 2):
                with Locations((lx, ly, face_t + LEP_STANDOFF_H / 2)):
                    Cylinder(radius=2.6, height=LEP_STANDOFF_H)
                with Locations((lx, ly, face_t + LEP_STANDOFF_H / 2 + 0.5)):
                    Cylinder(radius=M2_TAP_R, height=LEP_STANDOFF_H + 1.0, mode=Mode.SUBTRACT)
        # Open Ø16 mm LWIR optical aperture on Z=0 front face (zero plastic in IR path)
        with Locations((0, 0, face_t / 2)):
            Cylinder(radius=LEP_APERTURE_R, height=face_t + 4.0, mode=Mode.SUBTRACT)
        # Bottom (-Y) PG7 cable gland hole (Ø12.7 mm, Z=23.5 mm behind PCB -> natural downward drip-loop!)
        with Locations(Pos(0.0, -h / 2 + wall / 2, 23.5) * Rot(90, 0, 0)):
            Cylinder(radius=PG7_HOLE_R, height=wall + 6.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p04a_flir_pod_front"
    solid.color = C_ASA_DARK
    return solid


def build_p04b_flir_pod_rear():
    """Flat rear cover for FLIR pod with M3 mounting ears (0% support; PG7 moved to p04a bottom)."""
    w = FLIR_POD_W
    h = FLIR_POD_H
    t = FLIR_REAR_T
    ear_span = 62.0

    with BuildPart() as p:
        with Locations((0, 0, t / 2)):
            Box(w, h, t)
        with Locations((0, 0, t / 2)):
            Box(ear_span, 18.0, t)
        # 4x M3 cover closure holes matching p04a_flir_pod_front
        for bx in (-17.5, 17.5):
            for by in (-17.5, 17.5):
                with Locations((bx, by, t / 2)):
                    Cylinder(radius=M3_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)
        # 2x M3 mounting holes in side ears (X = ±26.5 mm -> M3x16 + nut to p04c!)
        for ex in (-26.5, 26.5):
            with Locations((ex, 0, t / 2)):
                Cylinder(radius=M3_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p04b_flir_pod_rear"
    solid.color = C_ASA_ORANGE
    return solid


def build_p04c_camera_tilt_bracket_25deg():
    """
    Rigid fixed 25-deg downward camera bracket bolted directly to IP65 box floor (replaces drooping ball-head).
    - Top horizontal flange bolts to IP65 floor at X = ±34, Y = -30 & -14 (100% clear of RPi 5!).
    - Rigid 25-deg front spine holds FLIR Pod at Z_bar = +10 and COTS Phone Clamp at Z_bar = -68
      with 14 mm clearance between FLIR & phone and 19 mm clearance below IP65 box!
    - Exported in print-ready flat orientation (rotated so the 25-deg spine lies flat on Z=0).
    """
    rad = math.radians(TILT_DEG)
    plate_t = 6.0

    # Build in assembly orientation first, then rotate to print-ready flat orientation
    with BuildPart() as p:
        # 1. Top mounting flange flush against IP65 floor (Z = -6..0, X = -44..+44, Y = -38..+8)
        with Locations((0.0, -15.0, -3.0)):
            Box(88.0, 46.0, 6.0)

        # 2. Tilted 25-deg camera spine plate in bar_frame
        bar_loc = Pos(0.0, BAR_ORIGIN_Y, BAR_ORIGIN_Z) * Rot(-TILT_DEG, 0, 0)
        # Upper ear bar for FLIR pod (Z_bar = +10, width 62 mm, Y_bar = -6..0)
        with Locations(bar_loc * Pos(0.0, -plate_t / 2, FLIR_Z_BAR)):
            Box(62.0, plate_t, 24.0)
        # Main vertical spine from FLIR down to phone clamp (Z_bar = -82..+22, width 30 mm)
        with Locations(bar_loc * Pos(0.0, -plate_t / 2, -30.0)):
            Box(30.0, plate_t, 104.0)

        # 3. Rigid connecting neck + twin side ribs bridging top flange (Z=-6) to tilted spine back (Y_bar=-6)
        #    Back of tilted spine at Z_bar=+10 is at (Y = 18 - 6*cos25 + 10*sin25 = 16.8, Z = -48 + 6*sin25 + 10*cos25 = -36.4)
        for rx in (-11.0, +11.0):
            with Locations((rx, -2.0, -21.0)):
                Box(8.0, 32.0, 34.0)
        # Lower horizontal gusset tie connecting neck to spine rear
        with Locations(bar_loc * Pos(0.0, -12.0, 8.0)):
            Box(30.0, 14.0, 20.0)

        # --- SUBTRACTIONS ---
        # 4x M4 floor mounting holes (clear of RPi 5!)
        for fx in (-34.0, 34.0):
            for fy in (-30.0, -14.0):
                with Locations((fx, fy, -3.0)):
                    Cylinder(radius=M4_CLEAR_R, height=12.0, mode=Mode.SUBTRACT)
        # 2x M3 mounting holes for p04b FLIR pod ears (X = ±26.5, Z_bar = +10)
        for ex in (-26.5, 26.5):
            with Locations(bar_loc * Pos(ex, -plate_t / 2, FLIR_Z_BAR) * Rot(90, 0, 0)):
                Cylinder(radius=M3_CLEAR_R, height=18.0, mode=Mode.SUBTRACT)
        # Lower 1/4"-20 hole for COTS spring phone clamp (Z_bar = -68)
        with Locations(bar_loc * Pos(0.0, -plate_t / 2, PHONE_Z_BAR) * Rot(90, 0, 0)):
            Cylinder(radius=QTR20_CLEAR_R, height=18.0, mode=Mode.SUBTRACT)

    asm_solid = p.part
    # Rotate onto its flat top flange (flip upside down: Z_asm=0 -> Z_print=0) for easy printing!
    bb = asm_solid.bounding_box()
    print_solid = asm_solid.moved(Rot(180, 0, 0))
    pbb = print_solid.bounding_box()
    print_solid = print_solid.moved(Pos(-(pbb.min.X + pbb.max.X) / 2, -(pbb.min.Y + pbb.max.Y) / 2, -pbb.min.Z))
    print_solid.label = "p04c_camera_tilt_bracket_25deg"
    print_solid.color = C_ASA_ORANGE
    asm_solid.label = "p04c_camera_tilt_bracket_25deg"
    asm_solid.color = C_ASA_ORANGE
    return print_solid, asm_solid


def build_p05a_shield_base_plate():
    """Bottom plate of 5-plate Stevenson shield — holes aligned with p05b/p05c at (0, ±15.5) (0% support)."""
    t = SHIELD_PLATE_T
    cradle_h = 10.0

    with BuildPart() as p:
        with Locations((0, 0, t / 2)):
            Cylinder(radius=SHIELD_OD / 2, height=t)
        # Internal AM2302 #1 clip cradle
        with Locations((0, 0, t + cradle_h / 2)):
            Box(SENSOR_W + 4.4, SENSOR_D + 4.4, cradle_h)
            Box(SENSOR_W, SENSOR_D, cradle_h + 1.0, mode=Mode.SUBTRACT)
        # Central wire pass-through slot (12.0 x 7.6 mm fits inside 8.4 mm cradle cleanly without undercutting walls)
        with Locations((0, 0, t / 2)):
            Box(12.0, 7.6, t + 0.4, mode=Mode.SUBTRACT)
        # 3x M3 threaded rod holes (120 deg apart on R = 28 mm)
        with Locations((0, 0, t / 2)):
            with PolarLocations(radius=SHIELD_ROD_R, count=3):
                Cylinder(radius=M3_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)
        # 2x M3 through-holes at (X=0, Y=±15.5) — EXACTLY co-axial with p05c & p05b!
        for my in (-SHIELD_CLAMP_Y, SHIELD_CLAMP_Y):
            with Locations((0.0, my, t / 2)):
                Cylinder(radius=M3_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p05a_shield_base_plate"
    solid.color = C_ASA_WHITE
    return solid


def build_p05c_shield_tube_saddle():
    """Upper Ø21 mm PVC saddle with 1.5 mm half-pinch-gap (prints upright along tube axis, 0% support)."""
    w = 42.0       # Local X -> Assembly Y
    d = 26.0       # Local Z -> Assembly X (extrusion height along tube axis)
    y_bot = 1.5    # 1.5 mm above tube centerline -> creates 3.0 mm total pinch gap with p05b!
    y_top = 16.0   # Top flat mating face for p05a_shield_base_plate
    h = y_top - y_bot

    with BuildPart() as p:
        with Locations((0.0, y_bot + h / 2, d / 2)):
            Box(w, h, d)
        # Concave Ø21.2 mm tube cradle along Z_local
        with Locations((0.0, 0.0, d / 2)):
            Cylinder(radius=BOOM_TUBE_OD / 2 + 0.1, height=d + 4.0, mode=Mode.SUBTRACT)
        # 2x M3 through-holes at X_local = ±15.5 -> Assembly Y = ±15.5 (shared with p05a & p05b!)
        for sx in (-SHIELD_CLAMP_Y, SHIELD_CLAMP_Y):
            with Locations(Pos(sx, y_bot + h / 2, d / 2) * Rot(90, 0, 0)):
                Cylinder(radius=M3_CLEAR_R, height=h + 4.0, mode=Mode.SUBTRACT)
        # Central Ø12 mm vertical wire bore
        with Locations(Pos(0.0, y_bot + h / 2, d / 2) * Rot(90, 0, 0)):
            Cylinder(radius=6.0, height=h + 4.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p05c_shield_tube_saddle"
    solid.color = C_ASA_ORANGE
    return solid


def build_p05b_tube_clamp_strap():
    """Lower Ø21 mm PVC clamp strap with 1.5 mm half-pinch-gap (3.0 mm total pinch gap, 0% support)."""
    w = 42.0
    d = 26.0
    y_bot = 1.5
    y_top = 15.0
    h = y_top - y_bot

    with BuildPart() as p:
        with Locations((0.0, y_bot + h / 2, d / 2)):
            Box(w, h, d)
        with Locations((0.0, 0.0, d / 2)):
            Cylinder(radius=BOOM_TUBE_OD / 2 + 0.1, height=d + 4.0, mode=Mode.SUBTRACT)
        for sx in (-SHIELD_CLAMP_Y, SHIELD_CLAMP_Y):
            with Locations(Pos(sx, y_bot + h / 2, d / 2) * Rot(90, 0, 0)):
                Cylinder(radius=M3_CLEAR_R, height=h + 4.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p05b_tube_clamp_strap"
    solid.color = C_ASA_DARK
    return solid


def build_p06_shield_mid_plate():
    """Flat louvered ring for Stevenson shield (print x3, 100% flat, 0% support)."""
    t = SHIELD_PLATE_T
    with BuildPart() as p:
        with Locations((0, 0, t / 2)):
            Cylinder(radius=SHIELD_OD / 2, height=t)
            Cylinder(radius=SHIELD_ID / 2, height=t + 2.0, mode=Mode.SUBTRACT)
            with PolarLocations(radius=SHIELD_ROD_R, count=3):
                Cylinder(radius=M3_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = "p06_shield_mid_plate"
    solid.color = C_ASA_WHITE
    return solid


def build_p07_shield_top_cap():
    """Solid rain-shedding roof plate for Stevenson shield (100% flat, 0% support)."""
    t = 3.2
    with BuildPart() as p:
        with Locations((0, 0, t / 2)):
            Cylinder(radius=SHIELD_OD / 2 + 2.0, height=t)
            with PolarLocations(radius=SHIELD_ROD_R, count=3):
                Cylinder(radius=M3_CLEAR_R, height=t + 2.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = "p07_shield_top_cap"
    solid.color = C_ASA_WHITE
    return solid


def build_p08_black_globe_endcap():
    """
    Ø21.8 mm PVC tip end-cap + vertical riser + Ø40 mm black globe seat.
    - Narrow top stalk stops 12 mm below globe center so AM2302 #2 sensing head sits
      OPEN in air at exact globe center (no ASA sleeve thermal bias!).
    - Ø12 mm vertical wire bore passes 3x Dupont or round cable cleanly.
    - Cut Ø18-20 mm bottom hole in 40 mm ping-pong ball (leaves 3-4 mm seating lip).
    """
    tube_cz = 15.0
    globe_cz = GLOBE_CENTER_Z - (BOOM_Z - tube_cz)   # 92 - (28 - 15) = 79.0 mm
    seat_rim_z = globe_cz - 15.5                      # 63.5 mm (sphere Ø25.3 mm at rim)
    stalk_top_z = globe_cz - 11.5                     # 67.5 mm (sensor sensing head sits at 79 mm!)

    with BuildPart() as p:
        # Horizontal socket housing receiving Ø21 mm PVC tube tip (+X_local side)
        with Locations((10.0, 0.0, tube_cz)):
            Box(30.0, 30.0, 30.0)
        # Vertical cylindrical riser up to flat-topped black globe seat rim
        with Locations((0.0, 0.0, seat_rim_z / 2)):
            Cylinder(radius=15.5, height=seat_rim_z)
        # Subtract spherical seat matching Ø40 mm matte-black ping-pong ball
        with Locations((0.0, 0.0, globe_cz)):
            Sphere(radius=GLOBE_R + 0.25, mode=Mode.SUBTRACT)
        # Narrow bottom pin-clip stalk (only grips bottom 6 mm of AM2302, sensing body stays open!)
        with Locations((0.0, 0.0, stalk_top_z - 5.0)):
            Cylinder(radius=8.5, height=10.0)
        # Horizontal Ø21.8 mm socket bore for real TCVN uPVC Φ21.0-21.3 mm (+X_local side)
        with Locations(Pos(13.0, 0.0, tube_cz) * Rot(0, 90, 0)):
            Cylinder(radius=BOOM_TUBE_OD / 2 + 0.40, height=28.0, mode=Mode.SUBTRACT)
        # Wide Ø12.0 mm vertical wire channel (passes 3x Dupont 10.16 mm easily!)
        with Locations((0.0, 0.0, (tube_cz + stalk_top_z) / 2)):
            Cylinder(radius=6.0, height=stalk_top_z - tube_cz + 4.0, mode=Mode.SUBTRACT)
        # Side M3 set-screw hole (Ø2.55 mm proper self-tap; use M3x8 or drill Ø3.5 mm into PVC)
        with Locations(Pos(15.0, 15.0, tube_cz) * Rot(90, 0, 0)):
            Cylinder(radius=M3_TAP_R, height=10.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "p08_black_globe_endcap"
    solid.color = C_ASA_DARK
    return solid


def build_p09_m3_spacer_8mm():
    """Printable 8.0 mm spacer sleeve for Stevenson shield M3 threaded rods (print x12)."""
    with BuildPart() as p:
        with Locations((0, 0, SHIELD_SPACER_H / 2)):
            Cylinder(radius=3.8, height=SHIELD_SPACER_H)
            Cylinder(radius=M3_CLEAR_R, height=SHIELD_SPACER_H + 2.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = "p09_m3_spacer_8mm"
    solid.color = C_ASA_WHITE
    return solid


# =============================================================================
# 3. COTS REFERENCE HARDWARE (For Full Assembly Fit & Zero-Collision Audit)
# =============================================================================
def build_cots_ip65_box():
    """COTS 200 x 120 x 75 mm IP65 ABS/PC waterproof junction box."""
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
        # Ø15 mm wire entry hole on -X wall aligned with boom flange
        with Locations(Pos(-IP65_W / 2, 0, BOOM_Z) * Rot(0, 90, 0)):
            Cylinder(radius=7.5, height=IP65_WALL + 4.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = "cots_ip65_box_200x120x75"
    solid.color = C_IP65
    return solid


def build_cots_pole_and_ubolts() -> list:
    """Ø48 mm vertical steel pole + 2x M6 stainless U-bolts with nuts cleanly inside 18 mm gap."""
    parts = []
    # p02 sits at Y = -IP65_D/2 (-60) extending to -Y; pole center is at Y = -60 - 52 = -112.0 mm!
    pole_y = -IP65_D / 2 - (POLE_STANDOFF_GAP + 10.0 + POLE_R)
    pole = Location((0.0, pole_y, 0.0)) * Cylinder(POLE_R, 460.0)
    pole.label = "cots_steel_pole_48mm"
    pole.color = C_POLE
    parts.append(pole)

    # 2x M6 U-bolts wrapping pole and terminating at Y = -66.0 mm (6 mm clear of IP65 wall at -60!)
    p02_z0 = 4.0
    for idx, uz in enumerate((p02_z0 + 25.0 - UBOLT_PITCH_Z / 2, p02_z0 + 25.0 + UBOLT_PITCH_Z / 2), start=1):
        with BuildPart() as ub:
            with BuildLine() as ln:
                FilletPolyline(
                    (-UBOLT_PITCH_X / 2, -IP65_D / 2 - 6.0, uz),
                    (-UBOLT_PITCH_X / 2, pole_y - POLE_R - 4.0, uz),
                    (+UBOLT_PITCH_X / 2, pole_y - POLE_R - 4.0, uz),
                    (+UBOLT_PITCH_X / 2, -IP65_D / 2 - 6.0, uz),
                    radius=POLE_R + 3.5,
                )
            with BuildSketch(Plane(origin=ln.line @ 0, z_dir=ln.line % 0)):
                Circle(3.0)
            sweep()
        s = ub.part
        s.label = f"cots_ubolt_m6_{idx}"
        s.color = C_STEEL
        parts.append(s)

    return parts


def build_cots_pvc_boom():
    """COTS Ø21 mm hollow PVC conduit boom tube (length 177 mm)."""
    x_start = -IP65_W / 2 - 3.0  # -103.0 mm
    x_end = GLOBE_X              # -280.0 mm
    length = abs(x_end - x_start)
    cx = (x_start + x_end) / 2.0
    with BuildPart() as p:
        with Locations(Pos(cx, 0.0, BOOM_Z) * Rot(0, 90, 0)):
            Cylinder(radius=BOOM_TUBE_OD / 2, height=length)
            Cylinder(radius=BOOM_TUBE_ID / 2, height=length + 2.0, mode=Mode.SUBTRACT)
    solid = p.part
    solid.label = "cots_pvc_boom_tube_21mm"
    solid.color = C_PVC
    return solid


def build_cots_camera_hardware() -> list:
    """COTS 2-hole 1/4"-20 spring phone clamp, smartphone, FLIR lens (zero collisions!)."""
    parts = []
    bar_frame = Pos(0.0, BAR_ORIGIN_Y, BAR_ORIGIN_Z) * Rot(-TILT_DEG, 0, 0)

    # 1. FLIR Lepton 3.5 lens visible through p04a aperture (p04a front face at Y_bar = +38.0)
    flir_lens = (
        Location((0.0, 35.5, FLIR_Z_BAR)) * Rot(90, 0, 0) * Cylinder(4.5, 4.0)
    ).move(bar_frame)
    flir_lens.label = "cots_flir_lepton_35_lens"
    flir_lens.color = C_LEP
    parts.append(flir_lens)

    # 2. COTS Spring Smartphone Tripod Clamp mounted flush on front of p04c (Y_bar = 0..8, Z_bar = -68)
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

    # 3. Smartphone (158 x 8.5 x 74 mm) in landscape inside COTS clamp (Y_bar = 8.2..16.7)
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


def build_cots_sensors_and_internals() -> list:
    """RPi 5 inside IP65 box (bare-wire GPIO), 3x M3x60 shield rods, 40 mm black globe."""
    parts = []
    # 1. RPi 5 inside IP65 box (floor 4.0 + sled 3.5 + standoff 6.0 = 13.5 mm)
    rpi_z = IP65_FLOOR + 3.5 + 6.0
    rpi_step = COTS_DIR / "raspberry_pi_5_detailed.step"
    if rpi_step.exists():
        rpi = import_step(str(rpi_step)).move(Pos(RPI_OX + RPI_W / 2, RPI_OY + RPI_D / 2, rpi_z))
        rpi.label = "cots_raspberry_pi_5"
        parts.append(rpi)

    # 2. 3x COTS M3x60 threaded rods holding the 5 Stevenson shield plates
    shield_z0 = BOOM_Z + 16.0
    rod_h = 4 * SHIELD_PITCH + 10.0
    rods = []
    for deg in (0.0, 120.0, 240.0):
        rx = SHIELD_X + SHIELD_ROD_R * math.cos(math.radians(deg))
        ry = SHIELD_ROD_R * math.sin(math.radians(deg))
        rods.append(Location((rx, ry, shield_z0 + rod_h / 2 - 2.0)) * Cylinder(1.5, rod_h))
    rod_comp = Compound(children=rods, label="cots_m3x60_shield_rods")
    rod_comp.color = C_STEEL
    parts.append(rod_comp)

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
def build_all():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    p01 = build_p01_rpi5_sled()
    p02 = build_p02_pole_ubolt_adapter()
    p03 = build_p03_boom_wall_flange()
    p04a = build_p04a_flir_pod_front()
    p04b = build_p04b_flir_pod_rear()
    p04c_print, p04c_asm = build_p04c_camera_tilt_bracket_25deg()
    p05a = build_p05a_shield_base_plate()
    p05b = build_p05b_tube_clamp_strap()
    p05c = build_p05c_shield_tube_saddle()
    p06 = build_p06_shield_mid_plate()
    p07 = build_p07_shield_top_cap()
    p08 = build_p08_black_globe_endcap()
    p09 = build_p09_m3_spacer_8mm()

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

    _pack_tray(
        [p01, p04c_print, p02, p04b, p04a, p03, p08, p05c, p05b],
        label="Stratasys_F120_Tray1_Structural_ASA",
        out_name="stratasys_f120_tray1_structural.step",
    )
    _pack_tray(
        [p07, p05a, p06, p06, p06] + [p09 for _ in range(12)],
        label="Stratasys_F120_Tray2_Shield_White_ASA",
        out_name="stratasys_f120_tray2_shield_white.step",
    )

    # 3. Full Assembled Station (Printed Parts + COTS Hardware)
    asm_parts = []
    asm_parts.append(p01.moved(Pos(0.0, 0.0, IP65_FLOOR)))
    # p02 stands upright (Z=4..54) with Y_local=0 flush at IP65 rear wall Y = -60 (Rot(0,0,180) maps +Y_local -> -Y_asm!)
    asm_parts.append(p02.moved(Pos(0.0, -IP65_D / 2, 4.0) * Rot(0, 0, 180)))
    asm_parts.append(p03.moved(Pos(-IP65_W / 2, 0.0, BOOM_Z) * Rot(0, -90, 0)))

    # Rigid 25-deg camera bracket + FLIR Pod (38 mm deep, zero collisions!)
    asm_parts.append(p04c_asm)
    bar_frame = Pos(0.0, BAR_ORIGIN_Y, BAR_ORIGIN_Z) * Rot(-TILT_DEG, 0, 0)
    asm_parts.append(p04b.moved(bar_frame * Pos(0.0, FLIR_REAR_T, FLIR_Z_BAR) * Rot(90, 0, 0)))
    asm_parts.append(
        p04a.moved(bar_frame * Pos(0.0, FLIR_REAR_T + FLIR_FRONT_DEPTH, FLIR_Z_BAR) * Rot(90, 0, 0))
    )

    # Stevenson Radiation Shield at X = SHIELD_X on Ø21 mm PVC tube (all holes aligned at Y = ±15.5!)
    asm_parts.append(p05c.moved(Pos(SHIELD_X - 13.0, 0.0, BOOM_Z) * Rot(0, 90, 0) * Rot(0, 0, 90)))
    asm_parts.append(p05b.moved(Pos(SHIELD_X - 13.0, 0.0, BOOM_Z) * Rot(0, 90, 0) * Rot(0, 0, -90)))
    shield_z0 = BOOM_Z + 16.0
    asm_parts.append(p05a.moved(Pos(SHIELD_X, 0.0, shield_z0)))
    for i in range(1, 4):
        asm_parts.append(p06.moved(Pos(SHIELD_X, 0.0, shield_z0 + i * SHIELD_PITCH)))
    asm_parts.append(p07.moved(Pos(SHIELD_X, 0.0, shield_z0 + 4 * SHIELD_PITCH)))

    # Black Globe End-Cap at X = GLOBE_X
    asm_parts.append(p08.moved(Pos(GLOBE_X, 0.0, BOOM_Z - 15.0)))

    # COTS Reference Hardware
    asm_parts.append(build_cots_ip65_box())
    asm_parts.extend(build_cots_pole_and_ubolts())
    asm_parts.append(build_cots_pvc_boom())
    asm_parts.extend(build_cots_camera_hardware())
    asm_parts.extend(build_cots_sensors_and_internals())

    full_asm = Compound(children=asm_parts, label="HeatGuard_Station_v3_1_F120_COTS")
    export_step(full_asm, str(OUT_DIR / "heatguard_station_v3_f120_assembly.step"))
    return full_asm


result = build_all()
