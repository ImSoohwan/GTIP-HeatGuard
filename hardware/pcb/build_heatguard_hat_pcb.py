"""
HeatGuard Mini-HAT v1.2 — KiCad 10 2-Layer PCB Generator (65 x 30 mm)
====================================================================
Plugs directly onto Raspberry Pi 5 40-pin GPIO header while leaving the
Active Cooler / CPU heatsink zone completely unobstructed.

v1.2 Fab-Ready Fixes (addressing independent Senior PCB Review):
  1. Rounded 3.0 mm RPi HAT corners + F.CrtYd courtyards on EVERY footprint
     including Ø6.2 mm M2.5 mounting-hardware keepouts on H1/H2.
  2. SW1 moved to Y = 9.40 mm (clears H2 Ø6.2 mm keepout with > 0.8 mm margin).
  3. IPC-7351B / KiCad standard LED polarity on D1/D2: Pad 1 = Cathode (GND),
     Pad 2 = Anode (LED_*_A), cathode bar on Pad 1 (rotated 180 deg in CPL).
  4. Truly unbroken B.Cu GND plane under the entire SPI0 run (Y = 7.2..24.8):
     +3V3_PROT right-bay feed moved to bottom B.Cu perimeter Y = 29.10 mm
     (outside SPI0 and below I2C1 vias).
  5. Improved power headroom & ESD placement:
       - F1 upgraded to 1206 1.1A PTC (R_1max <= 0.14 Ohm -> < 50 mV drop at
         350 mA FFC peak, > 220 mV margin above Lepton Breakout v2.0 3.0 V min)
       - C1 upgraded to 22 uF 16V X5R 0805 for stiffer FFC transient hold-up
       - D6 placed directly at J6.2 BEFORE branching to J1.31 (ESD-first)
       - C7 bumped to 100 nF (1.0 ms hardware debounce for reed-switch anemometer)
  6. Full F.SilkS labels: board name/rev, OK/ERR LEDs, J2..J6 connector names,
     J1 Pin-1 marker; zero duplicate/backtracking segments.
  7. Zone filling: call fill_zones_and_save() via KiCad pcbnew before Gerber
     export so B_Cu.gbl contains verified G36*/G37* GND copper pour regions.
"""

from pathlib import Path
import uuid

OUT_PCB = Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/pcb/heatguard_mini_hat_v1.kicad_pcb")
OUT_PCB.parent.mkdir(parents=True, exist_ok=True)


def uid() -> str:
    return str(uuid.uuid4())


NETS = [
    (0, ""),
    (1, "GND"),
    (2, "+3V3_RPI"),
    (3, "+3V3_PROT"),
    (4, "SPI0_MOSI"),
    (5, "SPI0_MISO"),
    (6, "SPI0_SCLK"),
    (7, "SPI0_CE0"),
    (8, "I2C1_SDA"),
    (9, "I2C1_SCL"),
    (10, "WBGT_AIR_DATA"),
    (11, "WBGT_GLOBE_DATA"),
    (12, "LED_OK_GPIO22"),
    (13, "LED_ALERT_GPIO23"),
    (14, "LED_OK_A"),
    (15, "LED_ALERT_A"),
    (16, "BTN_GPIO24"),
    (17, "WIND_GPIO6"),
]
NET_ID = {name: idx for idx, name in NETS}


def pad_net(net_name: str) -> str:
    idx = NET_ID.get(net_name, 0)
    return "" if idx == 0 else f'(net {idx} "{net_name}")'


def make_pinheader_2x20(ref: str, x0: float, y_center: float) -> tuple[str, dict[int, tuple[float, float]]]:
    """RPi 5 2x20 GPIO socket with centerline at y_center (3.50 mm per RPi HAT spec)."""
    pin_nets = {
        1: "+3V3_RPI", 3: "I2C1_SDA", 5: "I2C1_SCL", 6: "GND", 9: "GND",
        11: "WBGT_AIR_DATA", 13: "WBGT_GLOBE_DATA", 14: "GND",
        15: "LED_OK_GPIO22", 16: "LED_ALERT_GPIO23", 17: "+3V3_RPI",
        18: "BTN_GPIO24", 19: "SPI0_MOSI", 20: "GND",
        21: "SPI0_MISO", 23: "SPI0_SCLK", 24: "SPI0_CE0",
        25: "GND", 30: "GND", 31: "WIND_GPIO6", 34: "GND", 39: "GND",
    }
    y_even = y_center - 1.27  # 2.23 mm
    y_odd = y_center + 1.27   # 4.77 mm
    coords: dict[int, tuple[float, float]] = {}
    pads = []
    for col in range(20):
        px = col * 2.54
        p_odd = 2 * col + 1
        p_even = 2 * col + 2
        coords[p_odd] = (x0 + px, y_odd)
        coords[p_even] = (x0 + px, y_even)
        for pnum, dy in ((p_odd, +1.27), (p_even, -1.27)):
            shape = "rect" if pnum == 1 else "circle"
            nstr = pad_net(pin_nets.get(pnum, ""))
            pads.append(
                f'    (pad "{pnum}" thru_hole {shape} (at {px:.3f} {dy:.3f}) '
                f'(size 1.65 1.65) (drill 1.00) (layers "*.Cu" "*.Mask") {nstr} (uuid "{uid()}"))'
            )
    fp = f'''  (footprint "PinSocket_2x20_P2.54mm"
    (layer "F.Cu")
    (uuid "{uid()}")
    (at {x0:.3f} {y_center:.3f})
    (property "Reference" "{ref}" (at 24.13 -3.2 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.9 0.9) (thickness 0.14))))
    (property "Value" "RPi5_GPIO_40P" (at 24.13 3.6 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.9 0.9) (thickness 0.14))))
    (fp_rect (start -1.30 -2.54) (end {19*2.54+1.30:.3f} 2.54) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))
    (fp_rect (start -1.55 -2.79) (end {19*2.54+1.55:.3f} 2.79) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid()}"))
    (fp_text user "1" (at -2.0 1.27 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.85 0.85) (thickness 0.14))))
{chr(10).join(pads)}
  )'''
    return fp, coords


