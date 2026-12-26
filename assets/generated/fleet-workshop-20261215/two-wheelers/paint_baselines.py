"""Render the original rider views with the same Cycles lighting as the revisions."""
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_fleet import ACTIVA, IDS, assemble, scene_for_review
from rework_fleet import studio_detail

for model_id in (ACTIVA, *IDS):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    output = assemble(model_id)
    studio_detail(scene_for_review(), output / "images" / "before-painted-detail.png", model_id)
