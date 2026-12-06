"""Original storefront dressing on existing east Ranwar building shells."""

import math

import numpy as np

from L2_facades import Bucket, Frame, M
from bandra_studio import write_sign
from ranwar_east_retail_signs import write_marathi


JIMME_WAY = 545339672
MISU_WAY = 356426011
WAY_IDS = frozenset({JIMME_WAY, MISU_WAY})

# The 12 St Peter Road pin projects 6.45 m along this surveyed wall. The
# neighbouring 12-A Meraki pin projects 1.50 m from the same corner.
JIMME_EDGE = ((121.04, -472.68), (130.92, -472.75))
JIMME_CENTER = 6.45
JIMME_HALF_WIDTH = 1.79
JIMME_TOP = 4.93

# Blue Nile's exported roadside cap is inset from the unsnapped OSM polygon.
# Use the inset edge so the set stays flush with the current Waroda Lane wall.
MISU_EDGE = ((107.7295, -275.6681), (116.3343, -292.1825))
MISU_CENTER = 13.40
MISU_HALF_WIDTH = 1.58
MISU_TOP = 3.10

SOURCE_LINKS = (
    "https://www.district.in/dining/mumbai/jim-mes-kitchen-hill-road-bandra-west",
    "https://www.goya.in/blog/mumbai-meri-jaan-finding-love-food-in-bombay",
    "https://indianhospitalitygroup.com/magazine/cafe-edition/mr-misu-bandra",
    "https://www.youtube.com/watch?v=Xo9zU9V5gb8&t=8s",
    "https://www.youtube.com/watch?v=80vhDQPZn5A&t=11s",
    "https://www.corner.inc/place/p9yy4e6DT6kQ",
)


def storefront_frame(edge, offset):
    start, end = edge
    length = math.dist(start, end)
    tangent = tuple((b - a) / length for a, b in zip(start, end))
    center = tuple(a + offset * t for a, t in zip(start, tangent))
    return Frame(center, tangent, (tangent[1], -tangent[0]))


def facade_mask(vertices_xz, heights):
    """Clear the old cosmetic shop kit at the bay, preserving the host wall."""
    centers = vertices_xz.mean(axis=1)
    elevations = heights.mean(axis=1)
    mask = np.zeros(len(centers), dtype=bool)
    for edge, center, half, top in (
        (JIMME_EDGE, JIMME_CENTER, JIMME_HALF_WIDTH, JIMME_TOP),
        (MISU_EDGE, MISU_CENTER, MISU_HALF_WIDTH, MISU_TOP),
    ):
        frame = storefront_frame(edge, center)
        delta = centers - frame.o
        along, depth = delta @ frame.t, delta @ frame.n
        mask |= (np.abs(along) < half + 0.005) & (depth > -0.08) & (depth < 0.58) & (elevations < top)
    return mask


# Apertures are measured in the same wall frame as their storefronts.
JIMME_OPENING = (-1.15, 1.15, 0.15, 2.36)
MISU_OPENING = (-1.29, 1.29, 0.14, 2.43)