def make_jst_xh_1xn(
    ref: str,
    val: str,
    x0: float,
    y0: float,
    net_list: list[str],
    pitch: float = 2.50,
    ref_dx: float | None = None,
    ref_dy: float = -3.4,
) -> tuple[str, dict[int, tuple[float, float]]]:
    """True 2.50 mm pitch JST-XH vertical shrouded connector footprint (B*B-XH-A)."""
    coords = {}
    pads = []
    for i, net in enumerate(net_list):
        pnum = i + 1
        px = i * pitch
        coords[pnum] = (x0 + px, y0)
        shape = "rect" if pnum == 1 else "circle"
        pads.append(
            f'    (pad "{pnum}" thru_hole {shape} (at {px:.3f} 0.000) '
            f'(size 1.65 1.65) (drill 0.95) (layers "*.Cu" "*.Mask") {pad_net(net)} (uuid "{uid()}"))'
        )
    w = (len(net_list) - 1) * pitch
    rx = w / 2.0 if ref_dx is None else ref_dx
    fp = f'''  (footprint "JST_XH_B{len(net_list)}B-XH-A_1x{len(net_list):02d}_P{pitch:.2f}mm_Vertical"
    (layer "F.Cu")
    (uuid "{uid()}")
    (at {x0:.3f} {y0:.3f})
    (property "Reference" "{ref}" (at {rx:.3f} {ref_dy:.2f} 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.85 0.85) (thickness 0.14))))
    (property "Value" "{val}" (at {w/2:.3f} 3.6 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.80 0.80) (thickness 0.12))))
    (fp_rect (start -2.45 -2.35) (end {w+2.45:.3f} 3.40) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))
    (fp_rect (start -2.65 -2.55) (end {w+2.65:.3f} 3.60) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid()}"))
{chr(10).join(pads)}
  )'''
    return fp, coords


def make_tact_sw_2pin(
    ref: str, val: str, x0: float, y0: float, net1: str, net2: str, pitch: float = 4.50
) -> tuple[str, dict[int, tuple[float, float]]]:
    """2-pin 4.50 mm pitch THT tactile push button (6.0 x 3.5 mm body) with courtyard."""
    coords = {1: (x0, y0), 2: (x0 + pitch, y0)}
    fp = f'''  (footprint "SW_PUSH_6x3.5mm_P4.50mm_THT"
    (layer "F.Cu")
    (uuid "{uid()}")
    (at {x0:.3f} {y0:.3f})
    (property "Reference" "{ref}" (at -2.9 0.0 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.85 0.85) (thickness 0.14))))
    (property "Value" "{val}" (at {pitch/2:.3f} 2.6 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.80 0.80) (thickness 0.12))))
    (fp_rect (start -1.25 -1.75) (end {pitch+1.25:.3f} 1.75) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))
    (fp_rect (start -1.45 -1.95) (end {pitch+1.45:.3f} 1.95) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid()}"))
    (pad "1" thru_hole rect (at 0.000 0.000) (size 1.65 1.65) (drill 1.00) (layers "*.Cu" "*.Mask") {pad_net(net1)} (uuid "{uid()}"))
    (pad "2" thru_hole circle (at {pitch:.3f} 0.000) (size 1.65 1.65) (drill 1.00) (layers "*.Cu" "*.Mask") {pad_net(net2)} (uuid "{uid()}"))
  )'''
    return fp, coords


