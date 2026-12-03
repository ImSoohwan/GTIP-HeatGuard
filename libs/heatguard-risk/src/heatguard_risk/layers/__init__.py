"""The four pre-detection layers, one sub-package each.

1. ``workload``  - work intensity from poses
2. ``work_time`` - accumulated work time (fed by ``workload``)
3. ``skin_temp`` - skin-temperature deviation from other workers (dummy source until the
   thermal camera is integrated)
4. ``wbgt``      - site WBGT (dummy source until the ESP32 station is integrated)
"""

from heatguard_risk.layers.base import Layer

__all__ = ["Layer"]
