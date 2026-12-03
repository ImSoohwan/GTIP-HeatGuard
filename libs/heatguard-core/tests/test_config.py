from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Literal

import pytest

from heatguard_core import ConfigError, WorkloadLevel, from_mapping, load_toml


class Mode(StrEnum):
    A = "a"
    B = "b"


@dataclass(frozen=True, slots=True)
class Inner:
    rate_hz: float = 6.0
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class Outer:
    name: str
    count: int = 1
    mode: Mode = Mode.A
    source: Literal["none", "dummy"] = "none"
    path: Path | None = None
    ids: tuple[int, ...] = ()
    pair: tuple[float, float] = (0.08, 0.2)
    table: Mapping[WorkloadLevel, float] = field(default_factory=dict)
    inner: Inner = field(default_factory=Inner)
    items: list[Inner] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.pair[0] >= self.pair[1]:
            raise ValueError("pair must be increasing")


def test_defaults_are_kept_for_missing_keys() -> None:
    cfg = from_mapping(Outer, {"name": "x"})
    assert cfg == Outer(name="x")


def test_full_conversion() -> None:
    cfg = from_mapping(
        Outer,
        {
            "name": "x",
            "count": 3,
            "mode": "b",
            "source": "dummy",
            "path": "models/a.pt",
            "ids": [1, 2],
            "pair": [1, 2.5],
            "table": {"light": 30, "heavy": 90},
            "inner": {"rate_hz": 10},
            "items": [{"enabled": False}],
        },
    )
    assert cfg.mode is Mode.B
    assert cfg.path == Path("models/a.pt")
    assert cfg.ids == (1, 2)
    assert cfg.pair == (1.0, 2.5)
    assert cfg.table == {WorkloadLevel.LIGHT: 30.0, WorkloadLevel.HEAVY: 90.0}
    assert cfg.inner == Inner(rate_hz=10.0)
    assert cfg.items == [Inner(enabled=False)]


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"name": "x", "cuont": 2}, "unknown key"),
        ({}, "missing required"),
        ({"name": "x", "count": "3"}, "count: expected an integer"),
        ({"name": "x", "count": True}, "count: expected an integer"),
        ({"name": "x", "mode": "c"}, "mode: 'c' is not one of"),
        ({"name": "x", "source": "real"}, "source:"),
        ({"name": "x", "pair": [1, 2, 3]}, "pair: expected 2 items"),
        ({"name": "x", "inner": {"rate": 1}}, "inner: unknown key"),
        ({"name": "x", "items": [{"enabled": 1}]}, "items[0].enabled"),
        ({"name": "x", "table": {"extreme": 1}}, "table.extreme"),
        ({"name": "x", "pair": [2, 1]}, "pair must be increasing"),
    ],
)
def test_errors_name_the_bad_key(data: dict, message: str) -> None:
    with pytest.raises(ConfigError, match=message.replace("[", r"\[").replace("]", r"\]")):
        from_mapping(Outer, data)


def test_load_toml(tmp_path: Path) -> None:
    file = tmp_path / "c.toml"
    file.write_text('name = "x"\n[inner]\nrate_hz = 3\n', encoding="utf-8")
    assert from_mapping(Outer, load_toml(file)).inner.rate_hz == 3.0


def test_load_toml_errors(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_toml(tmp_path / "missing.toml")
    bad = tmp_path / "bad.toml"
    bad.write_text("name = ", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_toml(bad)