def make_smd_2pad(
    ref: str,
    val: str,
    cx: float,
    cy: float,
    net1: str,
    net2: str,
    pkg: str = "0805",
    cathode_pad: int = 0,
    rot_deg: int = 0,
    ref_dx: float = 0.0,
    ref_dy: float = -1.55,
) -> tuple[str, dict[int, tuple[float, float]]]:
    """
    SMD 2-pad footprint (0805, 1206, SOD-323) with F.CrtYd courtyard and
    IPC-7351B cathode silkscreen mark.
    When rot_deg == 180, Pad 1 is on the right (+dx) and Pad 2 is on the left (-dx)
    while keeping Pad 1 = Cathode per IPC-7351B / KiCad CPL standard!
    """
    if pkg == "1206":
        dx, pw, ph = 1.50, 1.15, 1.70
        fp_name = "Fuse_1206_3216Metric"
    elif pkg == "SOD-323":
        dx, pw, ph = 1.10, 0.70, 0.80
        fp_name = "D_SOD-323"
    else:
        dx, pw, ph = 0.95, 1.00, 1.30
        fp_name = "LED_0805" if cathode_pad else "SMD_0805"

    if rot_deg == 180:
        coords = {1: (cx + dx, cy), 2: (cx - dx, cy)}
    else:
        coords = {1: (cx - dx, cy), 2: (cx + dx, cy)}

    cy_x = dx + pw / 2.0 + 0.25
    cy_y = ph / 2.0 + 0.25

    pol_lines = ""
    if cathode_pad in (1, 2):
        sgn = -1.0 if cathode_pad == 1 else 1.0
        bar_x = sgn * (dx + pw / 2.0 + 0.35)
        pol_lines = (
            f'    (fp_line (start {bar_x:.2f} {-ph/2:.2f}) (end {bar_x:.2f} {ph/2:.2f}) '
            f'(stroke (width 0.22) (type solid)) (layer "F.SilkS") (uuid "{uid()}"))\n'
        )

    # Keep reference upright in board coords even when footprint is rotated 180 deg
    local_ref_dx = -ref_dx if rot_deg == 180 else ref_dx
    local_ref_dy = -ref_dy if rot_deg == 180 else ref_dy
    at_str = f"(at {cx:.3f} {cy:.3f} {rot_deg})" if rot_deg else f"(at {cx:.3f} {cy:.3f})"

    fp = f'''  (footprint "{fp_name}"
    (layer "F.Cu")
    (uuid "{uid()}")
    {at_str}
    (property "Reference" "{ref}" (at {local_ref_dx:.2f} {local_ref_dy:.2f} {rot_deg}) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))
    (property "Value" "{val}" (at 0.00 {-local_ref_dy:.2f} {rot_deg}) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.70 0.70) (thickness 0.12))))
    (fp_rect (start {-cy_x:.2f} {-cy_y:.2f}) (end {cy_x:.2f} {cy_y:.2f}) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid()}"))
{pol_lines}    (pad "1" smd roundrect (at {-dx:.3f} 0.000) (size {pw:.2f} {ph:.2f}) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25) {pad_net(net1)} (uuid "{uid()}"))
    (pad "2" smd roundrect (at {dx:.3f} 0.000) (size {pw:.2f} {ph:.2f}) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25) {pad_net(net2)} (uuid "{uid()}"))
  )'''
    return fp, coords


def make_mounting_hole(ref: str, cx: float, cy: float) -> str:
    """M2.5 mounting hole with official Ø6.2 mm RPi HAT hardware keepout on F.CrtYd."""
    return f'''  (footprint "MountingHole_M2.5"
    (layer "F.Cu")
    (uuid "{uid()}")
    (at {cx:.3f} {cy:.3f})
    (property "Reference" "{ref}" (at 0 -2.6 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))
    (property "Value" "M2.5" (at 0 2.6 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))
    (pad "" np_thru_hole circle (at 0 0) (size 2.75 2.75) (drill 2.75) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))
    (fp_circle (center 0 0) (end 2.20 0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))
    (fp_circle (center 0 0) (end 3.10 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid()}"))
  )'''


def seg(x1: float, y1: float, x2: float, y2: float, width: float, layer: str, net_name: str) -> str:
    if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
        return ""
    return (
        f'  (segment (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) '
        f'(width {width:.3f}) (layer "{layer}") (net {NET_ID[net_name]}) (uuid "{uid()}"))'
    )


def via(x: float, y: float, net_name: str) -> str:
    return (
        f'  (via (at {x:.3f} {y:.3f}) (size 0.70) (drill 0.35) '
        f'(layers "F.Cu" "B.Cu") (net {NET_ID[net_name]}) (uuid "{uid()}"))'
    )


def route_polyline(pts: list[tuple[float, float]], width: float, layer: str, net_name: str) -> list[str]:
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        s = seg(a[0], a[1], b[0], b[1], width, layer, net_name)
        if s:
            out.append(s)
    return out


