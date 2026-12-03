"""heatguard-core must stay light: importing it must not pull in heavy CV/ML packages."""

import subprocess
import sys

HEAVY = ("cv2", "torch", "mediapipe", "ultralytics")


def test_core_does_not_import_heavy_packages() -> None:
    code = f"import sys, heatguard_core; print([m for m in {HEAVY!r} if m in sys.modules])"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
