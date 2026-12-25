"""
HeatGuard Station v1 — Internal Electronics & Wiring Harness 3D Assembly
========================================================================
Open-lid inspection assembly showing:
  1. Enclosure Base + WBGT Boom + Radiation Shield + Black Globe Holder
  2. Real COTS Raspberry Pi 5 (8GB) seated on M2.5 standoffs
  3. HeatGuard Mini-HAT v1 (104-part populated PCBA) plugged onto RPi 5 GPIO
     using 14 mm tall stacking header + brass M2.5 standoffs (clears Active Cooler
     AND maintains 6.3 mm headroom under the 44 mm enclosure lid)
  4. FLIR Lepton 3.5 + Breakout v2.0 mounted on front (+Y) wall
  5. 2x AM2302 (DHT22) sensors inside Stevenson shield & 40 mm black globe
  6. Color-coded 3D Wire Harnesses with mated JST-XH plugs:
       - J2 (8-pin) <-> FLIR Lepton Breakout v2.0 (SPI0 + I2C1 + 3V3/GND)
       - J3 (3-pin) <-> AM2302 #1 (Air Temp + RH inside radiation shield)
       - J4 (3-pin) <-> AM2302 #2 (Black Globe Ø40 mm at boom tip)
       - USB-C 5V/5A power cable at rear (-Y) RPi 5 port
"""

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
    Plane,
    Pos,
    export_step,
    import_step,
    sweep,
)

# Import enclosure & PCB builders from existing project scripts
sys.path.insert(0, "/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure")
import heatguard_station_v1 as enc

OUT_STEP = Path(
    "/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/exports/heatguard_station_v1_internal_wiring.step"
)
PCBA_STEP = Path(
    "/home/sonnt/Projects/GTIP-HeatGuard/hardware/pcb/exports/heatguard_mini_hat_v1_populated.step"
)

# =============================================================================
# COLORS
# =============================================================================
C_BRASS = Color(0.82, 0.68, 0.24)
C_PLUG = Color(0.95, 0.94, 0.90)
C_WIRE_RED = Color(0.88, 0.16, 0.16)     # +3V3
C_WIRE_BLK = Color(0.14, 0.14, 0.16)     # GND
C_WIRE_YEL = Color(0.94, 0.78, 0.12)     # WBGT_AIR_DATA (GPIO17)
C_WIRE_ORG = Color(0.94, 0.48, 0.12)     # WBGT_GLOBE_DATA (GPIO27)
C_WIRE_BLU = Color(0.16, 0.45, 0.88)     # SPI0 (MOSI/MISO/SCLK/CE0)
C_WIRE_PUR = Color(0.58, 0.26, 0.78)     # I2C1 (SDA/SCL)
C_USBC = Color(0.22, 0.24, 0.28)         # USB-C 5V/5A power plug


def make_wire(points: list[tuple[float, float, float]], radius: float, color: Color, label: str):
    """Sweep a smooth rounded 3D wire along a multi-point polyline."""
    with BuildPart() as p:
        with BuildLine() as ln:
            FilletPolyline(*points, radius=2.5)
        with BuildSketch(Plane(origin=ln.line @ 0, z_dir=ln.line % 0)):
            Circle(radius)
        sweep()
    solid = p.part
    solid.label = label
    solid.color = color
    return solid


