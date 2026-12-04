"""Set a few scalar values in a TOML file while keeping everything else (comments, order).

Python has no TOML writer in the standard library, and rewriting the whole file would drop the
comments of the user's config. This edits only the lines of the given keys:

- ``key = value`` inside the ``[table]`` section is replaced (a trailing comment is kept),
- a missing key is added at the end of its section, a missing section at the end of the file.

The result is parsed again and checked; anything this simple editor cannot handle safely (the
key defined elsewhere as an inline table or dotted key, duplicate keys) raises ``ConfigError``
instead of writing a file with different values than asked for.
"""

import re
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from heatguard_core.config import ConfigError

type Scalar = bool | int | float | str
type TableUpdates = Mapping[str, Mapping[str, Scalar]]
"""``{"workload.thresholds": {"light_moderate": 0.1}}``: dotted table name -> key -> value."""


def format_value(value: Scalar) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return repr(round(value, 6))
    if isinstance(value, int):
        return str(value)
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _header(line: str) -> str | None:
    """Table name of a ``[table]`` header line (not ``[[array]]``), else None."""
    m = re.match(r"^\s*\[\s*([A-Za-z0-9_.\-\s]+?)\s*\]\s*(#.*)?$", line)
    if m is None or line.lstrip().startswith("[["):
        return None
    return ".".join(part.strip() for part in m.group(1).split("."))


def _is_header(line: str) -> bool:
    return line.lstrip().startswith("[")


def set_toml_values(text: str, updates: TableUpdates) -> str:
    """``text`` with the given values set; see the module docstring."""
    lines = text.splitlines()
    for table, values in updates.items():
        start = next((i for i, line in enumerate(lines) if _header(line) == table), None)
        if start is None:
            if lines and lines[-1].strip():
                lines.append("")
            lines.append(f"[{table}]")
            lines.extend(f"{key} = {format_value(v)}" for key, v in values.items())
            continue
        end = next((i for i in range(start + 1, len(lines)) if _is_header(lines[i])), len(lines))
        for key, value in values.items():
            pattern = re.compile(rf"^(\s*{re.escape(key)}\s*=\s*)(.*?)(\s+#.*)?$")
            hit = next((i for i in range(start + 1, end) if pattern.match(lines[i])), None)
            if hit is not None:
                m = pattern.match(lines[hit])
                assert m is not None
                lines[hit] = f"{m.group(1)}{format_value(value)}{m.group(3) or ''}"
                continue
            last = start
            for i in range(start + 1, end):
                stripped = lines[i].strip()
                if stripped and not stripped.startswith("#"):
                    last = i
            lines.insert(last + 1, f"{key} = {format_value(value)}")
            end += 1
    result = "\n".join(lines) + "\n"
    _check(result, updates)
    return result


def _check(text: str, updates: TableUpdates) -> None:
    try:
        data: Any = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"could not update the TOML safely: {e}") from e
    for table, values in updates.items():
        node = data
        for part in table.split("."):
            node = node.get(part, {}) if isinstance(node, dict) else {}
        for key, value in values.items():
            got = node.get(key) if isinstance(node, dict) else None
            same = (
                isinstance(got, float | int)
                and not isinstance(got, bool)
                and abs(float(got) - float(value)) < 1e-9
                if isinstance(value, float)
                else got == value
            )
            if not same:
                raise ConfigError(
                    f"could not update {table}.{key} safely (defined in another form?); "
                    f"set it by hand to {format_value(value)}"
                )


def update_toml_file(path: Path, updates: TableUpdates) -> None:
    """Edit ``path`` in place (created if missing)."""
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    new = set_toml_values(text, updates)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
