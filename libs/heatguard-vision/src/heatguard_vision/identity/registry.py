"""Identity settings and the tag -> worker_id registry.

``worker_id`` is stable across runs: ``W-{tag_id:03d}`` (tag 2 -> ``W-002``), unless the config
maps the tag to another ID (e.g. a replacement helmet tag for the same worker).
"""

from dataclasses import dataclass
from typing import Literal

from heatguard_core import WorkerId


def default_worker_id(tag_id: int) -> WorkerId:
    return f"W-{tag_id:03d}"


@dataclass(frozen=True, slots=True)
class WorkerMapping:
    tag_id: int
    worker_id: WorkerId


@dataclass(frozen=True, slots=True)
class IdentityConfig:
    bind_votes: int = 2
    """Reads of the same tag needed before a track is bound to a worker."""
    vote_decay: float = 0.8
    """Votes for other tags are multiplied by this on every read (handles ID switches)."""
    switch_margin: float = 3.0
    """Vote lead another tag needs before a bound track switches worker."""
    track_lost_s: float = 2.0
    """A track not seen for this long is considered gone."""
    relink_s: float = 3.0
    """An unidentified track that vanished can be continued by a new nearby track this soon."""
    relink_distance: float = 1.0
    """Max center distance for continuing a track, in multiples of the box height."""
    visible_hold_s: float = 1.0
    """A worker counts as visible until this long after the last observation."""
    session_gap_min: float = 15.0
    """Absence from all cameras that starts a new work session."""
    unknown_tags: Literal["accept", "ignore"] = "accept"
    """``accept``: unmapped tags become ``W-{tag:03d}``; ``ignore``: only mapped tags count."""
    workers: tuple[WorkerMapping, ...] = ()

    def __post_init__(self) -> None:
        if self.bind_votes < 1:
            raise ValueError("bind_votes must be >= 1")
        if not 0.0 < self.vote_decay <= 1.0:
            raise ValueError("vote_decay must be in (0, 1]")
        if self.session_gap_min <= 0:
            raise ValueError("session_gap_min must be > 0")
        tags = [m.tag_id for m in self.workers]
        if len(tags) != len(set(tags)):
            raise ValueError("each tag_id may be mapped only once")

    @property
    def session_gap_s(self) -> float:
        return self.session_gap_min * 60.0


class WorkerRegistry:
    def __init__(self, config: IdentityConfig) -> None:
        self._mapping = {m.tag_id: m.worker_id for m in config.workers}
        self._accept_unknown = config.unknown_tags == "accept"

    def worker_id_for(self, tag_id: int) -> WorkerId | None:
        """Worker for a tag, or None if the tag must be ignored."""
        if tag_id in self._mapping:
            return self._mapping[tag_id]
        return default_worker_id(tag_id) if self._accept_unknown else None
