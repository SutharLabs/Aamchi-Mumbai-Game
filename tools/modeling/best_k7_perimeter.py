"""Fit the exposed closeouts on the Mumbai eBuzz K7 exterior."""

import bmesh
import bpy
from mathutils import Vector

from best_k7_windshield import CAP_SILL_Z, cap_brow, cap_corner, closed_ribbon, tree_for, world_vertices


def samples(start, end, count):
    return [start + (end - start) * index / (count - 1) for index in range(count)]


def section(obj, axis, position):
    """Intersect mesh edges at the selected station in world metres."""
    points = world_vertices(obj)
    result = [point for point in points if abs(point[axis] - position) < 1e-5]
    for edge in obj.data.edges:
        a, b = (points[index] for index in edge.vertices)
        if min(a[axis], b[axis]) < position < max(a[axis], b[axis]):
            result.append(a.lerp(b, (position - a[axis]) / (b[axis] - a[axis])))
    return result


def project(points, axis, position):
    """Interpolate a single-valued ordered contour."""
    ordered = sorted(points, key=lambda point: point[axis])
    if position <= ordered[0][axis]:
        return ordered[0].copy()
    for a, b in zip(ordered, ordered[1:]):
        if position <= b[axis]:
            return a.lerp(b, (position - a[axis]) / (b[axis] - a[axis]))
    return ordered[-1].copy()


def strip(parts, name, first, last, backing, material, bias=None):
    """Create an opaque, closed four-station fiberglass or rubber closeout."""
    bias = Vector((0, 0, 0)) if bias is None else bias
    rows = [[a.lerp(b, t) + bias * (4 * t * (1 - t)) for t in (0, .2, .5, .8, 1)]
            for a, b in zip(first, last)]
    inner = [[point + backing for point in row] for row in rows]
    return closed_ribbon(name, parts, rows, inner, material)


def coverage(first, last, direction, original, added, removed=(), baseline=None):
    """Count old and new uncovered midpoints along an outside approach."""
    bpy.context.view_layer.update()
    old_tree = baseline if baseline is not None else tree_for((*original, *removed))
    new_tree = tree_for((*original, added))
    ray = Vector(direction).normalized()
    results = {"samples": 0, "old_uncovered": 0, "fitted_uncovered": 0}
    for a, b in zip(first[1:-1], last[1:-1]):
        start = a.lerp(b, .5) + .065 * ray
        results["samples"] += 1
        results["old_uncovered"] += old_tree.ray_cast(start, -ray, .090)[0] is None
        results["fitted_uncovered"] += new_tree.ray_cast(start, -ray, .090)[0] is None
    return results


def rear_glass(part, side, suffix, cowl, material):
    pane = bpy.data.objects["Continuous flush AC glazing" + suffix]
    rail = bpy.data.objects["Aerodynamic crimson cant rail" + suffix]
    lower = bpy.data.objects["Bonded glass bottom frit" + suffix]
    top = bpy.data.objects["Bonded glass top frit" + suffix]
    pane_points = world_vertices(pane)
    x0 = min(point.x for point in pane_points)
    y0 = max(side * point.y for point in pane_points)
    rear, glass = [], []
    for height in samples(1.026, 2.332, 47):
        cowl_edge = max(section(cowl, 2, height), key=lambda point: side * point.y)
        rear.append(cowl_edge + Vector((-.009, side * .0005, 0)))
        roof_blend = max(0, (height - 2.283) / (2.332 - 2.283))
        glass.append(Vector((x0 + .020 - .136 * roof_blend, side * (y0 + .001 - .012 * roof_blend), height)))
    fitted = strip(part, f"K7 rear {'curb' if side == 1 else 'traffic'} bonded glazing return",
                   rear, glass, Vector((.009, -side * .021, 0)), material)
    return coverage(rear, glass, (-.38, side, 0), (cowl, pane, rail, lower, top), fitted)


def lower_corners(part, side, suffix, cowl, nose, material):
    side_skin = bpy.data.objects["Contoured rocker, doors and fenders" + suffix]
    bumper = bpy.data.objects["Rear sleek EV bumper"]
    report = {}
    for label, front, fascia in (("rear", False, cowl), ("front", True, nose)):
        first, last = [], []
        direction = 1 if front else -1
        side_start = 4.103 if front else -4.224
        for z in samples(.313, 1.031, 31):
            from_fascia = max(section(fascia, 2, z), key=lambda point: side * point.y)
            flank = section(side_skin, 0, side_start)
            side_point = project(flank, 2, z)
            side_point.z = z
            # Behind the original exterior surfaces, the joined skins keep
            # their molded panel line while the seam closes through its depth.
            first.append(from_fascia + Vector((direction * .006, -side * .013, 0)))
            last.append(side_point + Vector((-direction * .018, -side * .013, 0)))
        fitted = strip(part, f"K7 {label} {'curb' if side == 1 else 'traffic'} lower corner closeout",
                       first, last, Vector((-.010 * direction, -side * .022, 0)), material)
        originals = (fascia, side_skin) if front else (fascia, side_skin, bumper)
        report[label] = coverage(first, last, (direction * .52, side, 0), originals, fitted)
    return report


