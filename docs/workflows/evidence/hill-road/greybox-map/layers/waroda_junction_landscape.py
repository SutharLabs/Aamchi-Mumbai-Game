"""Landscape for the Waroda arm in the supplied February 2026 junction views."""

from copy import copy
import math
import random

import bpy
import numpy as np
from mathutils import Vector

from common import unit_mesh
from L2_facades import Bucket, Frame, M, WEA
from L3_props import _uvl, tube
from chapel_junction_lane_tony import ACROSS, ALONG, BACK, FRONT_CENTER, LEFT, RIGHT_EDGE
from ranwar_v1_trees import UP, bark_material, foliage_material, grow_spray, polar
from waroda_junction_context import JUICE_FRONT, JUICE_WIDTH, WHITE_ROSE_DEPTH, WHITE_ROSE_RIDGE, WHITE_ROSE_WIDTH
from waroda_junction_frontage import CORNER_HOUSE
from waroda_neighbor_alignment import west_frontage_x


# Retire the original stock tree at its surveyed position after moving the
# authored banyan behind the juice stall.
STOCK_BANYAN = (145.70, -457.80)
BANYAN = (162.01, -461.27)
BANYAN_YAW = 0.9064
BANYAN_BRANCH_BEARING = -1.63
BANYAN_CROWN_BEARING = math.pi - BANYAN_YAW - 0.12
STAIR_SIDE_TREE = (164.40, -457.10)
TREE_ANCHORS = (STOCK_BANYAN, STAIR_SIDE_TREE, (145.47, -450.85))


def west_garden_point(station, setback):
    return (west_frontage_x(station) - setback, station)


def west_shoulder_clearance(keep_out):
    """Keep the drivable road clear while allowing the surveyed west shoulder frontage."""
    clearance = copy(keep_out)
    clearance.paths = keep_out.paths.copy()
    index = clearance.path_names.index("Waroda Road east")
    path, _ = clearance.paths[index]
    clearance.paths[index] = (path, clearance.path_half_widths[index])
    return clearance


# Offset the center of the masonry so the front edge of the coping meets the guide.
COMPOUND = tuple(west_garden_point(z, .226) for z in (-462.70, -461.35, -456.48, -449.43))
GROVE_SUPPORT = west_garden_point(-450.85, .60)
ROADSIDE_SAPLING = west_garden_point(-443.70, .54)


def replaces_stock_tree(obj):
    """Retire stock trees inside the authored grove, keeping the rest of the district's draws."""
    position = (obj.location.x, -obj.location.y)
    return obj.name.startswith(("V1_tree_", "L3_tree_")) and any(
        math.dist(position, anchor) < radius
        for anchor, radius in zip(TREE_ANCHORS, (3.7, 3.0, 2.2), strict=True)
    )


def twig_crown(bm, uv, tip, bearing, spread, count, randomizer, style):
    for cluster in range(count):
        angle = bearing + math.tau * cluster / count + randomizer.uniform(-0.28, 0.28)
        grow_spray(bm, uv, tip + UP * randomizer.uniform(-0.13, 0.22), polar(angle),
                   spread * randomizer.uniform(0.69, 1.18), randomizer.uniform(-0.31, 0.46),
                   style, randomizer)


def banyan_root_mass(bm, uv, trunk):
    """Form the old root curtain around the bole, inside the retained planting bed."""
    randomizer = random.Random(18037)
    inset = polar(BANYAN_BRANCH_BEARING) * -0.075
    for index in range(31):
        angle = math.tau * index / 31 + randomizer.uniform(-0.17, 0.17)
        radial, sideways = polar(angle), polar(angle + math.pi * 0.5)
        column = index % 4 == 0
        start = trunk[3].lerp(trunk[5], randomizer.uniform(0.29, 0.81))
        start += radial * randomizer.uniform(0.39, 0.69)
        if column or index % 3 != 1:
            end = inset + radial * randomizer.uniform(0.59, 0.91) - UP * 0.024
        else:
            end = inset + radial * randomizer.uniform(0.67, 0.99) + UP * randomizer.uniform(0.43, 2.20)
        upper = start.lerp(end, 0.21) + radial * randomizer.uniform(-0.03, 0.16)
        middle = start.lerp(end, 0.58) + sideways * randomizer.uniform(-0.18, 0.18)
        flare = start.lerp(end, 0.87) - radial * randomizer.uniform(-0.03, 0.17)
        radius = randomizer.uniform(0.083, 0.144) if column else randomizer.uniform(0.019, 0.059)
        toe = radius * (1.16 if column else 0.34)
        tube(bm, uv, (start, upper, middle, flare, end),
             (radius * 0.49, radius * 0.82, radius, radius * 0.85, toe),
             7 if column else 5, 2 if index % 5 != 0 else 0, vlen=0.83, cap_top=True)


