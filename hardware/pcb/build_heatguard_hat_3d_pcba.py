"""
HeatGuard Mini-HAT v1 — 3D Populated PCBA Assembly (Build123d + XCAF STEP)
==========================================================================
Generates a 1:1 3D populated PCB assembly matching heatguard_mini_hat_v1.kicad_pcb
coordinate-for-coordinate (with Y_3d = 30.0 - Y_kicad):
  - 65 x 30 x 1.6 mm matte-green FR-4 PCB with M2.5 mounting holes & ENIG gold pads
  - J1: 2x20 female stacking header (black PBT housing underneath + 40 gold pins)
  - J2 (8-pin), J3 (3-pin), J4 (3-pin), J5 (4-pin): JST-XH 2.54 mm shrouded headers
  - R1..R4: SMD 0805 chip resistors (black body + silver terminations)
  - C1..C4: SMD 0805 MLCC ceramic capacitors (tan body + silver terminations)
  - D1 (Green), D2 (Red): SMD 0805 LEDs with tinted lenses
  - SW1: 6.0 x 3.5 mm tactile push-button switch (safe shutdown)
"""

from pathlib import Path
from build123d import (
    Align,
    Axis,
    Box,
    Color,
    Compound,
    Cylinder,
    Location,
    export_step,
)

OUT_DIR = Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/pcb/exports")
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_STEP = OUT_DIR / "heatguard_mini_hat_v1_populated.step"

BOARD_W = 65.0
BOARD_H = 30.0
BOARD_T = 1.6

# Colors
C_PCB = Color(0.08, 0.30, 0.16)       # Matte solder-mask green
C_GOLD = Color(0.88, 0.72, 0.22)      # ENIG gold pads / pins
C_SILVER = Color(0.78, 0.80, 0.83)    # Tin/silver SMD end-caps & switch cap
C_BLK = Color(0.12, 0.12, 0.14)       # Black PBT / resistor / switch body
C_JST = Color(0.95, 0.94, 0.90)       # Off-white nylon JST-XH housing
C_CAP = Color(0.68, 0.48, 0.26)       # Tan/brown MLCC ceramic
C_LED_GRN = Color(0.10, 0.82, 0.28)   # Emerald green LED
C_LED_RED = Color(0.90, 0.14, 0.14)   # Ruby red LED
C_BTN = Color(0.22, 0.24, 0.28)       # Dark grey tactile actuator


def ky(y_kicad: float) -> float:
    """Convert KiCad Y (downward) to 3D CAD Y (upward)."""
    return BOARD_H - y_kicad


