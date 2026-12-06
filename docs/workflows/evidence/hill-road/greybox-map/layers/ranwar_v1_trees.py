"""Original meter-scale foliage for the runtime Ranwar street trees."""

import math
import random

import bpy
import numpy as np
from mathutils import Vector

from common import pbr, unit_mesh
from L3_props import _uvl, tube


UP = Vector((0, 0, 1))
FORMS = {
    # Main limbs, terminal sprays, trunk flare, main fork heights, crown tip heights.
    "spreading": (6, 5, 0.094, (0.25, 0.53), (0.60, 0.91)),
    "mature": (8, 8, 0.108, (0.24, 0.52), (0.55, 0.91)),
    "upright": (6, 4, 0.081, (0.32, 0.62), (0.66, 0.93)),
    "ornamental": (5, 4, 0.073, (0.31, 0.53), (0.66, 0.91)),
    "airy": (5, 5, 0.088, (0.31, 0.52), (0.64, 0.94)),
}
SEEDS = {"spreading": 2286, "mature": 6174, "upright": 6997, "ornamental": 3655, "airy": 8295, "palm": 5327}
ATLAS_SIDE = 4
PALM_ROW = 3
BROADLEAF_ROWS = {
    "spreading": (0, 0, 1),
    "mature": (0, 1, 2),
    "upright": (1, 2, 2),
    "ornamental": (1, 2, 2),
    "airy": (0, 0, 1),
}
SPRAY_PIXELS = 256


def paint_leaf(pixels, grid, origin, delta, width, pigment, noise, *, tapered=False):
    u, v = grid
    x, y = origin
    dx, dy = delta
    length = math.hypot(dx, dy)
    along = ((u - x) * dx + (v - y) * dy) / (length * length)
    across = ((u - x) * dy - (v - y) * dx) / length
    position = np.clip(along, 0, 1)
    # A raised central vein curves through each leaf as its tip tapers.
    rib = across - np.sin(math.pi * position) * width * .14
    outline = width * np.maximum(0.0, np.sin(math.pi * position)) ** (.66 if tapered else .58)
    outline *= 1.16 - .49 * position if tapered else 1.05 - .24 * position
    signed_distance = outline - np.abs(rib)
    alpha = np.clip(.53 + signed_distance * SPRAY_PIXELS, 0, 1) * (along > 0) * (along < 1)
    midrib = .068 * np.exp(-(rib / (width * .13)) ** 2) * (1 - .75 * position)
    lateral_veins = .013 * np.cos(66 * position - 22 * np.abs(rib / width))
    curved_light = noise + midrib + lateral_veins + .043 * (1 - position) + .036 * rib / width
    active = alpha > .19
    pixels[active, :3] = np.clip(pigment + curved_light[active, None], .016, .89)
    pixels[:, :, 3] = np.maximum(pixels[:, :, 3], alpha)


