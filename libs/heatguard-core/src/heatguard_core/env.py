"""Runtime paths from environment variables and an optional ``.env`` file.

Real environment variables win over ``.env``. Relative paths are resolved against the folder
that holds the ``.env`` file (normally the repo root), so commands work from any directory.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ENV_MODELS_DIR = "HEATGUARD_MODELS_DIR"
ENV_CONFIG = "HEATGUARD_CONFIG"
ENV_OUTPUT_DIR = "HEATGUARD_OUTPUT_DIR"


def parse_dotenv(text: str) -> dict[str, str]:
    """Parse ``KEY=VALUE`` lines. Supports comments, blank lines, ``export`` and quotes."""
    values: dict[str, str] = {}
    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or not key:
            raise ValueError(f".env line {line_no}: expected KEY=VALUE, got {raw!r}")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        else:
            value = value.split(" #", 1)[0].rstrip()
        values[key] = value
    return values


def find_dotenv(start: Path | None = None) -> Path | None:
    """Nearest ``.env`` in ``start`` (default: current directory) or one of its parents."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        candidate = folder / ".env"
        if candidate.is_file():
            return candidate
    return None


@dataclass(frozen=True, slots=True)
class RuntimePaths:
    models_dir: Path
    config_path: Path
    output_dir: Path

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        dotenv_path: Path | None = None,
    ) -> "RuntimePaths":
        environ = os.environ if environ is None else environ
        dotenv_path = dotenv_path if dotenv_path is not None else find_dotenv()
        file_values: dict[str, str] = {}
        base = Path.cwd()
        if dotenv_path is not None:
            file_values = parse_dotenv(dotenv_path.read_text(encoding="utf-8"))
            base = dotenv_path.resolve().parent

        def get(key: str, default: str) -> Path:
            value = environ.get(key) or file_values.get(key) or default
            path = Path(value).expanduser()
            return path if path.is_absolute() else (base / path).resolve()

        return cls(
            models_dir=get(ENV_MODELS_DIR, "models"),
            config_path=get(ENV_CONFIG, "config/heatguard.toml"),
            output_dir=get(ENV_OUTPUT_DIR, "var/output"),
        )