def build_board() -> list:
    parts = []
    # Main FR-4 substrate
    board = Box(BOARD_W, BOARD_H, BOARD_T, align=(Align.MIN, Align.MIN, Align.MIN))
    # Subtract M2.5 mounting holes (H1: 3.5, 3.5; H2: 61.5, 3.5 in KiCad)
    for hx, hy in ((3.5, 3.5), (61.5, 3.5)):
        hole = Location((hx, ky(hy), -0.5)) * Cylinder(1.375, BOARD_T + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        board = board - hole
    board.label = "PCB_FR4_65x30mm"
    board.color = C_PCB
    parts.append(board)

    # Mounting hole copper/gold rings
    rings = []
    for hx, hy in ((3.5, 3.5), (61.5, 3.5)):
        outer = Location((hx, ky(hy), BOARD_T)) * Cylinder(2.3, 0.06, align=(Align.CENTER, Align.CENTER, Align.MIN))
        inner = Location((hx, ky(hy), BOARD_T - 0.1)) * Cylinder(1.375, 0.3, align=(Align.CENTER, Align.CENTER, Align.MIN))
        rings.append(outer - inner)
    ring_comp = Compound(children=rings)
    ring_comp.label = "Mounting_Rings"
    ring_comp.color = C_GOLD
    parts.append(ring_comp)
    return parts


def build_gpio_header_2x20(x0: float, y_center_kicad: float) -> list:
    """
    2x20 female stacking header on the underside (plugs into RPi 5)
    + short top pin tips & solder fillets visible on top side.
    Centerline at y_center_kicad = 3.50 mm (colinear with H1/H2 per RPi HAT spec).
    """
    parts = []
    cx = x0 + 19 * 2.54 / 2.0
    cy = ky(y_center_kicad)

    # Bottom black PBT female socket housing (51.0 x 5.1 x 8.5 mm under board)
    housing_bot = Location((cx, cy, -8.5)) * Box(
        51.0, 5.1, 8.5, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    # Optional low-profile top shroud / spacer (2.5 mm tall on top for clean HAT look)
    housing_top = Location((cx, cy, BOARD_T)) * Box(
        51.0, 5.1, 2.2, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    housing = Compound(children=[housing_bot, housing_top])
    housing.label = "J1_RPi5_GPIO_40P_Housing"
    housing.color = C_BLK
    parts.append(housing)

    # 40 gold square pins (protruding 3.0 mm above top shroud + through board)
    pins = []
    for col in range(20):
        px = x0 + col * 2.54
        for py_k in (y_center_kicad - 1.27, y_center_kicad + 1.27):
            py = ky(py_k)
            pin = Location((px, py, -1.5)) * Box(
                0.64, 0.64, BOARD_T + 5.8, align=(Align.CENTER, Align.CENTER, Align.MIN)
            )
            pins.append(pin)
    pin_comp = Compound(children=pins)
    pin_comp.label = "J1_RPi5_GPIO_40P_Pins"
    pin_comp.color = C_GOLD
    parts.append(pin_comp)
    return parts


def build_jst_xh(ref: str, x0: float, y0_kicad: float, n_pins: int) -> list:
    """Detailed JST-XH 2.50 mm vertical shrouded connector (white nylon + pins)."""
    parts = []
    pitch = 2.50
    cx = x0 + (n_pins - 1) * pitch / 2.0
    cy = ky(y0_kicad)
    outer_w = (n_pins - 1) * pitch + 4.9
    outer_d = 5.75
    outer_h = 7.0
    wall = 0.85

    # Outer box minus inner cavity + front keying slot
    outer = Location((cx, cy, BOARD_T)) * Box(
        outer_w, outer_d, outer_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    cavity = Location((cx, cy, BOARD_T + 1.4)) * Box(
        outer_w - 2 * wall, outer_d - 2 * wall, outer_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    slot = Location((cx, cy - outer_d / 2.0 + 0.5, BOARD_T + 2.5)) * Box(
        outer_w * 0.45, 1.5, outer_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    housing = outer - cavity - slot
    housing.label = f"{ref}_JST_XH_{n_pins}P_Housing"
    housing.color = C_JST
    parts.append(housing)

    # Metallic pins inside shroud + solder leads underneath
    pins = []
    for i in range(n_pins):
        px = x0 + i * pitch
        pin = Location((px, cy, -1.5)) * Box(
            0.64, 0.64, BOARD_T + 6.2, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        pins.append(pin)
    pin_comp = Compound(children=pins)
    pin_comp.label = f"{ref}_JST_XH_{n_pins}P_Pins"
    pin_comp.color = C_SILVER
    parts.append(pin_comp)
    return parts


def build_smd_0805(ref: str, cx: float, cy_kicad: float, kind: str) -> list:
    """
    SMD 0805 component (2.0 x 1.25 mm):
      kind = 'R' (resistor), 'C' (capacitor), 'LED_GRN', 'LED_RED'
    """
    parts = []
    cy = ky(cy_kicad)

    # Two silver end-caps + PCB solder pads
    caps = []
    for dx in (-0.82, 0.82):
        cap = Location((cx + dx, cy, BOARD_T)) * Box(
            0.42, 1.28, 0.58 if kind != "C" else 0.90, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        caps.append(cap)
    cap_comp = Compound(children=caps)
    cap_comp.label = f"{ref}_Terminations"
    cap_comp.color = C_SILVER
    parts.append(cap_comp)

    if kind == "R":
        body = Location((cx, cy, BOARD_T + 0.02)) * Box(
            1.28, 1.24, 0.52, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        body.label = f"{ref}_Resistor_0805"
        body.color = C_BLK
        parts.append(body)
    elif kind == "C":
        body = Location((cx, cy, BOARD_T + 0.02)) * Box(
            1.28, 1.24, 0.86, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        body.label = f"{ref}_Capacitor_0805"
        body.color = C_CAP
        parts.append(body)
    elif kind in ("LED_GRN", "LED_RED"):
        base = Location((cx, cy, BOARD_T)) * Box(
            1.30, 1.25, 0.32, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        base.label = f"{ref}_LED_Base"
        base.color = C_JST
        parts.append(base)
        lens = Location((cx, cy, BOARD_T + 0.32)) * Box(
            1.15, 1.10, 0.58, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        lens.label = f"{ref}_{kind}_Lens"
        lens.color = C_LED_GRN if kind == "LED_GRN" else C_LED_RED
        parts.append(lens)
    return parts


def build_tactile_switch(ref: str, x1: float, y1_kicad: float, pitch: float = 4.5) -> list:
    """6.0 x 3.5 mm 2-pin tactile push-button switch (SW1)."""
    parts = []
    cx = x1 + pitch / 2.0
    cy = ky(y1_kicad)

    # Black base housing (6.0 x 3.5 x 2.5 mm)
    base = Location((cx, cy, BOARD_T)) * Box(
        6.0, 3.5, 2.5, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    base.label = f"{ref}_Body"
    base.color = C_BLK
    parts.append(base)

    # Silver metallic top retainer plate
    plate = Location((cx, cy, BOARD_T + 2.5)) * Box(
        5.8, 3.3, 0.35, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    plate.label = f"{ref}_Retainer"
    plate.color = C_SILVER
    parts.append(plate)

    # Rectangular push-button actuator
    btn = Location((cx, cy, BOARD_T + 2.85)) * Box(
        3.0, 1.8, 1.65, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    btn.label = f"{ref}_Actuator"
    btn.color = C_BTN
    parts.append(btn)

    # 2 THT leads
    leads = []
    for lx in (x1, x1 + pitch):
        lead = Location((lx, cy, -1.5)) * Cylinder(0.35, BOARD_T + 2.0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        leads.append(lead)
    lead_comp = Compound(children=leads)
    lead_comp.label = f"{ref}_Leads"
    lead_comp.color = C_SILVER
    parts.append(lead_comp)
    return parts


def main() -> None:
    all_parts = []
    all_parts.extend(build_board())
    all_parts.extend(build_gpio_header_2x20(8.37, 3.50))

    # Bottom true 2.50 mm JST-XH connectors (Y_kicad = 24.80)
    all_parts.extend(build_jst_xh("J3_WBGT_AIR", 4.00, 24.80, 3))
    all_parts.extend(build_jst_xh("J4_WBGT_GLOBE", 14.50, 24.80, 3))
    all_parts.extend(build_jst_xh("J5_I2C_AUX", 25.00, 24.80, 4))
    all_parts.extend(build_jst_xh("J2_FLIR_LEPTON", 38.50, 24.80, 8))

    # Right-bay Wind sensor (J6) & Safe-shutdown tactile switch (SW1)
    all_parts.extend(build_jst_xh("J6_WIND_PULSE", 56.50, 18.50, 3))
    all_parts.extend(build_tactile_switch("SW1_SHUTDOWN", 57.50, 9.00, pitch=4.50))

    # Power protection: F1 (1206 PTC 1.1A) + D3 (TVS SOD-323)
    all_parts.extend(build_smd_0805("F1_PTC_1A1", 5.50, 10.20, "R"))
    all_parts.extend(build_smd_0805("D3_PESD3V3", 5.50, 13.50, "R"))

    # SMD 0805/SOD-323 passives, ESD diodes & LEDs (exact v1.2 coordinates)
    all_parts.extend(build_smd_0805("R1_4k7", 5.80, 16.60, "R"))
    all_parts.extend(build_smd_0805("D4_PESD3V3", 9.60, 16.60, "R"))
    all_parts.extend(build_smd_0805("C2_100nF", 6.00, 19.70, "C"))
    all_parts.extend(build_smd_0805("R2_4k7", 16.80, 16.60, "R"))
    all_parts.extend(build_smd_0805("D5_PESD3V3", 21.00, 16.60, "R"))
    all_parts.extend(build_smd_0805("C3_100nF", 16.80, 19.70, "C"))
    all_parts.extend(build_smd_0805("R3_220R", 26.80, 12.20, "R"))
    all_parts.extend(build_smd_0805("D1_OK_GRN", 31.60, 12.20, "LED_GRN"))
    all_parts.extend(build_smd_0805("R4_330R", 26.80, 15.80, "R"))
    all_parts.extend(build_smd_0805("D2_ALERT_RED", 31.60, 15.80, "LED_RED"))
    all_parts.extend(build_smd_0805("C5_100nF", 26.80, 19.70, "C"))
    all_parts.extend(build_smd_0805("C1_22uF", 37.00, 16.40, "C"))
    all_parts.extend(build_smd_0805("C4_100nF", 37.00, 19.70, "C"))
    all_parts.extend(build_smd_0805("R5_10k", 54.50, 12.20, "R"))
    all_parts.extend(build_smd_0805("C6_100nF", 59.50, 12.20, "C"))
    all_parts.extend(build_smd_0805("R6_10k", 54.50, 14.90, "R"))
    all_parts.extend(build_smd_0805("D6_PESD3V3", 58.60, 14.90, "R"))
    all_parts.extend(build_smd_0805("C7_100nF", 62.40, 14.90, "C"))

    asm = Compound(children=all_parts, label="HeatGuard_Mini_HAT_v1_2_Populated")
    export_step(asm, str(OUT_STEP))
    bb = asm.bounding_box()
    print(f"Exported {OUT_STEP} ({OUT_STEP.stat().st_size} bytes)")
    print(f"Solids: {len(asm.solids())}, BBox: X=[{bb.min.X:.2f},{bb.max.X:.2f}] Y=[{bb.min.Y:.2f},{bb.max.Y:.2f}] Z=[{bb.min.Z:.2f},{bb.max.Z:.2f}] mm")


if __name__ == "__main__":
    main()
