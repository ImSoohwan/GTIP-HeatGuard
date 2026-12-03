"""Which information is drawn on the composited video.

Defaults come from config, can be changed on the command line (``--show risk,wbgt --hide
skeleton``) and toggled at runtime with the hotkeys in :data:`HOTKEYS`.
"""

from collections.abc import Iterable
from dataclasses import dataclass, fields, replace
from typing import Literal

type Language = Literal["en", "ko", "vi"]
LANGUAGES: tuple[Language, ...] = ("en", "ko", "vi")


@dataclass(frozen=True, slots=True)
class OverlayOptions:
    person_box: bool = True
    """Box around each person, colored by workload level."""
    skeleton: bool = True
    """12-joint skeleton."""
    apriltag: bool = True
    """Outline of the tags read in this frame."""
    worker_label: bool = True
    """Worker ID above the box ("Unidentified" before the tag is read)."""
    workload: bool = True
    """Level, intensity and score."""
    work_time: bool = True
    """Accumulated work time of the session and score."""
    skin_temp: bool = False
    """Skin-temperature deviation and score."""
    wbgt: bool = True
    """Site WBGT in the header."""
    risk: bool = True
    """Fused risk index per worker."""
    fall: bool = False
    """Fall-detection boxes."""
    hud: bool = True
    """Camera name, analysis rate and a "too slow" warning."""
    panel: bool = True
    """Side table of all workers."""
    lang: Language = "en"

    def toggled(self, name: str) -> "OverlayOptions":
        if name not in OVERLAY_NAMES:
            raise ValueError(f"unknown overlay {name!r}; one of {list(OVERLAY_NAMES)}")
        return replace(self, **{name: not getattr(self, name)})

    def with_overlays(self, show: Iterable[str] = (), hide: Iterable[str] = ()) -> "OverlayOptions":
        changes: dict[str, bool] = {}
        for value, names in ((True, show), (False, hide)):
            for name in names:
                name = name.strip()
                if not name:
                    continue
                if name == "all":
                    changes.update(dict.fromkeys(OVERLAY_NAMES, value))
                    continue
                if name not in OVERLAY_NAMES:
                    raise ValueError(f"unknown overlay {name!r}; one of {list(OVERLAY_NAMES)}")
                changes[name] = value
        return replace(self, **changes)

    def next_language(self) -> "OverlayOptions":
        i = LANGUAGES.index(self.lang)
        return replace(self, lang=LANGUAGES[(i + 1) % len(LANGUAGES)])

    def enabled(self) -> list[str]:
        return [n for n in OVERLAY_NAMES if getattr(self, n)]


OVERLAY_NAMES: tuple[str, ...] = tuple(
    f.name for f in fields(OverlayOptions) if f.type is bool or f.type == "bool"
)

HOTKEYS: dict[str, str] = {
    "1": "person_box",
    "2": "skeleton",
    "3": "apriltag",
    "4": "worker_label",
    "5": "workload",
    "6": "work_time",
    "7": "skin_temp",
    "8": "wbgt",
    "9": "risk",
    "0": "fall",
    "u": "hud",
    "p": "panel",
}
"""Key -> overlay toggled by the MVP viewer. ``l`` cycles the language, ``h`` shows help."""
