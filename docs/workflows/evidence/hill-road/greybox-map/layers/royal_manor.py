"""Royal Manor at the St. Roque Road bend, from its mapped parcel and 2024 views."""

from math import cos, hypot, pi, sin


WAY_ID = 356295170
PAVEMENT = "V1_RoyalManor_Pavement"
PREFIX = "V1_RoyalManor_"
FOOTPRINT = ((218.07, -100.20), (218.58, -106.47), (215.75, -106.81), (215.33, -109.68),
             (206.22, -110.74), (206.44, -111.98), (189.92, -115.08), (170.36, -113.92),
             (170.00, -101.91), (181.42, -101.55), (181.90, -99.11), (186.23, -98.75),
             (186.84, -101.23), (191.30, -100.85), (191.31, -105.96), (194.30, -105.96),
             (194.11, -99.86), (206.20, -99.49))
LOWER_EAST_EDGE = 216.94
# Station, offset from mapped center to curb road face, clear paver width.
PROFILE = ((5.50, 3.0, 0.99), (8.00, 2.76, 0.94), (10.20, 2.17, 0.89),
           (12.20, 1.42, 0.86), (13.70, 1.18, 0.86), (19.30, 1.18, 0.86),
           (21.00, 1.32, 0.86), (24.10, 1.93, 0.91), (27.60, 2.76, 0.98),
           (30.00, 3.00, 1.04))
GATE = (12.58, 15.91)
KERB_WIDTH = 0.13
FLOOR_HEIGHT = 21.30
PLINTH = 3.06
ALL = "FLRTBK"


def profile_at(station):
    for (start, d0, width0), (end, d1, width1) in zip(PROFILE, PROFILE[1:]):
        if station <= end:
            t = (station - start) / (end - start)
            return d0 + (d1 - d0) * t, width0 + (width1 - width0) * t
    return PROFILE[-1][1:]


def lower_outline():
    """Set the road-facing stilt wall back inside the pinned upper footprint."""
    result = []
    for a, b in zip(FOOTPRINT, FOOTPRINT[1:] + FOOTPRINT[:1]):
        if a[0] <= LOWER_EAST_EDGE:
            result.append(a)
        if (a[0] <= LOWER_EAST_EDGE) != (b[0] <= LOWER_EAST_EDGE):
            fraction = (LOWER_EAST_EDGE - a[0]) / (b[0] - a[0])
            result.append((LOWER_EAST_EDGE, a[1] + (b[1] - a[1]) * fraction))
    return result


def prepare(road, lane, current_drivable):
    from shapely.geometry import LineString, Polygon
    from shapely.ops import substring

    start, following = road.coords[:2]
    distance = hypot(following[0] - start[0], following[1] - start[1])
    along = ((following[0] - start[0]) / distance, (following[1] - start[1]) / distance)
    parcel = (-along[1], along[0])

    def at(station, lateral):
        return tuple(a + b * station + c * lateral for a, b, c in zip(start, along, parcel))

    stages = {point[0] for point in PROFILE}
    stages.update((*GATE, GATE[0] - 0.58, GATE[1] + 0.58))
    stages.update(round(PROFILE[0][0] + i * 0.53, 4) for i in range(1, 47)
                  if PROFILE[0][0] + i * 0.53 < PROFILE[-1][0])
    stations = sorted(stages)
    sections = []
    for station in stations:
        offset, width = profile_at(station)
        # Ground-level transitions span the threshold with a flat driveway crossing.
        to_gate = max(GATE[0] - station, station - GATE[1], 0.0)
        level = 0.050 + 0.057 * min(1.0, to_gate / 0.58)
        sections.append((station, at(station, offset), at(station, offset + KERB_WIDTH),
                         at(station, offset + KERB_WIDTH + width), level))
    sidewalk = Polygon([p[1] for p in sections] + [p[3] for p in reversed(sections)])
    if not sidewalk.is_valid or sidewalk.intersection(lane).area > 0.002:
        raise ValueError("Royal Manor sidewalk intrudes into the protected travel envelope")
    if sidewalk.intersection(Polygon(lower_outline())).area > 0.002:
        raise ValueError("Royal Manor sidewalk intersects the recessed ground-floor shell")
    if lane.difference(current_drivable.difference(sidewalk).buffer(0.025)).area > 0.025:
        raise ValueError("Royal Manor loses its measured 3.30 m passing envelope")

    def boundary_point(station):
        offset, width = profile_at(station)
        return at(station, offset + KERB_WIDTH + width + 0.23)

    # The closed boundary returns meet the recessed building instead of stopping
    # in the verge. The outside of the stone pillars stays behind the pavers.
    shell = Polygon(lower_outline())
    ends = (10.20, 18.45)
    returns = []
    for station in ends:
        outside = boundary_point(station)
        ray = LineString((outside, at(station, profile_at(station)[0] + 8.0)))
        depth = ray.intersection(shell)
        if depth.is_empty or depth.geom_type != "LineString":
            raise ValueError("The Royal Manor boundary return is missing its parcel tie")
        tie = min(ray.project(point) for point in depth.boundary.geoms)
        returns.append((outside, ray.interpolate(tie + 0.12).coords[0]))
    wall = (returns[0], (boundary_point(ends[0]), boundary_point(GATE[0])),
            (boundary_point(GATE[1]), boundary_point(ends[1])), returns[1])
    gate = (boundary_point(GATE[0]), boundary_point(GATE[1]))
    paint = substring(road, 0.0, 34.0).buffer(3.20, cap_style="round")
    return {"sections": sections, "walls": wall, "gate": gate}, sidewalk, paint



