"""heatguard-risk is pure logic: no vision package, no CV/ML libraries."""

import subprocess
import sys

FORBIDDEN = ("heatguard_vision", "heatguard_viz", "cv2", "torch", "mediapipe", "ultralytics")


def test_risk_does_not_import_vision_or_heavy_packages() -> None:
    code = (
        "import sys, heatguard_risk.policies, heatguard_risk.layers.work_time; "
        f"print([m for m in {FORBIDDEN!r} if m in sys.modules])"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
