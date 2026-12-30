"""The Holy Cross and its tiled approach on the Chapel–Waroda traffic island."""

import math

NODE = 13067345320
# Turn the front gable toward Waroda and clear both mapped travel edges.
CENTER = (158.55, -469.67)
HEADING = math.radians(-35.0)
FRONT = (math.sin(HEADING), -math.cos(HEADING))
RIGHT = (-FRONT[1], FRONT[0])
GRADE = 0.149
HALF_WIDTH = 0.81
HALF_DEPTH = 0.61
EAVE = 2.34
RIDGE_RISE = 0.34
CANOPY_HALF_WIDTH = 1.00
CANOPY_BACK = -0.80
CANOPY_FRONT = 0.87
BOX = "FKLRTB"
# The paving has its own position on the apron. It does not turn with the cage.
PAVING_ORIGIN = (158.40, -469.55)
PAVING_HEADING = math.radians(10.0)
PAVING_CENTRELINE = ((1.35, -0.10), (1.35, -0.65), (1.24, -1.02), (0.92, -1.125), (0.40, -1.14))
PAVING_WIDTH = 0.90


def paving_polygon():
    from shapely.geometry import LineString

    return LineString(PAVING_CENTRELINE).buffer(PAVING_WIDTH * 0.5, cap_style="flat", join_style="round", quad_segs=4)


def elevation(a):
    return EAVE + RIDGE_RISE * (1.0 - abs(a) / CANOPY_HALF_WIDTH)


def canopy(frame, sheet, steel):
    # Ribs follow the pitch and the front and back folds expose the sheet depth.
    for left, right in ((-CANOPY_HALF_WIDTH, 0.0), (0.0, CANOPY_HALF_WIDTH)):
        for index in range(12):
            start = left + (right - left) * index / 12
            end = left + (right - left) * (index + 1) / 12
            rib = ((start, 0.0), (start + 0.22 * (end - start), 0.012),
                   (start + 0.64 * (end - start), 0.012), (end, 0.0))
            for (a, ah), (b, bh) in zip(rib, rib[1:]):
                y0, y1 = elevation(a) + ah, elevation(b) + bh
                for lower, normal in ((0.0, (0.0, 0.0, 1.0)), (0.027, (0.0, 0.0, -1.0))):
                    sheet.face((frame.p(a, y0 - lower, CANOPY_BACK), frame.p(b, y1 - lower, CANOPY_BACK),
                                frame.p(b, y1 - lower, CANOPY_FRONT), frame.p(a, y0 - lower, CANOPY_FRONT)), normal)
                for edge, direction in ((CANOPY_BACK, -1), (CANOPY_FRONT, 1)):
                    sheet.face((frame.p(a, y0 - 0.027, edge), frame.p(b, y1 - 0.027, edge),
                                frame.p(b, y1, edge), frame.p(a, y0, edge)),
                               tuple(direction * value for value in frame.nb))
    for side in (-1, 1):
        edge = side * CANOPY_HALF_WIDTH
        sheet.face((frame.p(edge, EAVE - 0.027, CANOPY_BACK), frame.p(edge, EAVE - 0.027, CANOPY_FRONT),
                    frame.p(edge, EAVE, CANOPY_FRONT), frame.p(edge, EAVE, CANOPY_BACK)),
                   tuple(side * value for value in frame.tb))
    for d in (-0.75, 0.0, 0.79):
        for a, b in ((-CANOPY_HALF_WIDTH, 0.0), (0.0, CANOPY_HALF_WIDTH)):
            y0, y1 = elevation(a) - 0.027, elevation(b) - 0.027
            frame.prism(steel, ((a, y0 - 0.044), (b, y1 - 0.044), (b, y1), (a, y0)), d - 0.022, d + 0.022)
    # The street photograph shows the small steel truss behind each open eave.
    for end in (-0.65, 0.67):
        tie_height = EAVE - 0.032
        frame.box(steel, -0.77, 0.77, tie_height, tie_height + 0.029, end - 0.018, end + 0.018, BOX)
        frame.box(steel, -0.017, 0.017, tie_height, elevation(0.0) - 0.054,
                  end - 0.018, end + 0.018, BOX)
        for side in (-1.0, 1.0):
            a = side * 0.46
            mid = elevation(a) - 0.059
            frame.prism(steel, ((0.0, tie_height), (a, mid - 0.025), (a, mid), (0.0, tie_height + 0.025)),
                        end - 0.015, end + 0.015)


