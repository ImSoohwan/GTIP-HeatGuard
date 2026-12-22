"""
HeatGuard Station v1 — All-in-One Tripod Enclosure (Parametric Build123d CAD)
=============================================================================
Hardware integrated (verified against GTIP Purchase Approval Request Form v1.2
& Dec 04, 2026 architecture decision):
  - Raspberry Pi 5 (8GB) main compute node
  - FLIR Lepton 3.5 + Breakout Board v2.0 (SPI/I2C, co-aligned front optics)
  - Top ISO 518 Cold Shoe + 1/4"-20 mount for external smartphone clamp (RGB Cam)
  - Bottom 1/4"-20 captured hex nut + 38mm Arca-Swiss dovetail foot for tripod
  - Modular WBGT Sensor Boom (160mm lateral offset away from RPi 5 heat plume):
      * 5-plate Stevenson Radiation Shield for Sensor 1 (Air Temp + RH: AM2302/DHT22)
      * Elevated Black-Globe Holder for 40mm matte-black ping-pong ball + Sensor 2

All key dimensions are named parameters below so swapping AM2302 -> SHT31/DS18B20
takes a 2-line parameter edit.
"""

from pathlib import Path
from build123d import (
    Align,
    Axis,
    Box,
    BuildPart,
    BuildSketch,
    Circle,
    Color,
    Compound,
    Cylinder,
    Locations,
    Mode,
    Plane,
    PolarLocations,
    Polygon,
    Rectangle,
    RegularPolygon,
    Sphere,
    chamfer,
    extrude,
    export_step,
    export_stl,
    fillet,
    import_step,
    Pos,
    Rot,
)

# =============================================================================
# 1. PARAMETRIC DIMENSIONS (mm)
# =============================================================================
# Printing & fastener tolerances (FDM 0.4 mm nozzle)
WALL_T = 3.0
FLOOR_T = 7.5          # Thick flat floor for captured 1/4"-20 tripod hex nut (2.3 mm under-nut wall)
LID_T = 4.0
FIT_CLEAR = 0.35       # Lid slip-fit clearance
M3_CLEAR_R = 1.7       # M3 clearance hole radius (Ø3.4 mm)
M3_TAP_R = 1.45        # M3 self-tap / heat-set pilot radius
M25_TAP_R = 1.2        # RPi 5 M2.5 standoff pilot radius
M2_TAP_R = 0.95        # Lepton Breakout v2.0 M2 standoff pilot radius
TRIPOD_BORE_R = 3.4    # 1/4"-20 clearance bore (Ø6.8 mm)
TRIPOD_HEX_AF = 11.4   # 1/4"-20 hex nut across-flats (nominal 11.1 mm + tol)
TRIPOD_HEX_D = 5.2     # 1/4"-20 hex nut pocket depth

# Main Enclosure (RPi 5 + FLIR Lepton 3.5 Breakout v2.0)
BOX_W = 118.0          # X: -59 .. +59 (generous clearance around corner M3 bosses)
BOX_D = 88.0           # Y: -44 .. +44
BOX_H = 44.0           # Z: 0 .. 44

# Raspberry Pi 5 PCB (85 x 56 x 1.6 mm, holes 58 x 49 mm)
RPI_W = 85.0
RPI_D = 56.0
RPI_T = 1.6
RPI_HOLE_DX = 58.0
RPI_HOLE_DY = 49.0
RPI_STANDOFF_H = 6.0   # Z = FLOOR_T .. FLOOR_T + 6.0
RPI_ORIGIN_X = -44.0   # PCB spans X: -44 .. +41 (clears all 4 corner bosses)
RPI_ORIGIN_Y = -32.0   # PCB spans Y: -32 .. +24 (leaves +Y front bay for Lepton)

# FLIR Lepton 3.5 + Breakout Board v2.0 (25.5 x 29.0 x 1.6 mm)
LEP_W = 25.5
LEP_H = 29.0
LEP_T = 1.6
LEP_HOLE_DX = 20.5
LEP_HOLE_DY = 24.0
LEP_CENTER_X = 0.0     # Centered below top Cold Shoe (co-aligned with phone cam)
LEP_CENTER_Z = 25.0
LEP_APERTURE_R = 8.0   # Ø16 mm open aperture (no plastic in LWIR path, >57° FOV)
LEP_STANDOFF_L = 7.5   # Clears Lepton 3.5 module height (7.2 mm) cleanly

# Top Phone Clamp Mount (ISO 518 Cold Shoe + 1/4"-20)
SHOE_CENTER_X = 0.0
SHOE_CENTER_Y = 20.0   # Directly above Lepton optics
SHOE_OUTER_W = 26.0
SHOE_OUTER_D = 26.0
SHOE_H = 7.0
SHOE_SLOT_W = 18.6     # Standard cold shoe foot width (18.2 mm + tol)
SHOE_TOP_OPEN_W = 12.6 # Top rail opening
SHOE_LIP_T = 2.2

# Bottom Arca-Swiss 38 mm Dovetail Foot
ARCA_W = 38.0
ARCA_D = 46.0
ARCA_H = 6.0

# WBGT Sensor Boom (extending along -X, away from RPi 5 heat exhaust)
BOOM_LEN = 160.0       # X: -55 .. -215
BOOM_W = 16.0          # Y: -8 .. +8
BOOM_H = 12.0          # Z: 18 .. 30
BOOM_Z0 = 18.0
BOOM_BOLT_DY = 16.0
BOOM_BOLT_Z = 24.0

# Sensor 1 & 2 Dimensions (Default: AM2302 / DHT22; parametric for SHT31/DS18B20)
# Swap SENSOR_W / SENSOR_D to 7.0 / 7.0 if using DS18B20 or SHT31 probe.
SENSOR_W = 15.6        # AM2302 width (15.1 mm + tol)
SENSOR_D = 8.4         # AM2302 thickness (7.7 mm + tol)
SENSOR_H = 25.5        # AM2302 body height