def trim_front(obj, station):
    """Retain the original finish and UVs behind the molded front cap."""
    edit = bmesh.new()
    edit.from_mesh(obj.data)
    inverse = obj.matrix_world.inverted_safe()
    bmesh.ops.bisect_plane(
        edit, geom=[*edit.verts, *edit.edges, *edit.faces], dist=.00001,
        plane_co=inverse @ Vector((station, 0, 0)),
        plane_no=obj.matrix_world.to_3x3().transposed() @ Vector((1, 0, 0)),
        clear_outer=True,
    )
    edit.to_mesh(obj.data)
    edit.free()
    obj.data.update()


def front_roof(part, roof, paint):
    """Continue the crown into both side rails with a single rounded skin."""
    glass = bpy.data.objects["Raked wraparound panoramic glazing"]
    front_gasket = bpy.data.objects["K7 bonded windscreen upper seal"]
    glass_top = section(glass, 2, max(point.z for point in world_vertices(glass)))
    glass_half_width = max(point.y for point in glass_top)
    rear_x = 3.427
    roof_rear = section(roof, 0, rear_x)
    roof_half_width = max(point.y for point in roof_rear)
    rails = [bpy.data.objects["Aerodynamic crimson cant rail" + suffix] for suffix in (".001", "")]
    front, rear = [], []
    for fraction in samples(-1, 1, 65):
        front.append(cap_brow(project(glass_top, 1, fraction * glass_half_width)))
        rear.append(project(roof_rear, 1, fraction * roof_half_width))

    stations = {}
    for side, rail in zip((-1, 1), rails):
        tip_index = 0 if side < 0 else -1
        front_top, rear_top = front[tip_index], rear[tip_index]
        rail_profile = section(rail, 0, rear_x)
        rear_side = []
        front_side = []
        for t in samples(0, 1, 33)[1:]:
            edge = cap_corner(front_top, side, t)
            fraction = (front_top.z - edge.z) / (front_top.z - CAP_SILL_Z)
            height = rear_top.z + (CAP_SILL_Z - rear_top.z) * fraction
            flank = project(rail_profile, 2, height)
            # The old crown and rail used independent endpoints. Blend that
            # offset over the first few stations around the shoulder radius.
            blend = min(1.0, t / .20)
            flank.y = rear_top.y * (1 - blend) + flank.y * blend
            flank.x, flank.z = rear_x, height
            front_side.append(edge)
            rear_side.append(flank)
        stations[side] = front_side
        if side < 0:
            front[:0], rear[:0] = reversed(front_side), reversed(rear_side)
        else:
            front.extend(front_side)
            rear.extend(rear_side)

    original = (roof, *rails)
    before = tree_for(original)
    for obj in original:
        trim_front(obj, rear_x)
    exterior, backing = [], []
    for t in samples(0, 1, 25):
        # Reach the old panel tangentially, then roll down to the windshield
        # and pillar profile. An inward flange seats behind both seals.
        fade = t * t * (3 - 2 * t)
        row = [Vector((a.x + (b.x - a.x) * t,
                       a.y + (b.y - a.y) * fade,
                       a.z + (b.z - a.z) * fade + .007 * t * t * (1 - t)))
               for a, b in zip(rear, front)]
        exterior.append(row)
        backing.append([p - Vector((.012, .014 * p.y, .016)) for p in row])
    fitted = closed_ribbon("K7 painted windscreen header and wraparound roof corners",
                           part, exterior, backing, paint)
    columns = len(front)
    exterior_count = columns * len(exterior)
    # Split the return flange shading from the exterior. At the rear, carry
    # the retained panels' surface normals across the flush cap splice.
    bpy.context.view_layer.update()
    basis = fitted.matrix_world.to_3x3().transposed()
    normals = [Vector((0, 0, 0)) for _ in fitted.data.loops]
    for polygon in fitted.data.polygons:
        if max(polygon.vertices) >= exterior_count:
            polygon.use_smooth = False
            continue
        for loop_index in polygon.loop_indices:
            vertex = fitted.data.loops[loop_index].vertex_index
            row, column = divmod(vertex, columns)
            if row == 0:
                normal = before.find_nearest(rear[column])[1]
            else:
                across = exterior[row][min(column + 1, columns - 1)] - exterior[row][max(0, column - 1)]
                along = exterior[min(row + 1, len(exterior) - 1)][column] - exterior[row - 1][column]
                normal = along.cross(across)
            normal = (basis @ normal).normalized()
            normals[loop_index] = normal if normal.dot(polygon.normal) >= 0 else -normal
    fitted.data.normals_split_custom_set(normals)
    bpy.context.view_layer.update()
    report = {"header": coverage(front, rear, (.4, 0, 1), (glass, front_gasket, roof, *rails),
                                 fitted, baseline=before), "corners": {}}
    for side, pillar in ((-1, "K7 traffic-side sealed A-pillar return"), (1, "K7 curbside sealed A-pillar return")):
        post_tree = tree_for((bpy.data.objects[pillar],))
        sill = stations[side][-1]
        # At the outside shoulder, check the corner fit at the foot of the
        # paint and higher up as the cap narrows to the windscreen crown.
        distances = [post_tree.find_nearest(p)[3] for p in stations[side]]
        report["corners"][str(side)] = {
            "stations": len(distances),
            "max_pillar_to_cap_edge_mm": round(max(distances) * 1000, 2),
            "sill_pillar_to_cap_mm": round(post_tree.find_nearest(sill)[3] * 1000, 2),
            "sill_front_x_m": round(sill.x, 5),
        }
    return report


