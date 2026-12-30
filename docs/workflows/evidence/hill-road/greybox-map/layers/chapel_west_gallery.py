"""Covered timber gallery immediately west of the former Scarlett Heritage site."""

import math
from pathlib import Path

import numpy as np

from L2_facades import Bucket, Frame, M, WEA, clip_rect
from chapel_frontages import edges, wall_with_openings
from chapel_tarp_mesh import cloth_patch, smooth_cloth
from ranwar_timber_access import tag_collision
from solid_architecture import roof_volume


WAY_ID = 357472189
# OSM survey ring, rotated so its first edge follows Chapel Road from west to east.
FOOTPRINT = ((190.17, -391.67), (187.84, -400.54), (175.10, -396.50),
             (177.54, -387.72), (178.37, -387.97))
ENTRY_XZ = (188.45, -398.23)
ENTRY_WIDTH = 1.10
GALLERY_FLOOR = 3.22
EAVE = 5.67
RIDGE = 6.47
FRONT_EAVE = 0.27
PORCH_START = 4.02
RETURN_DEPTH = 3.06
PLINTH_HEIGHT = 0.86
SIDE_GATE = (0.82, 1.88)


def facade_mask(vertices_xz, heights):
    """Remove the original T2 bay detail along this building's wall lines."""
    centers = vertices_xz.mean(axis=1)
    matched = np.zeros(len(centers), dtype=bool)
    for start, length, along, normal in edges(FOOTPRINT):
        offset = centers - start
        station, depth = offset @ along, offset @ normal
        matched |= ((station >= -0.08) & (station <= length + 0.08)
                    & (depth >= -0.16) & (depth <= 0.53) & (heights.min(axis=1) <= 6.1))
    return matched


def _screen(frame, mesh, left, right, sill, head, depth):
    """Diamond grille ribbons clipped inside each timber sash."""
    width, height = right - left, head - sill
    half_bar, spacing = 0.0036, 0.089
    for sign in (-1, 1):
        for index in range(-math.ceil(height / spacing), math.ceil((width + height) / spacing) + 1):
            offset = left + index * spacing
            band = [(offset - half_bar, sill), (offset + half_bar, sill),
                    (offset + sign * height + half_bar, head), (offset + sign * height - half_bar, head)]
            ribbon = clip_rect(band, left, right, sill, head)
            if len(ribbon) < 3:
                continue
            area = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(ribbon, ribbon[1:] + ribbon[:1]))
            if abs(area) > 1e-5:
                mesh.face([frame.p(s, h, depth) for s, h in ribbon], frame.nb)


def _upper_gallery(frame, mesh, start, end, bays):
    pitch = (end - start) / bays
    mesh_box = frame.box
    for y in (GALLERY_FLOOR - 0.045, 4.01, 5.32):
        mesh_box(mesh["timber"], start, end, y, y + 0.09, -0.13, 0.06, "FLRTB")
    for index in range(bays + 1):
        station = start + index * pitch
        mesh_box(mesh["timber"], station - 0.049, station + 0.049, GALLERY_FLOOR, EAVE, -0.14, 0.062, "FLRTB")
    for index in range(bays):
        a, b = start + index * pitch + 0.065, start + (index + 1) * pitch - 0.065
        frame.quad(mesh["shade"], a, b, 4.10, 5.32, -0.087)
        middle = (a + b) / 2
        mesh_box(mesh["timber"], middle - 0.024, middle + 0.024, 4.10, 5.32, -0.075, 0.045, "FLRTB")
        for left, right in ((a, middle - 0.021), (middle + 0.021, b)):
            _screen(frame, mesh["wire"], left, right, 4.12, 5.30, 0.029)

    # Fasten the photographed canvas at the timber posts, with folds sagging between bays.
    def drape(u, v):
        station = start + u * (end - start)
        slack = math.sin(math.pi * u * bays) ** 2
        fold = math.sin(18.0 * u + v * 8.0) * math.sin(math.pi * v)
        height = GALLERY_FLOOR + .052 + .730 * v - .13 * slack * v + .024 * fold
        depth = .073 + (.118 * slack + .025 * fold) * math.sin(math.pi * v)
        return frame.p(station, height, depth)

    cloth_patch(mesh["apron"], drape, bays * 14, 8, frame.nb, uv_repeat=(1.9, .75))


