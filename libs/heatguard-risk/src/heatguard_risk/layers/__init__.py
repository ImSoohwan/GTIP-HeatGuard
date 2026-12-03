"""The four pre-detection layers, one sub-package each.

1. ``workload``  - work intensity from poses
2. ``work_time`` - accumulated work time (fed by ``workload``)
3. ``skin_temp`` - skin-temperature deviation from other workers (Phase 4, dummy source first)
4. ``wbgt``      - site WBGT (Phase 4, dummy source first)
"""

from heatguard_risk.layers.base import Layer

__all__ = ["Layer"]
