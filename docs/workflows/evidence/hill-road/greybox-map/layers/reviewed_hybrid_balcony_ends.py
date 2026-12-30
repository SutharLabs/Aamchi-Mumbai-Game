"""Close stock hybrid balcony ends verified against the baked district.

The data gives each measured front in game X/Z metres and the depth intervals
where the preceding map showed a supported opening. Geometry is additive and
follows the original visual near layer in the district export.
"""

import json
from pathlib import Path

import bpy
import numpy as np

from L2_facades import Bucket, Frame, M, wall


PLAN = Path(__file__).with_suffix(".json")
BOX = "FKLRTB"


def build_reviewed_hybrid_ends(collection):
    """Build only the missing masonry, handrail segments and infill bars."""
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    plaster = bpy.data.materials.get("mat_L2_wall_off_white") or wall("off_white")
    iron = bpy.data.materials.get("mat_L2_iron") or M("iron", (0.09, 0.13, 0.10), 0.50, metal=0.60)
    masonry = Bucket("reviewed_hybrid_balcony_end_masonry", plaster)
    steel = Bucket("reviewed_hybrid_balcony_end_steel", iron)

    for _, center, normal, width, bottom, cap, end, base, rail, posts in plan["ends"]:
        outward = np.asarray(normal, dtype=float)
        outward /= np.linalg.norm(outward)
        along = (-outward[1], outward[0])
        frame = Frame(center, along, outward)
        edge = (-1, 1)[end] * (0.5 * width - 0.05)
        rail_bottom, rail_top = bottom + 0.96, bottom + 1.01

        for back, front in base:
            frame.box(masonry, edge - 0.05, edge + 0.05, bottom - 0.004, cap, back, front, BOX)
        for back, front in rail:
            frame.box(steel, edge - 0.025, edge + 0.025, rail_bottom, rail_top, back, front, BOX)
        for depth in posts:
            frame.box(steel, edge - 0.018, edge + 0.018, cap - 0.004, rail_bottom + 0.004,
                      depth - 0.018, depth + 0.018, BOX)

    objects = []
    for bucket in (masonry, steel):
        obj = bucket.build(collection)
        if obj is not None:
            obj["lod"] = 0
            objects.append(obj)
    return objects