def prepare_public_interiors(originals, collection):
    """Cut only the render faces over the two apertures, retaining solid originals."""
    import bmesh
    from mathutils import Vector

    result = list(originals)
    for name, way, edge, center, opening in (
        (f"T6_{JIMME_WAY}", JIMME_WAY, JIMME_EDGE, JIMME_CENTER, JIMME_OPENING),
        (f"V1_RoadEdge_{MISU_WAY}", MISU_WAY, MISU_EDGE, MISU_CENTER, MISU_OPENING),
    ):
        host = next(obj for obj in originals if obj.name == name and obj.get("osm_way") == way)
        frame = storefront_frame(edge, center)
        world = host.matrix_world
        inverse = world.inverted()
        local_normal = world.to_3x3().transposed()
        mesh = bmesh.new()
        try:
            mesh.from_mesh(host.data)

            def wall_faces():
                origin = Vector(frame.p(0.0, 0.0, 0.0))
                normal = Vector(frame.nb)
                return [
                    face for face in mesh.faces
                    if all(abs((world @ vertex.co - origin).dot(normal)) < 0.025 for vertex in face.verts)
                ]

            a, b, low, high = opening
            for point, normal in (
                (frame.p(a, 0.0, 0.0), frame.tb),
                (frame.p(b, 0.0, 0.0), frame.tb),
                (frame.p(0.0, low, 0.0), (0.0, 0.0, 1.0)),
                (frame.p(0.0, high, 0.0), (0.0, 0.0, 1.0)),
            ):
                faces = wall_faces()
                geometry = {*faces, *(edge for face in faces for edge in face.edges),
                            *(vertex for face in faces for vertex in face.verts)}
                bmesh.ops.bisect_plane(
                    mesh, geom=list(geometry), dist=0.00002, plane_co=inverse @ Vector(point),
                    plane_no=(local_normal @ Vector(normal)).normalized(),
                )

            removed = []
            removed_area = 0.0
            origin = Vector(frame.p(0.0, 0.0, 0.0))
            tangent = Vector(frame.tb)
            for face in wall_faces():
                center_point = world @ face.calc_center_median()
                along = (center_point - origin).dot(tangent)
                if a < along < b and low < center_point.z < high:
                    removed.append(face)
                    removed_area += face.calc_area()
            expected = (b - a) * (high - low)
            # Receipt guards a changed source wall before it can silently
            # hide a whole building or produce a solid shop window again.
            if not removed or not math.isclose(removed_area, expected, abs_tol=0.04):
                raise ValueError(f"{name}: storefront cut area {removed_area:.3f} m², expected {expected:.3f} m²")
            bmesh.ops.delete(mesh, geom=removed, context="FACES_ONLY")
            visual = host.copy()
            visual.data = host.data.copy()
            mesh.to_mesh(visual.data)
            visual.data.update()
        finally:
            mesh.free()

        visual.name = f"V1_EastRetail_{way}_open_host"
        del visual["osm_way"]
        if way == MISU_WAY:
            visual["east_retail_way"] = way
        collection.objects.link(visual)
        visual.matrix_world = world.copy()
        host["east_retail_collision_only"] = True
        result.append(visual)
    return result


# Original strokes reproduce the irregular hand-lettered proportions from the
# photographs without incorporating any pixels from the study images.
BRUSH_LETTERS = {
    "J": (((0.24, 0.92), (0.74, 0.95)), ((0.62, 0.92), (0.56, 0.25), (0.45, 0.07), (0.28, 0.08), (0.13, 0.22))),
    "I": (((0.53, 0.95), (0.48, 0.56), (0.44, 0.08)),),
    "M": (((0.13, 0.08), (0.23, 0.94), (0.55, 0.44), (0.83, 0.94), (0.91, 0.08)),),
    "E": (((0.77, 0.91), (0.26, 0.92), (0.18, 0.08), (0.80, 0.11)), ((0.23, 0.48), (0.64, 0.46))),
    "S": (((0.80, 0.83), (0.65, 0.95), (0.34, 0.91), (0.23, 0.74), (0.35, 0.59),
           (0.66, 0.48), (0.78, 0.30), (0.66, 0.12), (0.41, 0.07), (0.17, 0.17)),),
    "K": (((0.27, 0.94), (0.20, 0.08)), ((0.79, 0.93), (0.26, 0.46), (0.83, 0.08))),
    "T": (((0.10, 0.94), (0.91, 0.90)), ((0.55, 0.90), (0.48, 0.07))),
    "C": (((0.84, 0.85), (0.64, 0.95), (0.35, 0.85), (0.18, 0.55),
           (0.17, 0.28), (0.37, 0.09), (0.64, 0.08), (0.81, 0.19)),),
    "H": (((0.23, 0.93), (0.18, 0.08)), ((0.81, 0.92), (0.75, 0.07)), ((0.22, 0.47), (0.78, 0.51))),
    "N": (((0.18, 0.07), (0.23, 0.92), (0.74, 0.10), (0.82, 0.94)),),
    "-": (((0.33, 0.50), (0.67, 0.51)),),
    "’": (((0.44, 0.98), (0.33, 0.79)),),
}


