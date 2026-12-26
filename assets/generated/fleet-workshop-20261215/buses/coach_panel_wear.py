"""Localized press-panel shape corrections for the BEST workshop copies."""
from dataclasses import dataclass
import math

import bmesh
from mathutils import Vector


@dataclass(frozen=True)
class PanelDent:
    material_suffix: tuple[str, ...]
    outward_sign: float
    plane_x: float
    center_y: float
    center_z: float
    radius_y: float
    radius_z: float
    depth: float


# Areas of deformation are taken from the photos, with conservative depth inferred
# from reflected highlights. Each field is zero outside the indicated steel panel.
SINGLE_DECKER = {
    "front apron off-centre press": PanelDent(("_22",), 1, 4.526, -.49, .546, .25, .054, .011),
    "rear lower skin shallow knock": PanelDent(("_05", "_21"), -1, -4.506, .64, .710, .16, .085, .0045),
}


def dent_profile(dent, y, z):
    radius_sq = ((y - dent.center_y) / dent.radius_y) ** 2 + ((z - dent.center_z) / dent.radius_z) ** 2
    if radius_sq >= 1:
        return 0.0
    return dent.depth * (1 - radius_sq) ** 2 * (1 - .14 * math.sqrt(radius_sq))


def apply_dent(objects, dent):
    scanned = 0
    displaced = 0
    deepest = 0
    for obj in objects:
        if obj.type != "MESH":
            continue
        slots = [i for i, slot in enumerate(obj.material_slots)
                 if slot.material and slot.material.name.split(".")[0].endswith(dent.material_suffix)]
        if not slots:
            continue
        assert obj.data.users == 1
        world = obj.matrix_world.copy()
        local = world.inverted_safe()
        normal_space = world.to_3x3()
        mesh = bmesh.new()
        mesh.from_mesh(obj.data)
        candidates = []
        for face in mesh.faces:
            if face.material_index not in slots or dent.outward_sign * (normal_space @ face.normal).normalized().x < .90:
                continue
            vertices = [world @ vertex.co for vertex in face.verts]
            if max(abs(point.x - dent.plane_x) for point in vertices) > .016:
                continue
            ys = [point.y for point in vertices]
            zs = [point.z for point in vertices]
            if (min(ys) <= dent.center_y + dent.radius_y and max(ys) >= dent.center_y - dent.radius_y
                    and min(zs) <= dent.center_z + dent.radius_z and max(zs) >= dent.center_z - dent.radius_z):
                candidates.append(face)
        if not candidates:
            mesh.free()
            continue
        scanned += len(candidates)
        selected = list({edge for face in candidates for edge in face.edges})
        bmesh.ops.subdivide_edges(mesh, edges=selected, cuts=28, use_grid_fill=True)
        mesh.normal_update()
        for v in mesh.verts:
            point = world @ v.co
            if abs(point.x - dent.plane_x) > .014:
                continue
            incident = [face for face in v.link_faces if face.material_index in slots
                        and dent.outward_sign * (normal_space @ face.normal).normalized().x > .86]
            if not incident:
                continue
            distance = dent_profile(dent, point.y, point.z)
            if distance <= .00002:
                continue
            v.co = local @ (point - Vector((dent.outward_sign * distance, 0, 0)))
            displaced += 1
            deepest = max(deepest, distance)
            for face in incident:
                face.smooth = True
        mesh.normal_update()
        mesh.to_mesh(obj.data)
        mesh.free()
        obj.data.update()
    return {"source_faces": scanned, "displaced_vertices": displaced, "maximum_depth_mm": round(deepest * 1000, 2)}
