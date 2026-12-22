"""
Render high-resolution 3D studio views of HeatGuard Station v1 assemblies
and compute exact 2D pixel projections for slide annotations.
"""

import json
import os
from pathlib import Path

os.environ.setdefault("PYVISTA_OFF_SCREEN", "true")

import numpy as np
import pyvista as pv
from build123d import import_step
from vtkmodules.vtkRenderingCore import vtkCoordinate

OUT_DIR = Path("/home/sonnt/Projects/GTIP-HeatGuard/docs/slides/assets")
OUT_DIR.mkdir(parents=True, exist_ok=True)

W, H = 1600, 1000


def _shape_to_pv(shape):
    """Tessellate a Build123d shape into a PyVista PolyData mesh."""
    verts, tris = shape.tessellate(0.25)
    if not verts or not tris:
        return None
    pts = np.array([[v.X, v.Y, v.Z] for v in verts], dtype=np.float32)
    faces = np.hstack([np.full((len(tris), 1), 3, dtype=np.int32), np.array(tris, dtype=np.int32)]).ravel()
    return pv.PolyData(pts, faces)


def _extract_colored_leaves(node, inherited_color=None):
    """Recursively collect (shape, rgb_tuple) pairs from a Build123d Compound/Part."""
    color = inherited_color
    if getattr(node, "color", None) is not None:
        c = node.color
        try:
            rgba = tuple(c)
            color = (float(rgba[0]), float(rgba[1]), float(rgba[2]))
        except Exception:
            pass
    children = getattr(node, "children", None)
    if children:
        out = []
        for ch in children:
            out.extend(_extract_colored_leaves(ch, color))
        return out
    return [(node, color or (0.65, 0.70, 0.75))]


def _project_point(plotter: pv.Plotter, xyz: tuple[float, float, float]) -> tuple[float, float]:
    """Project 3D world point to 2D image pixel coordinates (origin top-left)."""
    coord = vtkCoordinate()
    coord.SetCoordinateSystemToWorld()
    coord.SetValue(*xyz)
    disp_x, disp_y = coord.GetComputedDoubleDisplayValue(plotter.renderer)
    return (round(float(disp_x), 1), round(float(H - disp_y), 1))


def render_scene(
    step_path: Path,
    out_png: Path,
    camera_pos: tuple,
    focal_pt: tuple,
    view_up: tuple,
    targets: dict[str, tuple[float, float, float]],
    zoom: float = 1.0,
) -> dict[str, list[float]]:
    print(f"Loading {step_path.name}...")
    asm = import_step(str(step_path))
    leaves = _extract_colored_leaves(asm)

    pl = pv.Plotter(off_screen=True, window_size=(W, H))
    pl.set_background("#F8FAFC")
    pl.enable_anti_aliasing("msaa")

    for leaf, rgb in leaves:
        mesh = _shape_to_pv(leaf)
        if mesh is not None and mesh.n_cells > 0:
            pl.add_mesh(
                mesh,
                color=rgb,
                smooth_shading=True,
                specular=0.25,
                specular_power=25,
                ambient=0.28,
                diffuse=0.72,
            )

    pl.camera_position = [camera_pos, focal_pt, view_up]
    if zoom != 1.0:
        pl.camera.zoom(zoom)
    pl.render()
    pl.screenshot(str(out_png), transparent_background=False)

    proj = {}
    for k, xyz in targets.items():
        px, py = _project_point(pl, xyz)
        proj[k] = [px, py]
    pl.close()
    print(f"  Saved {out_png.name} ({out_png.stat().st_size} bytes)")
    return proj


def main():
    all_proj = {}

    # 1. Full System (3/4 front view framed cleanly with margin for 8 callout labels)
    all_proj["full_system"] = render_scene(
        Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/exports/heatguard_station_v1_full_system.step"),
        OUT_DIR / "view1_full_system.png",
        camera_pos=(-210, 680, 210),
        focal_pt=(-45, 0, -10),
        view_up=(0, 0, 1),
        zoom=0.72,
        targets={
            "phone": (0, 20, 120),
            "flir": (0, 46, 25),
            "enclosure": (35, 44, 20),
            "boom": (-95, 0, 24),
            "shield": (-145, 0, 58),
            "globe": (-205, 0, 102),
            "anemo": (115, -18, 104),
            "tripod": (0, 0, -150),
        },
    )

    # 2. Internal Wiring View (open-lid top-3/4 view showing enclosure + boom + shield + globe + all wires)
    all_proj["internal_wiring"] = render_scene(
        Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/enclosure/exports/heatguard_station_v1_internal_wiring.step"),
        OUT_DIR / "view2_internal_wiring.png",
        camera_pos=(-65, -240, 270),
        focal_pt=(-60, 0, 35),
        view_up=(0, 0, 1),
        zoom=0.72,
        targets={
            "rpi5": (28, -22, 16),
            "mini_hat": (-8, 8, 31),
            "lepton_inside": (0, 33, 26),
            "wire_lepton": (28, 12, 37),
            "wire_wbgt": (-72, -1, 25),
            "am2302_air": (-145, 0, 56),
            "am2302_globe": (-205, 0, 100),
            "usbc_power": (-33, -55, 18),
        },
    )

    # 3. Populated Mini-HAT PCBA (3/4 macro top view framed with generous margin for callouts)
    all_proj["mini_hat_pcba"] = render_scene(
        Path("/home/sonnt/Projects/GTIP-HeatGuard/hardware/pcb/exports/heatguard_mini_hat_v1_populated.step"),
        OUT_DIR / "view3_mini_hat_pcba.png",
        camera_pos=(32.5, -45, 78),
        focal_pt=(32.5, 15.0, 2.0),
        view_up=(0, 1, 0),
        zoom=0.72,
        targets={
            "j1_gpio": (32.5, 25.2, 4.0),
            "j3_air": (7.5, 4.5, 6.5),
            "j4_globe": (19.0, 4.5, 6.5),
            "j5_i2c": (31.8, 4.5, 6.5),
            "j2_lepton": (51.4, 4.5, 6.5),
            "sw1_btn": (60.2, 15.5, 5.5),
            "leds": (32.5, 14.8, 2.5),
            "passives": (18.8, 11.5, 2.5),
        },
    )

    (OUT_DIR / "projections.json").write_text(json.dumps(all_proj, indent=2), encoding="utf-8")
    print("Saved projections.json")


if __name__ == "__main__":
    main()
