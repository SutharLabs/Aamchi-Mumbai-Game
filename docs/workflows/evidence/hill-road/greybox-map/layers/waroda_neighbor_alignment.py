"""Stretch the static buildings behind the Care-N-Cure garden toward Waroda Road."""

import math

import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon

from waroda_crossing_grade import append_attribute, read_attribute


MAIN_WAY = "913464162"
PARCELS = (
    ((124.10, -449.51), (142.14, -448.31), (141.85, -460.83), (124.89, -459.57)),
    ((132.41, -441.66), (140.40, -441.36), (140.61, -447.21), (132.64, -447.50)),
)
OWNED = union_all([Polygon(ring).buffer(0.50) for ring in PARCELS])
SECTIONS = {f"V1_Tile_1_-5_{name}" for name in ("architecture", "near", "far", "collision", "props")}
FIXED_BACK_X = 128.0
SOUTH_STATION, NORTH_STATION = -460.83, -448.31
SOUTH_SCALE, NORTH_SCALE = 1.303, 1.251
SCALE_SLOPE = (NORTH_SCALE - SOUTH_SCALE) / (NORTH_STATION - SOUTH_STATION)
SOURCE_CHEMIST_SIDE = ((133.677, -472.193), (144.770, -471.905))
PREVIOUS_CHEMIST_SIDE = ((133.677, -472.193), (151.040, -472.530))
# Ground projection of the annotated corner and the north end of its long edge.
WEST_WARODA_EDGE = ((151.538, -472.826), (149.472, -437.786))
FITTED_CHEMIST_SIDE = ((133.677, -472.041), WEST_WARODA_EDGE[0])
RETURN_WINDOW = (-0.12, -.30, .57)


def west_frontage_x(z):
    start, end = WEST_WARODA_EDGE
    return start[0] + (end[0] - start[0]) * (z - start[1]) / (end[1] - start[1])


def frontage_scale(z):
    return SOUTH_SCALE + (np.asarray(z) - SOUTH_STATION) * SCALE_SLOPE


def stretch_x(x, z):
    return x + np.maximum(0.0, np.asarray(x) - FIXED_BACK_X) * (frontage_scale(z) - 1.0)


def shift_neighbor_access(access):
    """Keep the non-interactive address marker on the shifted main door."""
    for item in access:
        if str(item.get("owner")) != MAIN_WAY:
            continue
        x, z = item["x"], item["z"]
        angle = math.radians(item["heading_deg"])
        nx, nz = -math.sin(angle), -math.cos(angle)
        if x > FIXED_BACK_X:
            nx /= float(frontage_scale(z))
            nz -= SCALE_SLOPE * (x - FIXED_BACK_X) * nx
        item["x"] = round(float(stretch_x(x, z)), 2)
        item["heading_deg"] = round(math.degrees(math.atan2(-nx, -nz)) % 360.0, 1)


def owned_props(material):
    return material.startswith(("exterior_aircon_unit", "mat_V1_mat_alley_")) and not material.endswith("wire_black")


def write_attribute(document, arena, primitive, key, new):
    _, width = new.shape
    kind = {3: "VEC3", 4: "VEC4"}[width]
    primitive["attributes"][key] = append_attribute(document, arena, new.astype("<f4"),
                                                     5126, kind, 34962, key == "POSITION")


def plan_edge(edge):
    start, end = map(np.asarray, edge)
    length = np.linalg.norm(end - start)
    along = (end - start) / length
    return start, length, np.column_stack((along, (along[1], -along[0])))


