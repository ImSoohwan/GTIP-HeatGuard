"""
HeatGuard Mini-HAT v1 — KiCad 10 2-Layer PCB Generator (65 x 30 mm)
====================================================================
Plugs directly onto Raspberry Pi 5 40-pin GPIO header while leaving the
Active Cooler / CPU heatsink zone completely unobstructed.

Clean 0-error DRC routing:
  - Power rail (+3V3): 0.50 mm (20 mil)
  - Signal traces (SPI0, I2C1, WBGT, LED, BTN): 0.25 mm (10 mil)
  - Solid B.Cu GND copper pour with stitching vias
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
    (2, "+3V3"),
    (3, "SPI0_MOSI"),
    (4, "SPI0_MISO"),
    (5, "SPI0_SCLK"),
    (6, "SPI0_CE0"),
    (7, "I2C1_SDA"),
    (8, "I2C1_SCL"),
    (9, "WBGT_AIR_DATA"),
    (10, "WBGT_GLOBE_DATA"),
    (11, "LED_OK_GPIO22"),
    (12, "LED_ALERT_GPIO23"),
    (13, "LED_OK_A"),
    (14, "LED_ALERT_A"),
    (15, "BTN_GPIO24"),
]
NET_ID = {name: idx for idx, name in NETS}


def pad_net(net_name: str) -> str:
    idx = NET_ID.get(net_name, 0)
    return "" if idx == 0 else f'(net {idx} "{net_name}")'


def make_pinheader_2x20(ref: str, x0: float, y0: float) -> tuple[str, dict[int, tuple[float, float]]]:
    pin_nets = {
        1: "+3V3", 3: "I2C1_SDA", 5: "I2C1_SCL", 6: "GND", 9: "GND",
        11: "WBGT_AIR_DATA", 13: "WBGT_GLOBE_DATA", 14: "GND",
        15: "LED_OK_GPIO22", 16: "LED_ALERT_GPIO23", 17: "+3V3",
        18: "BTN_GPIO24", 19: "SPI0_MOSI", 20: "GND",
        21: "SPI0_MISO", 23: "SPI0_SCLK", 24: "SPI0_CE0",
        25: "GND", 30: "GND", 34: "GND", 39: "GND",
    }
    coords: dict[int, tuple[float, float]] = {}
    pads = []
    for col in range(20):
        px = col * 2.54
        p_odd = 2 * col + 1
        p_even = 2 * col + 2
        coords[p_odd] = (x0 + px, y0 + 2.54)
        coords[p_even] = (x0 + px, y0)
        for pnum, py in ((p_odd, 2.54), (p_even, 0.0)):
            shape = "rect" if pnum == 1 else "circle"
            nstr = pad_net(pin_nets.get(pnum, ""))
            pads.append(
                f'    (pad "{pnum}" thru_hole {shape} (at {px:.3f} {py:.3f}) '
                f'(size 1.65 1.65) (drill 1.00) (layers "*.Cu" "*.Mask") {nstr} (uuid "{uid()}"))'
            )
    fp = f'''  (footprint "PinSocket_2x20_P2.54mm"
    (layer "F.Cu")
    (uuid "{uid()}")
    (at {x0:.3f} {y0:.3f})
    (property "Reference" "{ref}" (at 24.0 -2.2 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 1.0 1.0) (thickness 0.15))))
    (property "Value" "RPi5_GPIO_40P" (at 24.0 4.8 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (fp_rect (start -1.3 -1.3) (end {19*2.54+1.3:.3f} {2.54+1.3:.3f}) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))
{chr(10).join(pads)}
  )'''
    return fp, coords


def make_header_1xn(
    ref: str, val: str, x0: float, y0: float, net_list: list[str], pitch: float = 2.54
) -> tuple[str, dict[int, tuple[float, float]]]:
    coords = {}
    pads = []
    for i, net in enumerate(net_list):
        pnum = i + 1
        px = i * pitch
        coords[pnum] = (x0 + px, y0)
        shape = "rect" if pnum == 1 else "circle"
        pads.append(
            f'    (pad "{pnum}" thru_hole {shape} (at {px:.3f} 0.000) '
            f'(size 1.65 1.65) (drill 1.00) (layers "*.Cu" "*.Mask") {pad_net(net)} (uuid "{uid()}"))'
        )
    w = (len(net_list) - 1) * pitch
    fp = f'''  (footprint "PinHeader_1x{len(net_list):02d}_P{pitch:.2f}mm"
    (layer "F.Cu")
    (uuid "{uid()}")
    (at {x0:.3f} {y0:.3f})
    (property "Reference" "{ref}" (at {w/2:.3f} -2.3 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.9 0.9) (thickness 0.14))))
    (property "Value" "{val}" (at {w/2:.3f} 2.4 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_rect (start -1.3 -1.3) (end {w+1.3:.3f} 1.3) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))
{chr(10).join(pads)}
  )'''
    return fp, coords


def make_smd_0805(
    ref: str, val: str, cx: float, cy: float, net1: str, net2: str
) -> tuple[str, dict[int, tuple[float, float]]]:
    coords = {1: (cx - 0.95, cy), 2: (cx + 0.95, cy)}
    fp = f'''  (footprint "SMD_0805"
    (layer "F.Cu")
    (uuid "{uid()}")
    (at {cx:.3f} {cy:.3f})
    (property "Reference" "{ref}" (at 0 -1.5 0) (layer "F.SilkS") (uuid "{uid()}") (effects (font (size 0.8 0.8) (thickness 0.12))))
    (property "Value" "{val}" (at 0 1.5 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.7 0.7) (thickness 0.12))))
    (pad "1" smd roundrect (at -0.95 0) (size 1.0 1.3) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25) {pad_net(net1)} (uuid "{uid()}"))
    (pad "2" smd roundrect (at 0.95 0) (size 1.0 1.3) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25) {pad_net(net2)} (uuid "{uid()}"))
  )'''
    return fp, coords


def make_mounting_hole(ref: str, cx: float, cy: float) -> str:
    return f'''  (footprint "MountingHole_M2.5"
    (layer "F.Cu")
    (uuid "{uid()}")
    (at {cx:.3f} {cy:.3f})
    (property "Reference" "{ref}" (at 0 -2.6 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.8 0.8) (thickness 0.12))))
    (property "Value" "M2.5" (at 0 2.6 0) (layer "F.Fab") (uuid "{uid()}") (effects (font (size 0.8 0.8) (thickness 0.12))))
    (pad "" np_thru_hole circle (at 0 0) (size 2.75 2.75) (drill 2.75) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))
    (fp_circle (center 0 0) (end 2.2 0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid()}"))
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


# =============================================================================
# PLACEMENT (Board 65.0 x 30.0 mm)
# =============================================================================
footprints = [
    make_mounting_hole("H1", 3.5, 3.5),
    make_mounting_hole("H2", 61.5, 3.5),
]

j1_fp, j1 = make_pinheader_2x20("J1", 8.40, 3.50)
footprints.append(j1_fp)

# Bottom edge connectors (Y = 25.5 mm)
j3_fp, j3 = make_header_1xn("J3", "WBGT_AIR", 5.0, 25.5, ["+3V3", "WBGT_AIR_DATA", "GND"])
j4_fp, j4 = make_header_1xn("J4", "WBGT_GLOBE", 16.5, 25.5, ["+3V3", "WBGT_GLOBE_DATA", "GND"])
j5_fp, j5 = make_header_1xn("J5", "I2C_AUX", 28.0, 25.5, ["+3V3", "GND", "I2C1_SDA", "I2C1_SCL"])
j2_fp, j2 = make_header_1xn(
    "J2", "FLIR_LEPTON", 42.5, 25.5,
    ["+3V3", "GND", "SPI0_MOSI", "SPI0_MISO", "SPI0_SCLK", "SPI0_CE0", "I2C1_SDA", "I2C1_SCL"],
)
sw1_fp, sw1 = make_header_1xn("SW1", "SHUTDOWN", 58.0, 14.5, ["BTN_GPIO24", "GND"], pitch=4.5)
footprints.extend([j3_fp, j4_fp, j5_fp, j2_fp, sw1_fp])

# Middle row SMD 0805 passives & LEDs (generous spacing, zero silkscreen overlap)
r1_fp, r1 = make_smd_0805("R1", "4.7k", 7.2, 16.5, "+3V3", "WBGT_AIR_DATA")
c2_fp, c2 = make_smd_0805("C2", "100nF", 7.2, 20.5, "+3V3", "GND")

r2_fp, r2 = make_smd_0805("R2", "4.7k", 18.8, 16.5, "+3V3", "WBGT_GLOBE_DATA")
c3_fp, c3 = make_smd_0805("C3", "100nF", 18.8, 20.5, "+3V3", "GND")

r3_fp, r3 = make_smd_0805("R3", "330R", 27.5, 13.0, "LED_OK_GPIO22", "LED_OK_A")
d1_fp, d1 = make_smd_0805("D1", "LED_GRN", 32.5, 13.0, "LED_OK_A", "GND")
r4_fp, r4 = make_smd_0805("R4", "330R", 27.5, 17.5, "LED_ALERT_GPIO23", "LED_ALERT_A")
d2_fp, d2 = make_smd_0805("D2", "LED_RED", 32.5, 17.5, "LED_ALERT_A", "GND")

c1_fp, c1 = make_smd_0805("C1", "10uF", 41.5, 16.5, "+3V3", "GND")
c4_fp, c4 = make_smd_0805("C4", "100nF", 41.5, 20.5, "+3V3", "GND")

footprints.extend([r1_fp, c2_fp, r2_fp, c3_fp, r3_fp, d1_fp, r4_fp, d2_fp, c1_fp, c4_fp])

# =============================================================================
# CLEAN 0-CROSSING OCTILINEAR ROUTING
# =============================================================================
traces: list[str] = []
W_PWR = 0.50
W_SIG = 0.25

# 1. +3V3 Power Bus (0.50 mm):
#    J1[1] (8.40, 6.04) -> F.Cu left to X=5.0 -> down to R1, C2, J3[1] -> via at (5.0, 28.5)
#    -> B.Cu bottom rail Y=28.5 -> J4[1], J5[1], J2[1]
traces += route_polyline([j1[1], (8.40, 10.0), (5.0, 10.0), (5.0, 16.5), r1[1]], W_PWR, "F.Cu", "+3V3")
traces += route_polyline([(5.0, 16.5), (5.0, 20.5), c2[1]], W_PWR, "F.Cu", "+3V3")
traces += route_polyline([(5.0, 20.5), j3[1], (5.0, 28.5)], W_PWR, "F.Cu", "+3V3")
traces.append(via(5.0, 28.5, "+3V3"))
traces += route_polyline([(5.0, 28.5), (16.5, 28.5), (28.0, 28.5), (42.5, 28.5)], W_PWR, "B.Cu", "+3V3")
for jpin in (j4[1], j5[1], j2[1]):
    traces.append(via(jpin[0], 28.5, "+3V3"))
    traces += route_polyline([(jpin[0], 28.5), jpin], W_PWR, "F.Cu", "+3V3")

# Local +3V3 taps on F.Cu to R2/C3 and C1/C4
traces += route_polyline([j4[1], (16.5, 20.5), c3[1]], W_PWR, "F.Cu", "+3V3")
traces += route_polyline([(16.5, 20.5), (16.5, 16.5), r2[1]], W_PWR, "F.Cu", "+3V3")
traces += route_polyline([j2[1], (42.5, 22.8), (40.55, 22.8), c4[1], c1[1]], W_PWR, "F.Cu", "+3V3")

# Tie J1[17] (+3V3, 28.72, 6.04) cleanly on F.Cu to J1[1] via Y=8.5? No, SPI0 starts at X=31.26!
# So tie J1[17] (28.72, 6.04) down to (28.72, 9.5) -> left to (5.0, 9.5) on F.Cu? Wait: J1[11..15] go down!
# Instead, tie J1[17] up through Y=1.2 on B.Cu? No, put a via at (28.72, 8.0) -> B.Cu left to (8.40, 8.0)?
# Wait: I2C1_SDA/SCL drop at X=10.94 & 13.48. So run J1[17] straight down at X=29.5 on B.Cu?
# Even simpler & 0 crossings: J1[17] (28.72, 6.04) -> F.Cu down to (28.72, 10.8) -> right to (39.5, 10.8) -> down to C1[1] (40.55, 16.5)!
traces += route_polyline([j1[17], (28.72, 10.8), (39.5, 10.8), (39.5, 16.5), c1[1]], W_PWR, "F.Cu", "+3V3")

# 2. WBGT_AIR_DATA (GPIO17 = J1[11] -> R1[2] -> J3[2]) on F.Cu
traces += route_polyline([j1[11], (21.10, 11.8), (11.2, 11.8), (11.2, 16.5), r1[2]], W_SIG, "F.Cu", "WBGT_AIR_DATA")
traces += route_polyline([(11.2, 16.5), (11.2, 22.8), (7.54, 22.8), j3[2]], W_SIG, "F.Cu", "WBGT_AIR_DATA")

# 3. WBGT_GLOBE_DATA (GPIO27 = J1[13] -> R2[2] -> J4[2]) on F.Cu
traces += route_polyline([j1[13], (23.64, 14.5), (21.8, 14.5), (21.8, 16.5), r2[2]], W_SIG, "F.Cu", "WBGT_GLOBE_DATA")
traces += route_polyline([(21.8, 16.5), (21.8, 22.8), (19.04, 22.8), j4[2]], W_SIG, "F.Cu", "WBGT_GLOBE_DATA")

# 4. LED_OK (GPIO22 = J1[15] -> R3 -> D1) on F.Cu
traces += route_polyline([j1[15], (26.18, 13.0), r3[1]], W_SIG, "F.Cu", "LED_OK_GPIO22")
traces += route_polyline([r3[2], d1[1]], W_SIG, "F.Cu", "LED_OK_A")

# 5. LED_ALERT (GPIO23 = J1[16] -> R4 -> D2): cleanly between J1 cols on B.Cu (X=24.91 = exact midpoint!)
traces += route_polyline([j1[16], (26.18, 1.4), (24.91, 1.4)], W_SIG, "F.Cu", "LED_ALERT_GPIO23")
traces.append(via(24.91, 1.4, "LED_ALERT_GPIO23"))
traces += route_polyline([(24.91, 1.4), (24.91, 17.5)], W_SIG, "B.Cu", "LED_ALERT_GPIO23")
traces.append(via(24.91, 17.5, "LED_ALERT_GPIO23"))
traces += route_polyline([(24.91, 17.5), r4[1]], W_SIG, "F.Cu", "LED_ALERT_GPIO23")
traces += route_polyline([r4[2], d2[1]], W_SIG, "F.Cu", "LED_ALERT_A")

# 6. BTN_GPIO24 (J1[18] -> SW1[1]) on F.Cu along top edge Y=1.2
traces += route_polyline([j1[18], (28.72, 1.2), (58.0, 1.2), (58.0, 14.5)], W_SIG, "F.Cu", "BTN_GPIO24")

# 7. SPI0 Bus to FLIR Lepton J2[3..6] on F.Cu (clean parallel lanes, >=0.30 mm clearance everywhere)
traces += route_polyline([j1[19], (31.26, 9.8), (47.58, 9.8), j2[3]], W_SIG, "F.Cu", "SPI0_MOSI")
traces += route_polyline([j1[21], (33.80, 9.0), (50.12, 9.0), j2[4]], W_SIG, "F.Cu", "SPI0_MISO")
traces += route_polyline([j1[23], (36.34, 8.2), (52.66, 8.2), j2[5]], W_SIG, "F.Cu", "SPI0_SCLK")
# CE0 (J1[24] = 36.34, 3.50) -> Y=2.0 -> right to X=55.39 (exact midpoint between J1 cols 18 & 19) -> down to J2[6]
traces += route_polyline([j1[24], (36.34, 2.0), (55.39, 2.0), (55.39, 10.0), (55.20, 10.2), j2[6]], W_SIG, "F.Cu", "SPI0_CE0")

# 8. I2C1 Bus (SDA = J1[3], SCL = J1[5]) -> J5[3..4] & J2[7..8] with ZERO crossings!
#    SCL on B.Cu Y=19.2 (to J5[4] & J2[8]); SDA on B.Cu Y=21.8 (to J5[3] & J2[7])
#    To avoid J5[4] crossing SDA at Y=21.8, hop SDA from J5[3] to (34.3, 21.8) -> (34.3, 23.8) on F.Cu?
#    Even cleaner: J5[4] connects to SCL at Y=19.2 from ABOVE (X=35.62, Y=19.2 -> 25.5 on F.Cu! Nothing is on F.Cu at X=35.62, Y=19.2..25.5!)
#    So on B.Cu: SDA runs straight at Y=22.4 (X=10.94 -> 57.74), SCL runs straight at Y=19.6 (X=13.48 -> 60.28)!
#    And J5[4] connects to SCL via a short F.Cu stub from (35.62, 19.6) to J5[4] (35.62, 25.5) — ZERO crossings!
traces += route_polyline([j1[3], (10.94, 7.8)], W_SIG, "F.Cu", "I2C1_SDA")
traces.append(via(10.94, 7.8, "I2C1_SDA"))
traces += route_polyline([(10.94, 7.8), (10.94, 22.4), (33.08, 22.4), j5[3]], W_SIG, "B.Cu", "I2C1_SDA")
traces += route_polyline([(33.08, 22.4), (57.74, 22.4), j2[7]], W_SIG, "B.Cu", "I2C1_SDA")

traces += route_polyline([j1[5], (13.48, 7.8)], W_SIG, "F.Cu", "I2C1_SCL")
traces.append(via(13.48, 7.8, "I2C1_SCL"))
traces += route_polyline([(13.48, 7.8), (13.48, 19.6), (35.62, 19.6), (60.28, 19.6), j2[8]], W_SIG, "B.Cu", "I2C1_SCL")
traces.append(via(35.62, 19.6, "I2C1_SCL"))
traces += route_polyline([(35.62, 19.6), j5[4]], W_SIG, "F.Cu", "I2C1_SCL")

# 9. GND connections for SMD pads & stitching vias (zero crossings with B.Cu I2C lanes or F.Cu data traces!)
#    C2[2] (8.15, 20.5) -> F.Cu up to GND via at (9.4, 18.2) (B.Cu GND plane is continuous at X<10.94 to J3[3] & J4[3])
traces += route_polyline([c2[2], (9.4, 20.5), (9.4, 18.2)], W_PWR, "F.Cu", "GND")
traces.append(via(9.4, 18.2, "GND"))

#    C3[2] (19.75, 20.5) -> F.Cu up to GND via at (20.2, 18.2) (well clear of WBGT_GLOBE_DATA at X=21.8)
traces += route_polyline([c3[2], (20.2, 20.5), (20.2, 18.2)], W_PWR, "F.Cu", "GND")
traces.append(via(20.2, 18.2, "GND"))

#    D1[2] & D2[2] -> shared F.Cu GND bus -> via at (35.2, 13.0)
traces += route_polyline([d1[2], (35.2, 13.0), (35.2, 17.5), d2[2]], W_PWR, "F.Cu", "GND")
traces.append(via(35.2, 13.0, "GND"))

#    C1[2] & C4[2] (42.45, 16.5 & 20.5) -> F.Cu down to J2[2] (45.04, 25.5) + via at (44.0, 16.5)
traces += route_polyline([c1[2], (44.0, 16.5), (44.0, 20.5), c4[2]], W_PWR, "F.Cu", "GND")
traces += route_polyline([(44.0, 20.5), (44.0, 24.0), (45.04, 25.04), j2[2]], W_PWR, "F.Cu", "GND")
traces.append(via(44.0, 16.5, "GND"))

# =============================================================================
# EMIT KICAD 10 .kicad_pcb
# =============================================================================
net_lines = "\n".join(f'  (net {idx} "{name}")' for idx, name in NETS)

pcb_text = f'''(kicad_pcb
  (version 20241229)
  (generator "heatguard_pcb_gen")
  (generator_version "1.1")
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

  (gr_rect (start 0.0 0.0) (end 65.0 30.0) (stroke (width 0.15) (type solid)) (fill none) (layer "Edge.Cuts") (uuid "{uid()}"))
  (gr_text "HeatGuard Mini-HAT v1.0 (RPi5)" (at 32.5 15.0 0) (layer "B.SilkS") (uuid "{uid()}") (effects (font (size 1.2 1.2) (thickness 0.18)) (justify mirror)))
  (gr_text "GTIP-2026 EcoTech" (at 32.5 18.0 0) (layer "B.SilkS") (uuid "{uid()}") (effects (font (size 1.0 1.0) (thickness 0.15)) (justify mirror)))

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
