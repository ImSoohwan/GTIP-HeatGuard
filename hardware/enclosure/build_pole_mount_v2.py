"""
HeatGuard Station v2 — Pole-Mount CCTV-Angle Edition (Parametric Build123d)
===========================================================================
Keeps the tripod v1 files completely untouched while building a pole-mounted
station where:
  1. Main Enclosure + WBGT Boom (Radiation Shield + 40 mm Black Globe) +
     Anemometer stay strictly horizontal (0 deg) for accurate WBGT airflow
     and rain shedding.
  2. Heavy-duty rear Split-Collar / U-Bolt Pole Bracket clamps onto a Ø48 mm
     vertical steel scaffold/utility pole.
  3. Independent Front-Bottom Tiltable Camera Bracket (hinged at 25 deg
     downward) holds BOTH the Smartphone (RGB) and FLIR Lepton 3.5 co-aligned
     toward workers below without tilting the WBGT sensors!
"""

import math
import sys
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
    Cylinder,
    FilletPolyline,
    Location,
    Locations,
    Mode,
    Plane,
    Pos,
    Rot,
    export_step,
    sweep,
)

sys.path.insert(0, "/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure")
import heatguard_station_v1 as enc

OUT_STEP = Path(
    "/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/exports/heatguard_station_v2_pole_mount.step"
)

# Pole & Tilt Parameters
POLE_R = 24.0          # Ø48 mm standard scaffold/CCTV pole
REAR_GAP = 36.0        # 36 mm clear gap behind rear wall (-44..-80) for USB-C & micro-HDMI plugs
SPINE_T = 8.0          # 8 mm rigid spine plate (-80..-88)
POLE_Y = -enc.BOX_D / 2 - REAR_GAP - SPINE_T - POLE_R  # -44 - 36 - 8 - 24 = -112.0 mm
POLE_H = 520.0         # Vertical pole segment for visual context
TILT_DEG = 25.0        # Camera pod downward tilt angle (deg)

# Colors
C_POLE = Color(0.58, 0.62, 0.66)     # Galvanized steel pole
C_CLAMP = Color(0.16, 0.19, 0.23)    # Matte charcoal bracket
C_ORANGE = Color(0.90, 0.49, 0.13)   # Safety orange accent (matches boom)
C_BOLT = Color(0.78, 0.80, 0.83)     # Stainless steel fasteners
C_LEP = Color(0.12, 0.55, 0.50)      # FLIR Lepton teal
C_PHONE = Color(0.11, 0.14, 0.19)    # Smartphone slate
C_CABLE = Color(0.18, 0.20, 0.24)    # Flexible weatherproof umbilical


def build_pole_and_clamps() -> list:
    """Ø48 mm vertical steel pole + rigid rear standoff plate + 2x split-collar clamps."""
    parts = []

    # 1. Vertical Ø48 mm galvanized steel pole (Z = -260 .. +260 mm)
    pole = Location((0.0, POLE_Y, 0.0)) * Cylinder(POLE_R, POLE_H)
    pole.label = "ref_steel_pole_48mm"
    pole.color = C_POLE
    parts.append(pole)

    # 2. Rear Mounting Plate bolted to enclosure back (-Y = -44 mm) with 36 mm clear standoff gap
    #    - Leaves full rear USB-C / 2x micro-HDMI cutout (X = -39..+3 mm) 100% unobstructed
    #    - Leaves 36 mm behind rear wall (-44..-80 mm) for straight or 90-deg USB-C & HDMI plugs
    #    - Clears rear-right anemometer flange (X = +19..+53 mm) and upper cooling slots (Z >= 32 mm)
    with BuildPart() as brk:
        # Back vertical spine plate along pole front face (X = -56..+28, Y = -88..-80)
        spine_y = POLE_Y + POLE_R + SPINE_T / 2  # -84.0 mm
        with Locations((-14.0, spine_y, 22.0)):
            Box(84.0, SPINE_T, 68.0)

        # Two offset spacer rails bridging spine (-80) to enclosure back (-44), Z = 2..30 mm:
        #   Left  rail: X = -50.0 (spans -56..-44, 5 mm clear of USB-C cutout at -39)
        #   Right rail: X = +11.0 (spans  +6..+16, 3 mm clear of HDMI at +3 & anemometer at +19)
        spacer_y = -enc.BOX_D / 2 - REAR_GAP / 2  # -62.0 mm
        with Locations((-50.0, spacer_y, 16.0)):
            Box(12.0, REAR_GAP, 28.0)
        with Locations((+11.0, spacer_y, 16.0)):
            Box(10.0, REAR_GAP, 28.0)

        # Two wrap-around split-collar pole clamps at Z = +46 and Z = -2 mm
        for cz in (46.0, -2.0):
            with Locations((0.0, POLE_Y, cz)):
                Cylinder(POLE_R + 6.5, 16.0)
                Cylinder(POLE_R + 0.4, 20.0, mode=Mode.SUBTRACT)
            # Side clamping ears for M6 bolts
            with Locations((0.0, POLE_Y, cz)):
                Box(POLE_R * 2 + 28.0, 14.0, 16.0)
            with Locations((0.0, POLE_Y, cz)):
                Cylinder(POLE_R + 0.4, 20.0, mode=Mode.SUBTRACT)
            # Split gap in collar
            with Locations((0.0, POLE_Y, cz)):
                Box(POLE_R * 2 + 32.0, 2.5, 20.0, mode=Mode.SUBTRACT)

    bracket = brk.part
    bracket.label = "pole_mount_bracket"
    bracket.color = C_CLAMP
    parts.append(bracket)

    # 3. 4x M6 stainless clamp bolts on left/right collar ears
    bolts = []
    for cz in (46.0, -2.0):
        for bx in (-(POLE_R + 9.0), +(POLE_R + 9.0)):
            b = Location((bx, POLE_Y, cz)) * Rot(90, 0, 0) * Cylinder(3.2, 24.0)
            bolts.append(b)
    bolt_comp = Compound(children=bolts, label="pole_clamp_bolts_m6")
    bolt_comp.color = C_BOLT
    parts.append(bolt_comp)

    return parts


