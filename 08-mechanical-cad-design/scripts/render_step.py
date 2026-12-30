#!/usr/bin/env python3
"""Render the phone-stand STEP solid to a PNG using trimesh and matplotlib."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import trimesh
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

ROOT = Path(__file__).resolve().parents[1]
STEP = ROOT / "SuporteCelular v1.step"
OUT = ROOT / "phone_stand_render.png"


def main() -> None:
    loaded = trimesh.load(STEP)
    mesh = loaded.to_geometry() if isinstance(loaded, trimesh.Scene) else loaded
    if not isinstance(mesh, trimesh.Trimesh):
        raise TypeError(f"Unexpected mesh type: {type(mesh)}")

    triangles = mesh.triangles
    fig = plt.figure(figsize=(8.0, 6.0))
    axis = fig.add_subplot(111, projection="3d")
    collection = Poly3DCollection(
        triangles,
        facecolor=(0.55, 0.62, 0.70, 0.95),
        edgecolor=(0.20, 0.22, 0.25, 0.15),
        linewidths=0.05,
    )
    axis.add_collection3d(collection)

    bounds = mesh.bounds
    center = bounds.mean(axis=0)
    span = (bounds[1] - bounds[0]).max() / 2.0
    axis.set_xlim(center[0] - span, center[0] + span)
    axis.set_ylim(center[1] - span, center[1] + span)
    axis.set_zlim(center[2] - span, center[2] + span)
    axis.set_xlabel("X (m)")
    axis.set_ylabel("Y (m)")
    axis.set_zlabel("Z (m)")
    axis.set_title("Phone stand STEP render")
    axis.view_init(elev=22, azim=38)
    axis.set_box_aspect((1, 1, 1))
    fig.tight_layout()
    fig.savefig(OUT, dpi=150)
    plt.close(fig)
    extents_mm = mesh.extents * 1000.0
    print(f"Wrote {OUT}")
    print(
        "Bounding box (mm): "
        f"{extents_mm[0]:.1f} x {extents_mm[1]:.1f} x {extents_mm[2]:.1f}"
    )


if __name__ == "__main__":
    main()