def make_jst_plug(cx: float, cy: float, z_bot: float, n_pins: int, label: str):
    """Mated white JST-XH 2.50 mm female cable plug (XHP-n) seated into the PCB header."""
    w = (n_pins - 1) * 2.50 + 5.7
    plug = Location((cx, cy, z_bot)) * Box(w, 5.75, 7.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    plug.label = label
    plug.color = C_PLUG
    return plug


def main() -> None:
    parts = []

    # 1. Open-lid Enclosure Base + WBGT Boom + Shield + Globe Holder
    base = enc.build_enclosure_base()
    boom = enc.build_wbgt_boom()
    shield = enc.build_radiation_shield()
    globe_holder = enc.build_black_globe_holder()
    parts.extend([base, boom, shield, globe_holder])

    # 2. Real COTS Hardware inside enclosure (RPi 5, FLIR Lepton 3.5, 2x AM2302, 40mm globe, nut)
    #    Keep out the lid screws so the open-top view is crystal clear
    ref_hw = enc.build_ref_hardware()
    for item in ref_hw:
        if "lid_" not in item.label:
            parts.append(item)

    # 3. HeatGuard Mini-HAT v1 Populated PCBA mounted onto RPi 5 40-pin GPIO
    #    RPi 5 PCB top = FLOOR_T (7.5) + RPI_STANDOFF_H (6.0) + RPI_T (1.6) = 15.1 mm
    #    Use 11.5 mm tall brass M2.5 standoffs so HAT bottom sits at Z = 26.6 mm
    #    (PCB top = 28.2 mm; real mated JST-XH 9.8 mm -> Z = 38.0 mm + 4 mm wire bend = 42.0 mm < 44 mm lid!)
    rpi_top_z = enc.FLOOR_T + enc.RPI_STANDOFF_H + enc.RPI_T  # 15.1 mm
    hat_standoff_h = 11.5
    hat_z = rpi_top_z + hat_standoff_h  # 26.6 mm
    hat_origin_x = enc.RPI_ORIGIN_X      # -44.0 mm
    hat_origin_y = enc.RPI_ORIGIN_Y + enc.RPI_D - 30.0  # -32 + 56 - 30 = -6.0 mm

    pcba_raw = import_step(str(PCBA_STEP))
    pcba_mounted = pcba_raw.move(Pos(hat_origin_x, hat_origin_y, hat_z))
    pcba_mounted.label = "HeatGuard_Mini_HAT_v1_Mounted"
    parts.append(pcba_mounted)

    # 2x M2.5 brass hex standoffs between RPi 5 and Mini-HAT (at H1 and H2)
    for idx, hx in enumerate((hat_origin_x + 3.5, hat_origin_x + 61.5), start=1):
        hy = hat_origin_y + 26.5  # +20.5 mm (matches RPi 5 upper mounting holes)
        st = Location((hx, hy, rpi_top_z)) * Cylinder(
            2.4, hat_standoff_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        st.label = f"HAT_Standoff_M25_{idx}"
        st.color = C_BRASS
        parts.append(st)

    # Connector world coordinates on Mini-HAT v1.2 (true 2.50 mm JST-XH at Y_kicad = 24.80 -> Y_local = 5.20)
    j_y = hat_origin_y + 5.20      # -0.80 mm
    plug_z = hat_z + 1.6 + 2.8     # 31.0 mm (mated XHP plug seated inside shroud)
    wire_z0 = plug_z + 7.0         # 38.0 mm (real 9.8 mm mated JST-XH top -> 6.0 mm headroom under 44 mm lid!)

    # Mated JST-XH plugs on J3 (3P), J4 (3P), J2 (8P), J6 (3P)
    j3_cx = hat_origin_x + 4.00 + 2.50         # -37.50
    j4_cx = hat_origin_x + 14.50 + 2.50        # -27.00
    j2_cx = hat_origin_x + 38.50 + 3.5 * 2.50  # +3.25
    j6_cx = hat_origin_x + 56.50 + 2.50        # +15.00
    j6_y = hat_origin_y + (30.0 - 18.50)       # +5.50
    parts.append(make_jst_plug(j3_cx, j_y, plug_z, 3, "Plug_J3_WBGT_AIR"))
    parts.append(make_jst_plug(j4_cx, j_y, plug_z, 3, "Plug_J4_WBGT_GLOBE"))
    parts.append(make_jst_plug(j2_cx, j_y, plug_z, 8, "Plug_J2_FLIR_LEPTON"))
    parts.append(make_jst_plug(j6_cx, j6_y, plug_z, 3, "Plug_J6_WIND_PULSE"))

    # =========================================================================
    # 4. WIRE HARNESS A: Mini-HAT J2 (8-pin) <-> FLIR Lepton 3.5 Breakout v2.0
    # =========================================================================
    # Lepton rear 2x10 header is at X = -10..+10, Y = 25.0, Z = 16.0
    lep_hdr_y = enc.BOX_D / 2 - enc.WALL_T - enc.LEP_STANDOFF_L - enc.LEP_T - 5.0  # ~26.9 mm
    lep_hdr_z = enc.LEP_CENTER_Z - 9.0  # 16.0 mm

    lepton_wires = [
        (0, C_WIRE_RED, "Wire_Lepton_3V3"),
        (1, C_WIRE_BLK, "Wire_Lepton_GND"),
        (2, C_WIRE_BLU, "Wire_Lepton_MOSI"),
        (3, C_WIRE_BLU, "Wire_Lepton_MISO"),
        (4, C_WIRE_BLU, "Wire_Lepton_SCLK"),
        (5, C_WIRE_BLU, "Wire_Lepton_CE0"),
        (6, C_WIRE_PUR, "Wire_Lepton_SDA"),
        (7, C_WIRE_PUR, "Wire_Lepton_SCL"),
    ]
    for idx, col, lbl in lepton_wires:
        wx0 = hat_origin_x + 38.50 + idx * 2.50
        wx_lep = -8.9 + idx * 2.54
        # Route neatly: up out of J2 -> curve over right side (+X=26..33) -> forward to Lepton rear header
        lane_x = 24.0 + idx * 1.15
        pts = [
            (wx0, j_y, wire_z0 - 1.0),
            (wx0, j_y, wire_z0 + 2.5),
            (lane_x, j_y, wire_z0 + 2.5),
            (lane_x, 22.0, wire_z0 + 2.5),
            (lane_x, 22.0, lep_hdr_z),
            (wx_lep, 22.0, lep_hdr_z),
            (wx_lep, lep_hdr_y, lep_hdr_z),
        ]
        parts.append(make_wire(pts, 0.42, col, lbl))

    # =========================================================================
    # 5. WIRE HARNESS B: Mini-HAT J3 (3-pin) <-> AM2302 #1 (Radiation Shield)
    # =========================================================================
    # Route from J3 -> left through -X enclosure wall boom grommet -> along boom -> up into AM2302 #1
    air_z_pins = enc.SHIELD_BASE_Z + enc.SHIELD_PLATE_T + 1.0 - 2.0  # 31.6 mm
    air_wires = [
        (0, -2.54, C_WIRE_RED, "Wire_Air_3V3"),
        (1, 0.0, C_WIRE_YEL, "Wire_Air_DATA_GPIO17"),
        (2, +2.54, C_WIRE_BLK, "Wire_Air_GND"),
    ]
    for idx, pin_dx, col, lbl in air_wires:
        wx0 = hat_origin_x + 4.00 + idx * 2.50
        by = 1.2 + idx * 1.1  # neat parallel bundle inside boom channel
        pts = [
            (wx0, j_y, wire_z0 - 1.0),
            (wx0, j_y, wire_z0 + 2.2),
            (-48.0, j_y, wire_z0 + 2.2),
            (-52.0, by, 24.5),
            (enc.SHIELD_X + pin_dx, by, 24.5),
            (enc.SHIELD_X + pin_dx, 0.0, air_z_pins),
        ]
        parts.append(make_wire(pts, 0.45, col, lbl))

    # =========================================================================
    # 6. WIRE HARNESS C: Mini-HAT J4 (3-pin) <-> AM2302 #2 (Black Globe Ø40mm)
    # =========================================================================
    globe_z_pins = enc.GLOBE_RISER_TOP_Z + 9.0 - 2.0  # 83.0 mm
    globe_wires = [
        (0, -2.54, C_WIRE_RED, "Wire_Globe_3V3"),
        (1, 0.0, C_WIRE_ORG, "Wire_Globe_DATA_GPIO27"),
        (2, +2.54, C_WIRE_BLK, "Wire_Globe_GND"),
    ]
    for idx, pin_dx, col, lbl in globe_wires:
        wx0 = hat_origin_x + 14.50 + idx * 2.50
        by = -3.4 + idx * 1.1  # parallel to Air bundle inside boom channel
        pts = [
            (wx0, j_y, wire_z0 - 1.0),
            (wx0, j_y, wire_z0 + 2.0),
            (wx0, -10.5 + idx * 1.2, wire_z0 + 2.0),
            (-50.0, -10.5 + idx * 1.2, 24.5),
            (-56.0, by, 24.5),
            (enc.GLOBE_X + pin_dx, by, 24.5),
            (enc.GLOBE_X + pin_dx, 0.0, globe_z_pins),
        ]
        parts.append(make_wire(pts, 0.45, col, lbl))

    # =========================================================================
    # 7. USB-C 5V/5A Power Cable entering RPi 5 rear (-Y) cutout
    # =========================================================================
    usbc_x = enc.RPI_ORIGIN_X + 11.2
    usbc_z = rpi_top_z + 3.2
    usbc_plug = Location((usbc_x, -enc.BOX_D / 2 - 4.0, usbc_z)) * Box(
        11.0, 14.0, 6.5, align=(Align.CENTER, Align.CENTER, Align.CENTER)
    )
    usbc_plug.label = "Power_USBC_5V5A_Plug"
    usbc_plug.color = C_USBC
    parts.append(usbc_plug)

    usbc_cable = make_wire(
        [
            (usbc_x, -enc.BOX_D / 2 - 11.0, usbc_z),
            (usbc_x, -enc.BOX_D / 2 - 32.0, usbc_z),
            (usbc_x, -enc.BOX_D / 2 - 42.0, usbc_z - 12.0),
        ],
        2.0,
        C_USBC,
        "Power_USBC_5V5A_Cable",
    )
    parts.append(usbc_cable)

    asm = Compound(children=parts, label="HeatGuard_Station_v1_Internal_Wiring")
    export_step(asm, str(OUT_STEP))
    bb = asm.bounding_box()
    print(f"Exported {OUT_STEP} ({OUT_STEP.stat().st_size} bytes)")
    print(f"Parts: {len(parts)}, Solids: {len(asm.solids())}")
    print(f"BBox: X=[{bb.min.X:.1f},{bb.max.X:.1f}] Y=[{bb.min.Y:.1f},{bb.max.Y:.1f}] Z=[{bb.min.Z:.1f},{bb.max.Z:.1f}] mm")

    # Also export unified MASTER DEMO STEP (Full System + Lid + Tripod + Phone + Anemometer + Mini-HAT + Wiring!)
    # In FreeCAD, press Space on `enclosure_lid` to open the lid live and reveal the Mini-HAT & wiring inside.
    master_step = OUT_STEP.parent / "heatguard_station_v1_full_system.step"
    master_parts = list(parts)
    master_parts.append(enc.build_enclosure_lid())
    master_parts.append(enc.build_anemometer_mast())
    master_parts.append(enc.build_anemometer_rotor())
    for item in ref_hw:
        if "lid_" in item.label:
            master_parts.append(item)
    master_parts.extend(enc.build_showcase_externals())
    master_asm = Compound(children=master_parts, label="HeatGuard_Station_v1_Master_Full_System")
    export_step(master_asm, str(master_step))
    print(f"Exported unified master {master_step} ({master_step.stat().st_size} bytes, {len(master_parts)} parts)")


if __name__ == "__main__":
    main()