def ink_line(frame, ink, points, thickness, depth):
    for (x, y), (u, v) in zip(points, points[1:]):
        length = math.hypot(u - x, v - y)
        dx, dy = (y - v) * thickness / length, (u - x) * thickness / length
        ink.face([frame.p(x - dx, y - dy, depth), frame.p(u - dx, v - dy, depth),
                  frame.p(u + dx, v + dy, depth), frame.p(x + dx, y + dy, depth)], frame.nb)


def jimme_letters(frame, ink):
    title = "JIM-ME’S KITCHEN"
    widths = {"I": 0.54, "M": 1.18, " ": 0.53, "-": 0.55, "’": 0.29}
    scale = 2.08 / sum(widths.get(letter, 1.0) for letter in title)
    # Increasing wall coordinates run from right to left in the street view.
    cursor = 1.04
    for letter in title:
        width = scale * widths.get(letter, 1.0)
        for path in BRUSH_LETTERS.get(letter, ()):
            points = [(cursor - x * width, 2.747 + y * 0.184) for x, y in path]
            ink_line(frame, ink, points, 0.0085 if letter in "IM" else 0.0095, 0.095)
        cursor -= width


def dessert_mark(frame, ink, center, middle, depth, scale):
    """Original outlined tiramisu block and saucer based on the shop's round sign."""
    def line(points, width=0.005):
        ink_line(frame, ink, [(center + x * scale, middle + y * scale) for x, y in points],
                 width * scale, depth)

    line(((-0.112, 0.019), (-0.014, 0.061), (0.112, 0.023),
          (0.018, -0.022), (-0.112, 0.019)))
    line(((-0.112, 0.019), (-0.112, -0.048), (0.018, -0.091),
          (0.112, -0.046), (0.112, 0.023)))
    line(((0.018, -0.022), (0.018, -0.091)), 0.004)
    for y in (-0.010, -0.034):
        line(((-0.111, y), (0.018, y - 0.043), (0.111, y + 0.003)), 0.0035)
    line(((-0.114, -0.041), (-0.146, -0.055), (-0.128, -0.091),
          (-0.066, -0.113), (0.017, -0.119), (0.100, -0.104),
          (0.143, -0.077), (0.143, -0.054), (0.113, -0.039)), 0.004)


def storefront_surround(frame, material, left, right, base, top, opening, depth):
    a, b, low, high = opening
    for x, z, y, h in (
        (left, a, base, top), (b, right, base, top),
        (a, b, base, low), (a, b, high, top),
    ):
        frame.quad(material, x, z, y, h, depth)


def public_room(frame, mats, half, back, ceiling):
    wall, floor, roof = (mats[k] for k in ("room_wall", "room_floor", "room_roof"))
    frame.quad(wall, -half, half, 0.12, ceiling, -back)
    frame.box(wall, -half - 0.01, -half, 0.12, ceiling, -back, -0.012, "R")
    frame.box(wall, half, half + 0.01, 0.12, ceiling, -back, -0.012, "L")
    frame.box(floor, -half, half, 0.11, 0.13, -back, -0.013, "T")
    frame.box(roof, -half, half, ceiling, ceiling + 0.02, -back, -0.013, "B")


def interior_lamp(frame, material, x, depth, height, radius):
    vertices = [
        frame.p(x + radius * math.cos(i * math.tau / 16), height,
                depth + radius * math.sin(i * math.tau / 16)) for i in range(16)
    ]
    material.face(vertices, (0, 0, -1))