def foliage_card(randomizer, row, column):
    centers = (np.arange(SPRAY_PIXELS, dtype=np.float32) + .5) / SPRAY_PIXELS
    u, v = np.meshgrid(centers, centers)
    noise = randomizer.uniform(-.028, .028, u.shape).astype(np.float32)
    pixels = np.zeros((SPRAY_PIXELS, SPRAY_PIXELS, 4), dtype=np.float32)
    pixels[:, :, :3] = (.25, .36, .095)
    lean = randomizer.uniform(-.12, .12) if row != PALM_ROW else 0.0
    core = np.abs(u - (.5 + lean * v))
    pixels[:, :, 3] = np.clip((.011 - .006 * v - core) * SPRAY_PIXELS + .33, 0, 1) * (v < .97)
    pixels[core < .011, :3] = (.37, .333, .139)

    if row == PALM_ROW:
        for y in np.linspace(.16, .92, 35):
            reach = .43 * math.sin(math.pi * (y - .06) / .99) ** .59 + .052
            for side in (-1, 1):
                base = y + randomizer.uniform(-.009, .009)
                yellow = .18 if column == 3 and base > .45 else .0
                pigment = np.array((.17 + yellow + .045 * column, .34 + .026 * column, .064 + yellow * .21))
                pigment += randomizer.uniform(-.038, .038)
                paint_leaf(pixels, (u, v), (.5, base),
                           (side * reach * randomizer.uniform(.87, 1.02), .087 - .042 * y),
                           randomizer.uniform(.009, .015), pigment, noise, tapered=True)
        return pixels

    if row == 0:
        # Rain-tree compound foliage carries small opposing leaflets on side stems.
        for y in np.linspace(.15, .77, 7):
            for side in (-1, 1):
                reach = side * randomizer.uniform(.18, .32) * (1.11 - .34 * y)
                slope = randomizer.uniform(.089, .16)
                start = .5 + lean * y
                for terminal in (.24, .52, .81):
                    pigment = np.array((.22, .385, .075)) + randomizer.uniform(-.045, .074)
                    at = (start + reach * terminal, y + slope * terminal)
                    span = randomizer.uniform(.065, .105) * (1 - .23 * terminal)
                    paint_leaf(pixels, (u, v), at, (side * span, -.013), .024, pigment, noise)
                    paint_leaf(pixels, (u, v), at, (side * span * .32, span * .77), .020, pigment, noise)
        return pixels

    for y in np.linspace(.13, .79, 7 if row == 1 else 5):
        for side in (-1, 1):
            height = y + randomizer.uniform(-.026, .026)
            x = .5 + lean * height
            dx = side * randomizer.uniform(.20, .38) * (1 - .47 * y)
            dy = randomizer.uniform(.084, .165)
            blade = randomizer.uniform(.043, .066) * (1.22 if row == 2 else 1.0)
            pigment = np.array((.21 + .045 * column, .36 + .036 * column, .083 + .022 * (row - 1)))
            pigment += randomizer.uniform(-.048, .061)
            paint_leaf(pixels, (u, v), (x, height), (dx, dy), blade, pigment, noise, tapered=row == 1)
    return pixels


def foliage_material():
    name = "mat_V1_tree_canopy"
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    size = ATLAS_SIDE * SPRAY_PIXELS
    pixels = np.empty((size, size, 4), dtype=np.float32)
    randomizer = np.random.default_rng(849731)
    for row in range(ATLAS_SIDE):
        for column in range(ATLAS_SIDE):
            y, x = row * SPRAY_PIXELS, column * SPRAY_PIXELS
            pixels[y:y + SPRAY_PIXELS, x:x + SPRAY_PIXELS] = foliage_card(randomizer, row, column)
    atlas = bpy.data.images.new("Ranwar_Tree_Leaves_and_Fronds_1024", size, size, alpha=True)
    atlas.alpha_mode = "STRAIGHT"
    atlas.pixels.foreach_set(pixels.ravel())
    atlas.pack()
    material = pbr("V1_tree_canopy", (.36, .52, .17), .82)
    material.use_backface_culling = False
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = atlas
    texture.extension = "EXTEND"
    texture.location = (-640, 140)
    cutoff = nodes.new("ShaderNodeMath")
    cutoff.operation = "GREATER_THAN"
    cutoff.inputs[1].default_value = .32
    cutoff.location = (-340, -80)
    links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    links.new(texture.outputs["Alpha"], cutoff.inputs[0])
    links.new(cutoff.outputs[0], shader.inputs["Alpha"])
    return material


def polar(angle):
    return Vector((math.cos(angle), math.sin(angle), 0.0))


def card_uv(face, uv, row, column, rectangle=(0, 0, 1, 1)):
    first_u, first_v, last_u, last_v = rectangle
    for loop, (u, v) in zip(face.loops, (
        (first_u, first_v), (last_u, first_v), (last_u, last_v), (first_u, last_v),
    ), strict=True):
        loop[uv].uv = ((column + .012 + u * .976) / ATLAS_SIDE, (row + .012 + v * .976) / ATLAS_SIDE)


def leaf_spray(bm, uv, base, tip, blade, width, rise, row, column, folded):
    side = width * blade
    base_l, base_r = base - side * .78, base + side * .78
    tip_l, tip_r = tip - side - rise * width * .22, tip + side - rise * width * .31
    if folded:
        mid_l = base_l.lerp(tip_l, .50) + rise * width * .48
        mid_r = base_r.lerp(tip_r, .50) + rise * width * .60
        points = (base_l, base_r, mid_r, mid_l, tip_r, tip_l)
        panels = ((0, 1, 2, 3), (3, 2, 4, 5))
    else:
        points = (base_l, base_r, tip_r, tip_l)
        panels = ((0, 1, 2, 3),)
    verts = [bm.verts.new(position) for position in points]
    for index, panel in enumerate(panels):
        face = bm.faces.new([verts[vertex] for vertex in panel])
        face.material_index = 1
        face.smooth = True
        card_uv(face, uv, row, column, (0, index / len(panels), 1, (index + 1) / len(panels)))


