"""Fit opaque windscreen retainers to the retained Mumbai eBuzz K7 cab."""

import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


GLASS = "Raked wraparound panoramic glazing"
PILLAR = "Wraparound black A pillar"
SEAL_OVERLAP = .014
CAP_SILL_Z = 2.300
REFERENCES = (
    "https://www.autocarpro.in/news-national/olectrabyd-supplies-10-ebuzz-k7-electric-buses-to-best-44052",
    "https://www.urbanmobilityindia.in/Upload/Conference/cc66d6c0-5212-4669-9ba1-ec0d1aca44e7.pdf#page=6",
    "https://eveytrans.com/mumbai/",
)


def world_vertices(obj):
    return [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]


def lerp(a, b, amount):
    return a.lerp(b, amount)


def cross_sections(glass, side):
    rows = {}
    for vertex in world_vertices(glass):
        rows.setdefault(round(vertex.z, 5), []).append(vertex)
    if len(rows) < 4 or not all(len(row) == len(next(iter(rows.values()))) for row in rows.values()):
        raise ValueError("Expected the retained K7 windscreen's transverse rows")
    ordered = [sorted(row, key=lambda value: side * value.y) for _, row in sorted(rows.items())]
    return [row[-1] for row in ordered], ordered[0], ordered[-1]


def slice_profile(points, height):
    for a, b in zip(points, points[1:]):
        if height <= b.z:
            return lerp(a, b, max(0.0, (height - a.z) / (b.z - a.z)))
    return points[-1].copy()


def cap_brow(point):
    return point + Vector((.006, 0, .014))


def cap_corner(top, side, fraction):
    """Molded roof edge shared by the paint and the upper pillar closeout."""
    z = top.z + (CAP_SILL_Z - top.z) * fraction**1.6
    x = top.x + (3.927 - top.x) * fraction**1.35 - .060 * fraction * (1 - fraction)
    y = top.y + (side * 1.214 - top.y) * (1 - (1 - fraction)**1.65)
    return Vector((x, y, z))


def fixed_join(height, side, top):
    # Keep the lower join ahead of the boarding aperture and buried in the jamb.
    bottom = Vector((3.945 if side == 1 else 3.892, side * (1.226 if side == 1 else 1.215), height))
    fraction = max(0.0, min(1.0, (top.z - height) / (top.z - CAP_SILL_Z)))**(1 / 1.6)
    upper = cap_corner(top, side, fraction) - Vector((.006, side * .003, 0))
    upper.z = height
    blend = max(0.0, min(1.0, (height - 2.17) / (CAP_SILL_Z - 2.17)))
    return lerp(bottom, upper, blend * blend * (3 - 2 * blend))