def facade_mask(vertices_xz, heights):
    """Remove generic shop and apartment attachments on the replaced host only."""
    import numpy as np

    center = vertices_xz.mean(axis=1)
    ring = np.asarray(FOOTPRINT)
    broad = (np.all(center >= ring.min(axis=0) - 0.90, axis=1)
             & np.all(center <= ring.max(axis=0) + 0.90, axis=1)
             & (heights.min(axis=1) < 21.75))
    selected = np.flatnonzero(broad)
    nearest = np.full(len(selected), np.inf)
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        segment = b - a
        relative = center[selected] - a
        at = np.clip((relative @ segment) / (segment @ segment), 0.0, 1.0)
        nearest = np.minimum(nearest, np.linalg.norm(relative - at[:, None] * segment, axis=1))
    result = np.zeros(len(center), dtype=bool)
    result[selected] = nearest <= 0.79
    return result


def pavement(collection, section):
    """Lay the warm pavers and low curb with a road-grade gate crossing."""
    import bpy

    materials = [bpy.data.materials[name] for name in ("mat_L1_pavers", "mat_L1_kerb")]
    vertices, faces, slots, uvs = [], [], [], []

    def face(points, height, uv, slot):
        first = len(vertices)
        vertices.extend((x, -z, level) for (x, z), level in zip(points, height))
        faces.append(tuple(range(first, first + len(points))))
        slots.append(slot)
        uvs.extend(uv)

    for a, b in zip(section, section[1:]):
        _, a_out, a_curb, a_in, a_y = a
        _, b_out, b_curb, b_in, b_y = b
        for points in ((a_out, a_curb, b_curb, b_out), (a_curb, a_in, b_in, b_curb)):
            face(points, (a_y, a_y, b_y, b_y), [(x / 1.3, -z / 1.3) for x, z in points], 0)
        face((a_out, a_out, b_out, b_out), (0.037, a_y, b_y, 0.037),
             [(a[0] / 1.30, 0.0), (a[0] / 1.30, a_y / .15),
              (b[0] / 1.30, b_y / .15), (b[0] / 1.30, 0.0)], 1)
    mesh = bpy.data.meshes.new(PAVEMENT)
    mesh.from_pydata(vertices, [], faces)
    for material in materials:
        mesh.materials.append(material)
    for poly, slot in zip(mesh.polygons, slots):
        poly.material_index = slot
    uv = mesh.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [value for pair in uvs for value in pair])
    mesh.update()
    obj = bpy.data.objects.new(PAVEMENT, mesh)
    collection.objects.link(obj)
    obj["osm_way"] = WAY_ID
    return obj


def outline_frames(points):
    from hill113_frontage import wall_frame

    ring = list(points)
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))
    if area < 0:
        ring.reverse()
    return (wall_frame(a, b) for a, b in zip(ring, ring[1:] + ring[:1]))