def grow_spray(bm, uv, base, direction, length, height, style, randomizer):
    stem = direction * length + UP * height
    tip = base + stem
    side = direction.cross(UP)
    rose = (UP + direction * randomizer.uniform(-.61, .58)).normalized()
    stem_face = bm.faces.new([bm.verts.new(position) for position in (
        base - .0032 * side, base + .0032 * side, tip + .0012 * side, tip - .0012 * side,
    )])
    stem_face.material_index = 0
    for loop, coordinates in zip(stem_face.loops, ((0, 0), (.36, 0), (.36, .45), (0, .45)), strict=True):
        loop[uv].uv = coordinates
    for index, (station, reach) in enumerate(((.20, .42), (.45, .38), (.73, .31))):
        span = length * reach
        for sign in (-1, 1):
            departure = base + stem * (station + randomizer.uniform(-.07, .07))
            axis = (side * sign + direction * randomizer.uniform(.42, .84)).normalized()
            target = departure + axis * span * randomizer.uniform(.85, 1.10) + rose * randomizer.uniform(-.034, .045)
            leaf_width = span * randomizer.uniform(.38, .51)
            row = randomizer.choice(BROADLEAF_ROWS[style])
            leaf_spray(bm, uv, departure, target, axis.cross(rose), leaf_width, rose,
                       row, randomizer.randrange(ATLAS_SIDE), folded=index == 0)


def broadleaf_tube(bm, uv, points, radii, sides, *, vlen):
    # Form circular sections in the proportions of a planted tree. Its template
    # is compressed vertically for height and crown-radius instancing.
    height_stretch = 3.6
    stretched = [Vector((point.x, point.y, point.z * height_stretch)) for point in points]
    faces = tube(bm, uv, stretched, radii, sides, 0, vlen=vlen, cap_top=True)
    for vertex in {vertex for face in faces for vertex in face.verts}:
        vertex.co.z /= height_stretch


def crown_tips(bm, uv, trunk, style, randomizer):
    limb_count, _, flare, forks, tops = FORMS[style]
    bearing = randomizer.uniform(0, math.tau)
    shoots = []
    for limb in range(limb_count):
        along = polar(bearing + math.tau * limb / limb_count + randomizer.uniform(-.31, .31))
        across = along.cross(UP)
        level = randomizer.uniform(*forks)
        lower, upper = next((a, b) for a, b in zip(trunk, trunk[1:]) if a.z <= level <= b.z)
        start = lower.lerp(upper, (level - lower.z) / (upper.z - lower.z))
        reach = randomizer.uniform(.76, 1.03)
        tip = along * reach + across * randomizer.uniform(-.09, .09) + UP * randomizer.uniform(*tops)
        elbow = start.lerp(tip, .46) + across * randomizer.uniform(-.16, .17)
        elbow.z -= .42 * randomizer.uniform(.026, .142 if style in {"spreading", "airy", "mature"} else .085)
        knee = elbow.lerp(tip, .54) + across * randomizer.uniform(-.08, .08)
        broadleaf_tube(bm, uv, (start, elbow, knee, tip), (flare * .49, flare * .30, flare * .17, flare * .055),
                      6, vlen=.32)
        shoots.append((tip, math.atan2(along.y, along.x)))
        for index, junction in enumerate((elbow, knee)):
            side = -1 if (limb + index) % 2 else 1
            offset = (across * side + along * randomizer.uniform(.24, .54)).normalized()
            end = junction + offset * randomizer.uniform(.24, .49) + UP * randomizer.uniform(.08, .20)
            bend = junction.lerp(end, .50) + UP * randomizer.uniform(-.026, .018)
            broadleaf_tube(bm, uv, (junction, bend, end), (flare * .18, flare * .095, flare * .038),
                          4, vlen=.29)
            shoots.append((end, math.atan2(offset.y, offset.x)))
    return shoots


