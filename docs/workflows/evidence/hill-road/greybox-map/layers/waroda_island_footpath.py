"""Re-form the tiled Chapel–Waroda island edge around the cage and hut."""

from copy import deepcopy

import numpy as np
from shapely import constrained_delaunay_triangles, get_parts, orient_polygons
from shapely.geometry import LineString, Polygon, box

from chapel_junction_lane_houses import LANE, WIDTH
from waroda_crossing_grade import (CHAPEL_FOOTPATH_GRADE, PAVEMENT, ROAD_GRADE, TARGETS,
                                   WIDTH_REFERENCE_AXIS, _chapel_raised_ground, append_attribute,
                                   counterclockwise, emit_faces, read_attribute, split_at_verge,
                                   triangle_fan)
from waroda_shop_alignment import CURB_END_Z, WARODA_ALONG, curb_edge_at


SITE = box(157.28, -471.56, 160.72, -464.25)
REGRADE_MATERIALS = PAVEMENT | {"mat_L1_concrete"}
ATTRIBUTES = [("POSITION", "VEC3", 3), ("NORMAL", "VEC3", 3), ("TEXCOORD_0", "VEC2", 2)]


def cubic_arc(controls, count):
    a, b, c, d = np.asarray(controls)
    for t in np.linspace(0.0, 1.0, count, endpoint=False):
        s = 1.0 - t
        yield s**3 * a + 3 * s**2 * t * b + 3 * s * t**2 * c + t**3 * d


def island_outline():
    waroda = LineString(WIDTH_REFERENCE_AXIS).buffer(3.0, cap_style="flat")
    chapel = LineString(LANE).buffer(WIDTH * .5, cap_style="flat")
    roads = waroda.union(chapel)
    # The traced arc wraps the original enclosure, then runs tangent to the
    # storefront aprons. Keep the protected lane-side edge at the rear.
    tangent = np.asarray(curb_edge_at(-469.40))
    join = (157.505, -470.21)
    nose = cubic_arc(((158.96, -470.71), (158.57, -471.27), (157.486, -470.84), join), 24)
    lead = cubic_arc((join, (157.514, -469.938), tangent - .275 * np.asarray(WARODA_ALONG), tangent), 14)
    outline = (*nose, *lead, tangent, curb_edge_at(CURB_END_Z), (159.08, -464.79),
               (160.34, -465.64), (160.94, -466.27), (161.21, -467.03),
               (160.59, -469.02), (159.42, -470.51), (159.08, -470.73))
    rounded = Polygon(outline)
    return rounded.difference(roads.buffer(.020)).intersection(SITE), roads


def top_faces(plan, height):
    for part in get_parts(plan):
        if part.geom_type != "Polygon" or part.area < .00005:
            continue
        for triangle in constrained_delaunay_triangles(part).geoms:
            xz = np.asarray(triangle.exterior.coords[:3])
            face = np.column_stack((xz[:, 0], np.full(3, height), xz[:, 1]))
            if np.cross(face[1] - face[0], face[2] - face[0])[1] < 0:
                face = face[::-1]
            yield face


def curb_faces(plan, existing):
    # Where the splice meets the original paving, both slab tops are at the same level.
    retained = existing.buffer(.009).intersection(SITE.boundary.buffer(.009))
    for part in get_parts(orient_polygons(plan)):
        if part.geom_type != "Polygon":
            continue
        for ring in (part.exterior, *part.interiors):
            for edge in get_parts(LineString(ring.coords).difference(retained)):
                if edge.geom_type != "LineString":
                    continue
                for a, b in zip(edge.coords, edge.coords[1:]):
                    if np.linalg.norm(np.subtract(a, b)) < .001:
                        continue
                    low_a, low_b = (a[0], ROAD_GRADE, a[1]), (b[0], ROAD_GRADE, b[1])
                    high_a, high_b = (a[0], CHAPEL_FOOTPATH_GRADE, a[1]), (b[0], CHAPEL_FOOTPATH_GRADE, b[1])
                    yield np.asarray((low_b, low_a, high_a))
                    yield np.asarray((low_b, high_a, high_b))