def _glass_star(frame, bucket, station, height, scale):
    from st_peters_retail_frontage import bar

    points = [(station + scale * (.46 if i % 2 else 1.0) * math.sin(i * math.pi / 5),
               height + scale * (.46 if i % 2 else 1.0) * math.cos(i * math.pi / 5))
              for i in range(10)]
    for (a, y), (b, top) in zip(points, points[1:] + points[:1], strict=True):
        bar(frame, bucket, a, y, b, top, -.08, width=.008)


def _green_roof(collection, frame, mesh):
    left, right = .17, PORCH_START - .16
    back, front = -2.65, .20
    low, high = 7.21, 7.83
    panels = []
    for index in range(36):
        a = left + (right - left) * index / 36
        b = left + (right - left) * (index + 1) / 36
        ya, yb = (.021, .0) if index % 2 else (.0, .021)
        panels.append((frame.p(a, low + ya, front), frame.p(b, low + yb, front),
                       frame.p(b, high + yb, back), frame.p(a, high + ya, back)))
    for x in (.32, right - .12):
        for depth, top in ((back + .15, high), (front - .24, low)):
            frame.box(mesh["timber"], x - .034, x + .034, EAVE - .21, top, depth - .032, depth + .032, "FKLRTB")
    for depth, height in ((back + .16, high - .035), (front - .20, low + .007)):
        frame.box(mesh["timber"], left, right, height - .065, height, depth - .027, depth + .039, "FKLRTB")
    return roof_volume(collection, "V1_Cordeliers_GreenRooftopShade", panels, .028, mesh["green_roof"].mat)


def _lower_sash(frame, mesh, left, right, sill, head, finish="sash"):
    face, box = frame.quad, frame.box
    face(mesh["glass"], left + 0.045, right - 0.045, sill + 0.040, head - 0.040, -0.088)
    for x in (left, (left + right) / 2, right - 0.052):
        box(mesh[finish], x, x + 0.052, sill, head, -0.103, 0.04, "FLRTB")
    for height in (sill, head - 0.057, head - 0.35):
        box(mesh[finish], left, right, height, height + 0.054, -0.108, 0.042, "FLRTB")


def _masonry_front(frame, mesh):
    import bpy
    from bandra_studio import write_sign

    lower, upper = (2.12, 3.48, 0.40, 2.50), (2.61, 3.88, 3.57, 5.25)
    wall_with_openings(frame, mesh["masonry"], PORCH_START, EAVE + 0.40, (lower, upper))
    left, right, sill, head = lower
    frame.quad(mesh["shade"], left, right, sill, head, -0.085)
    center, radius, rise = (left + right) / 2, (right - left) / 2, 0.50
    arc = [(center - radius * math.cos(angle), head - rise + rise * math.sin(angle))
           for angle in (math.pi * i / 10 for i in range(11))]
    for (a, y), (b, next_y) in zip(arc, arc[1:]):
        if max(abs(y - head), abs(next_y - head)) > 0.0001:
            mesh["masonry"].face((frame.p(a, y, 0), frame.p(b, next_y, 0),
                                   frame.p(b, head + 0.001, 0), frame.p(a, head + 0.001, 0)), frame.nb)
    for i in range(8):
        station = left + 0.06 + i * (right - left - 0.12) / 7.0
        top = head - rise + rise * math.sqrt(1.0 - ((station - center) / radius) ** 2)
        frame.box(mesh["wire"], station - 0.012, station + 0.012, sill, top,
                  -0.041, -0.018, "FLRTB")
    _lower_sash(frame, mesh, *upper, finish="muted_sash")
    frame.box(mesh["timber"], upper[0] - 0.15, upper[1] + 0.12, 5.26, 5.31, -0.05, 0.18, "FLRTB")
    frame.box(mesh["shade"], .32, 2.31, 2.68, 3.24, -.008, .048, "FLRTB")
    font_path = Path("C:/Windows/Fonts/seguisbi.ttf")
    font = bpy.data.fonts.load(str(font_path), check_existing=True) if font_path.is_file() else None
    write_sign(frame, mesh["letters"], "Cordelier’s", 1.315, 2.921, .051, 1.77, .192, font=font)
    write_sign(frame, mesh["letters"], "• CAFE •", 1.315, 2.760, .051, 1.23, .107)