def chain_link(frame, wire, left, right, bottom, top, gable=False):
    from L2_facades import clip_rect

    pitch, half_wire = 0.100, 0.003
    diagonal = top - bottom
    for slant in (-1, 1):
        for index in range(math.ceil((right - left + diagonal) / pitch) + 1):
            a = left - max(0.0, slant * diagonal) + index * pitch
            b = a + slant * diagonal
            outline = ((a - half_wire, bottom), (a + half_wire, bottom),
                       (b + half_wire, top), (b - half_wire, top))
            if gable:
                # Clip the two half-panels against their respective pitched roof lines.
                for lo, hi, slope in ((left, 0.0, RIDGE_RISE / CANOPY_HALF_WIDTH),
                                      (0.0, right, -RIDGE_RISE / CANOPY_HALF_WIDTH)):
                    transformed = [(u, v - slope * u) for u, v in outline]
                    points = clip_rect(transformed, lo, hi, bottom - abs(lo - hi) * abs(slope), top - 0.05)
                    if points:
                        points = clip_rect([(u, v + slope * u) for u, v in points], lo, hi, bottom, top)
                    if points:
                        wire.face([frame.p(u, v, 0.0) for u, v in points], frame.nb)
            else:
                points = clip_rect(outline, left, right, bottom, top)
                if points:
                    wire.face([frame.p(u, v, 0.0) for u, v in points], frame.nb)


def enclosure(frame, steel, wire, solid):
    from L2_facades import Frame

    width, depth = HALF_WIDTH - 0.055, HALF_DEPTH - 0.055
    sill, head = GRADE + 0.15, EAVE - 0.14
    panel_top = head - 0.03
    for a in (-width, width):
        for d in (-depth, depth):
            frame.box(steel, a - 0.027, a + 0.027, sill, EAVE + 0.045, d - 0.027, d + 0.027, BOX)
    for side in (-1, 1):
        d = side * depth
        a = side * width
        for y in (sill, GRADE + 1.03, head):
            frame.box(steel, -width, width, y, y + 0.032, d - 0.024, d + 0.024, BOX)
            frame.box(steel, a - 0.024, a + 0.024, y, y + 0.032, -depth, depth, BOX)
        for along in (-0.25, 0.25):
            frame.box(steel, along - 0.017, along + 0.017, sill, panel_top, d - 0.020, d + 0.020, BOX)
        frame.box(steel, a - 0.016, a + 0.016, sill, head, -0.022, 0.022, BOX)
        x, minus_z, _ = frame.p(0.0, 0.0, d)
        end = Frame((x, -minus_z), frame.t, tuple(side * component for component in frame.n))
        chain_link(end, wire, -width + 0.025, width - 0.025, sill + 0.034, panel_top)
        chain_link(end, wire, -width + 0.026, width - 0.026, head + 0.035, EAVE + RIDGE_RISE, gable=True)
        x, minus_z, _ = frame.p(a, 0.0, 0.0)
        side_face = Frame((x, -minus_z), frame.n, tuple(side * component for component in frame.t))
        chain_link(side_face, wire, -depth + 0.025, depth - 0.025, sill + 0.034, panel_top)
        frame.box(solid, -width, width, sill, head, d - 0.025, d + 0.025, BOX)
        frame.box(solid, a - 0.025, a + 0.025, sill, head, -depth, depth, BOX)
    # Photograph shows a wider center meeting stile and latch on the closed gate.
    for a in (-0.026, 0.026):
        frame.box(steel, a - 0.012, a + 0.012, sill, GRADE + 1.11, depth - 0.024, depth + 0.025, BOX)
    frame.box(steel, -0.061, 0.068, GRADE + 0.88, GRADE + 0.91, depth + 0.013, depth + 0.036, BOX)
    for side in (-1, 1):
        a = side * (width - 0.037)
        for y in (sill + 0.17, sill + 0.76):
            frame.box(steel, a - 0.039, a + 0.039, y, y + 0.025, depth + 0.012, depth + 0.039, BOX)
            frame.box(steel, a - 0.012, a + 0.012, y - 0.009, y + 0.034,
                      depth + 0.038, depth + 0.051, BOX)


def paved_approach(frame, grout, tile_materials):
    from shapely.geometry import box

    area = paving_polygon()
    rim = list(area.exterior.coords)[:-1]
    grout.face([frame.p(a, GRADE + 0.002, d) for a, d in rim], (0.0, 0.0, 1.0))
    pitch, gap = 0.142, 0.007
    left, rear, right, front = area.bounds
    for i in range(math.floor(left / pitch), math.ceil(right / pitch)):
        for j in range(math.floor(rear / pitch), math.ceil(front / pitch)):
            tile = box(i * pitch + gap, j * pitch + gap, (i + 1) * pitch, (j + 1) * pitch)
            clipped = tile.intersection(area)
            if clipped.area > 0.0005:
                target = tile_materials[(i * 13 + j * 7) % len(tile_materials)]
                ring = list(clipped.exterior.coords)[:-1]
                target.face([frame.p(a, GRADE + 0.006, d) for a, d in ring], (0.0, 0.0, 1.0))


