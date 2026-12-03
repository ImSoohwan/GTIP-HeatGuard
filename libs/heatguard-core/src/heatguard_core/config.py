"""Strict TOML -> frozen dataclass loading.

Each package declares its settings as a frozen dataclass whose defaults are the tuned values.
A TOML table only overrides what it names. Unknown keys and wrong types are errors (a typo in
a config file must never silently fall back to a default).

Supported field types: bool, int, float, str, Path, StrEnum/Enum, Literal, nested dataclasses,
``X | None``, ``tuple[X, ...]``, ``tuple[X, Y]``, ``list[X]``, ``dict[K, V]`` / ``Mapping[K, V]``.
"""

import dataclasses
import tomllib
import types
import typing
from collections.abc import Mapping
from enum import Enum
from pathlib import Path
from typing import Any, get_args, get_origin, get_type_hints


class ConfigError(ValueError):
    """Invalid configuration. The message starts with the dotted path of the bad value."""


def load_toml(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as f:
            return tomllib.load(f)
    except FileNotFoundError as e:
        raise ConfigError(f"config file not found: {path}") from e
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path}: {e}") from e


def from_mapping[T](cls: type[T], data: Mapping[str, Any] | None, path: str = "") -> T:
    """Build dataclass ``cls`` from ``data``; missing keys keep the dataclass defaults."""
    if not dataclasses.is_dataclass(cls):
        raise TypeError(f"{cls!r} is not a dataclass")
    data = {} if data is None else data
    if not isinstance(data, Mapping):
        raise ConfigError(f"{path or '<root>'}: expected a table, got {type(data).__name__}")

    fields = {f.name: f for f in dataclasses.fields(cls) if f.init}
    unknown = sorted(set(data) - set(fields))
    if unknown:
        raise ConfigError(
            f"{path or '<root>'}: unknown key(s) {unknown}; allowed: {sorted(fields)}"
        )

    hints = get_type_hints(cls)
    kwargs: dict[str, Any] = {}
    for name, value in data.items():
        kwargs[name] = _convert(value, hints[name], _join(path, name))

    missing = [
        name
        for name, f in fields.items()
        if name not in kwargs
        and f.default is dataclasses.MISSING
        and f.default_factory is dataclasses.MISSING
    ]
    if missing:
        raise ConfigError(f"{path or '<root>'}: missing required key(s) {missing}")

    try:
        return cls(**kwargs)
    except (TypeError, ValueError) as e:
        if isinstance(e, ConfigError):
            raise
        raise ConfigError(f"{path or '<root>'}: {e}") from e


def _join(path: str, key: str | int) -> str:
    if isinstance(key, int):
        return f"{path}[{key}]"
    return f"{path}.{key}" if path else key


def _convert(value: Any, tp: Any, path: str) -> Any:
    tp = _unalias(tp)
    origin = get_origin(tp)

    if tp is Any:
        return value
    if origin in (typing.Union, types.UnionType):
        return _convert_union(value, get_args(tp), path)
    if origin is typing.Literal:
        if value not in get_args(tp):
            raise ConfigError(f"{path}: {value!r} is not one of {list(get_args(tp))}")
        return value
    if tp is type(None):
        if value is not None:
            raise ConfigError(f"{path}: expected nothing, got {value!r}")
        return None
    if tp is bool:
        if not isinstance(value, bool):
            raise ConfigError(f"{path}: expected true/false, got {value!r}")
        return value
    if tp is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(f"{path}: expected an integer, got {value!r}")
        return value
    if tp is float:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ConfigError(f"{path}: expected a number, got {value!r}")
        return float(value)
    if tp is str:
        if not isinstance(value, str):
            raise ConfigError(f"{path}: expected a string, got {value!r}")
        return value
    if tp is Path:
        if not isinstance(value, str):
            raise ConfigError(f"{path}: expected a path string, got {value!r}")
        return Path(value)
    if isinstance(tp, type) and issubclass(tp, Enum):
        try:
            return tp(value)
        except ValueError as e:
            choices = [m.value for m in tp]
            raise ConfigError(f"{path}: {value!r} is not one of {choices}") from e
    if isinstance(tp, type) and dataclasses.is_dataclass(tp):
        return from_mapping(tp, value, path)
    if origin is tuple:
        return _convert_tuple(value, get_args(tp), path)
    if origin is list:
        (item_tp,) = get_args(tp)
        return [_convert(v, item_tp, _join(path, i)) for i, v in enumerate(_as_seq(value, path))]
    if origin in (dict, Mapping):
        key_tp, val_tp = get_args(tp)
        if not isinstance(value, Mapping):
            raise ConfigError(f"{path}: expected a table, got {value!r}")
        return {
            _convert(k, key_tp, _join(path, str(k))): _convert(v, val_tp, _join(path, str(k)))
            for k, v in value.items()
        }
    raise TypeError(f"{path}: unsupported config field type {tp!r}")


def _unalias(tp: Any) -> Any:
    # PEP 695 `type X = ...` aliases
    while isinstance(tp, typing.TypeAliasType):
        tp = tp.__value__
    return tp


def _convert_union(value: Any, options: tuple[Any, ...], path: str) -> Any:
    if value is None:
        if type(None) in options:
            return None
        raise ConfigError(f"{path}: a value is required")
    errors = []
    for option in options:
        if option is type(None):
            continue
        try:
            return _convert(value, option, path)
        except ConfigError as e:
            errors.append(str(e))
    raise ConfigError("; ".join(errors))


def _as_seq(value: Any, path: str) -> list[Any] | tuple[Any, ...]:
    if not isinstance(value, list | tuple):
        raise ConfigError(f"{path}: expected an array, got {value!r}")
    return value


def _convert_tuple(value: Any, args: tuple[Any, ...], path: str) -> tuple[Any, ...]:
    items = _as_seq(value, path)
    if len(args) == 2 and args[1] is Ellipsis:
        return tuple(_convert(v, args[0], _join(path, i)) for i, v in enumerate(items))
    if len(items) != len(args):
        raise ConfigError(f"{path}: expected {len(args)} items, got {len(items)}")
    return tuple(_convert(v, t, _join(path, i)) for i, (v, t) in enumerate(zip(items, args)))