def residence(layers):
    """Build the pale six-level residential exterior above the recessed stilt line."""
    for frame, width in outline_frames(lower_outline()):
        frame.box(layers["base"], 0, width, 0.0, PLINTH, -0.23, 0.0, ALL)
        if width >= 3.0:
            count = max(1, round(width / 3.26))
            span = width / count
            for index in range(count):
                a = (index + 0.5) * span
                half = min(0.72, span * 0.26)
                frame.box(layers["dark"], a - half, a + half, 0.40, 2.69, -0.008, 0.033, "FLRT")
                for offset in (-half - 0.17, half + 0.17):
                    frame.box(layers["stone"], a + offset - 0.095, a + offset + 0.095,
                              0.055, PLINTH, 0.015, 0.175, "FLRT")
    layers["base"].face([(x, -z, PLINTH) for x, z in FOOTPRINT], (0.0, 0.0, -1.0))
    layers["base"].face([(x, -z, FLOOR_HEIGHT) for x, z in FOOTPRINT], (0.0, 0.0, 1.0))
    for frame, width in outline_frames(FOOTPRINT):
        frame.box(layers["base"], 0.0, width, PLINTH, FLOOR_HEIGHT, -0.22, 0.0, ALL)
        frame.quad(layers["sand"], 0.02, width - 0.02, 3.18, 9.36, 0.016)
        for n in range(12):
            y = 3.18 + n * 0.50
            frame.quad(layers["joint"], 0.03, width - 0.03, y, y + 0.018, 0.019)
        for y, lip, ledge in ((3.13, 0.19, 0.32), (9.38, 0.32, 0.20),
                             (20.90, 0.35, 0.25), (21.12, 0.44, 0.09)):
            frame.box(layers["cornice"], 0, width, y, y + ledge, -0.04, lip, "FLRTB")
        if width < 1.85:
            continue
        count = max(1, round(width / 4.15))
        pitch = width / count
        for i in range(count):
            at = (i + 0.5) * pitch
            half = min(1.24, pitch * 0.32)
            if width <= 2.65:
                half *= 0.46
            for index, y in enumerate((4.02, 7.00, 9.96, 12.86, 15.76, 18.66)):
                shade = 0.10 if index % 3 else 0.16
                frame.box(layers["dark"], at - half, at + half, y, y + 1.48, 0.02, 0.055, "FLRT")
                frame.quad(layers["glazing"], at - half + 0.048, at + half - 0.048,
                           y + 0.07, y + 1.43, 0.060)
                frame.box(layers["cornice"], at - half - 0.10, at + half + 0.10, y - 0.09,
                          y + 0.004, 0.022, 0.19, "FT")
                frame.box(layers["shade"], at - half - 0.08, at + half + 0.08,
                          y + 1.45, y + 1.525, .041, shade + 0.12, "FLRT")
                for bar in range(1, int(2 * half / 0.15) + 1):
                    a = at - half + 2 * half * bar / (int(2 * half / 0.15) + 1)
                    frame.box(layers["window_bars"], a - 0.011, a + 0.011, y + 0.04, y + 1.44, .071, .098, "FLRT")
            if width >= 3.2:
                for a in (at - half - 0.21, at + half + 0.21):
                    frame.box(layers["cornice"], a - 0.11, a + 0.11, 9.44, 20.62, 0.015, 0.15, "FLRT")
                    for y, breadth, depth in ((20.36, .168, .235), (20.53, .19, .266), (20.70, .22, .30)):
                        frame.box(layers["cornice"], a - breadth, a + breadth, y, y + .15, .017, depth, "FLRT")


def iron_line(layer, frame, start, end, depth, width=0.021):
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = hypot(dx, dy)
    x, y = -dy * width / length, dx * width / length
    layer.face([frame.p(a, h, depth) for a, h in
                ((start[0] - x, start[1] - y), (end[0] - x, end[1] - y),
                 (end[0] + x, end[1] + y), (start[0] + x, start[1] + y))], frame.nb)


