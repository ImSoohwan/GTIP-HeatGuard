"""Make printable AprilTags for helmets.

    uv run python mvp/make_tags.py --ids 0 1 2 3 4 5 --size-mm 80
    -> var/output/tags/tag36h11_003.png ...  (one 300 dpi PNG per tag, ID printed below it)
    -> var/output/tags/sheet_A4_1.png ...    (all tags laid out on A4 pages)

Print at 100% ("actual size") so the size matches. ``--size-mm`` is the outer edge of the black
border; the white quiet zone around it is added automatically and must not be cut off.
Worker IDs follow the tag ID (tag 3 -> W-003) unless config/heatguard.toml maps it differently.
"""

import argparse
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import runtime_paths  # noqa: E402

from heatguard_vision.apriltag import ARUCO_DICTIONARIES, layout_pages, render_printable  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Make printable AprilTags for helmets.")
    parser.add_argument("--family", default="tag36h11", choices=sorted(ARUCO_DICTIONARIES))
    parser.add_argument("--ids", type=int, nargs="+", default=list(range(10)))
    parser.add_argument("--size-mm", type=float, default=80.0, help="black border edge length")
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--out-dir", type=Path, help="default: <HEATGUARD_OUTPUT_DIR>/tags")
    args = parser.parse_args()

    out_dir = args.out_dir or runtime_paths().output_dir / "tags"
    out_dir.mkdir(parents=True, exist_ok=True)
    png = [cv2.IMWRITE_PNG_COMPRESSION, 3]

    images = []
    for tag_id in args.ids:
        tag = render_printable(tag_id, args.family, args.size_mm, args.dpi)
        cv2.imwrite(str(out_dir / f"{args.family}_{tag_id:03d}.png"), tag.image, png)
        images.append(tag.image)
    print(f"{len(images)} tags, {tag.tag_mm:.1f} mm at {args.dpi} dpi -> {out_dir}")

    pages = layout_pages(images, args.dpi)
    for n, page in enumerate(pages, start=1):
        cv2.imwrite(str(out_dir / f"sheet_A4_{n}.png"), page, png)
    print(f"{len(pages)} A4 sheet(s); print at 100% (actual size)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
