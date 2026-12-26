"""Stage the reusable stair mesh for the existing legacy Waroda photo frontage."""

import math
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
LAYERS = ROOT / "docs/workflows/evidence/hill-road/greybox-map/layers"
ASSET = ROOT / "prototype/world/models/ranwar_legacy_timber_gallery.tres"
sys.path.insert(0, str(LAYERS))

from ranwar_timber_access import TimberPlacement, append_ground_approach, append_return_stair


class Faces:
    def __init__(self):
        self.triangles = []

    def face(self, vertices, normal, uvs=None):
        a, b, c = vertices[:3]
        u = tuple(q - p for p, q in zip(a, b, strict=True))
        v = tuple(q - p for p, q in zip(a, c, strict=True))
        axis = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        vertices = [(x, z, -y) for x, y, z in vertices]
        # Godot front faces wind clockwise, opposite to Blender.
        if sum(x * y for x, y in zip(axis, normal, strict=True)) > 0.0:
            vertices.reverse()
        for index in range(1, len(vertices) - 1):
            self.triangles.extend((vertices[0], vertices[index], vertices[index + 1]))


def serialize(points):
    numbers = [format(value if not math.isclose(value, 0.0, abs_tol=1e-7) else 0.0, ".6f")
               for point in points for value in point]
    return "PackedVector3Array(" + ", ".join(numbers) + ")"


def main():
    groups = {key: Faces() for key in ("tread", "frame", "rail", "stone", "collision")}
    placement = TimberPlacement((-3.30, -6.0), (1.0, 0.0), 0.32)
    append_return_stair(placement, 3.16, groups, groups["collision"])
    append_ground_approach(placement, 0.32, 0.90, groups["stone"], groups["collision"])
    rows = [f'"{name}": {serialize(mesh.triangles)}' for name, mesh in groups.items()]
    ASSET.parent.mkdir(parents=True, exist_ok=True)
    ASSET.write_text('[gd_resource type="JSON" format=3]\n\n[resource]\ndata = {\n'
                     + ",\n".join(rows) + '\n}\n', encoding="utf-8", newline="\n")
    print(f"{ASSET}: {sum(len(mesh.triangles) // 3 for mesh in groups.values())} triangles")


if __name__ == "__main__":
    main()