def build_tilted_camera_pod() -> list:
    """
    Independent downward-tilted (25 deg) Camera Pod hanging cleanly BELOW the enclosure.
    Holds BOTH FLIR Lepton 3.5 and Smartphone (RGB) rigidly co-aligned with zero collision
    against the horizontal (0 deg) main enclosure & WBGT sensors above.
    """
    parts = []
    pivot_y = 18.0
    pivot_z = -20.0

    # 1. Fixed U-Yoke hanging from underside of enclosure base (Z = 0 down to pivot_z)
    with BuildPart() as yoke:
        with Locations((0.0, 16.0, -3.0)):
            Box(72.0, 34.0, 6.0)
        for ax in (-32.0, 32.0):
            with Locations((ax, pivot_y, pivot_z / 2 - 2.0)):
                Box(8.0, 18.0, abs(pivot_z) + 10.0)
            with Locations((ax, pivot_y, pivot_z)):
                Rot(0, 90, 0) * Cylinder(9.0, 8.0)
    yoke_solid = yoke.part
    yoke_solid.label = "camera_tilt_yoke"
    yoke_solid.color = C_ORANGE
    parts.append(yoke_solid)

    # 2. Stainless hinge shaft + side locking thumb-knobs
    knob_l = Location((-40.0, pivot_y, pivot_z)) * Rot(0, 90, 0) * Cylinder(7.0, 8.0)
    knob_r = Location((+40.0, pivot_y, pivot_z)) * Rot(0, 90, 0) * Cylinder(7.0, 8.0)
    shaft = Location((0.0, pivot_y, pivot_z)) * Rot(0, 90, 0) * Cylinder(3.5, 82.0)
    knobs = Compound(children=[knob_l, knob_r, shaft], label="tilt_lock_knobs")
    knobs.color = C_BOLT
    parts.append(knobs)

    # 3. Tilted Camera Cradle (rotated -TILT_DEG around X so +Y front face aims 25 deg DOWN!)
    #    Everything sits at Z_local <= +12 so there is >10 mm clearance below Z=0 enclosure base.
    tilt_frame = Pos(0.0, pivot_y, pivot_z) * Rot(-TILT_DEG, 0, 0)

    # 3a. Compact FLIR Lepton 3.5 housing right at pivot (Z_local = -4)
    with BuildPart() as fpod:
        with Locations((0.0, 8.0, -4.0)):
            Box(54.0, 22.0, 32.0)
        # Front protective lens hood around FLIR LWIR window
        with Locations(Plane.XZ.offset(-19.0)):
            with Locations((0.0, -4.0)):
                Cylinder(10.5, 6.0, align=(Align.CENTER, Align.CENTER, Align.MAX))
        with Locations(Plane.XZ.offset(-19.0)):
            with Locations((0.0, -4.0)):
                Cylinder(7.8, 16.0, mode=Mode.SUBTRACT)
    flir_housing = fpod.part.move(tilt_frame)
    flir_housing.label = "tilted_flir_housing"
    flir_housing.color = C_CLAMP
    parts.append(flir_housing)

    # 3b. FLIR Lepton 3.5 Germanium lens visible inside tilted aperture
    lens = (
        Location((0.0, 19.5, -4.0)) * Rot(90, 0, 0) * Cylinder(4.5, 5.0)
    ).move(tilt_frame)
    lens.label = "tilted_flir_lepton_lens"
    lens.color = C_LEP
    parts.append(lens)

    # 3c. Smartphone clamp jaw + Landscape Smartphone mounted right below FLIR on the SAME tilted plane
    with BuildPart() as pclamp:
        with Locations((0.0, 6.0, -56.0)):
            Box(30.0, 6.0, 86.0)
        with Locations((0.0, 14.0, -24.0)):
            Box(32.0, 16.0, 5.0)
        with Locations((0.0, 14.0, -102.0)):
            Box(32.0, 16.0, 5.0)
    clamp_solid = pclamp.part.move(tilt_frame)
    clamp_solid.label = "tilted_phone_clamp"
    clamp_solid.color = C_CLAMP
    parts.append(clamp_solid)

    # Landscape Smartphone (158 x 8.5 x 74 mm) co-aligned on the tilted cradle
    with BuildPart() as phone:
        with Locations((0.0, 14.0, -63.0)):
            Box(158.0, 8.5, 74.0)
        # Rear camera island facing +Y_local (downward 25 deg!)
        with Locations((-42.0, 19.5, -48.0)):
            Box(34.0, 3.0, 26.0)
    phone_solid = phone.part.move(tilt_frame)
    phone_solid.label = "tilted_smartphone_rgb"
    phone_solid.color = C_PHONE
    parts.append(phone_solid)

    # 4. Flexible weatherproof cable umbilical from enclosure bottom into rear of tilted FLIR housing
    rad = math.radians(TILT_DEG)
    rear_y = pivot_y + (-4.0 * math.cos(rad) + (-4.0) * math.sin(rad))
    rear_z = pivot_z + (-4.0 * (-math.sin(rad)) + (-4.0) * math.cos(rad))
    with BuildPart() as cab:
        with BuildLine() as ln:
            FilletPolyline(
                (16.0, 6.0, 2.0),
                (16.0, -2.0, -16.0),
                (14.0, rear_y - 10.0, rear_z - 4.0),
                (10.0, rear_y, rear_z),
                radius=4.0,
            )
        with BuildSketch(Plane(origin=ln.line @ 0, z_dir=ln.line % 0)):
            Circle(2.6)
        sweep()
    cable_solid = cab.part
    cable_solid.label = "flir_flex_umbilical_cable"
    cable_solid.color = C_CABLE
    parts.append(cable_solid)

    return parts