def boundary(layers, plan, collection):
    from anzar_villa_frontage import lettering
    from hill113_frontage import wall_frame

    def pier(frame, a):
        for low, high, radius in ((0.04, 0.18, .205), (0.18, 1.39, .175),
                                  (1.39, 1.52, .212), (1.52, 1.57, .142)):
            frame.box(layers["stone"], a - radius, a + radius, low, high, -radius, radius, ALL)
        frame.box(layers["iron"], a - .079, a + .079, 1.57, 1.64, -.077, .077, ALL)
        frame.box(layers["lantern"], a - .071, a + .071, 1.64, 1.808, -.073, .073, ALL)
        for offset in (-.071, .071):
            frame.box(layers["iron"], a + offset - .011, a + offset + .011, 1.633, 1.82,
                      -.076, .076, "FLR")
        frame.prism(layers["iron"], ((a - .095, 1.808), (a + .095, 1.808),
                                    (a + .038, 1.86), (a - .038, 1.86)), -.094, .094)

    paths = plan["walls"]
    for run, path in enumerate(paths):
        frame, width = wall_frame(*path)
        frame.box(layers["stone"], 0, width, .03, .59, -.18, .17, ALL)
        count = max(2, round(width / .42))
        for course in range(3):
            for index in range(count):
                left = max(0.008, width * (index - (0.30 if course % 2 else 0.0)) / count + .013)
                right = min(width - 0.012, width * (index + 1.13) / count - .015)
                if right - left < .05:
                    continue
                top = .204 + course * .183
                material = "rubble" if (index * 7 + course * 11 + run) % 3 else "stone"
                frame.box(layers[material], left, right, top - .165, top, -.02, .188, "FLRT")
        def crest(a):
            return .648 + (.20 * (2 * a / width - 1) ** 2 if run in (1, 2) else 0.0)

        for step in range(12):
            a, b = width * step / 12, width * (step + 1) / 12
            y0, y1 = crest(a), crest(b)
            frame.prism(layers["rubble"], ((a, .58), (b, .58), (b, y1), (a, y0)), -.17, .17)
            frame.prism(layers["coping"], ((a, y0 - .011), (b, y1 - .011), (b, y1 + .042), (a, y0 + .042)),
                        -.22, .206)
        for index in range(1, max(2, int(width / .125))):
            a = index * width / max(2, int(width / .125))
            frame.box(layers["iron"], a - .009, a + .009, crest(a) + .035, 1.20, -.019, .018, "FLRT")
        frame.box(layers["iron"], 0.0, width, 1.137, 1.170, -.023, .022, "FLRT")
        if run in (1, 2):
            pier(frame, 0 if run == 1 else width)

    frame, width = wall_frame(*plan["gate"])
    pier(frame, 0.0)
    pier(frame, width)
    for a, b in ((.19, width / 2 - .022), (width / 2 + .022, width - .19)):
        for edge in (a, b):
            frame.box(layers["iron"], edge - .021, edge + .021, .09, 1.47, -.058, .062, ALL)
        for h in (.14, .41, 1.18, 1.44):
            frame.box(layers["iron"], a, b, h, h + .034, -.051, .063, "FLRT")
        for n in range(7):
            y = .449 + n * .100
            frame.box(layers["wood"], a + .031, b - .031, y, y + .083, -.011, .035, ALL)
        middle = (a + b) / 2
        for side, y in ((1, 1.31), (-1, .29)):
            for k in range(4):
                center = a + (b - a) * (.16 + k * .225)
                points = [(center + .088 * cos(step * pi / 6), y + side * .062 * sin(step * pi / 6))
                          for step in range(13)]
                for vertex, nect in zip(points, points[1:]):
                    iron_line(layers["iron"], frame, vertex, nect, .067, width=.008)
        frame.box(layers["iron"], middle - .13, middle + .13, .098, .132, -.035, .051, "FT")
    frame.box(layers["iron"], width / 2 - .023, width / 2 + .028, .12, 1.47, .038, .067, ALL)

    plaque_frame, length = wall_frame(*paths[2])
    s = length * .56
    plaque_frame.box(layers["coping"], s - .53, s + .53, .31, .54, .177, .209, ALL)
    plaque = lettering(plaque_frame, collection, layers["iron"].mat, "ROYAL MANOR",
                       (s, .43, .212), .119, .95)
    plaque.name = PREFIX + "Address"
    plaque["lod"] = 0
    return plaque


def build(collection, plan):
    from L2_facades import Bucket, M

    materials = {
        "base": ((.89, .875, .831), .88, {"tex": "gen_L2_plaster_soft.png"}),
        "cornice": ((.905, .895, .86), .83, {}),
        "sand": ((.83, .784, .675), .88, {"tex": "gen_L2_plaster_soft.png"}),
        "joint": ((.69, .628, .525), .95, {}),
        "dark": ((.29, .282, .252), .89, {}),
        "glazing": ((.30, .34, .365), .36, {"metal": .16}),
        "shade": ((.43, .357, .292), .76, {}),
        "stone": ((.645, .542, .399), .89, {"tex": "weathered_paint.jpg", "normal": "weathered_paint_normal.png"}),
        "rubble": ((.56, .465, .336), .92, {"tex": "weathered_paint.jpg", "normal": "weathered_paint_normal.png"}),
        "coping": ((.66, .568, .443), .89, {"tex": "gen_L2_plaster_soft.png"}),
        "iron": ((.175, .179, .16), .56, {"metal": .50}),
        "wood": ((.364, .266, .184), .73, {"tex": "weathered_paint.jpg"}),
        "lantern": ((.86, .758, .48), .43, {}),
    }
    layers = {key: Bucket("royal_manor_" + key, M("royal_manor_" + key, color, rough, **options))
              for key, (color, rough, options) in materials.items()}
    layers["window_bars"] = Bucket("royal_manor_window_bars", layers["iron"].mat)
    residence(layers)
    plaque = boundary(layers, plan, collection)
    objects = [pavement(collection, plan["sections"]), plaque]
    for key, layer in layers.items():
        obj = layer.build(collection)
        obj.name = PREFIX + key
        if key in {"base", "stone", "coping", "iron", "wood"}:
            obj["osm_way"] = WAY_ID
        else:
            obj["lod"] = 0
        objects.append(obj)
    return objects