def banyan_roof_tips():
    tony_center = tuple(o + (LEFT + RIGHT_EDGE) * 0.5 * along + BACK * 0.5 * across
                        for o, along, across in zip(FRONT_CENTER, ALONG, ACROSS, strict=True))
    hut_center = tuple(sum(axis) / len(CORNER_HOUSE) for axis in zip(*CORNER_HOUSE))
    cosine, sine = math.cos(BANYAN_YAW), math.sin(BANYAN_YAW)
    for center, height in ((tony_center, 9.40), (hut_center, 9.05)):
        x, y = center[0] - BANYAN[0], BANYAN[1] - center[1]
        yield Vector((cosine * x + sine * y, -sine * x + cosine * y, height))


def grow_banyan_roof_fork(bm, uv, trunk):
    """Fork a high limb above the hut and Tony Stores without adding low hanging roots."""
    tony, hut = banyan_roof_tips()
    start = trunk[5].lerp(trunk[6], 0.25)
    split = start.lerp(tony.lerp(hut, 0.5), 0.53) - UP * 0.55
    elbow = start.lerp(split, 0.48) + Vector((-0.17, 0.22, -0.19))
    tube(bm, uv, (start, elbow, split), (0.225, 0.172, 0.118), 8, 0, vlen=0.91)

    randomizer = random.Random(50402)
    for tip, fork_angle in ((tony, -0.61), (hut, 0.70)):
        shoulder = split.lerp(tip, 0.52) - UP * 0.26
        tube(bm, uv, (split, shoulder, tip), (0.119, 0.063, 0.016), 7, 0, vlen=0.87, cap_top=True)
        bearing = math.atan2(tip.y - split.y, tip.x - split.x)
        for station, turn in ((0.22, fork_angle), (0.61, -fork_angle * 0.76)):
            base = shoulder.lerp(tip, station)
            end = base + polar(bearing + turn) * (1.27 - 0.42 * station) + UP * 0.53
            curve = base.lerp(end, 0.53) - UP * 0.09
            tube(bm, uv, (base, curve, end), (0.044, 0.028, 0.011), 5, 0, vlen=0.72, cap_top=True)
            twig_crown(bm, uv, end, bearing + turn, 0.99, 7, randomizer, "mature")
        twig_crown(bm, uv, tip, bearing, 1.08, 9, randomizer, "mature")


