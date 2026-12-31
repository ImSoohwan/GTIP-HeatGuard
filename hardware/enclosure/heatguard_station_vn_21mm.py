"""
HeatGuard Station v3.4 (Vietnam Variant) — Stratasys F120 + uPVC Φ21.0 mm Pipe
==============================================================================
Dedicated Vietnam civil-store build targeting standard Binh Minh / Tien Phong
uPVC Φ21 water pipe (DN15 1/2", OD 21.0–21.2 mm) with native fit (zero tape!).
Exports all print-ready STEP/STL files and two Stratasys F120 trays into:
  hardware/enclosure/exports/vn/
"""

import sys
from pathlib import Path

_THIS_FILE = globals().get("__file__", "/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/heatguard_station_vn_21mm.py")
_ENCLOSURE_DIR = str(Path(_THIS_FILE).resolve().parent)
if _ENCLOSURE_DIR not in sys.path:
    sys.path.insert(0, _ENCLOSURE_DIR)

from _station_f120_common import build_variant  # noqa: E402

result = build_variant("vn")
