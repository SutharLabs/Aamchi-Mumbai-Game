"""Keep the Deja Vu footprint clear of the mapped Nagrana passage."""

import math

import bmesh
import bpy
import numpy as np

from common import V, obj_from_bm
from L2_facades import Bucket, Frame, bay_centres, planar_uv, society_door, window


WAY_ID = 1227731049
HEIGHT = 15.2
PARAPET = 0.9

# Largest polygon of the surveyed footprint after subtracting the mapped Nagrana
# centreline with a 1.5 m mitred buffer on each side. Coordinates are game X/Z.
REPLACEMENT_FOOTPRINT = (
    (57.940, -173.220), (56.096, -163.405), (47.126, -166.958),
    (37.451, -173.330), (31.239, -179.511), (28.499, -180.653),
    (29.400, -185.470), (37.560, -183.940), (38.080, -186.730),
    (45.520, -185.340), (43.740, -175.870),
)
DOOR_EDGE = 3
DOOR_ALONG = 4.298
ACCESS_POINT = (34.40, -176.36)
ACCESS_HEADING = 135.1

# This is the discarded side of the original footprint. L2 facade geometry is
# baked by tile and material, so mask geometry attached to these edges only.
OBSOLETE_FRONTAGE = (
    (28.499, -180.653), (27.95, -177.72), (33.32, -176.71), (32.65, -173.14),
    (36.05, -172.50), (36.71, -170.08), (40.43, -169.39), (40.11, -167.73),
    (42.33, -167.32), (41.96, -165.41), (55.98, -162.79), (56.096, -163.405),
)


def obsolete_facade_mask(vertices_xz):
    """Find baked door, window, and canopy triangles on the original frontage."""
    center = vertices_xz.mean(axis=1)
    in_site = np.flatnonzero(
        (center[:, 0] >= 26.0) & (center[:, 0] <= 58.0)
        & (center[:, 1] >= -183.0) & (center[:, 1] <= -161.0)
    )
    result = np.zeros(len(vertices_xz), dtype=bool)
    points = center[in_site]
    for start, end in zip(OBSOLETE_FRONTAGE, OBSOLETE_FRONTAGE[1:]):
        delta = np.subtract(end, start)
        length = np.linalg.norm(delta)
        tangent = delta / length
        normal = np.array((-tangent[1], tangent[0]))
        along = (points - start) @ tangent
        outward = (points - start) @ normal
        result[in_site[(along >= 0.0) & (along <= length) & (outward >= -0.05) & (outward <= 1.45)]] = True
    return result


def _closed_shell(original, collection):
    source_materials = tuple(original.data.materials)
    if len(source_materials) != 2 or any(material is None for material in source_materials):
        raise ValueError("Deja Vu lacks its reviewed wall and roof materials")

    mesh = bmesh.new()
    bottom = [mesh.verts.new(V(x, z)) for x, z in REPLACEMENT_FOOTPRINT]
    upper = [mesh.verts.new(V(x, z, HEIGHT)) for x, z in REPLACEMENT_FOOTPRINT]
    mesh.faces.new(bottom)
    for index in range(len(bottom)):
        after = (index + 1) % len(bottom)
        mesh.faces.new((bottom[index], upper[index], upper[after], bottom[after]))
    top = mesh.faces.new(tuple(reversed(upper)))
    bmesh.ops.recalc_face_normals(mesh, faces=list(mesh.faces))
    bmesh.ops.inset_region(mesh, faces=[top], thickness=0.25, use_even_offset=True)
    for vertex in top.verts:
        vertex.co.z -= PARAPET
    bmesh.ops.recalc_face_normals(mesh, faces=list(mesh.faces))
    for face in mesh.faces:
        face.material_index = int(face.normal.z > 0.7)
    if any(not edge.is_manifold for edge in mesh.edges):
        mesh.free()
        raise ValueError("The corrected Deja Vu shell must enclose a single volume")

    shell = obj_from_bm(mesh, "V1_DejaVu", collection, source_materials)
    for key in ("osm_way", "type", "height_m", "in_game"):
        shell[key] = original[key]
    planar_uv(shell, {0: 3.0, 1: 10.0})
    return shell


def _passage_facades(collection):
    materials = {
        "glass": "mat_L2_glass",
        "frame": "mat_L2_wall_off_white",
        "chajja": "mat_L2_concrete_light",
        "iron": "mat_L2_iron",
        "door": "mat_L2_door_timber",
        "lod": "mat_L2_facade_lod1_card",
    }
    buckets = {kind: Bucket(f"V1_DejaVu_{kind}", bpy.data.materials[material]) for kind, material in materials.items()}

    # Reuse the existing five-storey T4 treatment along the new passage face.
    for index in range(1, 5):
        start, end = REPLACEMENT_FOOTPRINT[index:index + 2]
        dx, dz = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dz)
        tangent = (dx / length, dz / length)
        normal = (tangent[1], -tangent[0])
        frame = Frame(start, tangent, normal)
        centers, _ = bay_centres(length, 3.0)
        for floor in range(5):
            for along in centers:
                if floor == 0 and index == DOOR_EDGE and abs(along - DOOR_ALONG) < 1.75:
                    continue
                window(frame, buckets, along, 1.1, floor * 2.93 + 0.85, 1.35, floor > 0, floor == 0, False, False, "T4")
        if index == DOOR_EDGE:
            society_door(frame, buckets, DOOR_ALONG, HEIGHT, canopy=False, steps=1)

    result = []
    for kind, bucket in buckets.items():
        obj = bucket.build(collection)
        obj.name = f"V1_DejaVu_{kind}"
        obj["lod"] = 1 if kind == "lod" else 0
        result.append(obj)
    return result


def build_replacement(original, collection):
    """Build the closed replacement shell and street-facing near/far details."""
    if original.get("osm_way") != WAY_ID:
        raise ValueError("Only the Deja Vu mesh may be replaced for the Nagrana passage")
    return [_closed_shell(original, collection), *_passage_facades(collection)]