def build_branching_mesh(bm, form):
    uv = _uvl(bm)
    if form == "banyan":
        seed, height, reach, trunk_radius, limb_count, leaves = 19580206, 10.25, 5.70, 0.63, 8, 7
    elif form == "canopy":
        seed, height, reach, trunk_radius, limb_count, leaves = 1936, 8.65, 3.50, 0.28, 6, 4
    elif form == "sapling":
        seed, height, reach, trunk_radius, limb_count, leaves = 27182, 3.92, 1.24, 0.092, 5, 4
    else:
        seed, height, reach, trunk_radius, limb_count, leaves = 5130, 8.8, 4.05, 0.24, 7, 2
    randomizer = random.Random(seed)
    sparse = form == "bare"
    twig_scale = .40 if form == "sapling" else 1.0
    lean = polar(randomizer.uniform(0.0, math.tau))
    trunk = [UP * (level * height) + lean * x for level, x in (
        (-0.008, 0.0), (0.08, 0.05), (0.21, 0.14), (0.38, 0.29),
        (0.55, 0.47), (0.73, 0.62), (0.86, 0.79),
    )]
    tube(bm, uv, trunk, tuple(trunk_radius * m for m in (1.25, 1.07, 0.87, 0.70, 0.53, 0.38, 0.12)),
         12, 0, vlen=1.14, cap_top=True)

    if form == "banyan":
        for i in range(11):
            angle = math.tau * i / 11 + randomizer.uniform(-0.12, 0.12)
            direction = polar(angle)
            toe = direction * randomizer.uniform(0.93, 1.36) - UP * 0.032
            root = (toe, toe.lerp(direction * 0.65 + UP * 0.38, 0.52),
                    direction * 0.57 + UP * randomizer.uniform(0.85, 1.53),
                    direction * 0.49 + UP * randomizer.uniform(1.65, 3.35))
            radius = randomizer.uniform(0.09, 0.16)
            tube(bm, uv, root, (radius * 0.38, radius * 1.2, radius, radius * 0.55), 6, 0, vlen=0.68)
        banyan_root_mass(bm, uv, trunk)

    for i in range(limb_count):
        angle = math.tau * i / limb_count + randomizer.uniform(-0.20, 0.22)
        direction, side = polar(angle), polar(angle + math.pi * 0.5)
        # The moved compound tree has its first forks above the vehicle envelope.
        start = trunk[4 if form == "canopy" else 3].lerp(trunk[5], randomizer.uniform(0.11, 0.62))
        reach_i = reach * randomizer.uniform(0.71, 1.00)
        if form == "banyan":
            reach_i += 2.30 * max(0.0, math.cos(angle - BANYAN_BRANCH_BEARING)) ** 2
        tip = direction * reach_i + UP * height * randomizer.uniform(0.74, 1.00)
        elbow = start.lerp(tip, 0.40) + side * randomizer.uniform(-0.54, 0.54)
        elbow -= UP * (0.22 if form == "canopy" else 0.50)
        shoulder = elbow.lerp(tip, 0.58) - UP * 0.21
        radius = trunk_radius * randomizer.uniform(0.36, 0.57)
        tube(bm, uv, (start, elbow, shoulder, tip), (radius, radius * 0.64, radius * 0.31, 0.032),
             8, 0, vlen=0.95, cap_top=True)

        for twig in range(4):
            bearing = angle + (-1 if twig % 2 else 1) * randomizer.uniform(0.46, 1.57)
            base = elbow.lerp(shoulder, (twig + 0.1) / 4)
            end = base + (polar(bearing) * randomizer.uniform(1.02, 2.01) + UP * randomizer.uniform(0.87, 2.04)) * twig_scale
            turn = base.lerp(end, 0.47) - UP * randomizer.uniform(0.03, 0.25)
            tube(bm, uv, (base, turn, end), (radius * 0.32, radius * 0.18, 0.013), 5, 0, vlen=0.58)
            if sparse:
                for sign in (-1, 1):
                    start_twig = turn.lerp(end, 0.48)
                    end_twig = start_twig + polar(bearing + sign * 0.73) * 0.62 + UP * 0.59
                    tube(bm, uv, (start_twig, end_twig), (0.026, 0.009), 4, 0, vlen=0.43)
            if not sparse or (i + twig) % 5 == 0:
                twig_crown(bm, uv, end, bearing, (0.47 if sparse else 1.02) * twig_scale, leaves, randomizer,
                           "airy" if sparse else "mature")

        if not sparse or i in (2, 5):
            twig_crown(bm, uv, tip, angle, (0.74 if sparse else 1.42) * twig_scale, leaves + 2, randomizer,
                       "airy" if sparse else "mature")
        if form == "banyan" and i in (0, 1, 2, 4, 6):
            # The inner hanging roots have caught and thickened at the tree's base.
            # Fine outer strands stop above the ground around the compound wall.
            for drop in range(3):
                top = elbow.lerp(shoulder, 0.12 * drop + 0.07) + side * (drop - 1) * 0.14
                grounded = i in (1, 4) and drop != 2
                bottom = direction * (1.10 + 0.17 * drop) + side * (drop - 1) * 0.23 if grounded else (
                    top - UP * (top.z - randomizer.uniform(2.03, 3.56)) + side * 0.12
                )
                middle = top.lerp(bottom, 0.6) + side * randomizer.uniform(-0.12, 0.12)
                tube(bm, uv, (top, middle, bottom), (0.038, 0.061 if grounded else 0.028,
                                                      0.10 if grounded else 0.011), 5, 0, vlen=0.73)
    twig_crown(bm, uv, trunk[-1] + UP * 0.36, 1.2, (1.2 if not sparse else 0.45) * twig_scale,
               leaves + 1, randomizer, "airy" if sparse else "mature")
    if form == "banyan":
        grow_banyan_roof_fork(bm, uv, trunk)