def jimme_room(frame, mats):
    """Street-visible front dining bay from the February 2026 visit."""
    public_room(frame, mats, 1.66, 4.35, 2.58)
    roof, white, timber, dark, lamp = (
        mats[k] for k in ("room_roof", "room_table", "room_wood", "room_seat", "room_lamp")
    )
    for x in (-1.28, -0.64, 0.0, 0.64, 1.28):
        frame.box(timber, x - 0.018, x + 0.018, 2.537, 2.581, -4.32, -0.06, "BLR")
    for depth in (-0.72, -1.90, -2.97, -4.02):
        frame.box(timber, -1.65, 1.65, 2.537, 2.581, depth - 0.016, depth + 0.016, "B")
        interior_lamp(frame, lamp, 0.48, depth, 2.53, 0.064)

    frame.box(white, 0.34, 1.28, 2.23, 2.44, -4.34, -4.22)
    frame.quad(dark, 0.37, 1.25, 2.246, 2.267, -4.217)
    frame.box(dark, 1.20, 1.64, 0.14, 0.49, -4.23, -0.81)
    frame.box(dark, 1.52, 1.64, 0.49, 0.99, -4.23, -0.81)
    for depth in (-1.15, -2.38, -3.61):
        frame.box(timber, 0.86, 0.92, 0.13, 0.74, depth - 0.04, depth + 0.04)
        frame.box(white, 0.52, 1.43, 0.74, 0.78, depth - 0.36, depth + 0.34)
        frame.box(dark, 0.37, 0.70, 0.42, 0.47, depth - 0.22, depth + 0.20)
        frame.box(dark, 0.36, 0.43, 0.46, 0.83, depth - 0.22, depth + 0.20)
        frame.box(timber, 0.43, 0.50, 0.13, 0.43, depth - 0.16, depth + 0.16)
    frame.box(timber, -1.40, -0.58, 0.13, 0.91, -2.10, -0.63)
    frame.box(white, -1.41, -0.57, 0.90, 0.96, -2.11, -0.62)
    frame.box(mats["glass"], -1.31, -0.64, 0.98, 1.31, -1.94, -0.65, "FLRT")
    frame.box(white, -1.22, -0.74, 1.10, 1.12, -1.89, -0.69, "T")
    for depth in (-1.77, -1.46, -1.13, -0.82):
        frame.box(timber, -1.15, -0.82, 1.12, 1.19, depth - 0.09, depth + 0.08, "FLRT")