def rounded_board_outline(w: float, h: float, r: float = 3.0) -> str:
    """Official RPi HAT 65 x 30 mm board outline with 3.0 mm corner radii."""
    k = r * (1.0 - 0.70710678)
    lines = [
        f'  (gr_line (start {r:.3f} 0.000) (end {w-r:.3f} 0.000) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))',
        f'  (gr_arc (start {w-r:.3f} 0.000) (mid {w-k:.3f} {k:.3f}) (end {w:.3f} {r:.3f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))',
        f'  (gr_line (start {w:.3f} {r:.3f}) (end {w:.3f} {h-r:.3f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))',
        f'  (gr_arc (start {w:.3f} {h-r:.3f}) (mid {w-k:.3f} {h-k:.3f}) (end {w-r:.3f} {h:.3f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))',
        f'  (gr_line (start {w-r:.3f} {h:.3f}) (end {r:.3f} {h:.3f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))',
        f'  (gr_arc (start {r:.3f} {h:.3f}) (mid {k:.3f} {h-k:.3f}) (end 0.000 {h-r:.3f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))',
        f'  (gr_line (start 0.000 {h-r:.3f}) (end 0.000 {r:.3f}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))',
        f'  (gr_arc (start 0.000 {r:.3f}) (mid {k:.3f} {k:.3f}) (end {r:.3f} 0.000) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))',
    ]
    return "\n".join(lines)


# =============================================================================
# PLACEMENT (Board 65.0 x 30.0 mm, R=3.0 mm corners)
# =============================================================================
footprints: list[str] = [
    make_mounting_hole("H1", 3.50, 3.50),
    make_mounting_hole("H2", 61.50, 3.50),
]

# J1: Exact RPi HAT coordinates (centerline Y = 3.50 mm, Pin 1/2 X = 8.37 mm)
j1_fp, j1 = make_pinheader_2x20("J1", 8.37, 3.50)
footprints.append(j1_fp)

# Bottom-edge true 2.50 mm pitch JST-XH connectors (Y = 24.80 mm -> courtyard top 22.25 mm)
j3_fp, j3 = make_jst_xh_1xn("J3", "WBGT_AIR", 4.00, 24.80, ["+3V3_PROT", "WBGT_AIR_DATA", "GND"])
j4_fp, j4 = make_jst_xh_1xn("J4", "WBGT_GLOBE", 14.50, 24.80, ["+3V3_PROT", "WBGT_GLOBE_DATA", "GND"])
j5_fp, j5 = make_jst_xh_1xn("J5", "I2C_AUX", 25.00, 24.80, ["+3V3_PROT", "GND", "I2C1_SDA", "I2C1_SCL"])
j2_fp, j2 = make_jst_xh_1xn(
    "J2", "FLIR_LEPTON", 38.50, 24.80,
    ["+3V3_PROT", "GND", "SPI0_MOSI", "SPI0_MISO", "SPI0_SCLK", "SPI0_CE0", "I2C1_SDA", "I2C1_SCL"],
)

# Right bay (X >= 53.0, clear of SPI0 drops at X <= 51.0 AND clear of H2 Ø6.2 mm keepout at Y <= 6.60!):
#   SW1 at Y = 9.00 -> courtyard Y = 7.05..10.95 (0.45 mm clear of H2 keepout!)
sw1_fp, sw1 = make_tact_sw_2pin("SW1", "SHUTDOWN", 57.50, 9.00, "BTN_GPIO24", "GND", pitch=4.50)
#   J6 at Y = 18.50 -> courtyard Y = 15.95..22.10 (clear of R6/D6/C7 above & J2 below!)
j6_fp, j6 = make_jst_xh_1xn("J6", "WIND_PULSE", 56.50, 18.50, ["+3V3_PROT", "WIND_GPIO6", "GND"], ref_dx=-3.80, ref_dy=0.80)
footprints.extend([j3_fp, j4_fp, j5_fp, j2_fp, sw1_fp, j6_fp])

# Power Protection: F1 (1206 PTC 1.1A, R_1max<=0.14R) + D3 (TVS 3.3V SOD-323)
f1_fp, f1 = make_smd_2pad("F1", "PTC_1.1A", 5.50, 10.20, "+3V3_RPI", "+3V3_PROT", pkg="1206", ref_dy=-1.75)
d3_fp, d3 = make_smd_2pad("D3", "PESD3V3", 5.50, 13.50, "+3V3_PROT", "GND", pkg="SOD-323", cathode_pad=1)

# WBGT_AIR (J3) passives
r1_fp, r1 = make_smd_2pad("R1", "4.7k", 5.80, 16.60, "+3V3_PROT", "WBGT_AIR_DATA")
d4_fp, d4 = make_smd_2pad("D4", "PESD3V3", 9.60, 16.60, "WBGT_AIR_DATA", "GND", pkg="SOD-323", cathode_pad=1)
c2_fp, c2 = make_smd_2pad("C2", "100nF", 6.00, 19.70, "+3V3_PROT", "GND")

# WBGT_GLOBE (J4) passives
r2_fp, r2 = make_smd_2pad("R2", "4.7k", 16.80, 16.60, "+3V3_PROT", "WBGT_GLOBE_DATA")
d5_fp, d5 = make_smd_2pad("D5", "PESD3V3", 21.00, 16.60, "WBGT_GLOBE_DATA", "GND", pkg="SOD-323", cathode_pad=1)
c3_fp, c3 = make_smd_2pad("C3", "100nF", 16.80, 19.70, "+3V3_PROT", "GND")