def fit_corner_mirrors():
    """Seat each retained mirror stalk in the new roof shoulder."""
    cap = bpy.data.objects["K7 painted windscreen header and wraparound roof corners"]
    skin = tree_for((cap,))
    report = {}
    for side, suffix in ((1, ""), (-1, ".001")):
        stalk = bpy.data.objects["Roof-hung coach mirror stalk" + suffix]
        points = world_vertices(stalk)
        minimum_x = min(p.x for p in points)
        foot = [(v, p) for v, p in zip(stalk.data.vertices, points) if p.x <= minimum_x + .038]
        center = sum((p for _, p in foot), Vector()) / len(foot)
        inverse = stalk.matrix_world.inverted_safe()
        depths = []
        for vertex, point in foot:
            delta = point - center
            x, z = 3.688 + delta.x, 2.657 + delta.z
            shell = skin.ray_cast(Vector((x, 2 * side, z)), Vector((0, -side, 0)), 1.1)[0]
            if shell is None:
                raise ValueError(f"No roof shoulder at the {stalk.name} mount")
            depth = .017 - .35 * side * delta.y
            vertex.co = inverse @ (shell - Vector((0, side * depth, 0)))
            depths.append(depth)
        stalk.data.update()
        report[str(side)] = {"mount_vertices": len(depths), "minimum_embed_mm": round(min(depths) * 1000, 2)}
    return report


def transverse_headers(part, roof, cowl, paint):
    spoiler = bpy.data.objects["Rear roof spoiler cap"]
    front = front_roof(part, roof, paint)
    roof_points = world_vertices(roof)
    roof_rear = section(roof, 0, min(point.x for point in roof_points))
    cowl_rear = section(cowl, 2, max(point.z for point in world_vertices(cowl)))

    outer_y = max(point.y for point in roof_rear)
    start, stop = [], []
    for y in samples(-outer_y, outer_y, 57):
        cowl_point = project(cowl_rear, 1, y)
        roof_point = project(roof_rear, 1, y)
        cowl_point.y = roof_point.y = y
        start.append(cowl_point + Vector((-.019, 0, -.008)))
        stop.append(roof_point + Vector((.022, 0, -.002)))
    rear_header = strip(part, "K7 flush rear roof spoiler return", start, stop,
                        Vector((.012, 0, -.027)), paint, Vector((-.011, 0, .008)))
    rear = coverage(start, stop, (-.65, 0, 1), (cowl, roof), rear_header, removed=(spoiler,))
    bpy.data.objects.remove(spoiler, do_unlink=True)
    return {"front_header": front, "rear_header": rear}