def _side_entry(frame, mesh):
    a, b = SIDE_GATE
    for x in (a, b):
        frame.box(mesh["timber"], x - .036, x + .036, .015, 1.04, -.080, .068)
    for y in (.11, .975):
        frame.box(mesh["wire"], a, b, y, y + .037, .041, .071)
    for i in range(9):
        x = a + .052 + i * (b - a - .104) / 8
        frame.box(mesh["wire"], x - .009, x + .009, .12, 1.00, .045, .065)
    frame.box(mesh["collision"], a, b, .04, 1.01, .041, .071)
    frame.box(mesh["plinth"], a, b, -.025, .11, -.21, .067, "FLRTB")


def _roadside_apron(frame, mesh, width):
    # The café-side pavement follows the projecting front and yields at both
    # ends of the bend. Keep the outside edge clear of the 3.60 m travel band.
    outline = ((.22, .04), (.89, .67), (width - .77, .83), (width - .08, .23), (width - .08, .04))
    deck = [frame.p(x, .163, depth) for x, depth in outline]
    mesh["paving"].face(deck, (0.0, 0.0, 1.0))
    mesh["collision"].face(deck, (0.0, 0.0, 1.0))
    for (a, first), (b, second) in zip(outline[:3], outline[1:4], strict=True):
        face = (frame.p(a, .095, first), frame.p(b, .095, second),
                frame.p(b, .163, second), frame.p(a, .163, first))
        mesh["paving"].face(face, frame.nb)


def _roof(frame, mesh, width):
    # The masonry body closes below the projecting gallery roof. The covered
    # corner has a short clay-tile gable facing its return next to Scarlett.
    deck = [(x, -z, EAVE - 0.20) for x, z in FOOTPRINT]
    mesh["deck"].face(deck, (0, 0, 1))
    mesh["collision"].face(deck, (0, 0, 1))
    left = PORCH_START - 0.22
    rear, saddle = -RETURN_DEPTH - 0.33, -1.56
    end_normal = tuple(edges(FOOTPRINT))[1][3]
    skew = -sum(n * side for n, side in zip(frame.n, end_normal)) / sum(
        t * side for t, side in zip(frame.t, end_normal))

    def verge(depth, overhang):
        return width + depth * skew + overhang

    for edge in (FRONT_EAVE, rear):
        face = (frame.p(left, EAVE, edge), frame.p(verge(edge, 0.065), EAVE, edge),
                frame.p(verge(saddle, 0.065), RIDGE, saddle), frame.p(left, RIDGE, saddle))
        span = verge(edge, 0.065) - left
        slope = math.hypot(edge - saddle, RIDGE - EAVE)
        uv = ((0, 0), (span / 3.6, 0), (span / 3.6, slope / 3.6), (0, slope / 3.6))
        mesh["tile"].face(face, (0, 0, 1), uv)
        mesh["collision"].face(face, (0, 0, 1))
        underside = tuple((x, y, z - 0.072) for x, y, z in face)
        mesh["timber"].face(underside, (0, 0, -1))
        mesh["timber"].face((face[0], face[1], underside[1], underside[0]), frame.nb)
        mesh["timber"].face((face[1], face[2], underside[2], underside[1]), frame.tb)

    for fraction in (0.13, 0.30, 0.47, 0.65, 0.82):
        depth = FRONT_EAVE + fraction * (rear - FRONT_EAVE)
        run = (FRONT_EAVE - depth) / (FRONT_EAVE - saddle) if depth >= saddle else (depth - rear) / (saddle - rear)
        underside = EAVE + (RIDGE - EAVE) * run - 0.072
        frame.box(mesh["timber"], verge(depth, -0.26), verge(depth, 0.060), underside - 0.108, underside,
                  depth - 0.028, depth + 0.028, "FLRTB")
    return_gable = (frame.p(verge(FRONT_EAVE - 0.14, -0.035), EAVE - 0.09, FRONT_EAVE - 0.14),
                    frame.p(verge(rear + 0.10, -0.035), EAVE - 0.09, rear + 0.10),
                    frame.p(verge(saddle, -0.035), RIDGE - 0.10, saddle))
    mesh["shade"].face(return_gable, frame.tb)
    mesh["collision"].face(return_gable, frame.tb)
    frame.box(mesh["timber"], verge(saddle, -0.083), verge(saddle, -0.008), EAVE - 0.10, RIDGE - 0.14,
              saddle - 0.042, saddle + 0.042, "FLRTB")


