import subprocess
import sys
from pathlib import Path

import pytest
from run_fall_worker import parse_arguments


def test_worker_cli_requires_explicit_fall_class(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_fall_worker.py", "--stream-url", "replay.mp4", "--model", "fall.pt"],
    )

    with pytest.raises(SystemExit):
        parse_arguments()


def test_worker_cli_accepts_validated_fall_class(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_fall_worker.py",
            "--stream-url",
            "replay.mp4",
            "--model",
            "fall.pt",
            "--fall-class-id",
            "0",
        ],
    )

    arguments = parse_arguments()

    assert arguments.fall_class_id == 0


DEV_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "run-dev.sh"


def test_dev_script_demo_help() -> None:
    result = subprocess.run(
        ["bash", str(DEV_SCRIPT), "--help"], capture_output=True, text=True, timeout=5
    )

    assert result.returncode == 0
    assert "--demo-video" in result.stdout
    assert "--demo-heat" in result.stdout
    assert "--demo-temp" in result.stdout
    assert "--demo-humidity" in result.stdout
    assert "var/demo" in result.stdout
    assert "notifications are disabled" in result.stdout


@pytest.mark.parametrize(
    ("arguments", "error"),
    [
        (["--demo-video"], "requires a video file path"),
        (["--demo-video", ""], "requires a video file path"),
        (["--invalid-option"], "unknown argument"),
        (["--simulate"], "requires indoor or outdoor"),
        (["--simulate", "unknown"], "requires indoor or outdoor"),
        (["--simulate", "outdoor", "--demo-heat", "high"], "mutually exclusive"),
        (["--demo-heat"], "requires a value"),
        (["--demo-temp"], "requires a value"),
        (["--demo-humidity"], "requires a value"),
        (["--demo-heat", "safe"], "must be caution, high, or unknown"),
        (["--demo-temp", "38"], "require --demo-heat"),
        (["--demo-humidity", "80"], "require --demo-heat"),
        (["--demo-heat", "high", "--demo-temp", "nan"], "invalid demo temperature"),
        (["--demo-heat", "high", "--demo-temp", "inf"], "invalid demo temperature"),
        (["--demo-heat", "high", "--demo-temp", "61"], "invalid demo temperature"),
        (["--demo-heat", "high", "--demo-temp", "-41"], "invalid demo temperature"),
        (["--demo-heat", "high", "--demo-humidity", "101"], "invalid demo temperature"),
        (["--demo-heat", "high", "--demo-humidity", "-1"], "invalid demo temperature"),
    ],
)
def test_dev_script_rejects_invalid_arguments(arguments: list[str], error: str) -> None:
    result = subprocess.run(
        ["bash", str(DEV_SCRIPT), *arguments], capture_output=True, text=True, timeout=5
    )

    assert result.returncode == 1
    assert error in result.stderr


def test_dev_script_rejects_missing_video(tmp_path: Path) -> None:
    result = subprocess.run(
        ["bash", str(DEV_SCRIPT), "--demo-video", str(tmp_path / "missing video.mp4")],
        capture_output=True,
        text=True,
        timeout=5,
    )

    assert result.returncode == 1
    assert "demo video not found or unreadable" in result.stderr