def misu_room(frame, mats):
    """The photographed shallow oak floor, bar stools and glazed cake case."""
    public_room(frame, mats, 1.61, 4.42, 2.61)
    timber, roof, white, stool, lamp = (
        mats[k] for k in ("room_wood", "room_roof", "room_table", "room_seat", "room_lamp")
    )
    for i in range(22):
        x = -1.61 + i * (3.22 / 22)
        surface = timber if i % 5 == 1 else mats["room_floor"]
        frame.box(surface, x + 0.003, x + 3.22 / 22 - 0.003, 0.129, 0.134, -4.42, -0.014, "T")
    for x in (-1.17, 0.0, 1.16):
        frame.box(roof, x - 0.12, x + 0.12, 2.48, 2.64, -4.41, -0.06, "BLR")
        for depth in (-1.15, -2.42, -3.78):
            interior_lamp(frame, lamp, x, depth, 2.476, 0.056)

    frame.box(timber, 1.22, 1.59, 1.03, 1.10, -4.11, -0.39)
    for depth in (-1.03, -1.89, -2.75, -3.62):
        frame.box(timber, 1.02, 1.37, 0.73, 0.77, depth - 0.20, depth + 0.20)
        frame.box(stool, 1.04, 1.33, 0.77, 0.804, depth - 0.175, depth + 0.175)
        frame.box(timber, 0.98, 1.05, 0.89, 1.08, depth - 0.21, depth + 0.21)
        for x in (1.05, 1.31):
            for d in (depth - 0.17, depth + 0.17):
                frame.box(timber, x - 0.021, x + 0.021, 0.13, 0.74, d - 0.024, d + 0.024)
        frame.box(timber, 1.04, 1.31, 0.37, 0.405, depth + 0.13, depth + 0.17)
    for depth in (-1.89, -2.46, -3.02):
        frame.box(roof, 1.56, 1.60, 1.49, 2.04, depth - 0.18, depth + 0.18, "L")
        frame.box(white, 1.55, 1.59, 1.52, 2.01, depth - 0.15, depth + 0.15, "L")
        for y in (1.69, 1.74, 1.79):
            frame.box(timber, 1.54, 1.56, y, y + 0.012, depth - 0.11, depth + 0.11, "L")
    frame.box(timber, -1.49, -0.47, 0.13, 0.92, -3.44, -0.43)
    frame.box(white, -1.51, -0.46, 0.90, 0.98, -3.48, -0.41)
    frame.box(mats["glass"], -1.46, -0.49, 0.98, 1.38, -3.19, -0.46, "FLRT")
    frame.box(white, -1.43, -0.54, 1.13, 1.15, -3.16, -0.49, "T")
    for depth in (-0.73, -1.11, -1.49, -1.87, -2.25, -2.64):
        frame.box(stool, -1.31, -0.93, 1.15, 1.217, depth - 0.13, depth + 0.13, "FLRT")
        frame.box(timber, -1.31, -0.93, 1.215, 1.241, depth - 0.13, depth + 0.13, "FLRT")
    frame.box(white, 0.36, 1.42, 2.18, 2.39, -4.41, -4.21)
    frame.box(roof, 0.42, 1.36, 2.199, 2.222, -4.21, -4.207)
    frame.box(timber, -1.59, -0.42, 0.96, 2.24, -4.41, -4.37)
    frame.quad(white, -1.49, -0.52, 1.01, 2.16, -4.366)


def jimme_front(frame, materials):
    """Model the permanent red tile, timber portal and bilingual white fascia."""
    red, mortar, ink, white, dark, wood, glass, stone, shutter, metal = (
        materials[key] for key in (
            "red", "mortar", "ink", "white", "dark", "wood", "glass", "stone", "shutter", "metal",
        )
    )
    half = JIMME_HALF_WIDTH
    storefront_surround(frame, mortar, -half, half, 0.05, JIMME_TOP, JIMME_OPENING, 0.018)
    # Shallow glazed tile relief with alternating seams.
    for row in range(41):
        low = 0.07 + row * 0.118
        high = low + 0.115
        first = -half - (0.28 if row % 2 else 0.0)
        for column in range(8):
            left = max(-half, first + column * 0.56 + 0.0015)
            right = min(half, first + (column + 1) * 0.56 - 0.0015)
            visible = ((left, right),) if low >= 2.36 else (
                (left, min(right, JIMME_OPENING[0])), (max(left, JIMME_OPENING[1]), right),
            )
            for a, b in visible:
                if b > a:
                    frame.quad(red, a, b, low, high, 0.021)

    # The plate photos show three dark panes in the timber surround, with the
    # center pane on a closed door and a narrow transom over the full entrance.
    storefront_surround(frame, dark, -1.25, 1.25, 0.10, 2.39, JIMME_OPENING, 0.042)
    frame.quad(glass, -1.10, 1.10, 0.17, 2.29, 0.044)
    for x in (-1.10, -0.50, 0.50, 1.10):
        frame.box(wood, x - 0.053, x + 0.053, 0.16, 2.31, 0.041, 0.064)
    for y, left, right, width in (
        (0.20, -1.12, 1.12, 0.11), (2.15, -1.12, 1.12, 0.064),
        (2.30, -1.13, 1.13, 0.083), (0.97, -0.49, 0.49, 0.14),
    ):
        frame.box(wood, left, right, y - width / 2, y + width / 2, 0.044, 0.071)
    frame.box(metal, -0.43, -0.399, 0.90, 1.08, 0.071, 0.089)
    frame.box(stone, -1.25, 1.25, 0.052, 0.17, 0.018, 0.079)

    frame.box(red, -1.49, 1.49, 2.37, 3.11, 0.023, 0.085)
    frame.box(dark, -1.54, 1.54, 3.08, 3.15, 0.030, 0.15)
    frame.box(metal, -1.55, 1.55, 3.079, 3.105, 0.148, 0.158)
    frame.box(white, -1.24, 1.24, 2.50, 2.98, 0.084, 0.091)
    jimme_letters(frame, ink)

    write_marathi(frame, ink, "jimme", 0.0, 2.535, 0.095, 1.83, 0.191)

    for center in (-0.83, 0.83):
        frame.box(dark, center - 0.51, center + 0.51, 3.49, 4.79, 0.023, 0.042)
        for a, b in ((center - 0.465, center - 0.015), (center + 0.015, center + 0.465)):
            frame.box(shutter, a, b, 3.53, 4.74, 0.041, 0.057)
            frame.quad(white, a + 0.032, b - 0.032, 3.57, 4.69, 0.059)
        frame.box(red, center - 0.55, center + 0.55, 4.78, 4.89, 0.023, 0.107)