def build_broadleaf(bm, style, randomizer):
    uv = _uvl(bm)
    _, sprays, flare, _, _ = FORMS[style]
    lean = Vector((randomizer.uniform(-.19, .19), randomizer.uniform(-.18, .18), 0))
    bend = Vector((randomizer.uniform(-.07, .07), randomizer.uniform(-.09, .09), 0))
    trunk = [lean * station * station + bend * math.sin(station * 5.1) + UP * station
             for station in (-.015, .08, .23, .35, .51, .66, .81)]
    trunk[0] = Vector((0, 0, -.015))
    tube(bm, uv, trunk, [flare * radius for radius in (1.18, .88, .73, .65, .51, .34, .095)],
         8, 0, vlen=.11, cap_top=True)
    if style in {"mature", "spreading"}:
        angle = randomizer.uniform(0, math.tau)
        for index in range(4):
            direction = polar(angle + index * math.tau / 4 + randomizer.uniform(-.24, .24))
            toe = direction * randomizer.uniform(.145, .194)
            stem = trunk[1] + direction * flare * .40
            broadleaf_tube(bm, uv, (stem, toe * .62 + UP * .034, toe - UP * .012),
                          (flare * .44, flare * .29, flare * .085), 5, vlen=.19)
    shoots = crown_tips(bm, uv, trunk, style, randomizer)
    shoots.append((trunk[-1], randomizer.uniform(0, math.tau)))
    for shoot, bearing in shoots:
        for index in range(sprays):
            angle = bearing + math.tau * index / sprays + randomizer.uniform(-.35, .35)
            length = randomizer.uniform(.34, .62) * (.76 if style == "airy" else 1)
            rise = randomizer.uniform(-.12, .16)
            grow_spray(bm, uv, shoot, polar(angle), length, rise, style, randomizer)


def palm_frond(bm, uv, root, bearing, reach, raise_height, drop, column, randomizer):
    direction = polar(bearing)
    across = UP.cross(direction)
    drift = randomizer.uniform(-.28, .28)
    rows = []
    count = 8
    for step in range(count + 1):
        t = step / count
        center = (root + direction * reach * t + across * drift * t * t
                  + UP * (raise_height * t - drop * t * t))
        span = .05 + .52 * math.sin(math.pi * t) ** .71
        dip = .23 * span * (1 + .46 * t)
        rows.append([bm.verts.new(p) for p in (center - across * span - UP * dip,
                                               center,
                                               center + across * span - UP * (dip * .85))])
    for step in range(count):
        t0, t1 = step / count, (step + 1) / count
        for side in range(2):
            face = bm.faces.new((rows[step][side], rows[step][side + 1],
                                 rows[step + 1][side + 1], rows[step + 1][side]))
            face.material_index = 1
            face.smooth = True
            card_uv(face, uv, PALM_ROW, column, (side * .5, t0, (side + 1) * .5, t1))


def build_coconut(bm, randomizer):
    uv = _uvl(bm)
    lean = polar(randomizer.uniform(0, math.tau)) * 1.06
    side = lean.cross(UP)
    stations = (-.045, .28, .85, 1.65, 2.8, 4.25, 5.95, 7.47, 8.8, 10.25, 10.83)
    trunk = [lean * (height / 10.83) ** 2 + side * .16 * math.sin(height * .46) + UP * height
             for height in stations]
    trunk[0] = Vector((0, 0, -.045))
    tube(bm, uv, trunk, (.238, .211, .172, .150, .146, .141, .129, .123, .114, .119, .156),
         11, 0, vlen=.78, cap_top=True)
    top = trunk[-1]
    bearing = randomizer.uniform(0, math.tau)
    # Older fronds hang below the spread. The newest spears rise through its center.
    tiers = ((7, -.34, (2.64, 3.23), (.48, 1.08), (1.50, 2.21), (1, 2, 3)),
             (9, -.04, (2.67, 3.38), (1.32, 1.87), (1.34, 1.84), (0, 1, 2)),
             (5, .13, (1.45, 2.34), (2.05, 2.72), (.75, 1.36), (0, 0, 1)))
    for tier, (count, level, reaches, rises, drops, colors) in enumerate(tiers):
        for index in range(count):
            azimuth = bearing + index * math.tau / count + tier * .856 + randomizer.uniform(-.20, .20)
            root = top + polar(azimuth) * .088 + UP * level
            palm_frond(bm, uv, root, azimuth, randomizer.uniform(*reaches), randomizer.uniform(*rises),
                       randomizer.uniform(*drops), randomizer.choice(colors), randomizer)


