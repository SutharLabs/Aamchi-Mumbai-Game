"""Rebuild the Padmini with the photographed front windshield profile."""

from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mumbai_premier_padmini_taxi_v2 import camera_at
from build_mumbai_premier_padmini_taxi_v3 import main, WIPER_START
from padmini_taxi_windscreen_v4 import build


OUT = Path(__file__).resolve().parents[2] / "assets/generated/mumbai-premier-padmini-taxi-v004"


def render_proofs(scene, camera):
    preview = OUT / "preview"
    preview.mkdir(exist_ok=True)
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 680
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    views = (
        ("02-front", (7,0,1.075), (0,0,.79), 75, 2.65, 1),
        ("01-hero", (6.8,5.8,3.10), (.02,0,.72), 75, None, 1),
        ("03-header-joint", (3.65,1.68,2.28), (.46,0,1.245), 80, None, 1),
        ("04-wiper-sweep", (4.2,1.4,2.65), (.51,0,1.19), 88, None, WIPER_START+19),
    )
    for name, location, target, lens, ortho, frame in views:
        scene.frame_set(frame)
        camera_at(camera, location, target, ortho=ortho)
        camera.data.lens = lens
        scene.render.filepath = str(preview / f"{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main(directory=OUT, front_windscreen=build, proofs=render_proofs)
