"""Editing single TOML values while keeping comments and layout."""

import tomllib
from pathlib import Path

import pytest

from heatguard_core import ConfigError, set_toml_values, update_toml_file

CONFIG = """\
# my settings
[workload.thresholds]   # tuned on site A
light_moderate = 0.08   # keep this comment
moderate_heavy = 0.20

[workload.motion]
body_weight = 0.2

[fusion]
weights = { workload = 0.25, work_time = 0.25, skin_temp = 0.25, wbgt = 0.25 }
"""

UPDATES = {
    "workload.thresholds": {"light_moderate": 0.112, "moderate_heavy": 0.31},
    "workload.motion": {"body_weight": 0.35},
}


def test_values_change_and_everything_else_stays() -> None:
    out = set_toml_values(CONFIG, UPDATES)
    data = tomllib.loads(out)
    assert data["workload"]["thresholds"] == {"light_moderate": 0.112, "moderate_heavy": 0.31}
    assert data["workload"]["motion"]["body_weight"] == 0.35
    assert data["fusion"]["weights"]["wbgt"] == 0.25
    assert "light_moderate = 0.112   # keep this comment" in out
    assert out.startswith("# my settings\n[workload.thresholds]   # tuned on site A\n")
    assert len(out.splitlines()) == len(CONFIG.splitlines())


def test_missing_keys_and_sections_are_added() -> None:
    text = '[workload.thresholds]\nlight_moderate = 0.08\n\n[wbgt]\nsource = "none"\n'
    out = set_toml_values(text, UPDATES)
    data = tomllib.loads(out)
    assert data["workload"]["thresholds"]["moderate_heavy"] == 0.31
    assert data["workload"]["motion"]["body_weight"] == 0.35
    assert data["wbgt"]["source"] == "none"
    # the added key sits in its own section, before the next header
    lines = out.splitlines()
    assert lines.index("moderate_heavy = 0.31") < lines.index("[wbgt]")
    assert set_toml_values("", UPDATES).startswith("[workload.thresholds]\n")


def test_unsafe_layouts_raise_instead_of_writing_wrong_values() -> None:
    inline = "[workload]\nthresholds = { light_moderate = 0.08, moderate_heavy = 0.2 }\n"
    with pytest.raises(ConfigError, match="could not update"):
        set_toml_values(inline, UPDATES)


def test_update_file_creates_and_edits(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "heatguard.toml"
    update_toml_file(path, UPDATES)
    update_toml_file(path, {"workload.motion": {"body_weight": 0.4}})
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    assert data["workload"]["motion"]["body_weight"] == 0.4
    assert data["workload"]["thresholds"]["light_moderate"] == 0.112


def test_key_set_elsewhere_as_dotted_key_raises() -> None:
    dotted = (
        "[workload]\nmotion.body_weight = 0.2\n\n[workload.thresholds]\nlight_moderate = 0.08\n"
    )
    with pytest.raises(ConfigError, match="could not update"):
        set_toml_values(dotted, {"workload.motion": {"body_weight": 0.35}})