def check_tree_clearance(mesh, label, anchor, yaw, keep_out):
    cosine, sine = math.cos(yaw), math.sin(yaw)
    low = [(anchor[0] + cosine * p.x - sine * p.y, anchor[1] - sine * p.x - cosine * p.y)
           for vertex in mesh.vertices if (p := vertex.co).z < 4.53]
    if low and keep_out.mask(np.asarray(low)).any():
        raise ValueError(f"The Waroda {label} tree enters the road below clearance.")


def lift_banyan_over_eaves(mesh):
    """Raise the branches that reach over White Rose, blending back to the natural crown."""
    points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    cosine, sine = math.cos(BANYAN_YAW), math.sin(BANYAN_YAW)
    world = np.column_stack((BANYAN[0] + cosine * points[:, 0] - sine * points[:, 1],
                             BANYAN[1] - sine * points[:, 0] - cosine * points[:, 1]))
    delta = world - JUICE_FRONT.o
    along, depth = delta @ JUICE_FRONT.t, delta @ JUICE_FRONT.n
    low, high = JUICE_WIDTH - 0.23, JUICE_WIDTH + WHITE_ROSE_WIDTH + 0.23
    offset = np.hypot(along - np.clip(along, low, high),
                      depth - np.clip(depth, -WHITE_ROSE_DEPTH - 0.25, 0.25))
    blend = np.clip(1.0 - offset / 1.5, 0.0, 1.0)
    y = points[:, 2]
    upper = y > 4.53
    y[upper] += np.maximum(0.0, WHITE_ROSE_RIDGE + 0.16 - y[upper]) * blend[upper] ** 2 * (3 - 2 * blend[upper])
    mesh.vertices.foreach_set("co", points.ravel())
    mesh.update()


def place_tree(collection, form, anchor, yaw, keep_out):
    materials = (bark_material("mature"), foliage_material())
    if form == "banyan":
        materials += (M("waroda_banyan_root_bark", (0.68, 0.57, 0.45), 0.89,
                        tex="ranwar_broadleaf_bark_color.jpg", normal="ranwar_broadleaf_bark_normal.png",
                        normal_strength=0.58),)
    mesh = unit_mesh(f"V1_Waroda_{form}_tree", lambda bm: build_branching_mesh(bm, form), materials)
    check_tree_clearance(mesh, form, anchor, yaw, keep_out)
    if form == "banyan":
        lift_banyan_over_eaves(mesh)
    obj = bpy.data.objects.new(f"V1_tree_Waroda_{form}", mesh)
    obj.location = (anchor[0], -anchor[1], 0.0)
    obj.rotation_euler.z = yaw
    if form in {"canopy", "sapling"}:
        # These authored shoulder trees have passed the gameplay-width road check.
        obj["bandra_section"] = "vegetation"
    collection.objects.link(obj)
    return obj