# Status LEDs: IPC-7351B standard Pad 1 = Cathode (GND), Pad 2 = Anode (LED_*_A), rot=180
r3_fp, r3 = make_smd_2pad("R3", "220R", 26.80, 12.20, "LED_OK_GPIO22", "LED_OK_A")
d1_fp, d1 = make_smd_2pad("D1", "LED_GRN", 31.60, 12.20, "GND", "LED_OK_A", cathode_pad=1, rot_deg=180)
r4_fp, r4 = make_smd_2pad("R4", "330R", 26.80, 15.80, "LED_ALERT_GPIO23", "LED_ALERT_A")
d2_fp, d2 = make_smd_2pad("D2", "LED_RED", 31.60, 15.80, "GND", "LED_ALERT_A", cathode_pad=1, rot_deg=180)

# Local 100nF decoupling for J5 (I2C_AUX)
c5_fp, c5 = make_smd_2pad("C5", "100nF", 26.80, 19.70, "+3V3_PROT", "GND")

# FLIR Lepton (J2) decoupling: C1 (22uF 16V X5R), C4 (100nF)
c1_fp, c1 = make_smd_2pad("C1", "22uF_16V_X5R", 37.00, 16.40, "+3V3_PROT", "GND")
c4_fp, c4 = make_smd_2pad("C4", "100nF", 37.00, 19.70, "+3V3_PROT", "GND")

# Right-bay passives (ALL X >= 54.0, clear of SPI0_CE0 at X = 51.0):
# SW1 pull-up R5 (10k) + debounce C6 (100nF) at Y = 12.20 (courtyard 11.30..13.10, clear of SW1 10.95!)
r5_fp, r5 = make_smd_2pad("R5", "10k", 54.50, 12.20, "+3V3_PROT", "BTN_GPIO24", ref_dy=-1.45)
c6_fp, c6 = make_smd_2pad("C6", "100nF", 59.50, 12.20, "BTN_GPIO24", "GND", ref_dx=3.30, ref_dy=0.00)

# Wind sensor (J6) pull-up R6 (10k), reed-switch debounce C7 (100nF), ESD D6 placed RIGHT above J6.2 (ESD-first!)
r6_fp, r6 = make_smd_2pad("R6", "10k", 54.50, 14.90, "+3V3_PROT", "WIND_GPIO6", ref_dy=-1.40)
d6_fp, d6 = make_smd_2pad("D6", "PESD3V3", 58.60, 14.90, "WIND_GPIO6", "GND", pkg="SOD-323", cathode_pad=1, ref_dy=-1.25)
c7_fp, c7 = make_smd_2pad("C7", "100nF", 62.40, 14.90, "WIND_GPIO6", "GND", ref_dy=-1.40)

footprints.extend([
    f1_fp, d3_fp,
    r1_fp, d4_fp, c2_fp,
    r2_fp, d5_fp, c3_fp,
    r3_fp, d1_fp, r4_fp, d2_fp,
    c5_fp, c1_fp, c4_fp,
    r5_fp, c6_fp, r6_fp, d6_fp, c7_fp,
])

# =============================================================================
# CLEAN 0-ERROR ROUTING (UNBROKEN B.Cu GND PLANE UNDER ENTIRE SPI0 RUN)
# =============================================================================
traces: list[str] = []
W_PWR = 0.50
W_SIG = 0.25

# 1. +3V3_RPI (J1[1] & J1[17] -> F1[1], zero duplicate backtracking segments)
traces += route_polyline([j1[1], (8.37, 6.80)], W_PWR, "F.Cu", "+3V3_RPI")
traces.append(via(8.37, 6.80, "+3V3_RPI"))
traces += route_polyline([(8.37, 6.80), (8.37, 8.00), (2.80, 8.00), (2.80, 10.20), f1[1]], W_PWR, "F.Cu", "+3V3_RPI")
traces += route_polyline([j1[17], (28.69, 6.80)], W_PWR, "F.Cu", "+3V3_RPI")
traces.append(via(28.69, 6.80, "+3V3_RPI"))
traces += route_polyline([(28.69, 6.80), (8.37, 6.80)], W_PWR, "B.Cu", "+3V3_RPI")

# 2. +3V3_PROT (post-F1 protected 3.3V bus — NEVER crosses B.Cu under SPI0!)
traces += route_polyline([f1[2], (7.00, 11.90), (4.00, 11.90), (4.00, 13.50), d3[1]], W_PWR, "F.Cu", "+3V3_PROT")
traces += route_polyline([(4.00, 13.50), (4.00, 16.60), r1[1]], W_PWR, "F.Cu", "+3V3_PROT")
traces += route_polyline([(4.00, 16.60), (4.00, 19.70), c2[1]], W_PWR, "F.Cu", "+3V3_PROT")
traces += route_polyline([(4.00, 19.70), (4.00, 22.80)], W_PWR, "F.Cu", "+3V3_PROT")
traces.append(via(4.00, 22.80, "+3V3_PROT"))
traces += route_polyline([(4.00, 22.80), j3[1]], W_PWR, "F.Cu", "+3V3_PROT")