def misu_front(frame, materials):
    """Build the photographed cream fascia and narrow striped valance."""
    cream, cocoa, ink, wood, glass, white = (
        materials[key] for key in ("cream", "cocoa", "ink", "wood", "glass", "white")
    )
    storefront_surround(frame, cream, -1.55, 1.55, 0.05, 2.74, MISU_OPENING, 0.017)
    storefront_surround(frame, cocoa, -1.32, 1.32, 0.09, 2.46, MISU_OPENING, 0.025)
    frame.quad(glass, -1.25, 1.25, 0.15, 2.40, 0.028)
    for x in (-1.27, -0.42, 0.42, 1.27):
        frame.box(wood, x - 0.040, x + 0.040, 0.15, 2.42, 0.025, 0.058)
    for y in (0.17, 2.20, 2.41):
        frame.box(wood, -1.28, 1.28, y - 0.03, y + 0.03, 0.027, 0.059)
    frame.box(cocoa, 0.329, 0.357, 0.87, 1.17, 0.059, 0.072)

    # The photograph shows alternating cocoa and cream fabric along the
    # eave. The shallow relief keeps it inside the existing façade envelope.
    for i in range(18):
        a = -1.58 + 3.16 * i / 18
        b = -1.58 + 3.16 * (i + 1) / 18
        textile = cream if i % 2 else cocoa
        textile.face([frame.p(a, 2.52, 0.110), frame.p(b, 2.52, 0.110),
                      frame.p(b, 2.63, 0.050), frame.p(a, 2.63, 0.050)], frame.nb)
        frame.quad(textile, a, b, 2.465, 2.52, 0.110)

    top = [(1.52 - 3.04 * i / 24, 3.028 + 0.050 * math.cos(i * math.tau / 8))
           for i in range(25)]
    profile = [(-1.52, 2.633), (1.52, 2.633), *top]
    cream.face([frame.p(x, y, 0.061) for x, y in profile], frame.nb)
    write_marathi(frame, ink, "misu", 0.62, 2.744, 0.066, 1.17, 0.195)
    rim = [(-0.80 + 0.175 * math.cos(i * math.tau / 32),
            2.846 + 0.175 * math.sin(i * math.tau / 32)) for i in range(32)]
    white.face([frame.p(x, y, 0.066) for x, y in rim], frame.nb)
    write_sign(frame, cocoa, "mr", -0.80, 2.932, 0.071, 0.117, 0.038)
    dessert_mark(frame, cocoa, -0.80, 2.852, 0.071, 0.71)
    write_sign(frame, cocoa, "MISU", -0.80, 2.710, 0.071, 0.184, 0.051)


