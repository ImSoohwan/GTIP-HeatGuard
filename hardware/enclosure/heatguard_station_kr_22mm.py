"""
HeatGuard Station v3.4 (Korea Variant) — Stratasys F120 + KS Ø22.0 mm Pipe
==========================================================================
Dedicated Korean build targeting KS C 8431 HI-VE 16C electrical conduit /
KS M 3401 16A water PVC pipe (exact OD 22.0 ± 0.2 mm).
Exports all print-ready STEP/STL files and two Stratasys F120 trays into:
  hardware/enclosure/exports/kr/
"""

import sys
from pathlib import Path

_THIS_FILE = globals().get("__file__", "/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/heatguard_station_kr_22mm.py")
_ENCLOSURE_DIR = str(Path(_THIS_FILE).resolve().parent)
if _ENCLOSURE_DIR not in sys.path:
    sys.path.insert(0, _ENCLOSURE_DIR)

from _station_f120_common import build_variant  # noqa: E402

result = build_variant("kr")