def build(collection):
    """Build the estimated gallery details, retaining the closed street entry."""
    materials = {
        "masonry": M("chapel_west_worn_render", (0.28, 0.28, 0.27), 0.95, **WEA),
        "timber": M("chapel_west_dark_timber", (0.25, 0.25, 0.23), 0.91,
                    tex="chapel_timber_timber_painted.png"),
        "apron": M("chapel_west_folded_canvas_apron", (0.43, 0.38, 0.30), 0.96,
                    tex="waroda_shop_canvas.png", normal="waroda_shop_canvas_junction_normal.png", normal_strength=.26),
        "wire": M("chapel_west_diamond_wire", (0.48, 0.48, 0.43), 0.84, metal=0.13),
        "shade": M("chapel_west_screen_backing", (0.16, 0.16, 0.14), 0.88),
        "glass": M("chapel_west_recessed_glass", (0.27, 0.29, 0.25), 0.40, metal=0.04),
        "sash": M("chapel_west_honey_timber", (0.74, 0.51, 0.29), 0.81, tex="timber.jpg"),
        "muted_sash": M("chapel_west_gray_sash", (0.54, 0.54, 0.48), 0.92),
        "plinth": M("chapel_west_stone_plinth", (0.19, 0.19, 0.17), 0.94, tex="concrete.jpg"),
        "letters": M("chapel_west_cafe_letters", (0.78, 0.59, 0.27), 0.46, metal=0.25),
        "paving": M("chapel_west_cafe_apron", (0.52, 0.49, 0.42), 0.91, tex="concrete.jpg"),
        "deck": M("chapel_west_roof_slab", (0.34, 0.34, 0.30), 0.94, **WEA),
        "tile": M("chapel_west_weathered_clay_tiles", (0.50, 0.41, 0.36), 0.89,
                  tex="bandra_clay_tile.png", normal="bandra_clay_tile_normal.png", normal_strength=0.65),
        "green_roof": M("chapel_west_green_roof_panels", (.12, .40, .24), .65, **WEA),
        "glass_decoration": M("chapel_west_pale_window_stars", (.75, .70, .59), .86),
    }
    mesh = {name: Bucket(f"V1_ChapelWestGallery_{name}", material, 3.60 if name == "tile" else 1.9)
            for name, material in materials.items()}
    mesh["collision"] = Bucket("V1_ChapelWestGallery_collision", materials["plinth"])
    walls = [(Frame(start, along, normal), length) for start, length, along, normal in edges(FOOTPRINT)]
    front, width = walls[0]
    _roadside_apron(front, mesh, width)
    entry = sum((a - b) * tangent for a, b, tangent in zip(ENTRY_XZ, front.o, front.t))

    for index, (frame, length) in enumerate(walls):
        gallery_end = (width, RETURN_DEPTH, 0.0, 0.0, 0.0)[index]
        gallery_start = PORCH_START if index == 0 else 0.0
        if gallery_end > gallery_start:
            frame.quad(mesh["masonry"], gallery_start, gallery_end, -0.06, EAVE, -0.27)
        if gallery_end < length:
            frame.quad(mesh["masonry"], gallery_end, length, -0.06, EAVE - 0.20, 0.0)
        frame.quad(mesh["collision"], 0, length, -0.06, EAVE, 0.0)
        if index != 0:
            frame.box(mesh["plinth"], 0, length, -0.05, 0.30, -0.045, 0.035, "FLRTB")
    _masonry_front(front, mesh)
    east_return = walls[1][0]

    left, right = entry - ENTRY_WIDTH / 2, entry + ENTRY_WIDTH / 2
    front.box(mesh["plinth"], PORCH_START, left, -0.055, PLINTH_HEIGHT, -0.13, 0.055)
    front.box(mesh["plinth"], right, width, -0.055, PLINTH_HEIGHT, -0.13, 0.055)
    gate_left, gate_right = SIDE_GATE
    for a, b in ((0.0, gate_left), (gate_right, RETURN_DEPTH)):
        east_return.box(mesh["plinth"], a, b, -0.055, PLINTH_HEIGHT, -0.13, 0.055)
    _side_entry(east_return, mesh)
    for low, high, sill in ((PORCH_START + 0.15, left - 0.10, PLINTH_HEIGHT),
                            (left, right, 0.11), (right + 0.10, width - 0.115, PLINTH_HEIGHT)):
        _lower_sash(front, mesh, low, high, sill, 2.88)
    for start, end, sill in ((0.0, gate_left, PLINTH_HEIGHT), (gate_left, gate_right, .11),
                             (gate_right, RETURN_DEPTH, PLINTH_HEIGHT)):
        _lower_sash(east_return, mesh, start + 0.06, end - 0.06, sill, 2.86)
        _glass_star(east_return, mesh["glass_decoration"], (start + end) / 2, 2.23, .111)
    for station, height, size in ((left - .35, 2.27, .093), (right + .41, 2.34, .124), (right + .77, 2.04, .085)):
        _glass_star(front, mesh["glass_decoration"], station, height, size)
    for station in (PORCH_START + 0.055, left - 0.035, right + 0.045, width - 0.055):
        front.box(mesh["timber"], station - 0.062, station + 0.062, 0.02,
                  GALLERY_FLOOR + 0.06, -0.11, 0.075)
    for station in (0.045, 1.03, 2.04, RETURN_DEPTH - 0.045):
        east_return.box(mesh["timber"], station - 0.052, station + 0.052, PLINTH_HEIGHT,
                        GALLERY_FLOOR + 0.06, -0.11, 0.075)
    front.box(mesh["plinth"], left - 0.025, right + 0.025, -0.035, 0.11, -0.15, 0.04, "FLRTB")
    for frame, lo, hi in ((front, PORCH_START, width), (east_return, 0.0, RETURN_DEPTH)):
        frame.box(mesh["timber"], lo, hi, 2.87, GALLERY_FLOOR + 0.04, -0.136, 0.068)
        _upper_gallery(frame, mesh, lo + 0.055, hi - 0.065, 3)
    front.box(mesh["timber"], PORCH_START - 0.031, width + 0.03, EAVE - 0.14,
              EAVE - 0.045, -0.11, FRONT_EAVE, "FLRTB")
    _roof(front, mesh, width)

    result = [_green_roof(collection, front, mesh)]
    for name, bucket in mesh.items():
        if not bucket.f:
            continue
        obj = bucket.build(collection)
        if name == "collision":
            tag_collision(obj)
        else:
            obj["bandra_section"] = "architecture"
        if name == "apron":
            smooth_cloth(obj)
        obj["chapel_west_gallery_site"] = WAY_ID
        result.append(obj)
    return result
