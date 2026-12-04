import math
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path


@dataclass(frozen=True, slots=True)
class WorkloadObservation:
    camera: str
    observed_at: datetime
    model_version: str
    score: float

    @property
    def level(self) -> str:
        return self.level_for_score(self.score)

    @staticmethod
    def level_for_score(score: float) -> str:
        if score < 0.08:
            return "light"
        return "moderate" if score < 0.20 else "heavy"


class WorkloadStore:
    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / "workload.sqlite3"

    def publish(
        self, camera: str, observed_at: datetime, model_version: str, score: float | None
    ) -> None:
        if observed_at.utcoffset() is None:
            raise ValueError("workload timestamp must include a time zone")
        if score is not None and (not math.isfinite(score) or score < 0):
            raise ValueError("workload score must be finite and nonnegative")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._path)) as connection, connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS workload (camera TEXT PRIMARY KEY, "
                "observed_at TEXT NOT NULL, model_version TEXT NOT NULL, score REAL)"
            )
            connection.execute(
                """
                INSERT INTO workload VALUES (?, ?, ?, ?)
                ON CONFLICT(camera) DO UPDATE SET observed_at = excluded.observed_at,
                    model_version = excluded.model_version, score = excluded.score
                WHERE excluded.observed_at >= workload.observed_at
                """,
                (camera, observed_at.astimezone(UTC).isoformat(), model_version, score),
            )

    def current(self, camera: str, now: datetime, max_age: timedelta) -> WorkloadObservation | None:
        if not self._path.is_file():
            return None
        try:
            with closing(
                sqlite3.connect(self._path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.1)
            ) as connection:
                row = connection.execute(
                    "SELECT observed_at, model_version, score FROM workload WHERE camera = ?",
                    (camera,),
                ).fetchone()
            if row is None or row[2] is None or not math.isfinite(row[2]) or row[2] < 0:
                return None
            observed_at = datetime.fromisoformat(row[0])
            if not timedelta(0) <= now - observed_at <= max_age:
                return None
        except (sqlite3.Error, TypeError, ValueError):
            return None
        return WorkloadObservation(camera, observed_at, row[1], row[2])