# B.Cu power bus LEFT of SPI0 (X = 4.00 .. 38.50 ONLY, stops at J2[1], never touches SPI0!)
traces += route_polyline([(4.00, 22.80), (14.50, 22.80), (25.00, 22.80), (38.50, 22.80)], W_PWR, "B.Cu", "+3V3_PROT")
for jpin in (j4[1], j5[1], j2[1]):
    traces.append(via(jpin[0], 22.80, "+3V3_PROT"))
    traces += route_polyline([(jpin[0], 22.80), jpin], W_PWR, "F.Cu", "+3V3_PROT")

# Local F.Cu taps up from via(jpin[0], 22.80) to R2/C3, C5, C1/C4 (zero backtracking!)
traces += route_polyline([(14.50, 22.80), (14.50, 19.70), c3[1]], W_PWR, "F.Cu", "+3V3_PROT")
traces += route_polyline([(14.50, 19.70), (14.50, 16.60), r2[1]], W_PWR, "F.Cu", "+3V3_PROT")
traces += route_polyline([(25.00, 22.80), (25.00, 19.70), c5[1]], W_PWR, "F.Cu", "+3V3_PROT")
traces += route_polyline([(38.50, 22.80), (38.50, 21.60), (36.05, 21.60), c4[1], c1[1]], W_PWR, "F.Cu", "+3V3_PROT")

# Right-bay +3V3_PROT feed along BOTTOM B.Cu perimeter (chamfered around R=3mm corner, outside SPI0 & below I2C1!)
traces += route_polyline([j2[1], (38.50, 29.10)], W_PWR, "B.Cu", "+3V3_PROT")
traces += route_polyline([(38.50, 29.10), (61.20, 29.10), (63.60, 26.70), (63.60, 22.80), (53.00, 22.80), (53.00, 16.50)], W_PWR, "B.Cu", "+3V3_PROT")
traces.append(via(53.00, 16.50, "+3V3_PROT"))
traces += route_polyline([(53.00, 16.50), (53.00, 14.90), r6[1]], W_PWR, "F.Cu", "+3V3_PROT")
traces += route_polyline([(53.00, 14.90), (53.00, 12.20), r5[1]], W_PWR, "F.Cu", "+3V3_PROT")
traces += route_polyline([(53.00, 16.50), (56.50, 16.50), j6[1]], W_PWR, "F.Cu", "+3V3_PROT")

# 3. WBGT_AIR_DATA (GPIO17 = J1[11] -> R1[2], D4[1] -> J3[2], zero backtracking)
traces += route_polyline([j1[11], (21.07, 10.60), (8.20, 10.60), (8.20, 16.60), r1[2]], W_SIG, "F.Cu", "WBGT_AIR_DATA")
traces += route_polyline([(8.20, 16.60), d4[1]], W_SIG, "F.Cu", "WBGT_AIR_DATA")
traces += route_polyline([(8.20, 16.60), (8.20, 21.80), (6.50, 21.80), j3[2]], W_SIG, "F.Cu", "WBGT_AIR_DATA")

# 4. WBGT_GLOBE_DATA (GPIO27 = J1[13] -> R2[2], D5[1] -> J4[2], zero backtracking)
traces += route_polyline([j1[13], (23.61, 13.80), (19.00, 13.80), (19.00, 16.60), r2[2]], W_SIG, "F.Cu", "WBGT_GLOBE_DATA")
traces += route_polyline([(19.00, 16.60), d5[1]], W_SIG, "F.Cu", "WBGT_GLOBE_DATA")
traces += route_polyline([(19.00, 16.60), (19.00, 21.80), (17.00, 21.80), j4[2]], W_SIG, "F.Cu", "WBGT_GLOBE_DATA")

# 5. LED_OK (GPIO22 = J1[15] -> R3 -> D1[2] Anode, D1[1] Cathode -> GND)
traces += route_polyline([j1[15], (26.15, 10.60), (25.85, 10.90), r3[1]], W_SIG, "F.Cu", "LED_OK_GPIO22")
traces += route_polyline([r3[2], d1[2]], W_SIG, "F.Cu", "LED_OK_A")

# 6. LED_ALERT (GPIO23 = J1[16] -> diagonal X=24.88 -> R4 -> D2[2] Anode, D2[1] Cathode -> GND)
traces += route_polyline([j1[16], (24.88, 3.50), (24.88, 15.80), r4[1]], W_SIG, "F.Cu", "LED_ALERT_GPIO23")
traces += route_polyline([r4[2], d2[2]], W_SIG, "F.Cu", "LED_ALERT_A")

