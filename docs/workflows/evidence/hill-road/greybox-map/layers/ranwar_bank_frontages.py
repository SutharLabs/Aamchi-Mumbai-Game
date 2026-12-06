"""Small, reversible bank lobbies on the confirmed Ranwar host façades.

The door and room dimensions are gameplay reconstructions. Each opening removes
only the surrounding shell within its oriented doorway, leaving all other faces.
"""

import json
from math import hypot
from pathlib import Path

from L2_facades import Bucket, Frame, M
from bandra_studio import write_sign


PLAN = Path(__file__).resolve().parents[6] / "prototype/world/areas/ranwar_v1/bank-frontages.json"
DOOR_EXTERIOR = 0.45
DOOR_INTERIOR = 0.60
ATM_OFFSET = 2.45
ATM_WIDTH = 1.45


def read_bank_frontages():
    config = json.loads(PLAN.read_text(encoding="utf-8"))
    branches = config["branches"]
    if config["schema"] != 1 or len({site["id"] for site in branches}) != len(branches):
        raise ValueError("Expected unique bank frontages in schema 1")
    return branches


def bank_frame(site, offset=0.0):
    nx, nz = site["normal"]
    length = hypot(nx, nz)
    normal = nx / length, nz / length
    tangent = -normal[1], normal[0]
    center = tuple(x + offset * t for x, t in zip(site["xz"], tangent))
    return Frame(center, tangent, normal)


def _cut_box(obj, center, axes, spans):
    import bmesh
    import numpy as np
    from mathutils import Vector

    minimum, maximum = (np.asarray(values) for values in zip(*spans))
    world = obj.matrix_world
    bounds = np.array([tuple(world @ Vector(corner)) for corner in obj.bound_box])
    local = (bounds - center) @ axes
    if (local.min(axis=0) > maximum).any() or (local.max(axis=0) < minimum).any():
        return 0
    mesh = bmesh.new()
    removed = []
    try:
        mesh.from_mesh(obj.data)
        inverse = world.inverted()
        transpose = world.to_3x3().transposed()

        def nearby_faces():
            hits = []
            for face in mesh.faces:
                verts = np.array([tuple(world @ v.co) for v in face.verts])
                locations = (verts - center) @ axes
                if (locations.min(axis=0) <= maximum + 0.001).all() and (locations.max(axis=0) >= minimum - 0.001).all():
                    hits.append(face)
            return hits

        faces = nearby_faces()
        if not faces:
            return 0
        for axis, (lo, hi) in enumerate(spans):
            direction = axes[:, axis]
            for plane in (lo, hi):
                geometry = {*faces, *(edge for face in faces for edge in face.edges),
                            *(vertex for face in faces for vertex in face.verts)}
                bmesh.ops.bisect_plane(mesh, geom=list(geometry), dist=0.00001,
                                      plane_co=inverse @ Vector(center + plane * direction),
                                      plane_no=(transpose @ Vector(direction)).normalized())
                faces = nearby_faces()
        for face in faces:
            position = (np.asarray(tuple(world @ face.calc_center_median())) - center) @ axes
            if (position > minimum - 0.0001).all() and (position < maximum + 0.0001).all():
                removed.append(face)
        if removed:
            bmesh.ops.delete(mesh, geom=removed, context="FACES_ONLY")
            # Authoring layer may share linked copies. Change this local object only.
            obj.data = obj.data.copy()
            mesh.to_mesh(obj.data)
            obj.data.update()
    finally:
        mesh.free()
    return len(removed)


