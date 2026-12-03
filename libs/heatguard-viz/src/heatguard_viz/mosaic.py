"""Multi-camera grid."""

import math

import cv2
import numpy as np


def fit(image: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """Resize ``image`` into ``size`` (width, height) keeping its aspect ratio, black borders."""
    cell_w, cell_h = size
    h, w = image.shape[:2]
    scale = min(cell_w / w, cell_h / h)
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    resized = cv2.resize(image, (nw, nh), interpolation=interpolation)
    out = np.zeros((cell_h, cell_w, 3), np.uint8)
    x, y = (cell_w - nw) // 2, (cell_h - nh) // 2
    out[y : y + nh, x : x + nw] = resized
    return out


def grid_shape(n: int) -> tuple[int, int]:
    """(columns, rows) for ``n`` cameras: 1x1, 2x1, 2x2, 3x2, 3x3, ..."""
    if n <= 1:
        return 1, 1
    cols = math.ceil(math.sqrt(n))
    return cols, math.ceil(n / cols)


def mosaic(images: list[np.ndarray], cell: tuple[int, int]) -> np.ndarray:
    """Tile camera images (any sizes) into one grid of equal cells."""
    cols, rows = grid_shape(len(images))
    cell_w, cell_h = cell
    out = np.zeros((rows * cell_h, cols * cell_w, 3), np.uint8)
    for i, image in enumerate(images):
        r, c = divmod(i, cols)
        out[r * cell_h : (r + 1) * cell_h, c * cell_w : (c + 1) * cell_w] = fit(image, cell)
    return out