# Branch A: 5-Plate Stevenson Radiation Shield (Sensor 1 — Air Temp + RH)
SHIELD_X = -145.0
SHIELD_OD = 76.0
SHIELD_ID = 36.0       # Spacious chamber for AM2302 + airflow
SHIELD_PLATES = 5
SHIELD_PLATE_T = 2.6
SHIELD_PITCH = 10.5
SHIELD_BASE_Z = BOOM_Z0 + BOOM_H  # 30.0 mm

# Branch B: Black-Globe Holder (40 mm matte-black ping-pong ball + Sensor 2)
GLOBE_X = -205.0
GLOBE_DIA = 40.0
GLOBE_R = GLOBE_DIA / 2.0
GLOBE_RISER_TOP_Z = 76.0
GLOBE_CENTER_Z = GLOBE_RISER_TOP_Z + GLOBE_R + 4.0  # 100.0 mm (clear of shield)

# Right-Side 3-Cup Anemometer Prop (3D-printable visual/mechanical model; wind data via API)
ANEMO_MOUNT_X = 36.0     # Bolts onto rear (-Y) right side (clears USB-C/HDMI & +X USB/Eth)
ANEMO_X = 115.0          # Symmetrical counterweight to -X WBGT boom
ANEMO_Y = -18.0          # Clear behind smartphone (Y=+20)
ANEMO_HUB_Z = 104.0      # Rotor cup centerline height
ANEMO_ARM_R = 40.0       # Cup center radius from spindle
ANEMO_CUP_R = 13.0       # Ø26 mm hemispherical wind cups


# =============================================================================
# 2. PART BUILDERS
# =============================================================================
def build_enclosure_base():
    """Main RPi 5 + FLIR Lepton 3.5 enclosure base with tripod foot & ventilation."""
    inner_w = BOX_W - 2 * WALL_T
    inner_d = BOX_D - 2 * WALL_T
    inner_h = BOX_H - FLOOR_T

    with BuildPart() as p:
        # Outer shell (100% flat Z=0 bottom for support-free FDM bed printing)
        with Locations((0, 0, BOX_H / 2)):
            Box(BOX_W, BOX_D, BOX_H)

        # Protective front lens hood around FLIR Lepton 3.5 aperture (+Y face)
        with Locations(Plane.XZ.offset(-BOX_D / 2)):
            with Locations((LEP_CENTER_X, LEP_CENTER_Z)):
                Cylinder(
                    radius=LEP_APERTURE_R + 3.5,
                    height=6.0,
                    align=(Align.CENTER, Align.CENTER, Align.MAX),
                )

        # Hollow main interior cavity
        with Locations((0, 0, FLOOR_T + inner_h / 2)):
            Box(inner_w, inner_d, inner_h, mode=Mode.SUBTRACT)

        # 4 corner M3 lid-mounting bosses inside cavity
        boss_x = BOX_W / 2 - WALL_T - 3.5
        boss_y = BOX_D / 2 - WALL_T - 3.5
        with Locations(
            (boss_x, boss_y, FLOOR_T + inner_h / 2),
            (-boss_x, boss_y, FLOOR_T + inner_h / 2),
            (boss_x, -boss_y, FLOOR_T + inner_h / 2),
            (-boss_x, -boss_y, FLOOR_T + inner_h / 2),
        ):
            Cylinder(radius=4.5, height=inner_h)

        # 4 RPi 5 M2.5 mounting standoffs (Z = FLOOR_T .. FLOOR_T + RPI_STANDOFF_H)
        rpi_hx0 = RPI_ORIGIN_X + 3.5
        rpi_hy0 = RPI_ORIGIN_Y + 3.5
        rpi_holes = [
            (rpi_hx0, rpi_hy0),
            (rpi_hx0 + RPI_HOLE_DX, rpi_hy0),
            (rpi_hx0, rpi_hy0 + RPI_HOLE_DY),
            (rpi_hx0 + RPI_HOLE_DX, rpi_hy0 + RPI_HOLE_DY),
        ]
        with Locations([(x, y, FLOOR_T + RPI_STANDOFF_H / 2) for x, y in rpi_holes]):
            Cylinder(radius=3.2, height=RPI_STANDOFF_H)

        # 4 FLIR Lepton Breakout v2.0 internal standoffs on +Y inner wall
        lep_y_inner = BOX_D / 2 - WALL_T
        lep_holes = [
            (LEP_CENTER_X - LEP_HOLE_DX / 2, LEP_CENTER_Z - LEP_HOLE_DY / 2),
            (LEP_CENTER_X + LEP_HOLE_DX / 2, LEP_CENTER_Z - LEP_HOLE_DY / 2),
            (LEP_CENTER_X - LEP_HOLE_DX / 2, LEP_CENTER_Z + LEP_HOLE_DY / 2),
            (LEP_CENTER_X + LEP_HOLE_DX / 2, LEP_CENTER_Z + LEP_HOLE_DY / 2),
        ]
        with Locations(Plane.XZ.offset(-lep_y_inner)):
            for lx, lz in lep_holes:
                with Locations((lx, lz)):
                    Cylinder(
                        radius=2.6,
                        height=LEP_STANDOFF_L,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                    )

        # --- SUBTRACTIONS (Holes, Ports, Pockets, Vents) ---

        # Corner M3 lid-screw tap holes (top 14 mm deep)
        with Locations(
            (boss_x, boss_y, BOX_H - 7.0),
            (-boss_x, boss_y, BOX_H - 7.0),
            (boss_x, -boss_y, BOX_H - 7.0),
            (-boss_x, -boss_y, BOX_H - 7.0),
        ):
            Cylinder(radius=M3_TAP_R, height=14.0, mode=Mode.SUBTRACT)

        # RPi 5 M2.5 standoff pilot holes
        with Locations([(x, y, FLOOR_T + RPI_STANDOFF_H / 2) for x, y in rpi_holes]):
            Cylinder(radius=M25_TAP_R, height=RPI_STANDOFF_H + 1.0, mode=Mode.SUBTRACT)

        # Lepton M2 standoff pilot holes
        with Locations(Plane.XZ.offset(-lep_y_inner)):
            for lx, lz in lep_holes:
                with Locations((lx, lz)):
                    Cylinder(
                        radius=M2_TAP_R,
                        height=LEP_STANDOFF_L + 1.0,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )

        # FLIR Lepton 3.5 open front aperture (clear LWIR optical path!)
        with Locations(Plane.XZ.offset(-BOX_D / 2)):
            with Locations((LEP_CENTER_X, LEP_CENTER_Z)):
                Cylinder(
                    radius=LEP_APERTURE_R,
                    height=WALL_T + 10.0,
                    align=(Align.CENTER, Align.CENTER, Align.CENTER),
                    mode=Mode.SUBTRACT,
                )

        # Bottom 1/4"-20 tripod bore + internal captured hex nut pocket (flush Z=0 base)
        with Locations((0, 0, FLOOR_T / 2)):
            Cylinder(
                radius=TRIPOD_BORE_R,
                height=FLOOR_T + 2.0,
                mode=Mode.SUBTRACT,
            )
        with BuildSketch(Plane.XY.offset(FLOOR_T - TRIPOD_HEX_D)):
            RegularPolygon(radius=TRIPOD_HEX_AF / (2 * 0.8660254), side_count=6)
        extrude(amount=TRIPOD_HEX_D + 0.5, mode=Mode.SUBTRACT)

        # RPi 5 Rear (-Y) Port Cutouts: USB-C power + 2x micro-HDMI
        pcb_top_z = FLOOR_T + RPI_STANDOFF_H + RPI_T
        with Locations((RPI_ORIGIN_X + 26.0, -BOX_D / 2, pcb_top_z + 4.5)):
            Box(42.0, WALL_T + 4.0, 11.0, mode=Mode.SUBTRACT)

        # RPi 5 East (+X) Port Cutout: USB-A x4 + Gigabit Ethernet
        with Locations((BOX_W / 2, RPI_ORIGIN_Y + RPI_D / 2, pcb_top_z + 8.5)):
            Box(WALL_T + 4.0, 52.0, 18.0, mode=Mode.SUBTRACT)

        # RPi 5 West (-X) microSD access slot (low, below boom flange)
        with Locations((-BOX_W / 2, RPI_ORIGIN_Y + RPI_D / 2, pcb_top_z - 2.0)):
            Box(WALL_T + 4.0, 16.0, 6.0, mode=Mode.SUBTRACT)

        # Left (-X) WBGT Boom M3 mounting holes + central cable pass-through slot
        with Locations(Plane.YZ.offset(-BOX_W / 2)):
            for by in (-BOOM_BOLT_DY, BOOM_BOLT_DY):
                with Locations((by, BOOM_BOLT_Z)):
                    Cylinder(
                        radius=M3_CLEAR_R,
                        height=WALL_T + 4.0,
                        mode=Mode.SUBTRACT,
                    )
            with Locations((0.0, BOOM_BOLT_Z)):
                Box(10.0, 8.0, WALL_T + 4.0, mode=Mode.SUBTRACT)

        # Rear (-Y) & East (+X) upper cooling slots (exhausts heat away from -X WBGT boom)
        for i in range(5):
            sx = -24.0 + i * 12.0
            with Locations((sx, -BOX_D / 2, BOX_H - 9.0)):
                Box(7.0, WALL_T + 4.0, 6.0, mode=Mode.SUBTRACT)

        # Rear-right (-Y) 2x M3 mounting holes for 3-cup anemometer mast
        with Locations(Plane.XZ.offset(BOX_D / 2)):
            for ax in (ANEMO_MOUNT_X - 10.0, ANEMO_MOUNT_X + 10.0):
                with Locations((ax, BOOM_BOLT_Z)):
                    Cylinder(
                        radius=M3_CLEAR_R,
                        height=WALL_T + 4.0,
                        mode=Mode.SUBTRACT,
                    )

    solid = p.part
    solid.label = "enclosure_base"
    solid.color = Color(0.17, 0.24, 0.31, 1.0)  # Dark slate blue
    return solid


