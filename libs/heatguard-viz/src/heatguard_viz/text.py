"""Text drawing with Pillow (OpenCV's built-in fonts cannot draw Korean or Vietnamese).

Each distinct label is rendered once into a small BGR patch and cached; drawing pastes it.
"""

import sys
from functools import cache, lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from heatguard_viz.options import Language

type Color = tuple[int, int, int]
"""BGR."""

_FONT_CANDIDATES: dict[str, list[str]] = {
    "ko": [
        "malgunbd.ttf",
        "malgun.ttf",
        "NanumGothicBold.ttf",
        "NanumGothic.ttf",
        "NotoSansCJK-Bold.ttc",
        "NotoSansCJK-Regular.ttc",
        "AppleSDGothicNeo.ttc",
    ],
    "vi": ["segoeuib.ttf", "segoeui.ttf", "arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"],
    "en": ["segoeuib.ttf", "segoeui.ttf", "arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"],
}
_FONT_DIRS = [
    Path("C:/Windows/Fonts"),
    Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
    Path("/usr/share/fonts"),
    Path("/System/Library/Fonts"),
    Path("/Library/Fonts"),
]


@cache
def _font_path(lang: str) -> str | None:
    for name in _FONT_CANDIDATES.get(lang, _FONT_CANDIDATES["en"]):
        for folder in _FONT_DIRS:
            if not folder.exists():
                continue
            path = folder / name
            if path.exists():
                return str(path)
            if not sys.platform.startswith("win"):  # fonts live in sub-folders on Linux/macOS
                hits = list(folder.rglob(name))
                if hits:
                    return str(hits[0])
    return None


@lru_cache(maxsize=32)
def _font(lang: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = _font_path(lang)
    return ImageFont.truetype(path, size) if path else ImageFont.load_default(size)


@lru_cache(maxsize=2048)
def text_patch(text: str, lang: Language, size: int, fg: Color, bg: Color | None) -> np.ndarray:
    """Rendered label (BGR). ``bg=None`` uses a dark background."""
    font = _font(lang, size)
    left, top, right, bottom = font.getbbox(text or " ")
    pad = max(2, size // 6)
    w, h = right - left + 2 * pad, bottom - top + 2 * pad
    bg_rgb = (24, 24, 24) if bg is None else (bg[2], bg[1], bg[0])
    image = Image.new("RGB", (max(1, w), max(1, h)), bg_rgb)
    ImageDraw.Draw(image).text((pad - left, pad - top), text, font=font, fill=(fg[2], fg[1], fg[0]))
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)


def put_text(
    image: np.ndarray,
    text: str,
    x: int,
    y: int,
    lang: Language,
    size: int,
    fg: Color = (255, 255, 255),
    bg: Color | None = None,
    anchor_bottom: bool = False,
) -> tuple[int, int]:
    """Paste a label with its top-left (or bottom-left) at (x, y); returns its (width, height).

    The label is clipped at the image border.
    """
    patch = text_patch(text, lang, int(size), fg, bg)
    h, w = patch.shape[:2]
    if anchor_bottom:
        y -= h
    img_h, img_w = image.shape[:2]
    x, y = int(max(0, min(img_w - 1, x))), int(max(0, min(img_h - 1, y)))
    cw, ch = min(w, img_w - x), min(h, img_h - y)
    if cw > 0 and ch > 0:
        image[y : y + ch, x : x + cw] = patch[:ch, :cw]
    return w, h


def text_size(text: str, lang: Language, size: int) -> tuple[int, int]:
    h, w = text_patch(text, lang, int(size), (255, 255, 255), None).shape[:2]
    return w, h
