"""Model file locations.

Model files are not stored in git. ``scripts/fetch_models.py`` downloads the public ones into
the models folder (``HEATGUARD_MODELS_DIR``, default ``models/``).
"""

from pathlib import Path


def resolve_model(name_or_path: str | Path, models_dir: Path) -> Path:
    """Absolute paths are used as-is; bare names are looked up in ``models_dir``."""
    path = Path(name_or_path)
    return path if path.is_absolute() else models_dir / path