def build_banyan_crown(collection, keep_out):
    """Fill the overlapping foliage lobes, with a higher extension across Waroda Road."""
    tones = ((0.18, 0.255, 0.071), (0.235, 0.330, 0.095), (0.152, 0.226, 0.063), (0.30, 0.394, 0.123))
    materials = [M(f"waroda_banyan_leaf_{index}", tone, 0.81)
                 for index, tone in enumerate(tones)]
    for material in materials:
        material.use_backface_culling = False

    randomizer = random.Random(24652)
    vertices, faces, slots = [], [], []
    # Irregular outer lobes overlap the lower skirt and the upper crown. The
    # asymmetric gaps at the perimeter retain the outline of the existing sprays.
    bands = (
        (10, 4.25, 8.72, 1.56, 1.52, 265),
        (8, 3.06, 7.82, 1.65, 1.09, 275),
        (7, 2.72, 10.18, 1.62, 1.22, 285),
        (4, 0.96, 9.15, 1.74, 1.32, 285),
    )
    lobes_to_build = []
    for band, (lobes, distance, height, spread, depth, density) in enumerate(bands):
        for lobe in range(lobes):
            bearing = math.tau * lobe / lobes + band * 0.29 + randomizer.uniform(-0.12, 0.12)
            over_street = max(0.0, math.cos(bearing - BANYAN_CROWN_BEARING)) ** 2
            lobes_to_build.append((bearing, distance + 1.25 * over_street, height + 0.24 * over_street,
                                   spread, depth, density))

    # Offset the extended lobes along the street as well as across it. Small
    # leaves keep the eaves legible through the lower edge of the canopy.
    for offset, distance, height in ((-0.28, 6.34, 8.87), (-0.03, 7.48, 9.74), (0.24, 6.86, 9.11)):
        lobes_to_build.append((BANYAN_CROWN_BEARING + offset, distance, height, 1.51, 1.07, 322))

    tony, hut = banyan_roof_tips()
    shoulder = tony.lerp(hut, 0.5)
    shoulder.x *= 0.72
    shoulder.y *= 0.72
    for tip, spread, density in ((tony, 1.65, 585), (hut, 1.57, 495), (shoulder, 1.52, 345)):
        lobes_to_build.append((math.atan2(tip.y, tip.x), math.hypot(tip.x, tip.y),
                               tip.z + 0.22, spread, 1.05, density))

    for bearing, distance, height, spread, depth, density in lobes_to_build:
        radial = polar(bearing)
        sideways = polar(bearing + math.pi * 0.5)
        center = radial * (distance + randomizer.uniform(-0.39, 0.32))
        center += UP * (height + randomizer.uniform(-0.42, 0.38))
        width = spread * randomizer.uniform(0.91, 1.18)

        for _ in range(density):
            turn = randomizer.uniform(0.0, math.tau)
            vertical = randomizer.uniform(-1.0, 1.0)
            radius = randomizer.random() ** (1 / 3)
            horizontal = radius * math.sqrt(1.0 - vertical * vertical)
            origin = center + radial * (spread * horizontal * math.cos(turn))
            origin += sideways * (width * horizontal * math.sin(turn))
            origin += UP * (depth * radius * vertical)

            angle = bearing + turn + randomizer.uniform(-0.79, 0.79)
            along = polar(angle)
            cross = polar(angle + math.pi * 0.5)
            length = randomizer.uniform(0.19, 0.41)
            half_width = length * randomizer.uniform(0.23, 0.34)
            pitch = randomizer.uniform(-0.65, 0.54)
            twist = randomizer.uniform(-0.56, 0.56)
            along += UP * pitch
            cross += UP * twist
            i = len(vertices)
            vertices.extend((origin - along * (0.45 * length),
                             origin - along * (0.23 * length) - cross * (0.78 * half_width),
                             origin + along * (0.15 * length) - cross * half_width,
                             origin + along * (0.55 * length) - UP * (0.085 * length),
                             origin + along * (0.15 * length) + cross * half_width,
                             origin - along * (0.23 * length) + cross * (0.78 * half_width),
                             origin + UP * (0.11 * length)))
            faces.extend((i + edge, i + (edge + 1) % 6, i + 6) for edge in range(6))
            slot = randomizer.choices((0, 1, 2, 3), (41, 31, 22, 6))[0]
            slots.extend([slot] * 6)

    mesh = bpy.data.meshes.new("WarodaBanyan_DenseCrown")
    mesh.from_pydata(vertices, [], faces)
    for material in materials:
        mesh.materials.append(material)
    mesh.polygons.foreach_set("material_index", slots)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    mesh.update()
    check_tree_clearance(mesh, "banyan canopy", BANYAN, BANYAN_YAW, keep_out)
    lift_banyan_over_eaves(mesh)
    crown = bpy.data.objects.new("V1_WarodaBanyan_DenseCrown", mesh)
    crown.location = (BANYAN[0], -BANYAN[1], 0.0)
    crown.rotation_euler.z = BANYAN_YAW
    crown["bandra_section"] = "vegetation"
    collection.objects.link(crown)
    return crown