def build(collection):
    jimme_palette = {
        "red": ((0.61, 0.030, 0.019), 0.55),
        "mortar": ((0.235, 0.035, 0.027), 0.88),
        "ink": ((0.014, 0.013, 0.012), 0.85),
        "white": ((0.76, 0.729, 0.652), 0.80),
        "dark": ((0.021, 0.017, 0.016), 0.43),
        "wood": ((0.251, 0.105, 0.041), 0.53),
        "glass": ((0.69, 0.76, 0.74), 0.22),
        "stone": ((0.27, 0.258, 0.235), 0.92),
        "shutter": ((0.49, 0.45, 0.41), 0.76),
        "metal": ((0.30, 0.304, 0.275), 0.58),
    }
    misu_palette = {
        "cream": ((0.77, 0.689, 0.525), 0.80),
        "cocoa": ((0.227, 0.095, 0.052), 0.70),
        "ink": ((0.061, 0.039, 0.025), 0.86),
        "wood": ((0.49, 0.289, 0.138), 0.58),
        "glass": ((0.75, 0.73, 0.66), 0.20),
        "white": ((0.95, 0.896, 0.748), 0.70),
    }
    jimme_palette.update({
        "room_wall": ((0.76, 0.713, 0.629), 0.92),
        "room_floor": ((0.38, 0.31, 0.24), 0.85),
        "room_roof": ((0.29, 0.21, 0.14), 0.94),
        "room_table": ((0.86, 0.83, 0.76), 0.68),
        "room_wood": ((0.38, 0.273, 0.158), 0.74),
        "room_seat": ((0.241, 0.177, 0.129), 0.80),
        "room_lamp": ((1.0, 0.89, 0.72), 0.32),
    })
    misu_palette.update({
        "room_wall": ((0.92, 0.865, 0.785), 0.92),
        "room_floor": ((0.75, 0.624, 0.467), 0.83),
        "room_roof": ((0.43, 0.30, 0.20), 0.89),
        "room_table": ((0.91, 0.84, 0.73), 0.70),
        "room_wood": ((0.60, 0.411, 0.25), 0.64),
        "room_seat": ((0.63, 0.385, 0.323), 0.74),
        "room_lamp": ((1.0, 0.89, 0.72), 0.32),
    })
    objects = []
    for way, label, edge, center, palette, model, room in (
        (JIMME_WAY, "Jimme", JIMME_EDGE, JIMME_CENTER, jimme_palette, jimme_front, jimme_room),
        (MISU_WAY, "Misu", MISU_EDGE, MISU_CENTER, misu_palette, misu_front, misu_room),
    ):
        materials = {}
        for name, (color, roughness) in palette.items():
            material_name = f"east_retail_{label.lower()}_{name}"
            options = {}
            if name == "glass":
                options["alpha"] = 0.115
            if name.startswith("room_"):
                # A low baked fill preserves visible material colors in the
                # unlit map shell. Only the actual fixture lenses are bright.
                options.update(emit=color, emit_strength=1.2 if name == "room_lamp" else 0.29)
            material = M(material_name, color, roughness, **options)
            if name == "glass":
                material.surface_render_method = "BLENDED"
                material.use_backface_culling = False
            materials[name] = Bucket(f"V1_EastRetail_{label}_{name}", material)
        room(storefront_frame(edge, center), materials)
        frame = storefront_frame(edge, center)
        if way == MISU_WAY:
            # Use less than 2.4 cm of relief on the cap's 4 cm road margin.
            # Keep the independent world-facing unit normal for shading.
            frame.n = tuple(component * 0.21 for component in frame.n)
        model(frame, materials)
        for material in materials.values():
            if material.f:
                obj = material.build(collection)
                obj["east_retail_way"] = way
                objects.append(obj)
    return objects