def _lobby_mesh(collection, site, frame, width, depth, atm_room=False):
    floor, height = site["floor"], site["height"]
    alcove = width * 0.5
    outer = alcove + (0.13 if atm_room else 0.34)
    finish = {
        "walls": ((0.70, 0.68, 0.61), 0.82),
        "floor": ((0.48, 0.47, 0.43), 0.55),
        "reveal": ((0.32, 0.34, 0.37), 0.63),
        "plinth": ((0.63, 0.64, 0.61), 0.66),
        "brand": (site["accent"], 0.57),
        "type": ((0.93, 0.93, 0.88), 0.68),
        "counter": ((0.37, 0.29, 0.23), 0.74),
    }
    buckets = {key: Bucket(f"Bank_{site['id']}_{'atm_' if atm_room else ''}{key}",
                           M(f"bank_{site['id']}_{key}", color, roughness))
               for key, (color, roughness) in finish.items()}
    wall, tile, steel = (buckets[key] for key in ("walls", "floor", "reveal"))
    frame.box(tile, -outer, outer, floor - 0.045, floor, -depth, 0.04, "FLRTBK")
    for a in (-outer, outer - 0.095):
        frame.box(wall, a, a + 0.095, floor, floor + height, -depth, 0.005, "FLRTBK")
    frame.box(wall, -outer, outer, floor, floor + height, -depth, -depth + 0.10, "FLRTBK")
    frame.box(wall, -outer, outer, floor + height, floor + height + 0.045, -depth, 0.01, "FLRTBK")
    for a in (-alcove - 0.09, alcove):
        frame.box(steel, a, a + 0.09, floor, floor + height + 0.08, -0.085, 0.076, "FLRTBK")
    frame.box(steel, -alcove - 0.09, alcove + 0.09, floor + height,
              floor + height + 0.14, -0.105, 0.147, "FLRTBK")
    if atm_room or not site.get("existing_fascia"):
        frame.box(buckets["brand"], -outer, outer, floor + height + 0.13,
                  floor + height + 0.53, -0.005, 0.112, "FLRTBK")
        write_sign(frame, buckets["type"], "AXIS BANK ATM" if atm_room else site["name"].upper(),
                   0.0, floor + height + 0.24, 0.122, width, 0.17)
    if not atm_room:
        counter = buckets["counter"]
        frame.box(counter, -outer + 0.19, outer - 0.19, floor, floor + 0.92, -depth + 0.14, -depth + 0.73, "FLRTBK")
        frame.box(buckets["plinth"], -outer + 0.14, outer - 0.14, floor + 0.90,
                  floor + 0.98, -depth + 0.13, -depth + 0.78, "FLRTBK")
        frame.box(buckets["brand"], -outer + 0.34, outer - 0.34, floor + 1.24,
                  floor + 1.67, -depth + 0.10, -depth + 0.115, "FLRTBK")
        write_sign(frame, buckets["type"], "CUSTOMER SERVICE", 0.0, floor + 1.36,
                   -depth + 0.122, width * 0.78, 0.112)
    result = []
    for key, bucket in buckets.items():
        if bucket.f:
            obj = bucket.build(collection)
            obj["bank_frontage"] = key in {"walls", "floor", "reveal", "counter", "plinth"}
            result.append(obj)
    return result


def build_bank_frontages(originals, collection, source_section):
    import bpy
    import numpy as np

    bpy.context.view_layer.update()
    candidates = [obj for obj in originals if obj.type == "MESH" and not obj.get("superseded_by")
                  and source_section(obj) in {"architecture", "near", "far", "props"}]
    result = []
    for site in read_bank_frontages():
        rooms = [(bank_frame(site), site["width"], site["depth"], False)]
        if site.get("atm") == "separate":
            rooms.append((bank_frame(site, ATM_OFFSET), ATM_WIDTH, 1.62, True))
        for frame, width, depth, atm_room in rooms:
            center = np.asarray(frame.p(0.0, site["floor"], 0.0))
            axes = np.column_stack((frame.tb, frame.nb, (0.0, 0.0, 1.0)))
            spans = ((-width * 0.5, width * 0.5), (-DOOR_INTERIOR, DOOR_EXTERIOR), (-0.20, site["height"]))
            faces = sum(_cut_box(obj, center, axes, spans) for obj in candidates)
            if not faces:
                raise ValueError(f"Bank aperture did not meet a mapped façade at {site['id']}")
            result.extend(_lobby_mesh(collection, site, frame, width, depth, atm_room))
            print(f"BANK_OPENING {site['id']} {'ATM' if atm_room else 'branch'} removed {faces} wall faces")
    return result