def main() -> None:
    parts = []

    # Horizontal Main Enclosure + Lid + WBGT Boom + Shield + Globe + Anemometer
    parts.append(enc.build_enclosure_base())
    parts.append(enc.build_enclosure_lid())
    parts.append(enc.build_wbgt_boom())
    parts.append(enc.build_radiation_shield())
    parts.append(enc.build_black_globe_holder())
    parts.append(enc.build_anemometer_mast())
    parts.append(enc.build_anemometer_rotor())

    # Internal sensors (AM2302 x2, 40 mm black globe, lid screws — omit RPi5 inside closed exterior lid)
    for item in enc.build_ref_hardware():
        if (
            "flir" not in item.label
            and "tripod" not in item.label
            and "raspberry_pi" not in item.label
        ):
            parts.append(item)

    # Flush blanking plate sealing the legacy front FLIR cutout (FLIR moved to tilted pod below)
    with BuildPart() as front_plug:
        with Locations((0.0, 44.8, 25.0)):
            Box(34.0, 4.0, 34.0)
    plug_solid = front_plug.part
    plug_solid.label = "front_aperture_blanking_plate"
    plug_solid.color = Color(0.14, 0.18, 0.24, 1.0)
    parts.append(plug_solid)

    # Pole + Split-Collar Clamps
    parts.extend(build_pole_and_clamps())

    # Independent 25-deg Downward-Tilted Camera Pod (Phone RGB + FLIR Lepton 3.5)
    parts.extend(build_tilted_camera_pod())

    asm = Compound(children=parts, label="HeatGuard_Station_v2_Pole_Mount")
    export_step(asm, str(OUT_STEP))
    bb = asm.bounding_box()
    print(f"Exported {OUT_STEP} ({OUT_STEP.stat().st_size} bytes)")
    print(f"Parts: {len(parts)}, Solids: {len(asm.solids())}")
    print(f"BBox: X=[{bb.min.X:.1f},{bb.max.X:.1f}] Y=[{bb.min.Y:.1f},{bb.max.Y:.1f}] Z=[{bb.min.Z:.1f},{bb.max.Z:.1f}] mm")


if __name__ == "__main__":
    main()
