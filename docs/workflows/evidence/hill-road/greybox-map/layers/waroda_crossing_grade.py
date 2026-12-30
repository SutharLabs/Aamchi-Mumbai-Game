"""Fit the flush shoulders and visible travel surface of the Waroda crossing approach."""

from copy import deepcopy

import numpy as np


# Keep the raised cross island and Tony apron on the east side of Waroda Road.
# This polygon follows the visible opposite shoulder and stops short of the pharmacy stairs.
WEST_VERGE = np.array(((146.45, -471.225), (153.06, -474.45), (153.28, -471.05),
                      (150.99, -454.60), (148.0, -454.50), (146.80, -462.15)))
ROAD_GRADE = 0.030
PAVEMENT = {"mat_L1_pavers", "mat_L1_kerb"}
ROAD_SURFACE = {"mat_L1_asphalt", "mat_L1_asphalt_lane"}
# Bounds of the original modeled triangular nose in front of the Holy Cross.
CHAPEL_TIP_X = (158.12, 159.65)
CHAPEL_TIP_Z = (-471.64, -470.46)
CHAPEL_TIP_BEVEL = 0.055
GENERIC_DIVIDER = "mat_V1_mat_road_paint_white"
TARGETS = {"V1_Tile_1_-5_ground", "V1_Tile_1_-5_collision"}
WARODA_TRAVEL_WIDTH_M = 5.25
WIDTH_REFERENCE_AXIS = np.array(((155.78, -476.95), (152.80, -461.10), (151.98, -452.65),
                                 (151.53, -447.89), (153.57, -428.66)))
# Keep the four-way mouth wider and merge into the stock path at the end of the views.
TRAVEL_WIDTH_PROFILE = ((6.0, 6.0), (9.0, WARODA_TRAVEL_WIDTH_M),
                        (30.0, WARODA_TRAVEL_WIDTH_M), (35.0, 6.0))
# The generic road-paint kit used the old Waroda Road east keep-out chord.
# Follow that narrow footprint for the photo-reviewed stretch only.
LEGACY_DIVIDER_CHORD = np.array(((155.6672, -477.45566), (153.55084, -429.21695)))
DIVIDER_RETIREMENT_STATIONS = (6.0, 38.9)


def counterclockwise(ring):
    signed = np.sum(ring[:, 0] * np.roll(ring[:, 1], -1) - np.roll(ring[:, 0], -1) * ring[:, 1])
    return ring[::-1] if signed < 0 else ring


def travel_shoulder_rings():
    """Return narrow flush strips between the fitted lane and its earlier edges."""
    arms = np.diff(WIDTH_REFERENCE_AXIS, axis=0)
    lengths = np.linalg.norm(arms, axis=1)
    stations = np.concatenate(([0.0], np.cumsum(lengths)))
    directions = arms / lengths[:, None]
    normals = directions[:, ::-1] * (-1.0, 1.0)
    profile_at, widths = zip(*TRAVEL_WIDTH_PROFILE, strict=True)
    breaks = sorted({*profile_at, *(s for s in stations if profile_at[0] < s < profile_at[-1])})
    edges = []
    for station, width in zip(breaks, np.interp(breaks, profile_at, widths), strict=True):
        segment = np.searchsorted(stations, station, side="right") - 1
        center = WIDTH_REFERENCE_AXIS[segment] + directions[segment] * (station - stations[segment])
        normal = normals[segment]
        if station == stations[segment] and segment:
            miter = normal + normals[segment - 1]
            normal = miter / (miter @ normal)
        edges.append((center, normal * (width / 2), normal * 3.05))
    return [counterclockwise(np.array((a + sign * outer_a, b + sign * outer_b,
                                        b + sign * inner_b, a + sign * inner_a)))
            for (a, inner_a, outer_a), (b, inner_b, outer_b) in zip(edges, edges[1:])
            for sign in (-1.0, 1.0)]


def legacy_divider_ring():
    origin, end = LEGACY_DIVIDER_CHORD
    axis = end - origin
    axis /= np.linalg.norm(axis)
    normal = np.asarray((-axis[1], axis[0])) * 0.145
    start, end = (origin + station * axis for station in DIVIDER_RETIREMENT_STATIONS)
    return counterclockwise(np.array((start - normal, end - normal, end + normal, start + normal)))