def stretch_chemist_return(document, source, arena, part, material, origin, *, fitted=False):
    # This is the side carrying Nagori and the grocery openings, perpendicular
    # to the pharmacy sign. Its doors/awnings are part of the fitted wall.
    old_edge = PREVIOUS_CHEMIST_SIDE if fitted else SOURCE_CHEMIST_SIDE
    old, length, old_axes = plan_edge(old_edge)
    new, fitted_length, new_axes = plan_edge(FITTED_CHEMIST_SIDE)
    corner_box = material.startswith("mat_L2_waroda_utility_")
    attributes = part["attributes"]
    positions = read_attribute(document, source, attributes["POSITION"]).copy()
    local = (positions[:, [0, 2]] + origin[[0, 2]] - old) @ old_axes
    start, inside, outside = RETURN_WINDOW
    model_scale = length / math.dist(*SOURCE_CHEMIST_SIDE) if fitted and not corner_box else 1.0
    if corner_box:
        start = length - .55
    # The first bake scaled along-edge distances, including the small overhangs.
    owned = ((local[:, 0] >= start * model_scale - .001) & (local[:, 0] <= length + .08 * model_scale + .001) &
             (local[:, 1] >= inside - .001) & (local[:, 1] <= outside + .001))
    indices = read_attribute(document, source, part["indices"]).reshape(-1, 3)
    selected = np.unique(indices[owned[indices].all(axis=1)])
    if not len(selected):
        return False
    scale = fitted_length / length if not corner_box else 1.0
    shift = fitted_length - length if corner_box else 0.0
    local[selected, 0] = local[selected, 0] * scale + shift
    positions[np.ix_(selected, [0, 2])] = local[selected] @ new_axes.T + new - origin[[0, 2]]
    write_attribute(document, arena, part, "POSITION", positions)
    linear = new_axes @ np.diag((scale, 1.0)) @ old_axes.T
    for key, transform in (("NORMAL", np.linalg.inv(linear).T), ("TANGENT", linear)):
        if key not in attributes:
            continue
        vectors = read_attribute(document, source, attributes[key]).copy()
        vectors[np.ix_(selected, [0, 2])] = vectors[np.ix_(selected, [0, 2])] @ transform.T
        norms = np.linalg.norm(vectors[selected, :3], axis=1)
        vectors[selected, :3] /= norms[:, None]
        write_attribute(document, arena, part, key, vectors)
    return True


def apply_chemist_alignment_delta(document, arena):
    """Update the side shop and utility boxes of the previously fitted corner."""
    source = bytes(arena)
    changed = set()
    for node in document["nodes"]:
        if node["name"] not in SECTIONS:
            continue
        origin = np.asarray(node["translation"])
        for part in document["meshes"][node["mesh"]]["primitives"]:
            if "material" not in part:
                continue
            material = document["materials"][part["material"]]["name"]
            if material.startswith(("mat_L2_st_peters_waroda_market_", "mat_L2_waroda_utility_")):
                if stretch_chemist_return(document, source, arena, part, material, origin, fitted=True):
                    changed.add(node["name"])
    return changed


def apply_neighbor_frontages(document, arena):
    """Move the selected baked geometry with the same footprint fit at every detail level."""
    source = bytes(arena)
    changed = set()
    for node in (node for node in document["nodes"] if node["name"] in SECTIONS):
        origin = np.asarray(node["translation"])
        for part in document["meshes"][node["mesh"]]["primitives"]:
            material = document["materials"][part["material"]]["name"] if "material" in part else ""
            if material.startswith(("mat_L2_st_peters_waroda_market_", "mat_L2_waroda_utility_")):
                if stretch_chemist_return(document, source, arena, part, material, origin):
                    changed.add(node["name"])
                continue
            if node["name"].endswith("_props") and not owned_props(material):
                continue
            attributes = part["attributes"]
            positions = read_attribute(document, source, attributes["POSITION"])
            world = positions + origin
            x, y, z = world.T
            inside = intersects_xy(OWNED, x, z) & (y >= -0.20) & (y <= 9.0)
            indices = read_attribute(document, source, part["indices"]).reshape(-1, 3)
            faces = inside[indices].all(axis=1)
            if node["name"].endswith("_collision"):
                # The unchanged low terrain and curbs support the premises underneath the fitted shell.
                faces &= y[indices].max(axis=1) > 0.19
            selected = np.unique(indices[faces])
            selected = selected[x[selected] > FIXED_BACK_X]
            if not len(selected):
                continue
            new = positions.copy()
            new[selected, 0] = stretch_x(x[selected], z[selected]) - origin[0]
            write_attribute(document, arena, part, "POSITION", new)
            scale = frontage_scale(z[selected])
            shear = (x[selected] - FIXED_BACK_X) * SCALE_SLOPE
            if "NORMAL" in attributes:
                normals = read_attribute(document, source, attributes["NORMAL"]).copy()
                normals[selected, 0] /= scale
                normals[selected, 2] -= shear * normals[selected, 0]
                normals[selected] /= np.linalg.norm(normals[selected], axis=1)[:, None]
                write_attribute(document, arena, part, "NORMAL", normals)
            if "TANGENT" in attributes:
                tangents = read_attribute(document, source, attributes["TANGENT"]).copy()
                tangents[selected, 0] = scale * tangents[selected, 0] + shear * tangents[selected, 2]
                tangents[selected, :3] /= np.linalg.norm(tangents[selected, :3], axis=1)[:, None]
                write_attribute(document, arena, part, "TANGENT", tangents)
            changed.add(node["name"])
    return changed
