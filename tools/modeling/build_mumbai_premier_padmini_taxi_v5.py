"""Build the fitted Premier Padmini windshield surround and A-pillars."""

from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mumbai_premier_padmini_taxi_v2 import camera_at
from build_mumbai_premier_padmini_taxi_v3 import ACCESS_START, main
from padmini_taxi_windscreen_v5 import build


OUT = Path(__file__).resolve().parents[2] / "assets/generated/mumbai-premier-padmini-taxi-v005"


def render_proofs(scene, camera, *, directory=OUT):
    preview = directory / "preview"
    preview.mkdir(exist_ok=True)
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 680
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    views = (
        ("02-front", (7,0,1.075), (0,0,.79), 75, 2.65, 1),
        ("03-left-pillar", (3.65,1.68,2.28), (.46,0,1.245), 80, None, 1),
        ("04-right-pillar", (3.65,-1.68,2.28), (.46,0,1.245), 80, None, 1),
        ("01-hero", (6.8,5.8,3.10), (.02,0,.72), 75, None, 1),
        ("05-door-reveal", (4.95,-3.0,2.55), (.37,-.2,1.04), 67, None, ACCESS_START+48),
    )
    for name, location, target, lens, ortho, frame in views:
        scene.frame_set(frame)
        camera_at(camera, location, target, ortho=ortho)
        camera.data.lens = lens
        scene.render.filepath = str(preview / f"{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main(directory=OUT, front_windscreen=build, separate_front_sash=True, proofs=render_proofs)