def read_attribute(document, data, index):
    accessor = document["accessors"][index]
    view = document["bufferViews"][accessor["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[accessor["type"]]
    dtype = np.dtype({5123: "<u2", 5125: "<u4", 5126: "<f4"}[accessor["componentType"]])
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", width * dtype.itemsize)
    return np.ndarray((accessor["count"], width), dtype=dtype, buffer=data, offset=offset,
                      strides=(stride, dtype.itemsize))


def append_attribute(document, data, values, component, shape, target, bounds=False):
    data.extend(b"\0" * (-len(data) % 4))
    view = len(document["bufferViews"])
    document["bufferViews"].append({"buffer": 0, "byteOffset": len(data), "byteLength": values.nbytes, "target": target})
    data.extend(values.tobytes())
    accessor = {"bufferView": view, "componentType": component, "count": len(values), "type": shape}
    if bounds:
        accessor.update(min=values.min(axis=0).tolist(), max=values.max(axis=0).tolist())
    document["accessors"].append(accessor)
    return len(document["accessors"]) - 1


def split_polygon(vertices, start, end):
    """Split a convex polygon against a plan edge, interpolating all vertex attributes."""
    inside, outside = [], []
    vector = end - start
    offsets = vertices[:, [0, 2]] - start
    distances = vector[0] * offsets[:, 1] - vector[1] * offsets[:, 0]
    for i, point in enumerate(vertices):
        before, after = distances[i - 1], distances[i]
        if (before >= -1e-8) != (after >= -1e-8):
            vertex = vertices[i - 1] + (point - vertices[i - 1]) * before / (before - after)
            inside.append(vertex)
            outside.append(vertex)
        (inside if after >= -1e-8 else outside).append(point)
    return np.asarray(inside), np.asarray(outside)


def split_at_verge(triangle, ring):
    outside = []
    inside = triangle
    for start, end in zip(ring, np.roll(ring, -1, axis=0), strict=True):
        inside, tail = split_polygon(inside, start, end)
        if len(inside) < 3:
            return None, [triangle]
        if len(tail) >= 3:
            outside.append(tail)
    return inside, outside


def split_at_shoulders(triangle, rings):
    retained, shoulders = [triangle], []
    for ring in rings:
        remainder = []
        for piece in retained:
            inside, outside = split_at_verge(piece, ring)
            if inside is not None:
                shoulders.append(inside)
            remainder.extend(outside)
        retained = remainder
    return shoulders, retained


def triangle_fan(polygon):
    for i in range(1, len(polygon) - 1):
        face = polygon[[0, i, i + 1]]
        if np.linalg.norm(np.cross(face[1, :3] - face[0, :3], face[2, :3] - face[0, :3])) > 1e-8:
            yield face


def emit_faces(document, arena, primitive, faces, attributes, material=None):
    if not faces:
        return None
    vertices = np.asarray(faces, dtype="<f4").reshape(-1, faces[0].shape[-1])
    packet = deepcopy(primitive)
    packet["indices"] = append_attribute(document, arena, np.arange(len(vertices), dtype="<u4").reshape(-1, 1),
                                         5125, "SCALAR", 34963, True)
    packet["attributes"] = {}
    offset = 0
    for name, shape, width in attributes:
        values = vertices[:, offset:offset + width].copy()
        packet["attributes"][name] = append_attribute(document, arena, values, 5126, shape, 34962, name == "POSITION")
        offset += width
    if material is not None:
        packet["material"] = material
    return packet


def apply_waroda_crossing_grade(document, data, arena):
    """Lower the west apron, and dress the narrow shared travel band and flush verges."""
    from shapely.geometry import MultiPoint

    ring = counterclockwise(np.asarray(MultiPoint(WEST_VERGE).convex_hull.exterior.coords[:-1]))
    shoulder_rings = travel_shoulder_rings()
    divider_rings = (legacy_divider_ring(),)
    material_names = {m["name"]: i for i, m in enumerate(document["materials"])}
    concrete = material_names["mat_L1_concrete"]
    changes = {}
    for node in document["nodes"]:
        name = node["name"]
        if name not in TARGETS:
            continue
        origin = np.asarray(node["translation"])
        collision = name.endswith("_collision")
        mesh = document["meshes"][node["mesh"]]
        revised = []
        affected = 0
        for primitive in mesh["primitives"]:
            material = document["materials"][primitive["material"]]["name"] if "material" in primitive else ""
            regrade = collision or material in PAVEMENT
            retire_paint = not collision and material == GENERIC_DIVIDER
            if not (regrade or retire_paint or material in ROAD_SURFACE):
                revised.append(primitive)
                continue
            indices = read_attribute(document, data, primitive["indices"]).reshape(-1, 3)
            vertices = read_attribute(document, data, primitive["attributes"]["POSITION"])
            tris = vertices[indices] + origin
            lo, hi = tris.min(axis=1), tris.max(axis=1)
            if regrade:
                rings, (lower, upper) = (ring,), (0.070, 0.152)
            elif retire_paint:
                rings, (lower, upper) = divider_rings, (0.027, 0.047)
            else:
                rings, (lower, upper) = shoulder_rings, (-0.025, 0.069)
            selected = np.zeros(len(tris), dtype=bool)
            for section in rings:
                selected |= ((hi[:, [0, 2]] >= section.min(axis=0))
                             & (lo[:, [0, 2]] <= section.max(axis=0))).all(axis=1)
            selected &= (lo[:, 1] > -0.055) & (hi[:, 1] >= lower) & (hi[:, 1] <= upper)
            if not selected.any():
                revised.append(primitive)
                continue
            keys = ["POSITION", *[key for key in primitive["attributes"] if key != "POSITION"]]
            inputs = [read_attribute(document, data, primitive["attributes"][key]) for key in keys]
            fields = [(key, document["accessors"][primitive["attributes"][key]]["type"], item.shape[1])
                      for key, item in zip(keys, inputs, strict=True)]
            keep = np.ones(len(indices), dtype=bool)
            retained, graded = [], []
            for index in np.flatnonzero(selected):
                face = np.column_stack([values[indices[index]] for values in inputs]).astype(float)
                face[:, :3] += origin
                refitted, outside = split_at_shoulders(face, rings)
                if not refitted:
                    continue
                keep[index] = False
                affected += 1
                for polygon in outside:
                    polygon[:, :3] -= origin
                    retained.extend(triangle_fan(polygon))
                # The old kerb stops at the verge. The width strips leave the road height intact.
                if not retire_paint and material != "mat_L1_kerb":
                    for inside in refitted:
                        if regrade:
                            inside[:, 1] = ROAD_GRADE
                            if "NORMAL" in keys:
                                n = sum(item.shape[1] for item in inputs[:keys.index("NORMAL")])
                                inside[:, n:n + 3] = (0.0, 1.0, 0.0)
                        inside[:, :3] -= origin
                        graded.extend(triangle_fan(inside))
            if keep.all():
                revised.append(primitive)
                continue
            if keep.any():
                packet = deepcopy(primitive)
                available = indices[keep].astype("<u4").reshape(-1, 1)
                packet["indices"] = append_attribute(document, arena, available, 5125, "SCALAR", 34963, True)
                revised.append(packet)
            for faces, finish in ((retained, None), (graded, None if collision else concrete)):
                packet = emit_faces(document, arena, primitive, faces, fields, finish)
                if packet:
                    revised.append(packet)
        mesh["primitives"] = revised
        if affected:
            changes[name] = affected
    return changes


# Keep the original apex at the fork. The widening tapers along the Waroda
# shoulder and opens onto the freed forecourt beside the narrower shop.
CHAPEL_TRIANGLE_WIDEN = (
    ((158.428, -471.363), (157.99, -470.12), (158.02, -468.97),
     (158.53, -468.62), (158.59, -470.28)),
    ((158.56, -468.71), (158.57, -467.51), (158.76, -465.79),
     (159.72, -465.65), (160.55, -465.92), (161.04, -467.15),
     (160.14, -468.67)),
)
CHAPEL_FOOTPATH_GRADE = 0.149


def _chapel_raised_ground(document, data, extent):
    from shapely import union_all
    from shapely.geometry import Polygon

    node = next(item for item in document["nodes"] if item["name"] == "V1_Tile_1_-5_ground")
    origin = np.asarray(node["translation"])
    faces, texture_matrix = [], None
    lo_x, lo_z, hi_x, hi_z = extent.bounds
    for primitive in document["meshes"][node["mesh"]]["primitives"]:
        material = document["materials"][primitive["material"]]["name"] if "material" in primitive else ""
        indices = read_attribute(document, data, primitive["indices"]).reshape(-1, 3)
        vertices = read_attribute(document, data, primitive["attributes"]["POSITION"])
        triangles = vertices[indices] + origin
        lo, hi = triangles.min(axis=1), triangles.max(axis=1)
        local = ((hi[:, 0] > lo_x) & (lo[:, 0] < hi_x) & (hi[:, 2] > lo_z) & (lo[:, 2] < hi_z)
                 & (lo[:, 1] > .140) & (hi[:, 1] < .157))
        texture = primitive["attributes"].get("TEXCOORD_0")
        for index in np.flatnonzero(local):
            corners = triangles[index][:, [0, 2]]
            plan = Polygon(corners)
            if plan.area < 1e-7 or not plan.intersects(extent):
                continue
            faces.append(plan.intersection(extent))
            if texture_matrix is None and material == "mat_L1_pavers" and texture is not None:
                coords = read_attribute(document, data, texture)[indices[index]]
                texture_matrix = np.linalg.solve(np.column_stack((corners, np.ones(3))), coords)
    return union_all(faces, grid_size=.001), texture_matrix


def apply_chapel_triangle_footpath(document, data, arena, *, donor_document=None, donor_data=None):
    """Retain the triangular island and add raised paving only in the clear forecourt."""
    from shapely import constrained_delaunay_triangles, get_parts, orient_polygons, union_all
    from shapely.geometry import LineString, Polygon, box

    from chapel_junction_lane_houses import LANE, WIDTH

    study = box(157.75, -471.70, 161.25, -465.35)
    tip = box(CHAPEL_TIP_X[0], CHAPEL_TIP_Z[0], CHAPEL_TIP_X[1], CHAPEL_TIP_Z[1] + CHAPEL_TIP_BEVEL)
    existing, current_uv = _chapel_raised_ground(document, data, study)
    if donor_document is not None:
        original, donor_uv = _chapel_raised_ground(donor_document, donor_data, tip)
    else:
        original, donor_uv = existing.intersection(tip), current_uv
    if original.is_empty:
        raise ValueError("The untrimmed Chapel island geometry does not contain the triangular nose.")
    texture = donor_uv if donor_uv is not None else current_uv
    if texture is None:
        raise ValueError("No local paver UV frame is available.")
    # Keep the full six-metre nominal Waroda width, including the wide fork.
    waroda = LineString(WIDTH_REFERENCE_AXIS).buffer(3.00, cap_style="flat")
    chapel = LineString(LANE).buffer(WIDTH * .5, cap_style="flat")
    road = waroda.union(chapel)
    widened = union_all([original, *(Polygon(ring) for ring in CHAPEL_TRIANGLE_WIDEN)], grid_size=.001)
    addition = widened.difference(existing).difference(road.buffer(.025))
    parts = [item for item in get_parts(addition) if item.geom_type == "Polygon" and item.area > .001]
    if not parts:
        raise ValueError("The Chapel island widening has no unobstructed new paving.")
    addition = orient_polygons(union_all(parts, grid_size=.001))
    parts = list(get_parts(addition))
    if addition.intersection(road).area > 1e-6:
        raise ValueError("The widened Chapel paving overlaps a protected lane ribbon.")

    covered_edge = existing.buffer(.006)
    surface, curb = [], []
    for part in parts:
        for tri in constrained_delaunay_triangles(part).geoms:
            xz = np.asarray(tri.exterior.coords[:3])
            positions = np.column_stack((xz[:, 0], np.full(3, CHAPEL_FOOTPATH_GRADE), xz[:, 1]))
            if np.cross(positions[1] - positions[0], positions[2] - positions[0])[1] < 0:
                positions = positions[::-1]
            surface.append(positions)
        for ring in (part.exterior, *part.interiors):
            for start, end in zip(ring.coords, ring.coords[1:]):
                for edge in get_parts(LineString((start, end)).difference(covered_edge)):
                    if edge.length < .008:
                        continue
                    a, b = edge.coords[0], edge.coords[-1]
                    lo_a, lo_b = (a[0], ROAD_GRADE, a[1]), (b[0], ROAD_GRADE, b[1])
                    hi_a, hi_b = (a[0], CHAPEL_FOOTPATH_GRADE, a[1]), (b[0], CHAPEL_FOOTPATH_GRADE, b[1])
                    curb.extend([np.asarray((lo_b, lo_a, hi_a)), np.asarray((lo_b, hi_a, hi_b))])
    materials = {m["name"]: i for i, m in enumerate(document["materials"])}
    changes = {}
    for node in (item for item in document["nodes"] if item["name"] in TARGETS):
        collision = node["name"].endswith("_collision")
        origin = np.asarray(node["translation"])
        used = 0
        for faces, finish in ((surface, "mat_L1_pavers"), (curb, "mat_L1_concrete")):
            if not faces:
                continue
            if collision:
                data_fields = [face - origin for face in faces]
                attrib = [("POSITION", "VEC3", 3)]
                material = None
            else:
                data_fields = []
                for face in faces:
                    normal = np.cross(face[1] - face[0], face[2] - face[0])
                    normal /= np.linalg.norm(normal)
                    xz = face[:, [0, 2]]
                    if finish == "mat_L1_concrete":
                        uv = np.column_stack(((xz - xz[0]) @ np.array((normal[2], -normal[0])), face[:, 1]))
                    else:
                        uv = np.column_stack((xz, np.ones(3))) @ texture
                    data_fields.append(np.column_stack((face - origin, np.tile(normal, (3, 1)), uv)))
                attrib = [("POSITION", "VEC3", 3), ("NORMAL", "VEC3", 3), ("TEXCOORD_0", "VEC2", 2)]
                material = materials[finish]
            primitive = emit_faces(document, arena, {}, data_fields, attrib, material)
            document["meshes"][node["mesh"]]["primitives"].append(primitive)
            used += len(faces)
        changes[node["name"]] = used
    if set(changes) != TARGETS:
        raise ValueError(f"The Chapel footpath needs matching ground and collision tiles: {changes}")
    return dict(
        sections=changes,
        donor_triangle_area_m2=round(original.area, 4),
        restored_triangle_area_m2=round(addition.intersection(original).area, 4),
        widened_surface_area_m2=round(addition.difference(original).area, 4),
        added_ground_area_m2=round(addition.area, 4),
        road_overlap_area_m2=round(addition.intersection(road).area, 6),
        road_clearance_m=round(addition.distance(road), 4),
        footpath_grade_m=CHAPEL_FOOTPATH_GRADE,
        added_outline_wkt=addition.simplify(.008, preserve_topology=True).wkt,
    )


def apply_classic_frontage_grade(document, data, arena):
    """Bring the Chapel asphalt up to Classic Furnishing's entrance."""
    from chapel_junction_lane_houses import lane_frame
    from chapel_junction_lane_shops import CLASSIC_START, CLASSIC_END, ROW_SETBACK, ROW_START

    origin, along, outward = map(np.asarray, lane_frame(0, ROW_START, -1, ROW_SETBACK))
    # The inherited turn inlet reaches 1.94 m off the storefront.
    ring = counterclockwise(np.array([origin + station * along + depth * outward
                                     for station, depth in ((CLASSIC_START, -.026), (CLASSIC_END, -.026),
                                                            (CLASSIC_END, 1.99), (CLASSIC_START, 1.99))]))
    low, high = ring.min(axis=0), ring.max(axis=0)
    surface = np.column_stack((ring[:, 0], np.full(4, ROAD_GRADE - .001), ring[:, 1]))[::-1]
    asphalt = next(index for index, item in enumerate(document["materials"])
                   if item["name"] == "mat_L1_asphalt_lane")
    counts = {}
    for node in (item for item in document["nodes"] if item["name"] in TARGETS):
        solid = node["name"].endswith("_collision")
        tile_origin = np.asarray(node["translation"])
        mesh = document["meshes"][node["mesh"]]
        result, texture = [], None
        removed = 0
        for primitive in mesh["primitives"]:
            material = document["materials"][primitive["material"]]["name"] if "material" in primitive else ""
            if not solid and material not in PAVEMENT | ROAD_SURFACE | {"mat_L1_concrete"}:
                result.append(primitive)
                continue
            indices = read_attribute(document, data, primitive["indices"]).reshape(-1, 3)
            values = read_attribute(document, data, primitive["attributes"]["POSITION"])
            triangles = values[indices] + tile_origin
            lo, hi = triangles.min(axis=1), triangles.max(axis=1)
            selected = ((hi[:, [0, 2]] >= low) & (lo[:, [0, 2]] <= high)).all(axis=1)
            selected &= (lo[:, 1] > -.08) & (hi[:, 1] < .19)
            if not selected.any():
                result.append(primitive)
                continue
            attributes = ["POSITION", *[key for key in primitive["attributes"] if key != "POSITION"]]
            source = [read_attribute(document, data, primitive["attributes"][key]) for key in attributes]
            fields = [(key, document["accessors"][primitive["attributes"][key]]["type"], array.shape[1])
                      for key, array in zip(attributes, source, strict=True)]
            keep = np.ones(len(indices), dtype=bool)
            clipped = []
            for index in np.flatnonzero(selected):
                vertex_indices = indices[index]
                world = np.column_stack([array[vertex_indices] for array in source]).astype(float)
                world[:, :3] += tile_origin
                inside, outside = split_at_verge(world, ring)
                if inside is None or not list(triangle_fan(inside)):
                    continue
                if texture is None and material == "mat_L1_asphalt_lane" and "TEXCOORD_0" in attributes:
                    stencil = np.column_stack((world[:, [0, 2]], np.ones(3)))
                    if abs(np.linalg.det(stencil)) > 1e-7:
                        texture = np.linalg.solve(stencil, source[attributes.index("TEXCOORD_0")][vertex_indices])
                keep[index] = False
                removed += 1
                for piece in outside:
                    piece[:, :3] -= tile_origin
                    clipped.extend(triangle_fan(piece))
            if keep.all():
                result.append(primitive)
                continue
            if keep.any():
                packet = deepcopy(primitive)
                packet["indices"] = append_attribute(document, arena, indices[keep].astype("<u4").reshape(-1, 1),
                                                     5125, "SCALAR", 34963, True)
                result.append(packet)
            packet = emit_faces(document, arena, primitive, clipped, fields)
            if packet:
                result.append(packet)
        grade = list(triangle_fan(surface))
        fields = [("POSITION", "VEC3", 3)]
        if solid:
            surfaces = [face - tile_origin for face in grade]
        else:
            if texture is None:
                raise ValueError("No adjacent Chapel asphalt texture projection at Classic Furnishing.")
            fields.extend((("NORMAL", "VEC3", 3), ("TEXCOORD_0", "VEC2", 2)))
            surfaces = [
                np.column_stack((face - tile_origin, np.tile((0.0, 1.0, 0.0), (3, 1)),
                                 np.column_stack((face[:, [0, 2]], np.ones(3))) @ texture))
                for face in grade
            ]
        result.append(emit_faces(document, arena, {}, surfaces, fields, None if solid else asphalt))
        mesh["primitives"] = result
        counts[node["name"]] = removed
    return counts


def regrade_waroda_export(path):
    from compact_game_area import read_glb, write_compacted_glb
    from ranwar_road_continuity import apply_road_continuity
    from waroda_island_footpath import apply_curved_footpath
    from waroda_neighbor_alignment import apply_neighbor_frontages

    document, data = read_glb(path)
    arena = bytearray(data)
    changes = apply_waroda_crossing_grade(document, data, arena)
    if set(changes) != TARGETS:
        raise ValueError(f"The Waroda shoulder needs a ground and collision regrade: {changes}")
    footpath = apply_curved_footpath(document, arena)
    classic = apply_classic_frontage_grade(document, bytes(arena), arena)
    neighbors = apply_neighbor_frontages(document, arena)
    roads = apply_road_continuity(document, arena)
    updated = path.with_suffix(".graded.glb")
    write_compacted_glb(updated, document, arena)
    updated.replace(path)
    print(f"Waroda crossing grade: {changes}", flush=True)
    print(f"Curved Chapel footpath: {footpath}", flush=True)
    print(f"Classic Furnishing road grade: {classic}", flush=True)
    print(f"Waroda neighbor frontage fit: {sorted(neighbors)}", flush=True)
    print(f"Continuous Ranwar asphalt: {len(roads)} ground batches", flush=True)
