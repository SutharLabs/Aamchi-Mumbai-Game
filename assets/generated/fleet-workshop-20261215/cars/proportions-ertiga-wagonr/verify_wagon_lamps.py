"""Probe the final WagonR lamp geometry for cover and reflector intersections."""

from pathlib import Path
from statistics import median
import json
import sys

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from wagon_optics import depth, mesh_bvh

folder = HERE / "wagonr-taxi"
bpy.ops.wm.open_mainfile(filepath=str(folder/"Refined.blend"), load_ui=False)
collection = bpy.data.collections["Tour H3 revised front lamp assemblies"]
cover = mesh_bvh([obj for obj in collection.objects if "smooth outer lens" in obj.name])
reflector = mesh_bvh([obj for obj in collection.objects if any(
    label in obj.name for label in ("main shaped reflector", "halogen capsule", "lamp interior tray"))])
checks = []
for side in (-1,1):
    for i in range(68):
        y = side * (.374+.0055*i)
        for j in range(42):
            z = .674+.0055*j
            a,b=depth(cover,y,z),depth(reflector,y,z)
            if a is not None and b is not None:
                checks.append(1000*(a-b))
counts = {
    "sampled_comparable_surface_rays": len(checks),
    "cover_forward_gap_min_median_max_mm": [round(v, 3) for v in (min(checks),median(checks),max(checks))],
    "rays_at_or_below_one_mm": sum(v<=1 for v in checks),
    "rays_with_reflector_forward_of_cover": sum(v<0 for v in checks),
}
(folder/"lamp-layer-verification.json").write_text(json.dumps(counts,indent=2)+"\n",encoding="utf-8")
print(json.dumps(counts,indent=2),flush=True)
if len(checks) < 1000 or any(gap<0 for gap in checks):
    raise ValueError("The revised lamp cover and internal optics still cross in the sampled area.")
