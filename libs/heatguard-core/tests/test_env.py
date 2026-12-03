from pathlib import Path

import pytest

from heatguard_core.env import RuntimePaths, find_dotenv, parse_dotenv


def test_parse_dotenv() -> None:
    text = """
# comment
HEATGUARD_MODELS_DIR=models
export A = "quoted # not a comment"
B=plain value # trailing comment
EMPTY=
"""
    assert parse_dotenv(text) == {
        "HEATGUARD_MODELS_DIR": "models",
        "A": "quoted # not a comment",
        "B": "plain value",
        "EMPTY": "",
    }


def test_parse_dotenv_rejects_garbage() -> None:
    with pytest.raises(ValueError, match="line 1"):
        parse_dotenv("NOT_A_PAIR")


def test_paths_resolve_relative_to_the_dotenv_folder(tmp_path: Path) -> None:
    dotenv = tmp_path / ".env"
    dotenv.write_text("HEATGUARD_MODELS_DIR=weights\n", encoding="utf-8")
    paths = RuntimePaths.from_env(environ={}, dotenv_path=dotenv)
    assert paths.models_dir == (tmp_path / "weights").resolve()
    assert paths.config_path == (tmp_path / "config/heatguard.toml").resolve()
    assert paths.output_dir == (tmp_path / "var/output").resolve()


def test_environment_wins_over_dotenv(tmp_path: Path) -> None:
    dotenv = tmp_path / ".env"
    dotenv.write_text("HEATGUARD_MODELS_DIR=weights\n", encoding="utf-8")
    absolute = tmp_path / "elsewhere"
    paths = RuntimePaths.from_env(
        environ={"HEATGUARD_MODELS_DIR": str(absolute)}, dotenv_path=dotenv
    )
    assert paths.models_dir == absolute


def test_find_dotenv_walks_up(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("", encoding="utf-8")
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert find_dotenv(nested) == (tmp_path / ".env").resolve()