def clear_old_paving(document, data, arena, node, collision):
    """Clip the old low paving faces to the splice bounds, retaining their outer vertices and UVs."""
    cut = counterclockwise(np.array(SITE.exterior.coords[:-1]))
    low, high = cut.min(axis=0), cut.max(axis=0)
    origin = np.asarray(node["translation"])
    mesh = document["meshes"][node["mesh"]]
    result, removed = [], 0
    for part in mesh["primitives"]:
        material = document["materials"][part["material"]]["name"] if "material" in part else ""
        if not collision and material not in REGRADE_MATERIALS:
            result.append(part)
            continue
        indices = read_attribute(document, data, part["indices"]).reshape(-1, 3)
        key_order = ["POSITION", *(key for key in part["attributes"] if key != "POSITION")]
        values = [read_attribute(document, data, part["attributes"][key]) for key in key_order]
        vertices = values[0][indices] + origin
        lo, hi = vertices.min(axis=1), vertices.max(axis=1)
        hits = ((hi[:, [0, 2]] >= low) & (lo[:, [0, 2]] <= high)).all(axis=1)
        hits &= (lo[:, 1] >= -.025) & (hi[:, 1] > .092) & (hi[:, 1] <= .154)
        if not hits.any():
            result.append(part)
            continue
        fields = [(key, document["accessors"][part["attributes"][key]]["type"], value.shape[1])
                  for key, value in zip(key_order, values, strict=True)]
        retained, keep = [], np.ones(len(indices), dtype=bool)
        for i in np.flatnonzero(hits):
            face = np.column_stack((vertices[i], *(value[indices[i]] for value in values[1:])))
            inside, tail = split_at_verge(face, cut)
            if inside is None:
                continue
            keep[i] = False
            for polygon in tail:
                polygon[:, :3] -= origin
                retained.extend(triangle_fan(polygon))
        removed += int((~keep).sum())
        if keep.all():
            result.append(part)
            continue
        if keep.any():
            packet = deepcopy(part)
            packet["indices"] = append_attribute(document, arena, indices[keep].astype("<u4").reshape(-1, 1),
                                                  5125, "SCALAR", 34963, True)
            result.append(packet)
        packet = emit_faces(document, arena, part, retained, fields)
        if packet:
            result.append(packet)
    mesh["primitives"] = result
    return removed


def apply_curved_footpath(document, arena):
    """Replace the island surface in the reviewed patch and match its solid curb."""
    existing, texture = _chapel_raised_ground(document, arena, SITE)
    if texture is None or existing.is_empty:
        raise ValueError("The existing Chapel island paving is missing.")
    plan, roads = island_outline()
    # Retain the forecourt connection farther inside the island.
    inner = existing.intersection(box(159.78, -468.94, 161.0, -465.58))
    plan = plan.union(inner).difference(roads.buffer(.020))
    if not plan.is_valid or plan.intersection(roads).area > 1e-6:
        raise ValueError("The Chapel island curb enters a protected lane.")
    old_margin = existing.difference(plan)
    new_faces = (
        (list(top_faces(plan, CHAPEL_FOOTPATH_GRADE)), "mat_L1_pavers"),
        (list(curb_faces(plan, existing)), "mat_L1_concrete"),
        (list(top_faces(old_margin, ROAD_GRADE)), "mat_L1_asphalt_lane"),
    )
    materials = {mat["name"]: i for i, mat in enumerate(document["materials"])}
    changed = {}
    source = bytes(arena)
    for node in document["nodes"]:
        name = node["name"]
        if name not in TARGETS:
            continue
        collision = name.endswith("_collision")
        retired = clear_old_paving(document, source, arena, node, collision)
        if not retired:
            raise ValueError(f"Could not identify the old paving in {name}")
        origin = np.asarray(node["translation"])
        mesh = document["meshes"][node["mesh"]]
        for faces, finish in new_faces:
            if not faces:
                continue
            data_fields = []
            for face in faces:
                if collision:
                    data_fields.append(face - origin)
                    continue
                normal = np.cross(face[1] - face[0], face[2] - face[0])
                normal /= np.linalg.norm(normal)
                xz = face[:, [0, 2]]
                if finish == "mat_L1_concrete":
                    uv = np.column_stack(((xz - xz[0]) @ np.array((normal[2], -normal[0])), face[:, 1]))
                elif finish == "mat_L1_pavers":
                    uv = np.column_stack((xz, np.ones(3))) @ texture
                else:
                    uv = xz * .25
                data_fields.append(np.column_stack((face - origin, np.tile(normal, (3, 1)), uv)))
            fields = [("POSITION", "VEC3", 3)] if collision else ATTRIBUTES
            mesh["primitives"].append(emit_faces(document, arena, {}, data_fields, fields,
                                                 None if collision else materials[finish]))
        changed[name] = {"retired_faces": retired, "added_faces": sum(len(faces) for faces, _ in new_faces)}
    return {"sections": changed, "area_m2": round(plan.area, 3), "minimum_road_clearance_m": round(plan.distance(roads), 3),
            "outline_wkt": plan.simplify(.006, preserve_topology=True).wkt}