def wall_frame(start, end):
    length = math.dist(start, end)
    tangent = tuple((b - a) / length for a, b in zip(start, end, strict=True))
    return Frame(start, tangent, (tangent[1], -tangent[0])), length


def compound_wall(collection, keep_out):
    base = Bucket("WarodaCompound_Base", M("waroda_stone_base", (0.32, 0.285, 0.206), 0.96, **WEA), 1.2)
    mortar = Bucket("WarodaCompound_Mortar", M("waroda_mortar", (0.42, 0.376, 0.28), 0.94, **WEA), 1.13)
    coping = Bucket("WarodaCompound_Coping", M("waroda_stone_coping", (0.52, 0.48, 0.37), 0.93, **WEA), 0.84)
    stones = [Bucket(f"WarodaCompound_Stone_{i}", M(f"waroda_stone_{i}", color, 0.94, **WEA), 1.25)
              for i, color in enumerate(((0.44, 0.39, 0.29), (0.51, 0.46, 0.35), (0.36, 0.34, 0.27),
                                         (0.48, 0.44, 0.32)))]
    collision = Bucket("WarodaCompound_Collision", base.mat)
    randomizer = random.Random(9784)
    for segment, (start, end) in enumerate(zip(COMPOUND, COMPOUND[1:])):
        frame, length = wall_frame(start, end)
        frame.box(base, 0.0, length, -0.035, 0.18, -0.145, 0.145, faces="FKLRTB")
        between = math.ceil(length / 2.28)
        for i in range(between):
            a, b = length * i / between, length * (i + 1) / between
            wall_top = 0.68 + randomizer.uniform(-0.04, 0.035)
            frame.box(mortar, a, b, 0.16, wall_top, -0.125, 0.120, faces="FKLRTB")
            cap = ((a, wall_top - 0.01), (b, wall_top - 0.01), (b, wall_top + 0.065),
                   (a, wall_top + 0.065))
            frame.prism(coping, cap, -0.162, 0.172)
            for course in range(3):
                x = a
                bottom = 0.177 + course * (wall_top - 0.177) / 3
                top = bottom + (wall_top - 0.177) / 3 - 0.012
                while x < b - 0.045:
                    limit = min(x + randomizer.uniform(0.21, 0.47), b)
                    x1 = min(limit - 0.015, b - 0.017)
                    d = randomizer.uniform(0.128, 0.151)
                    frame.box(randomizer.choice(stones), x + 0.012, x1,
                              bottom + randomizer.uniform(0.0, 0.012), top, 0.119, d, faces="FLRT")
                    x = limit
            frame.box(collision, a, b, -0.035, wall_top + 0.065, -0.145, 0.16, faces="FKLRTB")
            if segment > 0 or i > 0:
                top = 1.00 + randomizer.uniform(-0.03, 0.037)
                frame.box(mortar, a - 0.175, a + 0.175, 0.06, top, -0.193, 0.198, faces="FKLRTB")
                frame.box(coping, a - 0.208, a + 0.208, top, top + 0.082, -0.225, 0.227, faces="FKLRTB")
                frame.prism(coping, ((a - 0.185, top + 0.082), (a + 0.188, top + 0.082),
                                     (a + 0.030, top + 0.23), (a - 0.030, top + 0.23)), -0.175, 0.18)
                frame.box(collision, a - 0.18, a + 0.18, -0.035, top + 0.09, -0.20, 0.20, faces="FKLRTB")

    result = []
    for bucket in (base, mortar, coping, *stones, collision):
        samples = np.asarray([(x, -y) for x, y, _ in bucket.v])
        if keep_out.mask(samples).any():
            raise ValueError("The Waroda tree-side compound enters the road corridor.")
        obj = bucket.build(collection)
        obj.name = f"V1_{bucket.name}"
        obj["bandra_section"] = "collision" if bucket is collision else "architecture"
        if bucket is collision:
            obj["bandra_collision"] = True
        result.append(obj)
    return result