def bark_material(style):
    prefix = "ranwar_palm" if style == "palm" else "ranwar_broadleaf"
    tint = (.82, .80, .74) if style == "palm" else (.90, .86, .80)
    strength = .60 if style == "palm" else .68
    return pbr(f"V1_{prefix}_bark", tint, .86,
               tex=f"{prefix}_bark_color.jpg", normal=f"{prefix}_bark_normal.png", normal_strength=strength)


def tree_template(style):
    name = f"V1_foliage_{style}"
    existing = bpy.data.meshes.get(name)
    if existing is not None:
        return existing
    palette = (bark_material(style), foliage_material())
    randomizer = random.Random(SEEDS[style])

    def build(bm):
        if style == "palm":
            build_coconut(bm, randomizer)
        else:
            build_broadleaf(bm, style, randomizer)
        # Match physical crown radius and whole height about the trunk origin.
        radius = max(math.hypot(vertex.co.x, vertex.co.y) for vertex in bm.verts)
        height = max(vertex.co.z for vertex in bm.verts)
        if style in {"upright", "ornamental"}:
            # Narrow the low part of the canopy on the compact street tree forms.
            for vertex in bm.verts:
                level = vertex.co.z / height
                shoulder = math.hypot(vertex.co.x, vertex.co.y) / radius
                taper = min(1.0, max(0.0, (.83 - level) / .34))
                taper *= min(1.0, max(0.0, (shoulder - .12) / .31))
                vertex.co.x *= 1 - .28 * taper
                vertex.co.y *= 1 - .28 * taper
            radius = max(math.hypot(vertex.co.x, vertex.co.y) for vertex in bm.verts)
        for vertex in bm.verts:
            vertex.co.x /= radius
            vertex.co.y /= radius
            vertex.co.z /= height

    return unit_mesh(name, build, palette)


def plant_tree(collection, name, xz, style, height, crown_radius, yaw=0.0, ground_y=0.0):
    """Place a mesh at a confirmed trunk origin, in game meters."""
    obj = bpy.data.objects.new(name, tree_template(style))
    x, z = xz
    obj.location = (x, -z, ground_y)
    obj.rotation_euler.z = yaw
    obj.scale = (crown_radius, crown_radius, height)
    obj["tree_style"] = style
    obj["tree_height_m"] = round(height, 2)
    obj["crown_radius_m"] = round(crown_radius, 2)
    collection.objects.link(obj)
    return obj


def points_in_ring(points, ring):
    x, z = points.T
    inside = np.zeros(len(points), dtype=bool)
    for a, b in zip(ring, np.roll(ring, -1, axis=0), strict=True):
        if a[1] != b[1]:
            crosses = (z > a[1]) != (z > b[1])
            inside ^= crosses & (x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0])
    return inside


def edge_distance(point, ring):
    starts = ring
    edges = np.roll(ring, -1, axis=0) - starts
    offsets = point - starts
    squares = np.einsum("ij,ij->i", edges, edges)
    span = np.einsum("ij,ij->i", offsets, edges) / np.maximum(squares, 1e-10)
    return float(np.min(np.linalg.norm(offsets - edges * np.clip(span, 0.0, 1.0)[:, None], axis=1)))


def planting_style(road_name, draw):
    if "hill road" in road_name:
        if draw < .22:
            return "palm", (10.5, 14.4), (2.25, 3.15)
        if draw < .74:
            return "spreading", (9.4, 14.0), (3.6, 5.25)
        return "ornamental", (5.0, 7.8), (2.1, 3.15)
    if "vaidya" in road_name:
        return ("airy" if draw < .55 else "spreading"), (10.2, 15.0), (3.2, 5.0)
    if draw < .16:
        return "palm", (9.1, 12.8), (1.95, 2.7)
    if draw < .58:
        return "upright", (7.3, 11.3), (2.35, 3.85)
    return "ornamental", (5.2, 8.8), (1.8, 3.1)


