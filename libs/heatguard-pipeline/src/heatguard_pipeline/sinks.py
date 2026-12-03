"""Run outputs: per-session work-time CSV (legacy column layout + ``session_id``).

The legacy app wrote one row per worker with English headers; the first six columns are kept
in the same order and format so existing spreadsheets keep working. ``low/mid/high`` map to
light/moderate/heavy. ``session_id`` is appended because one worker can now have several
sessions in a run.
"""

import csv
from collections.abc import Mapping, Sequence
from pathlib import Path

from heatguard_core import WorkerId, WorkloadLevel
from heatguard_risk.layers.work_time import SessionTime

CSV_HEADER = [
    "worker_id",
    "april_tag",
    "total_work_time",
    "low_intensity_time",
    "mid_intensity_time",
    "high_intensity_time",
    "session_id",
]


def fmt_hms(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def write_sessions_csv(
    path: Path, sessions: Sequence[SessionTime], tags: Mapping[WorkerId, int]
) -> None:
    """One row per session. The total is the sum of the rounded per-level times (as legacy),
    so the displayed columns add up."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_HEADER)
        for s in sessions:
            levels = [s.seconds.get(lv, 0.0) for lv in WorkloadLevel]
            total = sum(round(v) for v in levels)
            tag = tags.get(s.worker_id)
            writer.writerow(
                [
                    s.worker_id,
                    "" if tag is None else f"tag_{tag}",
                    fmt_hms(total),
                    *(fmt_hms(v) for v in levels),
                    s.session_id,
                ]
            )