def closed_ribbon(name, parts, front, back, material):
    """Close both longitudinal edges and both ends of a model-space ribbon."""
    rows, columns = len(front), len(front[0])
    depth_offset = rows * columns
    vertices = [point for sheet in (front, back) for row in sheet for point in row]
    faces = []
    for row in range(rows - 1):
        for column in range(columns - 1):
            u = row * columns + column
            shape = (u, u + 1, u + columns + 1, u + columns)
            faces.append(shape)
            faces.append(tuple(index + depth_offset for index in reversed(shape)))
    perimeter = [*range(columns), *(r * columns + columns - 1 for r in range(1, rows)),
                 *(depth_offset - 1 - c for c in range(1, columns)),
                 *(r * columns for r in range(rows - 2, 0, -1))]
    for i, start in enumerate(perimeter):
        end = perimeter[(i + 1) % len(perimeter)]
        faces.append((end, start, start + depth_offset, end + depth_offset))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    editable = bmesh.new()
    editable.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(editable, faces=editable.faces[:])
    if not all(edge.is_manifold for edge in editable.edges):
        raise ValueError(f"Open edges in {name}")
    editable.to_mesh(mesh)
    editable.free()
    obj = bpy.data.objects.new(name, mesh)
    parts.collection.objects.link(obj)
    # Vertices are authored in world metres to match the retained glazing.
    inverse = parts.anchor.matrix_world.inverted_safe()
    for vertex in mesh.vertices:
        vertex.co = inverse @ vertex.co
    obj.parent = parts.anchor
    mesh.materials.append(material)
    uv = mesh.uv_layers.new(name="K7 moulding UV")
    for polygon in mesh.polygons:
        polygon.use_smooth = True
        for loop in polygon.loop_indices:
            index = mesh.loops[loop].vertex_index % depth_offset
            uv.data[loop].uv = ((index % columns) / (columns - 1), (index // columns) / (rows - 1))
    mesh.update()
    return obj


def rail_seal(name, parts, edge, material):
    points = []
    for a, b in zip(edge, edge[1:]):
        points.extend(lerp(a, b, i / 4) for i in range(4))
    points.append(edge[-1])
    front, back = [], []
    for point in points:
        front.append([point + Vector((.004, 0, -.013)), point + Vector((.007, 0, 0)),
                      point + Vector((.004, 0, .013))])
        back.append([corner - Vector((.016, 0, 0)) for corner in front[-1]])
    return closed_ribbon(name, parts, front, back, material)


def tree_for(objects):
    vertices, faces = [], []
    for obj in objects:
        offset = len(vertices)
        vertices.extend(world_vertices(obj))
        faces.extend(tuple(offset + index for index in face.vertices) for face in obj.data.polygons)
    return BVHTree.FromPolygons(vertices, faces)


def approaches(side, targets, original, repaired):
    """Probe the old transparent corridor at six exterior azimuths."""
    output = {}
    for angle in (0, 18, 36, 54, 72, 84):
        radians = math.radians(angle)
        outward = Vector((math.cos(radians), side * math.sin(radians), 0))
        count = {"samples": len(targets), "old_uncovered": 0, "fitted_uncovered": 0}
        misses = []
        for target in targets:
            start = target + .11 * outward
            if original.ray_cast(start, -outward, .123)[0] is None:
                count["old_uncovered"] += 1
            if repaired.ray_cast(start, -outward, .135)[0] is None:
                count["fitted_uncovered"] += 1
                if len(misses) < 3:
                    misses.append([round(component, 5) for component in target])
        if misses:
            count["first_missed_positions_m"] = misses
        output[str(angle)] = count
    return output


def fit_front_route_display(parts):
    """Mount the flat LED assembly behind the closest point of the curved glass."""
    name = "Front LED black housing"
    prior = bpy.data.objects[name]
    frit = bpy.data.objects["Upper destination black glass frit"]
    lettering = bpy.data.objects["A-211 BANDRA STN (W)"]
    glass = tree_for((bpy.data.objects[GLASS],))
    z_min, z_max, half_width = 2.414, 2.616, .827
    mid_z = (z_min + z_max) / 2
    setback = .031

    def pane_x(y, z):
        hit = glass.ray_cast(Vector((5, y, z)), Vector((-1, 0, 0)), 2)[0]
        if hit is None:
            raise ValueError(f"Route display enters the edge of the K7 windshield at {y:.3f}, {z:.3f}")
        return hit.x

    rake = (pane_x(0, z_max) - pane_x(0, z_min)) / (z_max - z_min)
    sample_points = [(half_width * (i / 16 - 1), z_min + (z_max - z_min) * j / 8)
                     for i in range(33) for j in range(9)]
    offset = min(pane_x(y, z) - rake * (z - mid_z) for y, z in sample_points) - setback

    def face_x(z):
        return offset + rake * (z - mid_z)

    previous_x = max(p.x for p in world_vertices(prior))
    outer = [[Vector((face_x(z), y, z)) for y in (-half_width, half_width)] for z in (z_min, z_max)]
    inner = [[p - Vector((.052, 0, 0)) for p in row] for row in outer]
    material = prior.data.materials[0]
    bpy.data.objects.remove(prior, do_unlink=True)
    board = closed_ribbon(name, parts, outer, inner, material)
    for face in board.data.polygons:
        face.use_smooth = False

    # The matte frit remains behind the box and glyphs. Only the windshield
    # is in front of the viewing face.
    for obj, front_offset in ((frit, -.040), (lettering, .003)):
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        inverse = obj.matrix_world.inverted_safe()
        for vertex in obj.data.vertices:
            point = obj.matrix_world @ vertex.co
            point.x = min(point.x, face_x(point.z) + front_offset) if obj == frit else face_x(point.z) + front_offset
            vertex.co = inverse @ point
        obj.data.update()
    gaps = [pane_x(y, z) - face_x(z) for y, z in sample_points]
    glyph_points = world_vertices(lettering)
    glyph_gaps = [pane_x(point.y, point.z) - point.x for point in glyph_points]
    if min(*gaps, *glyph_gaps) < .025:
        raise ValueError("Route display does not clear the inside of the windshield")
    bpy.context.view_layer.update()
    opaque = tree_for((frit, board))
    for yaw in (-45, 0, 45):
        direction = Vector((math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0))
        if any(opaque.ray_cast(point + direction, -direction, .999)[0] is not None for point in glyph_points):
            raise ValueError(f"Route display housing obstructs the lettering at {yaw} degrees")
    return {
        "board_probe_count": len(gaps), "glyph_vertices": len(glyph_gaps),
        "minimum_glass_to_board_mm": round(min(gaps) * 1000, 2),
        "minimum_glass_to_glyph_mm": round(min(glyph_gaps) * 1000, 2),
        "prior_max_housing_x_m": round(previous_x, 5),
        "board_m": [half_width * 2, z_max - z_min, .052],
        "unobstructed_glyph_view_angles_deg": [-45, 0, 45],
    }


def fit_windshield(parts):
    """Close the original paired gaps without moving the glazing, jambs or pivots."""
    if bpy.data.objects.get("K7 bonded windscreen lower seal"):
        raise ValueError("Fit windscreen retainers once to the retained factory scene")
    glass = bpy.data.objects[GLASS]
    report = {"method": "closed opaque profiles measured from the retained K7 glass and fixed side pieces",
              "photo_references": REFERENCES, "fit_is_model_scale": True,
              "glass_overlap_mm": SEAL_OVERLAP * 1000, "sides": {}}
    fixed_pillars = []
    for side, name, suffix in ((1, "curbside", ""), (-1, "traffic-side", ".001")):
        previous = bpy.data.objects[PILLAR + suffix]
        material = previous.data.materials[0]
        vertices = world_vertices(previous)
        if len(vertices) % 2:
            raise ValueError(f"Expected paired contour stations for {previous.name}")
        inner = vertices[:len(vertices) // 2]
        inner.sort(key=lambda p: p.z)
        edge, bottom, top = cross_sections(glass, side)
        crest = cap_brow(edge[-1])
        original = tree_for((previous,))
        front, back, seal_front, seal_back, targets, widths = [], [], [], [], [], []
        heights = sorted({CAP_SILL_Z, *(edge[0].z + (edge[-1].z - edge[0].z) * i / 80 for i in range(81))})
        for station, height in enumerate(heights):
            pane = slice_profile(edge, height)
            old_inner = slice_profile(inner, height)
            endpoint = fixed_join(height, side, crest)
            if side * (endpoint.y - pane.y) < .006:
                endpoint.y = pane.y + side * .006
            lead = pane + Vector((.009, -side * SEAL_OVERLAP, 0))
            control = pane + Vector((.004, side * .021, 0))
            if side * (control.y - endpoint.y) > -.002:
                control.y = endpoint.y - side * .002
            row = [((1 - t)**2 * lead + 2*t*(1 - t)*control + t*t*endpoint)
                   for t in (j / 10 for j in range(11))]
            front.append(row)
            back.append([point - Vector((.021, side * .013, 0)) for point in row])
            seal = [pane + Vector((offset, side * width, 0)) for offset, width in
                    ((.010, -SEAL_OVERLAP), (.012, -.006), (.011, .006),
                     (.008, .017), (.002, .032))]
            seal_front.append(seal)
            seal_back.append([point - Vector((.039, 0, 0)) for point in seal])
            if 2 <= station <= len(heights) - 3:
                targets.append(lerp(pane, old_inner, .55))
                widths.append((old_inner - pane).length * 1000)
        fixed = closed_ribbon(f"K7 {name} sealed A-pillar return", parts, front, back, material)
        bond = closed_ribbon(f"K7 {name} bonded windscreen vertical seal", parts,
                             seal_front, seal_back, material)
        fixed_pillars.append(fixed)
        bpy.context.view_layer.update()
        repaired = tree_for((fixed, bond))
        report["sides"][name] = {"retained_join_gap_mm_range": [round(min(widths), 2), round(max(widths), 2)],
                                 "geometry_faces": len(fixed.data.polygons) + len(bond.data.polygons),
                                 "cabin_seam_probes": approaches(side, targets, original, repaired)}
        bpy.data.objects.remove(previous, do_unlink=True)
    material = fixed_pillars[0].data.materials[0]
    rail_seal("K7 bonded windscreen lower seal", parts, bottom, material)
    rail_seal("K7 bonded windscreen upper seal", parts, top, material)
    bpy.context.view_layer.update()
    return report