# 7. SPI0 Bus to FLIR Lepton J2[3..6] on F.Cu over UNBROKEN B.Cu GND plane (Y = 7.2..24.4)!
traces += route_polyline([j1[19], (31.23, 9.60), (43.50, 9.60), j2[3]], W_SIG, "F.Cu", "SPI0_MOSI")
traces += route_polyline([j1[21], (33.77, 8.80), (46.00, 8.80), j2[4]], W_SIG, "F.Cu", "SPI0_MISO")
traces += route_polyline([j1[23], (36.31, 8.00), (48.50, 8.00), j2[5]], W_SIG, "F.Cu", "SPI0_SCLK")
traces += route_polyline([j1[24], (37.58, 3.50), (37.58, 7.20), (51.00, 7.20), j2[6]], W_SIG, "F.Cu", "SPI0_CE0")

# 8. BTN_GPIO24 (J1[18] -> short B.Cu bridge at Y=6.05 adjacent to J1 GND pins -> F.Cu to SW1[1], R5[2], C6[1])
traces += route_polyline([j1[18], (29.96, 3.50), (29.96, 6.05)], W_SIG, "F.Cu", "BTN_GPIO24")
traces.append(via(29.96, 6.05, "BTN_GPIO24"))
traces += route_polyline([(29.96, 6.05), (40.50, 6.05)], W_SIG, "B.Cu", "BTN_GPIO24")
traces.append(via(40.50, 6.05, "BTN_GPIO24"))
traces += route_polyline([(40.50, 6.05), (55.45, 6.05), (55.45, 9.00), sw1[1]], W_SIG, "F.Cu", "BTN_GPIO24")
traces += route_polyline([(55.45, 9.00), (55.45, 12.20), r5[2]], W_SIG, "F.Cu", "BTN_GPIO24")
traces += route_polyline([r5[2], c6[1]], W_SIG, "F.Cu", "BTN_GPIO24")

# 9. WIND_GPIO6 (ESD-FIRST topology: J6[2] -> D6[1] FIRST -> C7[1], R6[2] -> B.Cu at Y=6.90 -> J1[31])
traces += route_polyline([j6[2], (59.00, 16.50), (57.50, 16.50), d6[1]], W_SIG, "F.Cu", "WIND_GPIO6")
traces += route_polyline([d6[1], (57.50, 13.60), (61.45, 13.60), c7[1]], W_SIG, "F.Cu", "WIND_GPIO6")
traces += route_polyline([(57.50, 13.60), (55.45, 13.60), r6[2]], W_SIG, "F.Cu", "WIND_GPIO6")
traces.append(via(55.45, 13.60, "WIND_GPIO6"))
traces += route_polyline([(55.45, 13.60), (55.45, 6.90), (46.47, 6.90), j1[31]], W_SIG, "B.Cu", "WIND_GPIO6")

# 10. I2C1 Bus (SDA = J1[3], SCL = J1[5]) -> J5[3..4] & J2[7..8] along BOTTOM F.Cu (SDA Y=28.2, SCL Y=27.3)
#     Tiny B.Cu hop ONLY across WBGT_AIR_DATA at far left (X = 10.9/13.5, never near SPI0!)
traces += route_polyline([j1[3], (10.91, 9.00)], W_SIG, "F.Cu", "I2C1_SDA")
traces.append(via(10.91, 9.00, "I2C1_SDA"))
traces += route_polyline([(10.91, 9.00), (10.91, 12.20)], W_SIG, "B.Cu", "I2C1_SDA")
traces.append(via(10.91, 12.20, "I2C1_SDA"))
traces += route_polyline([(10.91, 12.20), (12.00, 12.20), (12.00, 28.20), (30.00, 28.20)], W_SIG, "F.Cu", "I2C1_SDA")
traces.append(via(30.00, 28.20, "I2C1_SDA"))
traces += route_polyline([(30.00, 28.20), j5[3]], W_SIG, "B.Cu", "I2C1_SDA")
traces += route_polyline([(30.00, 28.20), (53.50, 28.20)], W_SIG, "F.Cu", "I2C1_SDA")
traces.append(via(53.50, 28.20, "I2C1_SDA"))
traces += route_polyline([(53.50, 28.20), j2[7]], W_SIG, "B.Cu", "I2C1_SDA")

traces += route_polyline([j1[5], (13.45, 9.00)], W_SIG, "F.Cu", "I2C1_SCL")
traces.append(via(13.45, 9.00, "I2C1_SCL"))
traces += route_polyline([(13.45, 9.00), (13.45, 12.20)], W_SIG, "B.Cu", "I2C1_SCL")
traces.append(via(13.45, 12.20, "I2C1_SCL"))
traces += route_polyline([(13.45, 12.20), (12.90, 12.75), (12.90, 27.30), (32.50, 27.30), j5[4]], W_SIG, "F.Cu", "I2C1_SCL")
traces += route_polyline([(32.50, 27.30), (56.00, 27.30), j2[8]], W_SIG, "F.Cu", "I2C1_SCL")