def rear_rail_corner(part, cowl, paint, side, suffix):
    rail = bpy.data.objects["Aerodynamic crimson cant rail" + suffix]
    before = tree_for((cowl, rail))
    vertices = world_vertices(rail)
    rear_x = min(point.x for point in vertices)
    inverse = rail.matrix_world.inverted_safe()
    fitted_edge = []
    for vertex, point in zip(rail.data.vertices, vertices):
        if abs(point.x - rear_x) < .0001:
            cowl_edge = max(section(cowl, 2, point.z), key=lambda value: side * value.y)
            # The original trailing end was vertical in plan and extended
            # behind the raked rear cowl. Fit all three heel stations to the cowl.
            point.x = cowl_edge.x + .018
            point.y = cowl_edge.y + side * .007
            vertex.co = inverse @ point
            fitted_edge.append(point)
    rail.data.update()
    first, last = [], []
    for z in samples(2.292, max(point.z for point in fitted_edge), 28):
        cowl_edge = max(section(cowl, 2, z), key=lambda value: side * value.y)
        cant_edge = project(fitted_edge, 2, z)
        cant_edge.z = z
        first.append(cowl_edge + Vector((-.009, -side * .005, 0)))
        last.append(cant_edge + Vector((.015, -side * .004, 0)))
    fitted = strip(part, f"K7 {'curb' if side == 1 else 'traffic'} rear cant-rail corner",
                   first, last, Vector((.008, -side * .023, 0)), paint)
    return coverage(first, last, (-.45, side, 0), (rail, cowl), fitted, baseline=before)


def coach_roof_edges(part, roof, paint, side, suffix):
    rail = bpy.data.objects["Aerodynamic crimson cant rail" + suffix]
    corners = world_vertices(rail)
    top = max(point.z for point in corners)
    rail_top = [point for point in corners if point.z >= top - .001]
    roof_pts = world_vertices(roof)
    start, stop = [], []
    common_start = max(min(point.x for point in roof_pts), min(point.x for point in rail_top))
    common_end = min(max(point.x for point in roof_pts), max(point.x for point in rail_top))
    for x in samples(common_start, common_end, 85):
        fixed_roof = max(section(roof, 0, x), key=lambda point: side * point.y)
        fixed_rail = project(rail_top, 0, x)
        start.append(fixed_roof + Vector((0, -side * .020, -.013)))
        stop.append(fixed_rail + Vector((0, side * .014, -.008)))
    fitted = strip(part, f"K7 {'curb' if side == 1 else 'traffic'} coach roof seam backing", start, stop,
                   Vector((0, -side * .008, -.019)), paint)
    return coverage(start, stop, (0, side, .4), (roof, rail), fitted)


def pod_ends(part):
    crown = bpy.data.objects["Sculpted EV battery HVAC fairing"]
    material = crown.data.materials[0]
    roof = bpy.data.objects["Main coach roof"]
    points = world_vertices(crown)
    output = {}
    for label, x, outward in (("front", max(p.x for p in points), 1),
                              ("rear", min(p.x for p in points), -1)):
        lip = section(crown, 0, x)
        y_extent = max(p.y for p in lip)
        top, foot = [], []
        for y in samples(-y_extent, y_extent, 35):
            point = project(lip, 1, y)
            top.append(point + Vector((-outward * .007, 0, .002)))
            foot.append(Vector((x - outward * .001, y, 2.770)))
        fitted = strip(part, f"K7 HVAC pod {label} end return", top, foot,
                       Vector((-outward * .018, 0, 0)), material)
        output[label] = coverage(top, foot, (outward, 0, .35), (crown, roof), fitted)
    return output


def fit_perimeter(parts):
    """Close the fixed exterior joins while retaining the animated mechanisms."""
    if bpy.data.objects.get("K7 painted windscreen header and wraparound roof corners"):
        raise ValueError("Fit fixed K7 perimeter only once")
    cowl = bpy.data.objects["Clean curved EV rear crimson shell"]
    nose = bpy.data.objects["Curved fiberglass crimson nose"]
    roof = bpy.data.objects["Main coach roof"]
    paint = cowl.data.materials[0]
    rubber = bpy.data.objects["K7 bonded windscreen lower seal"].data.materials[0]
    result = {"roof": transverse_headers(parts, roof, cowl, paint), "hvac": pod_ends(parts), "sides": {}}
    result["mirror_mounts"] = fit_corner_mirrors()
    for side, name, suffix in ((1, "curb", ""), (-1, "traffic", ".001")):
        result["sides"][name] = {
            "rear_glazing": rear_glass(parts, side, suffix, cowl, rubber),
            "sill_corners": lower_corners(parts, side, suffix, cowl, nose, paint),
            "rear_cant_rail": rear_rail_corner(parts, cowl, paint, side, suffix),
            "coach_roof": coach_roof_edges(parts, roof, paint, side, suffix),
        }
    return result