def planted_ground(collection, keep_out):
    soil = Bucket("WarodaTreeBed_WornSoil", M("waroda_tree_bed_soil", (0.46, 0.40, 0.30), 0.96,
                                              tex="gen_L1_dirt.png"), 2.7)
    leaf_tones = ((0.35, 0.25, 0.118), (0.26, 0.20, 0.105), (0.415, 0.323, 0.185))
    leaves = [Bucket(f"WarodaTreeBed_Litter_{i}", M(f"waroda_dry_leaf_{i}", tone, 0.94), 0.13)
              for i, tone in enumerate(leaf_tones)]
    loop = (*[west_garden_point(z, .39) for z in (-461.27, -456.40, -449.57)],
            (145.90, -450.55), (145.70, -453.34), (145.45, -456.83), (146.10, -461.72),
            west_garden_point(-462.47, .39))
    # The installed base tile is at grade zero here, outside the raised pavement.
    soil.face([(x, -z, 0.012) for x, z in loop], (0.0, 0.0, 1.0))
    x, z = BANYAN
    bed = [(x + 1.40 * math.cos(angle), -z + 1.42 * math.sin(angle), 0.021)
           for angle in (math.tau * i / 14 for i in range(14))]
    soil.face(bed, (0.0, 0.0, 1.0))

    randomizer = random.Random(793656)
    for i in range(100):
        # Litter is uneven and collects along the stone edge and around the root plate.
        z = randomizer.uniform(-459.66, -452.19)
        x = west_frontage_x(z) - randomizer.uniform(.44, 2.04)
        angle, size = randomizer.uniform(0.0, math.tau), randomizer.uniform(0.025, 0.071)
        dx, dz = math.cos(angle) * size, math.sin(angle) * size
        leaves[i % len(leaves)].face(((x - dx, -z - dz, 0.018), (x - dz * 0.42, -z + dx * 0.42, 0.024),
                                      (x + dx, -z + dz, 0.019), (x + dz * 0.32, -z - dx * 0.32, 0.020)),
                                     (0.0, 0.0, 1.0))

    result = []
    for bucket in (soil, *leaves):
        samples = np.asarray([(x, -y) for x, y, _ in bucket.v])
        if keep_out.mask(samples).any():
            raise ValueError("The Waroda tree bed enters the road corridor.")
        obj = bucket.build(collection)
        obj.name = f"V1_{bucket.name}"
        obj["bandra_section"] = "ground"
        result.append(obj)
    return result


def banyan_collision(collection):
    solid = Bucket("Waroda_BanyanCollision", bark_material("mature"))
    x, z = BANYAN
    for i in range(12):
        angle = math.tau * (i + 0.5) / 12
        normal = (math.cos(angle), math.sin(angle), 0.0)
        ends = [math.tau * j / 12 for j in (i, i + 1)]
        solid.face([(x + 0.62 * math.cos(side), -z + 0.62 * math.sin(side), y)
                    for side, y in ((ends[0], 0.013), (ends[1], 0.013), (ends[1], 2.7), (ends[0], 2.7))], normal)
    obj = solid.build(collection)
    obj["bandra_section"] = "collision"
    obj["bandra_collision"] = True
    return obj


def build(collection, keep_out):
    west_clearance = west_shoulder_clearance(keep_out)
    return [
        place_tree(collection, "banyan", BANYAN, BANYAN_YAW, keep_out),
        banyan_collision(collection),
        build_banyan_crown(collection, keep_out),
        place_tree(collection, "bare", STAIR_SIDE_TREE, -0.16, keep_out),
        place_tree(collection, "canopy", GROVE_SUPPORT, 0.46, west_clearance),
        place_tree(collection, "sapling", ROADSIDE_SAPLING, -0.72, west_clearance),
        *compound_wall(collection, west_clearance),
        *planted_ground(collection, west_clearance),
    ]