def build_junction_holy_cross(collection):
    from L2_facades import Bucket, Frame, M, WEA
    from wanton_house_exterior import planter

    frame = Frame(CENTER, RIGHT, FRONT)
    style = {
        "plinth": ((0.35, 0.32, 0.28), .92, WEA),
        "stone": ((0.65, 0.57, 0.48), .94, WEA),
        "metal": ((0.25, 0.18, 0.14), .83, {"metal": .26}),
        "mesh": ((0.40, 0.37, 0.29), .82, {"metal": .26}),
        "roof": ((0.48, 0.47, 0.43), .77, {"metal": .28}),
        "wood": ((0.35, 0.22, 0.14), .90, {"tex": "timber.jpg"}),
        "ceramic": ((0.43, 0.23, 0.13), .92, {}),
        "soil": ((0.19, 0.14, 0.083), .96, {}),
        "foliage": ((0.28, 0.38, 0.14), .91, {}),
        "foliage_light": ((0.41, 0.50, 0.21), .88, {}),
        "grout": ((0.46, 0.42, 0.35), .94, {}),
        "tile_warm": ((0.77, 0.70, 0.58), .94, WEA),
        "tile_light": ((0.82, 0.75, 0.64), .94, WEA),
        "tile_worn": ((0.72, 0.66, 0.57), .94, WEA),
    }
    detail = {key: Bucket(f"V1_HolyCross_{key}", M(f"holy_cross_{key}", color, rough, **surface), 0.64)
              for key, (color, rough, surface) in style.items()}
    solid = Bucket("V1_HolyCross_Collision", detail["metal"].mat)
    for bucket in (detail["plinth"], solid):
        frame.box(bucket, -HALF_WIDTH, HALF_WIDTH, GRADE - 0.15, GRADE + 0.133,
                  -HALF_DEPTH, HALF_DEPTH, BOX)
    frame.box(detail["stone"], -HALF_WIDTH, HALF_WIDTH, GRADE + 0.133, GRADE + 0.153,
              -HALF_DEPTH, HALF_DEPTH, BOX)
    frame.box(detail["stone"], -0.46, 0.46, GRADE + 0.153, GRADE + 0.27, -0.45, 0.13, BOX)
    frame.box(detail["stone"], -0.36, 0.36, GRADE + 0.27, GRADE + 0.38, -0.44, -0.05, BOX)
    frame.box(detail["plinth"], -0.22, 0.22, GRADE + 0.38, GRADE + 0.55, -0.36, -0.13, BOX)
    # The timber cruciform is set inside the enclosure behind the steps.
    frame.box(detail["wood"], -0.068, 0.068, GRADE + 0.55, GRADE + 1.97, -0.31, -0.19, BOX)
    for a, b in ((-0.43, -0.068), (0.068, 0.43)):
        frame.box(detail["wood"], a, b, GRADE + 1.55, GRADE + 1.67, -0.31, -0.19, BOX)
    enclosure(frame, detail["metal"], detail["mesh"], solid)
    canopy(frame, detail["roof"], detail["metal"])
    for a, d, size, angle in ((-0.53, 0.38, 0.108, 0.50), (0.54, 0.35, 0.14, 1.24), (0.52, 0.03, 0.115, 2.0)):
        planter(frame, detail, a, d, size, angle, False)
    for key in ("ceramic", "soil", "foliage", "foliage_light"):
        bucket = detail[key]
        bucket.v = [(x, y, z + GRADE + 0.108) for x, y, z in bucket.v]
    paving_names = ["grout", "tile_warm", "tile_light", "tile_worn"]
    grout, *tiles = [detail[key] for key in paving_names]
    paved_approach(Frame(PAVING_ORIGIN, (math.cos(PAVING_HEADING), math.sin(PAVING_HEADING)),
                          (math.sin(PAVING_HEADING), -math.cos(PAVING_HEADING))), grout, tiles)
    objects = []
    for name, bucket in (*detail.items(), ("collision", solid)):
        obj = bucket.build(collection)
        if obj is None:
            continue
        obj["osm_node"] = str(NODE)
        obj["bandra_section"] = "ground" if name in paving_names else "collision" if bucket is solid else "props"
        obj["bandra_collision"] = bucket is solid
        objects.append(obj)
    return objects