class PavedStreetReserve:
    cell_size = 16.0
    trunk_clearance = 0.52

    def __init__(self, triangles):
        bins = {}
        for raw in triangles:
            triangle = np.asarray(raw, dtype=float)
            if abs(self.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])) < 1e-8:
                continue
            low = np.floor((triangle.min(axis=0) - self.trunk_clearance) / self.cell_size).astype(int)
            high = np.floor((triangle.max(axis=0) + self.trunk_clearance) / self.cell_size).astype(int)
            for x in range(low[0], high[0] + 1):
                for z in range(low[1], high[1] + 1):
                    bins.setdefault((x, z), []).append(triangle)
        self.bins = {cell: np.asarray(triangles) for cell, triangles in bins.items()}

    @staticmethod
    def cross(a, b):
        return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]

    def overlaps_trunk(self, point):
        cell = tuple(np.floor(point / self.cell_size).astype(int))
        triangles = self.bins.get(cell)
        if triangles is None:
            return False
        edges = np.roll(triangles, -1, axis=1) - triangles
        offsets = point - triangles
        turns = self.cross(edges, offsets)
        if (np.all(turns >= 0, axis=1) | np.all(turns <= 0, axis=1)).any():
            return True
        span = np.sum(edges * offsets, axis=2) / np.maximum(np.sum(edges * edges, axis=2), 1e-12)
        closest = offsets - edges * np.clip(span, 0.0, 1.0)[..., None]
        return bool(np.any(np.sum(closest * closest, axis=2) <= self.trunk_clearance ** 2))


def roadside_trees(scene, keep_out, access, collection, seed, parking):
    randomizer = random.Random(seed)
    styles = random.Random(seed ^ 47389)
    footprints = [np.asarray(item["fp"]) for item in scene["buildings"]]
    bins = {}
    for ring in footprints:
        lower = np.floor((ring.min(axis=0) - 6.5) / 16).astype(int)
        upper = np.floor((ring.max(axis=0) + 6.5) / 16).astype(int)
        for x in range(lower[0], upper[0] + 1):
            for z in range(lower[1], upper[1] + 1):
                bins.setdefault((x, z), []).append(ring)
    entrances = np.array([(item["x"], item["z"]) for item in access] + parking)
    bounds = np.asarray(scene["bounds_xz"])
    street_reserve = PavedStreetReserve(scene["roads"]["carriageway"])
    points = [np.asarray((obj.location.x, -obj.location.y))
              for obj in collection.objects if obj.name.startswith("V1_tree_")]
    trees = []
    generated_sites = 0
    angles = np.linspace(0, math.tau, 18, endpoint=False)
    circle = np.column_stack((np.cos(angles), np.sin(angles)))
    trunk_space = np.vstack(((0, 0), circle * .95))

    def put(point, name):
        nonlocal generated_sites
        if np.any(point <= bounds[:2] + .95) or np.any(point >= bounds[2:] - .95):
            return
        if keep_out.mask(point + trunk_space).any():
            return
        if len(entrances) and np.min(np.linalg.norm(entrances - point, axis=1)) < 4.1:
            return
        if any(np.linalg.norm(point - previous) < 9.5 for previous in points):
            return
        cell = tuple(np.floor(point / 16).astype(int))
        neighbors = bins.get(cell, ())
        if any(points_in_ring(point[None, :], ring).any() for ring in neighbors):
            return
        edge = min((edge_distance(point, ring) for ring in neighbors), default=7.0)
        if edge < 1.45:
            return
        style, scale, widths = planting_style(name, styles.random())
        height = styles.uniform(*scale)
        radius = min(styles.uniform(*widths), edge - 0.37)
        if radius < 1.24:
            return
        # Nearest building limits the crown. Clearance is checked again against
        # the actual low branches and overhanging foliage during mesh collection.
        yaw = styles.uniform(0, math.tau)
        # Preserve candidate spacing, style draws and IDs for the rest of the map.
        points.append(point)
        tree_name = f"V1_tree_{generated_sites:03d}"
        generated_sites += 1
        # A candidate set back from its own road can still land on a parallel street or junction.
        if street_reserve.overlaps_trunk(point):
            return
        trees.append(plant_tree(collection, tree_name, point, style, height, radius, yaw))

    for road in scene["road_lines"]:
        if road["hw"] not in {"tertiary", "secondary", "residential", "unclassified", "living_street"}:
            continue
        path = np.asarray(road["xz"])
        for a, b in zip(path, path[1:]):
            delta = b - a
            length = float(np.linalg.norm(delta))
            if length >= 12.0:
                direction = delta / length
                across = np.array([-direction[1], direction[0]])
                for distance in range(6, int(length) - 5, 19):
                    side = randomizer.choice((-1, 1))
                    along = a + direction * (distance + randomizer.uniform(-2.0, 2.0))
                    offset = side * (road["w"] * .5 + randomizer.uniform(3.1, 5.9))
                    put(along + across * offset, (road.get("name") or "").lower())
    return trees