def build_enclosure_lid():
    """Bolt-on lid with ventilation grille and ISO 518 Cold Shoe + 1/4"-20 phone mount."""
    inner_w = BOX_W - 2 * WALL_T - 2 * FIT_CLEAR
    inner_d = BOX_D - 2 * WALL_T - 2 * FIT_CLEAR
    lip_h = 2.5
    boss_x = BOX_W / 2 - WALL_T - 3.5
    boss_y = BOX_D / 2 - WALL_T - 3.5

    with BuildPart() as p:
        # Main lid plate (Z = BOX_H .. BOX_H + LID_T)
        with Locations((0, 0, BOX_H + LID_T / 2)):
            Box(BOX_W, BOX_D, LID_T)

        # Inner alignment frame lip (avoids corner bosses cleanly)
        with Locations((0, 0, BOX_H - lip_h / 2)):
            Box(inner_w, inner_d, lip_h)
            Box(inner_w - 5.0, inner_d - 5.0, lip_h + 1.0, mode=Mode.SUBTRACT)
        # Clear corners of alignment lip around the 4 corner bosses
        with Locations(
            (boss_x, boss_y, BOX_H - lip_h / 2),
            (-boss_x, boss_y, BOX_H - lip_h / 2),
            (boss_x, -boss_y, BOX_H - lip_h / 2),
            (-boss_x, -boss_y, BOX_H - lip_h / 2),
        ):
            Cylinder(radius=5.2, height=lip_h + 1.0, mode=Mode.SUBTRACT)

        # Top ISO 518 Cold Shoe Receiver Boss (Z = BOX_H + LID_T .. + SHOE_H)
        shoe_z0 = BOX_H + LID_T
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y, shoe_z0 + SHOE_H / 2)):
            Box(SHOE_OUTER_W, SHOE_OUTER_D, SHOE_H)

        # Subtract inner Cold Shoe slide channel (open toward +Y front, rear stop at -Y)
        slot_h = SHOE_H - SHOE_LIP_T
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y + 2.0, shoe_z0 + slot_h / 2)):
            Box(SHOE_SLOT_W, SHOE_OUTER_D - 2.0, slot_h, mode=Mode.SUBTRACT)
        # Subtract top rail opening
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y + 2.0, shoe_z0 + SHOE_H - SHOE_LIP_T / 2)):
            Box(SHOE_TOP_OPEN_W, SHOE_OUTER_D - 2.0, SHOE_LIP_T + 1.0, mode=Mode.SUBTRACT)

        # Central 1/4"-20 through-bore in Cold Shoe floor + underside hex nut recess
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y, BOX_H + LID_T / 2)):
            Cylinder(radius=TRIPOD_BORE_R, height=LID_T + 4.0, mode=Mode.SUBTRACT)

        # 4 Corner M3 clearance holes + counterbores
        with Locations(
            (boss_x, boss_y, BOX_H + LID_T / 2),
            (-boss_x, boss_y, BOX_H + LID_T / 2),
            (boss_x, -boss_y, BOX_H + LID_T / 2),
            (-boss_x, -boss_y, BOX_H + LID_T / 2),
        ):
            Cylinder(radius=M3_CLEAR_R, height=LID_T + 2.0, mode=Mode.SUBTRACT)
        with Locations(
            (boss_x, boss_y, BOX_H + LID_T - 1.0),
            (-boss_x, boss_y, BOX_H + LID_T - 1.0),
            (boss_x, -boss_y, BOX_H + LID_T - 1.0),
            (-boss_x, -boss_y, BOX_H + LID_T - 1.0),
        ):
            Cylinder(radius=3.1, height=2.2, mode=Mode.SUBTRACT)

        # Top cooling slots over RPi 5 CPU area (Y = -28 .. 0, away from Cold Shoe)
        for i in range(6):
            vx = -34.0 + i * 11.0
            with Locations((vx, -14.0, BOX_H + LID_T / 2)):
                Box(6.0, 24.0, LID_T + 2.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "enclosure_lid"
    solid.color = Color(0.62, 0.67, 0.70, 1.0)  # Cool gray
    return solid


def build_wbgt_boom():
    """Modular side boom offsetting WBGT sensors 145–205 mm away from RPi 5 heat."""
    x_mount = -BOX_W / 2  # -55.0 mm (mates flush with -X wall of base)
    flange_t = 6.0

    with BuildPart() as p:
        # Mounting flange mating flush against -X wall
        with Locations((x_mount - flange_t / 2, 0.0, BOOM_BOLT_Z)):
            Box(flange_t, 44.0, 20.0)

        # Horizontal boom arm (X = x_mount - BOOM_LEN .. x_mount - flange_t)
        arm_len = BOOM_LEN - flange_t
        arm_cx = x_mount - flange_t - arm_len / 2
        with Locations((arm_cx, 0.0, BOOM_Z0 + BOOM_H / 2)):
            Box(arm_len, BOOM_W, BOOM_H)

        # Branch A: Vertical mounting collar for Radiation Shield at X = SHIELD_X
        with Locations((SHIELD_X, 0.0, SHIELD_BASE_Z)):
            Cylinder(radius=11.0, height=6.0, align=(Align.CENTER, Align.CENTER, Align.MAX))

        # Branch B: Elevated vertical riser post for Black-Globe Holder at X = GLOBE_X
        riser_h = GLOBE_RISER_TOP_Z - (BOOM_Z0 + BOOM_H)
        with Locations((GLOBE_X, 0.0, BOOM_Z0 + BOOM_H + riser_h / 2)):
            Cylinder(radius=8.5, height=riser_h)

        # --- SUBTRACTIONS ---
        # 2x M3 mounting holes in flange
        with Locations(Plane.YZ.offset(x_mount)):
            for by in (-BOOM_BOLT_DY, BOOM_BOLT_DY):
                with Locations((by, BOOM_BOLT_Z)):
                    Cylinder(
                        radius=M3_CLEAR_R,
                        height=flange_t * 2 + 2.0,
                        mode=Mode.SUBTRACT,
                    )

        # Underside cable routing groove along entire boom + flange pass-through
        with Locations((x_mount - BOOM_LEN / 2 + 3.0, 0.0, BOOM_Z0 + 3.0)):
            Box(BOOM_LEN - 6.0, 7.0, 6.5, mode=Mode.SUBTRACT)
        with Locations((x_mount - flange_t / 2, 0.0, BOOM_BOLT_Z)):
            Box(flange_t + 2.0, 8.0, 7.0, mode=Mode.SUBTRACT)

        # Vertical wire channel inside Branch A and Branch B posts
        with Locations((SHIELD_X, 0.0, SHIELD_BASE_Z - 3.0)):
            Cylinder(radius=4.5, height=16.0, mode=Mode.SUBTRACT)
        with Locations((GLOBE_X, 0.0, BOOM_Z0 + BOOM_H / 2 + riser_h / 2)):
            Cylinder(radius=4.5, height=riser_h + BOOM_H + 2.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "wbgt_boom"
    solid.color = Color(0.90, 0.49, 0.13, 1.0)  # Safety orange
    return solid


def build_radiation_shield():
    """5-plate Stevenson radiation shield for Sensor 1 (Air Temp + RH, AM2302/DHT22)."""
    total_h = (SHIELD_PLATES - 1) * SHIELD_PITCH + SHIELD_PLATE_T
    z0 = SHIELD_BASE_Z  # 30.0 mm (sits flush on Branch A of wbgt_boom)

    with BuildPart() as p:
        # Bottom mounting flange (solid ring with wire hole)
        with Locations((SHIELD_X, 0.0, z0 + SHIELD_PLATE_T / 2)):
            Cylinder(radius=SHIELD_OD / 2, height=SHIELD_PLATE_T)

        # Middle louvered rings (plates 1 .. SHIELD_PLATES-2)
        for i in range(1, SHIELD_PLATES - 1):
            pz = z0 + i * SHIELD_PITCH + SHIELD_PLATE_T / 2
            with Locations((SHIELD_X, 0.0, pz)):
                Cylinder(radius=SHIELD_OD / 2, height=SHIELD_PLATE_T)
                Cylinder(radius=SHIELD_ID / 2, height=SHIELD_PLATE_T + 1.0, mode=Mode.SUBTRACT)

        # Top solid rain-shedding roof plate
        top_z = z0 + (SHIELD_PLATES - 1) * SHIELD_PITCH + SHIELD_PLATE_T / 2
        with Locations((SHIELD_X, 0.0, top_z)):
            Cylinder(radius=SHIELD_OD / 2 + 2.0, height=SHIELD_PLATE_T + 1.0)

        # 3 vertical connecting struts joining all 5 plates (printable as 1 piece or stacked)
        with Locations((SHIELD_X, 0.0, z0 + total_h / 2)):
            with PolarLocations(radius=28.0, count=3):
                Cylinder(radius=3.5, height=total_h)

        # Internal Sensor 1 clip cradle on bottom plate (parametric for AM2302 / SHT31)
        cradle_h = 10.0
        with Locations((SHIELD_X, 0.0, z0 + SHIELD_PLATE_T + cradle_h / 2)):
            Box(SENSOR_W + 4.4, SENSOR_D + 4.4, cradle_h)
            Box(SENSOR_W, SENSOR_D, cradle_h + 1.0, mode=Mode.SUBTRACT)

        # Central wire pass-through hole through bottom plate
        with Locations((SHIELD_X, 0.0, z0 + SHIELD_PLATE_T / 2)):
            Cylinder(radius=4.5, height=SHIELD_PLATE_T + 2.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "radiation_shield"
    solid.color = Color(0.95, 0.96, 0.97, 1.0)  # Matte white (solar reflective)
    return solid


def build_black_globe_holder():
    """Cupped saddle & sensor stem holding 40 mm matte-black ping-pong ball + Sensor 2."""
    z0 = GLOBE_RISER_TOP_Z  # 76.0 mm (sits flush on Branch B riser)
    saddle_h = 12.0

    with BuildPart() as p:
        # Outer cupped collar sitting on riser
        with Locations((GLOBE_X, 0.0, z0 + saddle_h / 2)):
            Cylinder(radius=14.0, height=saddle_h)

        # Internal sensor stem reaching up to globe center (parametric for AM2302)
        stem_h = (GLOBE_CENTER_Z - z0) - 4.0
        with Locations((GLOBE_X, 0.0, z0 + stem_h / 2)):
            Cylinder(radius=10.5, height=stem_h)

        # Subtract spherical seat matching Ø40 mm ping-pong ball (leaves snug cradle)
        with Locations((GLOBE_X, 0.0, GLOBE_CENTER_Z)):
            Sphere(radius=GLOBE_R + 0.25, mode=Mode.SUBTRACT)

        # Re-add internal sensor cradle neck inside the ball bottom opening
        with Locations((GLOBE_X, 0.0, z0 + 16.0)):
            Box(SENSOR_W + 3.6, SENSOR_D + 3.6, 18.0)

        # Subtract parametric Sensor 2 pocket + central wire bore
        with Locations((GLOBE_X, 0.0, z0 + 18.0)):
            Box(SENSOR_W, SENSOR_D, 22.0, mode=Mode.SUBTRACT)
        with Locations((GLOBE_X, 0.0, z0 + 5.0)):
            Cylinder(radius=4.5, height=14.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "black_globe_holder"
    solid.color = Color(0.20, 0.28, 0.36, 1.0)  # Dark charcoal
    return solid


def build_anemometer_mast():
    """3D-printable right-side mast & SEN0170-style housing for 3-cup anemometer prop."""
    y_mount = -BOX_D / 2  # -44.0 mm (mates flush against rear -Y wall)
    flange_t = 6.0

    with BuildPart() as p:
        # Rear mounting flange (X = ANEMO_MOUNT_X, Y = y_mount - flange_t .. y_mount)
        with Locations((ANEMO_MOUNT_X, y_mount - flange_t / 2, BOOM_BOLT_Z)):
            Box(34.0, flange_t, 18.0)

        # Horizontal arm sweeping right to X = ANEMO_X along Y = y_mount - flange_t - 6
        arm_y = y_mount - flange_t - 6.0
        arm_span_x = ANEMO_X - ANEMO_MOUNT_X + 12.0
        with Locations(((ANEMO_MOUNT_X + ANEMO_X) / 2, arm_y, BOOM_BOLT_Z)):
            Box(arm_span_x, 12.0, 12.0)

        # Forward stub bringing mast center to (ANEMO_X, ANEMO_Y)
        stub_len_y = ANEMO_Y - arm_y + 12.0
        with Locations((ANEMO_X, (arm_y + ANEMO_Y) / 2, BOOM_BOLT_Z)):
            Box(14.0, stub_len_y, 12.0)

        # Vertical mast column rising from BOOM_BOLT_Z to SEN0170-style body base
        body_bot_z = ANEMO_HUB_Z - 36.0  # 68.0 mm
        mast_h = body_bot_z - BOOM_BOLT_Z
        with Locations((ANEMO_X, ANEMO_Y, BOOM_BOLT_Z + mast_h / 2)):
            Cylinder(radius=7.5, height=mast_h)

        # SEN0170-style cylindrical sensor housing (Ø26 x 24 mm)
        with Locations((ANEMO_X, ANEMO_Y, body_bot_z + 12.0)):
            Cylinder(radius=13.0, height=24.0)

        # Top free-spin spindle shaft (Ø6 mm, Z = 92 .. 106 mm)
        with Locations((ANEMO_X, ANEMO_Y, body_bot_z + 24.0 + 7.0)):
            Cylinder(radius=3.0, height=14.0)

        # 2x M3 mounting clearance holes in rear flange
        with Locations(Plane.XZ.offset(-y_mount)):
            for ax in (ANEMO_MOUNT_X - 10.0, ANEMO_MOUNT_X + 10.0):
                with Locations((ax, BOOM_BOLT_Z)):
                    Cylinder(
                        radius=M3_CLEAR_R,
                        height=flange_t * 2 + 2.0,
                        mode=Mode.SUBTRACT,
                    )

    solid = p.part
    solid.label = "anemometer_mast"
    solid.color = Color(0.90, 0.49, 0.13, 1.0)  # Safety orange (matches WBGT boom)
    return solid


def build_anemometer_rotor():
    """Free-spinning 3-cup hemispherical rotor (prints flat, drops onto mast spindle)."""
    with BuildPart() as p:
        # Central rotor hub cap (sits over spindle with 0.35 mm radial clearance)
        with Locations((ANEMO_X, ANEMO_Y, ANEMO_HUB_Z)):
            Cylinder(radius=9.5, height=13.0)

        # 3 radial arms + hollow hemispherical cups (120 deg apart)
        for angle_deg in (0.0, 120.0, 240.0):
            with Locations(Pos(ANEMO_X, ANEMO_Y, ANEMO_HUB_Z) * Rot(0, 0, angle_deg)):
                # Radial arm rod
                with Locations((ANEMO_ARM_R / 2, 0.0, 0.0)):
                    Box(ANEMO_ARM_R, 4.5, 4.5)
                # Hollow hemispherical wind cup facing tangentially (+Y local)
                with Locations((ANEMO_ARM_R, 0.0, 0.0)):
                    Sphere(radius=ANEMO_CUP_R)
                    Sphere(radius=ANEMO_CUP_R - 2.0, mode=Mode.SUBTRACT)
                    # Cut front half (+Y) to open the cup mouth cleanly
                    with Locations((0.0, ANEMO_CUP_R / 2 + 1.0, 0.0)):
                        Box(
                            ANEMO_CUP_R * 2 + 4.0,
                            ANEMO_CUP_R + 2.0,
                            ANEMO_CUP_R * 2 + 4.0,
                            mode=Mode.SUBTRACT,
                        )

        # Central spindle bore (Ø6.7 mm blind hole from bottom so rotor spins freely)
        with Locations((ANEMO_X, ANEMO_Y, ANEMO_HUB_Z - 1.5)):
            Cylinder(radius=3.35, height=11.0, mode=Mode.SUBTRACT)

    solid = p.part
    solid.label = "anemometer_rotor"
    solid.color = Color(0.18, 0.22, 0.27, 1.0)  # Matte charcoal
    return solid


# =============================================================================
# 3. REAL COTS & DETAILED HARDWARE MODELS (For Fit, Clearance & Visual Assembly)
# =============================================================================
COTS_DIR = Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/cots")


def _build_am2302(x: float, y: float, z_bottom: float, label: str):
    """Detailed datasheet-accurate AM2302 (DHT22) sensor body (15.1 x 7.7 x 25.1 mm)."""
    with BuildPart() as s:
        # Main white louvered housing (15.1 x 7.7 x 20.0 mm)
        with Locations((x, y, z_bottom + 10.0)):
            Box(15.1, 7.7, 20.0)
        # Top mounting tab with screw eye (15.1 x 2.0 x 5.1 mm)
        with Locations((x, y - 2.85, z_bottom + 22.55)):
            Box(15.1, 2.0, 5.1)
        with Locations(Plane.XZ.offset(-(y - 2.85))):
            with Locations((x, z_bottom + 22.8)):
                Cylinder(radius=1.6, height=4.0, mode=Mode.SUBTRACT)
        # Front sensor grille louvers (cosmetic slots on +Y face)
        for row in range(3):
            with Locations((x, y + 3.5, z_bottom + 5.0 + row * 4.5)):
                Box(10.5, 1.2, 2.0, mode=Mode.SUBTRACT)
        # 3 metallic header pins at bottom (2.54 mm pitch)
        for px in (-2.54, 0.0, 2.54):
            with Locations((x + px, y, z_bottom - 3.0)):
                Box(0.6, 0.6, 6.0)
    solid = s.part
    solid.label = label
    solid.color = Color(0.92, 0.94, 0.96, 1.0)  # AM2302 off-white
    return solid


def build_ref_hardware():
    """Real COTS STEP imports (RPi 5, ISO M3x12 screws) + detailed Lepton 3.5, AM2302 x2, 40mm globe."""
    parts = []

    # 1. Detailed 103-solid Raspberry Pi 5 STEP (PCB centered at X=0, Y=0, PCB bottom Z=0)
    pcb_z = FLOOR_T + RPI_STANDOFF_H
    rpi_detailed = COTS_DIR / "raspberry_pi_5_detailed.step"
    rpi_step = rpi_detailed if rpi_detailed.exists() else (COTS_DIR / "cots_maker_cots_raspberrypi_pi_5_b0.step")
    if rpi_step.exists():
        rpi_raw = import_step(str(rpi_step))
        rpi_solid = rpi_raw.move(
            Pos(RPI_ORIGIN_X + RPI_W / 2, RPI_ORIGIN_Y + RPI_D / 2, pcb_z)
        )
        rpi_solid.label = "cots_raspberry_pi_5"
        if rpi_step != rpi_detailed:
            rpi_solid.color = Color(0.15, 0.68, 0.38, 1.0)
    else:
        with BuildPart() as rpi:
            with Locations(
                (RPI_ORIGIN_X + RPI_W / 2, RPI_ORIGIN_Y + RPI_D / 2, pcb_z + RPI_T / 2)
            ):
                Box(RPI_W, RPI_D, RPI_T)
        rpi_solid = rpi.part
        rpi_solid.label = "cots_raspberry_pi_5"
        rpi_solid.color = Color(0.15, 0.68, 0.38, 1.0)
    parts.append(rpi_solid)

    # 2. Detailed FLIR Lepton 3.5 + Breakout Board v2.0 (25.5 x 29.0 mm + Molex socket + Germanium lens)
    lep_pcb_y = BOX_D / 2 - WALL_T - LEP_STANDOFF_L - LEP_T / 2
    with BuildPart() as lep:
        # Breakout v2.0 PCB
        with Locations((LEP_CENTER_X, lep_pcb_y, LEP_CENTER_Z)):
            Box(LEP_W, LEP_T, LEP_H)
        # Lepton 3.5 metallic socket + body facing +Y
        with Locations((LEP_CENTER_X, lep_pcb_y + LEP_T / 2 + 3.2, LEP_CENTER_Z)):
            Box(10.5, 6.4, 12.7)
        # Circular Germanium IR lens barrel protruding into open Ø16 mm aperture
        with Locations(Plane.XZ.offset(-(lep_pcb_y + LEP_T / 2 + 6.4))):
            with Locations((LEP_CENTER_X, LEP_CENTER_Z)):
                Cylinder(
                    radius=3.8,
                    height=3.2,
                    align=(Align.CENTER, Align.CENTER, Align.MAX),
                )
        # 2x10 pin header on rear (-Y) of Breakout Board v2.0
        with Locations((LEP_CENTER_X, lep_pcb_y - LEP_T / 2 - 3.5, LEP_CENTER_Z - 9.0)):
            Box(25.0, 7.0, 5.0)
    lep_solid = lep.part
    lep_solid.label = "cots_flir_lepton_35_breakout_v2"
    lep_solid.color = Color(0.12, 0.55, 0.50, 1.0)  # Dark teal
    parts.append(lep_solid)

    # 3. Sensor 1: AM2302 (DHT22) seated inside the 5-plate Stevenson Radiation Shield
    parts.append(
        _build_am2302(
            x=SHIELD_X,
            y=0.0,
            z_bottom=SHIELD_BASE_Z + SHIELD_PLATE_T + 1.0,
            label="cots_am2302_air_sensor",
        )
    )

    # 4. Sensor 2: AM2302 (DHT22) seated inside the Black-Globe Holder reaching ball center
    parts.append(
        _build_am2302(
            x=GLOBE_X,
            y=0.0,
            z_bottom=GLOBE_RISER_TOP_Z + 9.0,
            label="cots_am2302_globe_sensor",
        )
    )

    # 5. 40 mm Matte-Black Ping-Pong Ball seated in black_globe_holder
    with BuildPart() as globe:
        with Locations((GLOBE_X, 0.0, GLOBE_CENTER_Z)):
            Sphere(radius=GLOBE_R)
            Sphere(radius=GLOBE_R - 0.8, mode=Mode.SUBTRACT)
        with Locations((GLOBE_X, 0.0, GLOBE_CENTER_Z - GLOBE_R)):
            Cylinder(radius=12.5, height=14.0, mode=Mode.SUBTRACT)
    globe_solid = globe.part
    globe_solid.label = "cots_black_globe_40mm"
    globe_solid.color = Color(0.08, 0.08, 0.08, 1.0)  # Matte black
    parts.append(globe_solid)

    # 6. Captured 1/4"-20 brass/steel tripod hex nut inside bottom pocket
    with BuildPart() as nut:
        with BuildSketch(Plane.XY.offset(FLOOR_T - TRIPOD_HEX_D + 0.1)):
            RegularPolygon(radius=11.0 / (2 * 0.8660254), side_count=6)
        extrude(amount=4.8)
        with Locations((0, 0, FLOOR_T - TRIPOD_HEX_D + 2.5)):
            Cylinder(radius=3.1, height=6.0, mode=Mode.SUBTRACT)
    nut_solid = nut.part
    nut_solid.label = "cots_tripod_hex_nut_1_4_20"
    nut_solid.color = Color(0.78, 0.65, 0.25, 1.0)  # Brass
    parts.append(nut_solid)

    # 7. ISO 4762 M3x12 Stainless Socket Head Cap Screws (4x lid corners + 2x boom flange)
    m3_step = COTS_DIR / "cots_iso_standards_iso4762-m3x12_b3.step"
    if m3_step.exists():
        m3_raw = import_step(str(m3_step))
        boss_x = BOX_W / 2 - WALL_T - 3.5
        boss_y = BOX_D / 2 - WALL_T - 3.5
        for idx, (bx, by) in enumerate(
            [(boss_x, boss_y), (-boss_x, boss_y), (boss_x, -boss_y), (-boss_x, -boss_y)],
            start=1,
        ):
            screw = m3_raw.moved(Pos(bx, by, BOX_H + LID_T - 2.0))
            screw.label = f"cots_iso4762_m3x12_lid_{idx}"
            screw.color = Color(0.76, 0.78, 0.80, 1.0)  # Stainless steel
            parts.append(screw)
        for idx, by in enumerate((-BOOM_BOLT_DY, BOOM_BOLT_DY), start=1):
            screw = m3_raw.moved(Pos(-BOX_W / 2 - 6.0, by, BOOM_BOLT_Z) * Rot(0, -90, 0))
            screw.label = f"cots_iso4762_m3x12_boom_{idx}"
            screw.color = Color(0.76, 0.78, 0.80, 1.0)
            parts.append(screw)

    return parts


def build_showcase_externals():
    """Visual reference models for external tripod, cold-shoe phone clamp, and smartphone (RGB cam)."""
    externals = []
    shoe_z0 = BOX_H + LID_T  # 48.0 mm

    # 1. External Cold-Shoe Smartphone Clamp seated in top Cold Shoe mount
    with BuildPart() as clamp:
        # Cold shoe foot sliding into ISO 518 slot (18.0 x 18.0 x 2.0 mm)
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y, shoe_z0 + 1.2)):
            Box(18.0, 18.0, 2.0)
        # Neck + knurled locking wheel above Cold Shoe
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y, shoe_z0 + 6.5)):
            Cylinder(radius=5.5, height=9.0)
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y, shoe_z0 + 10.0)):
            Cylinder(radius=11.0, height=4.0)
        # Vertical spine behind smartphone (Y = SHOE_CENTER_Y - 7.5 mm)
        jaw_bot_z = shoe_z0 + 13.0   # 61.0 mm
        phone_h = 76.0               # Smartphone height in landscape
        jaw_top_z = jaw_bot_z + phone_h + 6.0  # 143.0 mm
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y - 7.0, (jaw_bot_z + jaw_top_z) / 2)):
            Box(28.0, 6.0, jaw_top_z - jaw_bot_z)
        # Bottom & top rubberized phone jaws gripping the smartphone
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y, jaw_bot_z + 2.0)):
            Box(30.0, 16.0, 4.0)
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y, jaw_top_z - 2.0)):
            Box(30.0, 16.0, 4.0)
    clamp_solid = clamp.part
    clamp_solid.label = "ref_external_phone_clamp"
    clamp_solid.color = Color(0.22, 0.25, 0.29, 1.0)
    externals.append(clamp_solid)

    # 2. Smartphone in Landscape Orientation (158 x 8.5 x 76 mm, rear RGB camera facing +Y)
    phone_w = 158.0
    phone_t = 8.5
    phone_cz = jaw_bot_z + 4.0 + phone_h / 2  # Centered cleanly between jaws
    with BuildPart() as phone:
        # Main smartphone chassis
        with Locations((SHOE_CENTER_X, SHOE_CENTER_Y, phone_cz)):
            Box(phone_w, phone_t, phone_h)
        # Rear camera island on +Y face (aligned near center/upper-left, facing forward with Lepton!)
        with Locations((SHOE_CENTER_X - 42.0, SHOE_CENTER_Y + phone_t / 2 + 1.5, phone_cz + 16.0)):
            Box(34.0, 3.0, 26.0)
        # Dual/Triple camera lens rings on +Y face
        with Locations(Plane.XZ.offset(-(SHOE_CENTER_Y + phone_t / 2 + 3.0))):
            for cx, cz in (
                (SHOE_CENTER_X - 50.0, phone_cz + 21.0),
                (SHOE_CENTER_X - 34.0, phone_cz + 21.0),
                (SHOE_CENTER_X - 42.0, phone_cz + 10.0),
            ):
                with Locations((cx, cz)):
                    Cylinder(
                        radius=4.5,
                        height=1.5,
                        align=(Align.CENTER, Align.CENTER, Align.MAX),
                    )
    phone_solid = phone.part
    phone_solid.label = "ref_smartphone_rgb_camera"
    phone_solid.color = Color(0.11, 0.14, 0.19, 1.0)  # Midnight slate
    externals.append(phone_solid)

    # 3. External Camera Tripod (Ball Head + Central Column + 3 Splayed Legs)
    with BuildPart() as tripod:
        # Quick-release top plate mating flush against Z = 0 bottom of enclosure_base
        with Locations((0.0, 0.0, -5.0)):
            Box(44.0, 44.0, 10.0)
        # Ball-head housing + locking knob
        with Locations((0.0, 0.0, -25.0)):
            Cylinder(radius=19.0, height=30.0)
        with Locations((0.0, 0.0, -25.0)):
            Sphere(radius=14.0)
        with Locations(Plane.YZ.offset(19.0)):
            with Locations((0.0, -25.0)):
                Cylinder(radius=7.5, height=16.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # Central vertical column + 3-leg spider hub
        with Locations((0.0, 0.0, -85.0)):
            Cylinder(radius=11.0, height=90.0)
        with Locations((0.0, 0.0, -110.0)):
            Cylinder(radius=24.0, height=24.0)
        # 3 splayed aluminum telescoping legs (120 deg apart, 26 deg splay, ~300 mm long)
        for angle_deg in (30.0, 150.0, 270.0):
            with Locations(Pos(0.0, 0.0, -112.0) * Rot(0, 0, angle_deg)):
                with Locations(Pos(16.0, 0.0, 0.0) * Rot(0, 26.0, 0)):
                    # Upper leg tube
                    with Locations((0.0, 0.0, -75.0)):
                        Cylinder(radius=9.0, height=150.0)
                    # Twist-lock collar
                    with Locations((0.0, 0.0, -150.0)):
                        Cylinder(radius=10.5, height=16.0)
                    # Lower leg tube
                    with Locations((0.0, 0.0, -220.0)):
                        Cylinder(radius=7.0, height=130.0)
                    # Rubber foot pad
                    with Locations((0.0, 0.0, -290.0)):
                        Sphere(radius=9.5)
    tripod_solid = tripod.part
    tripod_solid.label = "ref_external_tripod"
    tripod_solid.color = Color(0.14, 0.15, 0.17, 1.0)  # Anodized black aluminum
    externals.append(tripod_solid)

    return externals


# =============================================================================
# 4. ASSEMBLE & EXPORT
# =============================================================================
printable_parts = [
    build_enclosure_base(),
    build_enclosure_lid(),
    build_wbgt_boom(),
    build_radiation_shield(),
    build_black_globe_holder(),
    build_anemometer_mast(),
    build_anemometer_rotor(),
]
ref_parts = build_ref_hardware()
showcase_externals = build_showcase_externals()

# Export individual printable STLs/STEPs (clean — printable parts only!)
out_dir = Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/exports")
out_dir.mkdir(parents=True, exist_ok=True)
for part_obj in printable_parts:
    export_stl(part_obj, str(out_dir / f"{part_obj.label}.stl"))
    export_step(part_obj, str(out_dir / f"{part_obj.label}.step"))

# Full System Showcase Assembly (Enclosure + Internal COTS + Tripod + Phone Clamp + Smartphone)
result = Compound(children=printable_parts + ref_parts + showcase_externals)
result.label = "heatguard_station_v1_full_system"