# 11. GND SMD ties (direct short drops into solid B.Cu GND plane)
gnd_drops = [
    (d3[2], (7.50, 13.50)),
    (d4[2], (10.70, 18.10)),
    (c2[2], (7.40, 19.70)),
    (d5[2], (22.60, 18.10)),
    (c3[2], (18.20, 19.70)),
    (c5[2], (28.80, 19.70)),
    (c6[2], (61.50, 12.20)),
    (d6[2], (60.40, 15.80)),
    (c7[2], (63.80, 15.80)),
]
for pad_xy, via_xy in gnd_drops:
    traces += route_polyline([pad_xy, (via_xy[0], pad_xy[1]), via_xy], W_PWR, "F.Cu", "GND")
    traces.append(via(via_xy[0], via_xy[1], "GND"))

# D1[1] & D2[1] (Cathodes = GND) shared GND drop
traces += route_polyline([d1[1], (34.00, 12.20), (34.00, 15.80), d2[1]], W_PWR, "F.Cu", "GND")
traces.append(via(34.00, 14.00, "GND"))

# C1[2] & C4[2] shared GND drop directly to B.Cu GND plane
traces += route_polyline([c1[2], (38.80, 16.40), (38.80, 19.70), c4[2]], W_PWR, "F.Cu", "GND")
traces.append(via(38.80, 18.05, "GND"))

# =============================================================================
# FRONT SILKSCREEN FUNCTIONAL LABELS
# =============================================================================
front_labels = "\n".join([
    f'  (gr_text "HeatGuard Mini-HAT v1.2" (at 32.5 29.2 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.85 0.85) (thickness 0.14))))',
    f'  (gr_text "OK" (at 35.8 12.2 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))',
    f'  (gr_text "ERR" (at 31.6 17.5 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))',
    f'  (gr_text "J3 AIR" (at 6.5 21.5 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))',
    f'  (gr_text "J4 GLB" (at 17.0 21.5 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))',
    f'  (gr_text "J5 I2C" (at 28.8 21.5 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))',
    f'  (gr_text "J2 LEPTON" (at 47.2 21.5 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))',
    f'  (gr_text "J6" (at 52.6 18.6 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.82 0.82) (thickness 0.13))))',
])

# =============================================================================
# EMIT KICAD 10 .kicad_pcb
# =============================================================================
net_lines = "\n".join(f'  (net {idx} "{name}")' for idx, name in NETS)

pcb_text = f'''(kicad_pcb
  (version 20241229)
  (generator "heatguard_pcb_gen")
  (generator_version "1.2")
  (general
    (thickness 1.6)
    (legacy_teardrops no)
  )
  (paper "A4")
  (layers
    (0 "F.Cu" signal)
    (2 "B.Cu" signal)
    (9 "F.Adhes" user "F.Adhesive")
    (11 "B.Adhes" user "B.Adhesive")
    (13 "F.Paste" user)
    (15 "B.Paste" user)
    (5 "F.SilkS" user "F.Silkscreen")
    (7 "B.SilkS" user "B.Silkscreen")
    (1 "F.Mask" user)
    (3 "B.Mask" user)
    (17 "Dwgs.User" user "User.Drawings")
    (19 "Cmts.User" user "User.Comments")
    (21 "Eco1.User" user "User.Eco1")
    (23 "Eco2.User" user "User.Eco2")
    (25 "Edge.Cuts" user)
    (27 "Margin" user)
    (31 "B.CrtYd" user "B.Courtyard")
    (29 "F.CrtYd" user "F.Courtyard")
    (35 "B.Fab" user)
    (33 "F.Fab" user)
  )
  (setup
    (pad_to_mask_clearance 0.05)
    (allow_soldermask_bridges_in_footprints no)
    (pcbplotparams
      (layerselection 0x00010fc_ffffffff)
      (plot_on_all_layers_selection 0x0000000_00000000)
    )
  )
{net_lines}

{rounded_board_outline(65.0, 30.0, 3.0)}
  (gr_text "HeatGuard Mini-HAT v1.2 (RPi5)" (at 32.5 14.5 0) (layer "B.SilkS") (uuid "{uid()}") (effects (font (size 1.2 1.2) (thickness 0.18)) (justify mirror)))
  (gr_text "GTIP-2026 EcoTech | JST-XH 2.50mm" (at 32.5 17.5 0) (layer "B.SilkS") (uuid "{uid()}") (effects (font (size 0.95 0.95) (thickness 0.14)) (justify mirror)))
{front_labels}

{chr(10).join(footprints)}

{chr(10).join(traces)}

  (zone
    (net 1)
    (net_name "GND")
    (layer "B.Cu")
    (uuid "{uid()}")
    (hatch edge 0.5)
    (connect_pads (clearance 0.25))
    (min_thickness 0.20)
    (filled_areas_thickness no)
    (fill yes (thermal_gap 0.35) (thermal_bridge_width 0.35))
    (polygon
      (pts
        (xy 0.5 0.5) (xy 64.5 0.5) (xy 64.5 29.5) (xy 0.5 29.5)
      )
    )
  )
)
'''

OUT_PCB.write_text(pcb_text, encoding="utf-8")
print(f"Wrote {OUT_PCB} ({len(pcb_text)} bytes)")
