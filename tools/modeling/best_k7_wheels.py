"""Rebuild the 2019 BEST K7 wheel assemblies around their existing pivots."""

import math
from typing import NamedTuple

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


WHEEL_NAMES = ("FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel")
TYRE_RADIUS = 0.470
BEAD_RADIUS = 0.282
FRONT_WIDTH = 0.220
REAR_WIDTH = 0.216
REAR_TYRE_SPACING = 0.258
SEGMENTS = 64
VENT_COUNT = 8
LUG_COUNT = 10
BODY_APERTURE_PARTS = ("Low-floor chassis deck", "Silver belt stripe")
STEERING_CLEARANCE_DEG = 42.0
SUSPENSION_CLEARANCE_M = .035
TREAD_CHANNELS = (-.192, 0.0, .192)
TREAD_DEPTH_M = .0095
TREAD_PITCHES = 24
PITCH_WEIGHTS = (.91, 1.06, .97, 1.12, .94, 1.0)
PITCH_STATIONS = ((0.0, 0.0), (.26, 0.0), (.30, 1.0), (.41, 1.0), (.45, 0.0), (.74, 0.0))


class TyreRing(NamedTuple):
    width_fraction: float
    radius: float
    groove: int | None = None
    shoulder_depth: float = 0.0
    rubber: int = 0


# The lower carcass stays rounded and full width. The recessed slots start
# on the outer shoulder and reach full depth toward the usable tread.
SIDEWALL_PROFILE = (
    TyreRing(.430, BEAD_RADIUS - .002, rubber=1),
    TyreRing(.465, .319, rubber=1),
    TyreRing(.490, .358, rubber=1),
    TyreRing(.500, .388, rubber=1),
    TyreRing(.492, .411, rubber=1),
    TyreRing(.470, .429, rubber=1),
    TyreRing(.442, .445, shoulder_depth=.0015),
    TyreRing(.407, .457, shoulder_depth=.0065),
    TyreRing(.374, .464, shoulder_depth=.009),
    TyreRing(.347, .4675, shoulder_depth=.009),
)

REFERENCES = (
    "https://gggi.org/wp-content/uploads/2021/07/GGGI_2019_India-Nepal-Electric-Mobility-Knowledge-Exchange_Final.pdf#page=17",
    "https://www.carandbike.com/news/best-deploys-10-olectra-byd-ebuzz-k7-electric-buses-in-mumbai-2098496",
    "https://nsearchives.nseindia.com/corporate/OLECTRA_02022022170745_outcome_02022022.pdf#page=5",
    "https://www.urbanmobilityindia.in/Upload/Conference/cc66d6c0-5212-4669-9ba1-ec0d1aca44e7.pdf#page=6",
    "https://cff-prod.s3.amazonaws.com/storage/files/AypnXoTJs5WseUoNs4wA9GU0ySmnK9ZWy0p4Djg7.pdf#page=58",
    "https://www.bridgestone.co.uk/truck-and-bus/urban-bus/u-ap-002",
    "https://business.michelinman.com/tires/michelin-x-incity-ev-z",
)


def finish(name, rgb, roughness, metallic=0.0):
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.diffuse_color = (*rgb, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb, 1.0)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return material


def attach(anchor, label, vertices, faces, material, smooth=True, ring_layout=None):
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    mesh.materials.append(material)
    uv = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        polygon.use_smooth = smooth
        if ring_layout is not None:
            around, section, closed = ring_layout
            segments, profile_count = len(around), len(section)
            indices = [divmod(index, segments) for index in polygon.vertices]
            rows, sectors = map(set, zip(*indices, strict=True))
            wrap_rows = closed and rows == {0, profile_count - 1}
            wrap_sectors = sectors == {0, segments - 1}
            for loop, (row, sector) in zip(polygon.loop_indices, indices, strict=True):
                u = 1.0 if wrap_sectors and sector == 0 else around[sector]
                v = 1.0 if wrap_rows and row == 0 else section[row]
                uv.uv[loop].vector = (u, v)
        else:
            drop = max(range(3), key=lambda axis: abs(polygon.normal[axis]))
            side, up = (axis for axis in range(3) if axis != drop)
            for loop in polygon.loop_indices:
                position = mesh.vertices[mesh.loops[loop].vertex_index].co
                uv.uv[loop].vector = (position[side] + .5, position[up] + .5)
    obj = bpy.data.objects.new(label, mesh)
    anchor.users_collection[0].objects.link(obj)
    obj.parent = anchor
    obj.matrix_parent_inverse = Matrix.Identity(4)
    return obj


def axial_point(side, depth, radius, angle, origin=(0.0, 0.0)):
    return (origin[0] + radius * math.cos(angle), side * depth, origin[1] + radius * math.sin(angle))


def ring_faces(side, segments, rows, closed):
    spans = rows if closed else rows - 1
    faces = []
    for span in range(spans):
        first, next_row = span * segments, ((span + 1) % rows) * segments
        for i in range(segments):
            following = (i + 1) % segments
            face = (first + i, first + following, next_row + following, next_row + i)
            faces.append(tuple(reversed(face)) if side > 0 else face)
    return faces


def sleeve(anchor, label, side, profile, material, segments=SEGMENTS, closed=False):
    """Revolve a cross-section around the stock local steering and rolling centre."""
    around = [i / segments for i in range(segments)]
    section = [row / (len(profile) if closed else len(profile) - 1) for row in range(len(profile))]
    vertices = [axial_point(side, depth, radius, math.tau * turn)
                for depth, radius in profile for turn in around]
    return attach(anchor, label, vertices, ring_faces(side, segments, len(profile), closed), material,
                  ring_layout=(around, section, closed))


def crown_radius(fraction):
    shoulder = max(abs(fraction) - .10, 0.0) / .25
    return TYRE_RADIUS - .0025 * shoulder ** 2


def radial_tyre(anchor, label, side, width, middle, rubber, phase=0.0):
    """Make the rib, groove and shoulder details part of a closed rubber carcass."""
    profile = [ring._replace(width_fraction=-ring.width_fraction) for ring in SIDEWALL_PROFILE]
    profile.extend(TyreRing(fraction, crown_radius(fraction), shoulder_depth=depth)
                   for fraction, depth in ((-.301, .006), (-.268, 0.0)))
    for groove, centre in enumerate(TREAD_CHANNELS):
        for offset, depth in ((-.029, 0.0), (-.021, .002), (-.012, TREAD_DEPTH_M),
                              (.012, TREAD_DEPTH_M), (.021, .002), (.029, 0.0)):
            station = centre + offset
            profile.append(TyreRing(station, crown_radius(station) - depth, groove, rubber=2 if depth else 0))
    profile.extend(TyreRing(fraction, crown_radius(fraction), shoulder_depth=depth)
                   for fraction, depth in ((.268, 0.0), (.301, .006)))
    profile.extend(reversed(SIDEWALL_PROFILE))
    profile.append(TyreRing(0.0, BEAD_RADIUS - .003, rubber=1))

    weights = PITCH_WEIGHTS * (TREAD_PITCHES // len(PITCH_WEIGHTS))
    total = sum(weights)
    sectors = []
    accumulated = 0.0
    for weight in weights:
        length = weight / total
        sectors.extend((accumulated + point * length, point, notch, length) for point, notch in PITCH_STATIONS)
        accumulated += length

    vertices = []
    for fraction, nominal_radius, groove, shoulder_depth, _ in profile:
        # The shallow angle on the shoulder sipes breaks up the otherwise
        # straight shoulder edge. Mirrored shoulders stagger the siping cuts.
        sweep = math.copysign(min(1.0, max(0.0, (abs(fraction) - .268) / .174)) * .22, fraction)
        for turn, pitch, notch, pitch_length in sectors:
            angle = math.tau * (turn + phase + sweep * pitch_length)
            wave = 0.0
            if groove is not None:
                amplitude = -.013 if groove == 1 else .021
                wave = amplitude * math.sin(math.tau * (pitch - .12))
            depth = middle + (fraction + wave) * width
            radius = nominal_radius - shoulder_depth * notch
            vertices.append(axial_point(side, depth, radius, angle))

    # Use physical cross-section distances so the narrow groove walls do
    # not take an outsized share of the rubber surface texture.
    distances = [0.0]
    for first, second in zip(profile, profile[1:] + profile[:1], strict=True):
        distances.append(distances[-1] + math.hypot(width * (second.width_fraction - first.width_fraction),
                                                   second.radius - first.radius))
    around = [turn for turn, _, _, _ in sectors]
    section = [distance / distances[-1] for distance in distances[:-1]]
    obj = attach(anchor, label, vertices, ring_faces(side, len(sectors), len(profile), True), rubber[0],
                 ring_layout=(around, section, True))
    for finish_index in (1, 2):
        obj.data.materials.append(rubber[finish_index])
    for polygon in obj.data.polygons:
        row, sector = divmod(polygon.index, len(sectors))
        first, second = profile[row], profile[(row + 1) % len(profile)]
        open_slot = all((first.shoulder_depth, second.shoulder_depth,
                         sectors[sector][2], sectors[(sector + 1) % len(sectors)][2]))
        polygon.material_index = max(first.rubber, second.rubber) if not open_slot else 2
    obj["k7_tyre"] = True
    return obj


def hub_cylinder(anchor, label, side, inside, outside, radius, material, centre=(0, 0), segments=24):
    bevel = min(.0018, (outside - inside) * .22)
    rings = ((inside, radius * .89), (inside + bevel, radius),
             (outside - bevel, radius), (outside, radius * .89))
    vertices = [axial_point(side, depth, ring_radius, math.tau * s / segments, centre)
                for depth, ring_radius in rings for s in range(segments)]
    faces = [tuple(reversed(range(segments))), tuple(range(3 * segments, 4 * segments))]
    for ring in range(len(rings) - 1):
        front, back = ring * segments, (ring + 1) * segments
        for i in range(segments):
            j = (i + 1) % segments
            faces.append((front + i, front + j, back + j, back + i))
    # The circle is clockwise viewed along the positive axle.
    if side > 0:
        faces = [tuple(reversed(face)) for face in faces]
    return attach(anchor, label, vertices, faces, material, smooth=segments != 6)


def stamped_vents(anchor, side, face_depth, material):
    """Build real pressed-through cooling apertures in the road-wheel face."""
    vertices, faces = [], []
    steps = 16
    centre_radius = .202
    sector_half = math.pi / VENT_COUNT
    for vent in range(VENT_COUNT):
        theta = math.tau * (vent + .5) / VENT_COUNT
        base = len(vertices)
        for ring in range(3):
            for i in range(steps):
                a = math.tau * i / steps
                c, s = math.cos(a), math.sin(a)
                if ring == 0:
                    scale = max(abs(c), abs(s))
                    radius, angle = centre_radius + .037 * s / scale, theta + sector_half * c / scale
                    depth = face_depth + (radius - centre_radius) * .19
                else:
                    radius, angle = centre_radius + .020 * s, theta + .132 * c
                    depth = face_depth + (radius - centre_radius) * .19 - (.002 if ring == 1 else .010)
                vertices.append(axial_point(side, depth, radius, angle))
        for ring in range(2):
            outer, inner = base + ring * steps, base + (ring + 1) * steps
            for i in range(steps):
                j = (i + 1) % steps
                face = (outer + i, outer + j, inner + j, inner + i)
                faces.append(face if side > 0 else tuple(reversed(face)))
    return attach(anchor, anchor.name.removesuffix(" pivot") + " | pressed disc with eight open vents",
                  vertices, faces, material, smooth=False)


def build_road_wheel(anchor, name, side, rear, finishes):
    rubber, steel, edging, hub, hardware, motor = finishes
    width = REAR_WIDTH if rear else FRONT_WIDTH
    axle = REAR_TYRE_SPACING * .5 if rear else 0.0
    if rear:
        radial_tyre(anchor, name + " | inner twin tyre", side, width, -axle, rubber, phase=.011)
    radial_tyre(anchor, name, side, width, axle, rubber)

    tyre_outer = axle + width * .43
    face = tyre_outer - (.067 if rear else .023)
    lip = tyre_outer + .004
    sleeve(anchor, name + " | rolled steel rim flange", side,
           [(axle - width * .42, BEAD_RADIUS + .001), (tyre_outer - .006, BEAD_RADIUS + .001),
            (lip - .002, BEAD_RADIUS + .006), (lip, BEAD_RADIUS + .003),
            (lip, BEAD_RADIUS - .007), (lip - .008, BEAD_RADIUS - .015),
            (face + .00703, .239)], edging)
    stamped_vents(anchor, side, face, steel)
    sleeve(anchor, name + " | stamped mounting face", side,
           [(face - .018, .063), (face - .010, .088), (face - .003, .128),
            (face - .00703, .165)], steel)
    hub_cylinder(anchor, name + " | disc brake backing", side, face - .045, face - .030, .218, motor)
    hub_cylinder(anchor, name + " | cast centre hub shoulder", side, face - .023,
                 face + (.025 if rear else .019), .071 if rear else .063, hub)
    hub_cylinder(anchor, name + " | small dust cap", side, face + (.024 if rear else .018),
                 face + (.037 if rear else .030), .053 if rear else .047, hub)
    for index in range(LUG_COUNT):
        angle = math.tau * index / LUG_COUNT
        centre = (.106 * math.cos(angle), .106 * math.sin(angle))
        hub_cylinder(anchor, f"{name} | seated lug nut {index + 1}", side,
                     face - .012, face + .008, .012, hardware, centre=centre, segments=6)
    hub_cylinder(anchor, name + " | tyre valve", side, lip - .023, lip - .005, .004,
                 hardware, centre=(.0, -.269), segments=10)


def anchors():
    return {name: bpy.data.objects[name + " pivot"] for name in WHEEL_NAMES}


def swept_clearance_cutter(anchor, name):
    """Clear the occupied wheel envelope, with margin for steering and jounce."""
    origin = anchor.matrix_world.translation
    side = 1 if anchor.location.y > 0 else -1
    rear = name.startswith("Rear")
    offsets = (-REAR_TYRE_SPACING / 2, REAR_TYRE_SPACING / 2) if rear else (0.0,)
    width = REAR_WIDTH if rear else FRONT_WIDTH
    steering = (0.0,) if rear else tuple(math.radians(i) for i in range(-42, 43, 7))
    profile = [(offset + direction * ring.width_fraction * (width + .021), ring.radius)
               for offset in offsets for direction in (-1, 1) for ring in SIDEWALL_PROFILE if ring.radius >= .388]
    profile.extend((offset, TYRE_RADIUS) for offset in offsets)

    bm = bmesh.new()
    for depth, radius in profile:
        for steering_angle in steering:
            rotation = Matrix.Rotation(steering_angle, 3, "Z")
            for index in range(48):
                local = Vector(axial_point(side, depth, radius + .016, math.tau * index / 48))
                point = origin + rotation @ local
                bm.verts.new(point)
                bm.verts.new(point + Vector((0.0, 0.0, SUSPENSION_CLEARANCE_M)))
    bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
    unused = [vertex for vertex in bm.verts if not vertex.link_faces]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    mesh = bpy.data.meshes.new(name + " temporary tyre clearance")
    bm.to_mesh(mesh)
    bm.free()
    cutter = bpy.data.objects.new(mesh.name, mesh)
    anchor.users_collection[0].objects.link(cutter)
    return cutter


def world_mesh_tree(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    points = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
    return BVHTree.FromPolygons(points, [triangle.vertices for triangle in mesh.loop_triangles],
                                all_triangles=True)


def intersects_meshes(a, b):
    return bool(world_mesh_tree(a).overlap(world_mesh_tree(b)))


# Profiles are (radius from the true axle, distance beyond the painted skin).
# The thin exposed shoulder is backed by the two rows set inside the fender.
ARCH_PROFILE = (
    (.534, -.009), (.534, .006), (.539, .010), (.548, .012), (.553, .009), (.557, .008),
    (.563, .006), (.568, .002), (.568, -.009), (.557, -.011),
)
ARCH_SECTIONS = 73
BELT_TO_FLARE_CLEARANCE_M = .0015
ARCH_LIP_SUPPORT_RADIUS_M = .553


def mount_arch_flare(obj, skin, center, side):
    """Trace the steel opening and make a closed rubber trim with a seating flange."""
    transform = obj.matrix_world
    inverse = transform.inverted_safe()
    old_gaps = [skin.find_nearest(transform @ v.co)[3] for v in obj.data.vertices]
    old_mesh = obj.data
    material = next(material for material in old_mesh.materials if material is not None)
    outward = Vector((0, side, 0))
    vertices, faces = [], []

    for index in range(ARCH_SECTIONS):
        angle = math.pi * index / (ARCH_SECTIONS - 1)
        radial = Vector((math.cos(angle), 0, math.sin(angle)))
        # The face nearest the opening blends around the steel edge into the
        # wheel well. It shares the measured plane of the first supported row.
        supported_lip = None
        for radius, projection in ARCH_PROFILE:
            point = center + radial * radius
            point.y = side * 1.39
            hit = skin.ray_cast(point, -outward, .32)[0]
            if hit is None and radius >= ARCH_LIP_SUPPORT_RADIUS_M:
                raise ValueError(f"The {obj.name} flange has no fender at {math.degrees(angle):.1f} degrees.")
            if hit is None:
                if supported_lip is None:
                    sample = center + radial * ARCH_LIP_SUPPORT_RADIUS_M
                    sample.y = side * 1.39
                    supported_lip = skin.ray_cast(sample, -outward, .32)[0]
                if supported_lip is None:
                    raise ValueError(f"No painted wheel opening behind {obj.name}.")
                distance = abs(supported_lip.y)
            else:
                distance = abs(hit.y)
            point.y = side * (distance + projection)
            vertices.append(tuple(inverse @ point))

    profile_count = len(ARCH_PROFILE)
    for row in range(ARCH_SECTIONS - 1):
        start = row * profile_count
        for section in range(profile_count):
            after = (section + 1) % profile_count
            faces.append((start + section, start + after, start + after + profile_count, start + section + profile_count))
    faces.append(tuple(reversed(range(profile_count))))
    faces.append(tuple(range(len(vertices) - profile_count, len(vertices))))

    mesh = bpy.data.meshes.new(obj.name + " bonded molding")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    uv = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
        for loop in polygon.loop_indices:
            row, section = divmod(mesh.loops[loop].vertex_index, profile_count)
            if section == 0 and any(v % profile_count == profile_count - 1 for v in polygon.vertices):
                section = profile_count
            uv.uv[loop].vector = (row / (ARCH_SECTIONS - 1), section / profile_count)
    closed = bmesh.new()
    closed.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(closed, faces=list(closed.faces))
    if not all(e.is_manifold for e in closed.edges) or closed.calc_volume(signed=True) <= 0:
        closed.free()
        raise ValueError(f"Invalid enclosed wheel-arch molding geometry: {obj.name}")
    closed.to_mesh(mesh)
    closed.free()
    mesh.update()
    obj.data = mesh
    if old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)
    return {"supported_mount_sections": ARCH_SECTIONS,
            "original_max_gap_to_side_skin_mm": round(1000 * max(old_gaps), 1)}


def relieve_belt_at_arch(stripe, flare, center, side):
    """Cut the stripe along the outside of the mounted wheel arch."""
    clearance_radius = max(radius for radius, _ in ARCH_PROFILE) + BELT_TO_FLARE_CLEARANCE_M
    skin_depths = [(stripe.matrix_world @ vertex.co).y for vertex in stripe.data.vertices]
    depths = (min(skin_depths) - .02, max(skin_depths) + .02)
    sides = 144
    points = [axial_point(1, depth, clearance_radius, math.tau * i / sides, (center.x, center.z))
              for depth in depths for i in range(sides)]
    faces = [(i, i + sides, (i + 1) % sides + sides, (i + 1) % sides) for i in range(sides)]
    faces += [tuple(range(sides)), tuple(reversed(range(sides, 2 * sides)))]
    mesh = bpy.data.meshes.new("K7 belt arch relief volume")
    mesh.from_pydata(points, [], faces)
    mesh.update()
    cutter = bpy.data.objects.new(mesh.name, mesh)
    stripe.users_collection[0].objects.link(cutter)
    bpy.context.view_layer.update()
    try:
        if not intersects_meshes(stripe, cutter):
            if intersects_meshes(stripe, flare):
                raise ValueError(f"The K7 belt still intersects {flare.name}.")
            return False
        modifier = stripe.modifiers.new("K7 belt clearance to mounted arch", "BOOLEAN")
        modifier.object = cutter
        modifier.operation = "DIFFERENCE"
        modifier.solver = "EXACT"
        graph = bpy.context.evaluated_depsgraph_get()
        replacement = bpy.data.meshes.new_from_object(stripe.evaluated_get(graph), preserve_all_data_layers=True,
                                                       depsgraph=graph)
        stripe.modifiers.remove(modifier)
        if not replacement.polygons:
            bpy.data.meshes.remove(replacement)
            raise ValueError(f"Arch relief removed the entire K7 belt on side {side}.")
        old_mesh = stripe.data
        stripe.data = replacement
        if old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)
        bpy.context.view_layer.update()
        if intersects_meshes(stripe, flare):
            raise ValueError(f"The K7 belt still intersects {flare.name}.")
        return True
    finally:
        bpy.data.objects.remove(cutter, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def fit_k7_arch_flares():
    """Mount each external arch trim and verify the full front and rear tyre sweep."""
    flares = [o for o in bpy.context.scene.objects if o.name.startswith("Wheel arch flare")]
    skins = [o for o in bpy.context.scene.objects if o.name.startswith("Contoured rocker, doors and fenders")]
    stripes = [o for o in bpy.context.scene.objects if o.name.startswith("Silver belt stripe")]
    if len(flares) != 4 or len(skins) != 2 or len(stripes) != 2:
        raise ValueError("Expected four outer K7 arch moldings, two belt panels and two painted sides.")
    skin_trees = {1 if (obj.matrix_world @ obj.data.vertices[0].co).y > 0 else -1:
                  world_mesh_tree(obj) for obj in skins}
    belt_sides = {1 if (obj.matrix_world @ obj.data.vertices[0].co).y > 0 else -1: obj for obj in stripes}
    result = {}
    available = set(flares)
    for name, anchor in anchors().items():
        center = anchor.matrix_world.translation
        side = 1 if center.y > 0 else -1
        flare = min(available, key=lambda obj: (
            sum((obj.matrix_world @ Vector(p) for p in obj.bound_box), Vector()) / 8 - center).length_squared)
        available.remove(flare)
        clearance = swept_clearance_cutter(anchor, name)
        clearance_mesh = clearance.data
        try:
            result[name] = mount_arch_flare(flare, skin_trees[side], center, side)
            bpy.context.view_layer.update()
            if intersects_meshes(flare, clearance):
                raise ValueError(f"{name} contacts the mounted arch trim at full wheel movement.")
            result[name]["swept_tyre_contacts"] = 0
            result[name]["belt_relief_cut"] = relieve_belt_at_arch(belt_sides[side], flare, center, side)
        finally:
            bpy.data.objects.remove(clearance, do_unlink=True)
            bpy.data.meshes.remove(clearance_mesh)
    return {"openings": result, "steering_sweep_degrees": STEERING_CLEARANCE_DEG,
            "suspension_compression_mm": SUSPENSION_CLEARANCE_M * 1000,
            "inner_lip_radius_mm": 1000 * min(radius for radius, _ in ARCH_PROFILE),
            "belt_to_flare_clearance_mm": BELT_TO_FLARE_CLEARANCE_M * 1000}


def drop_trim_fragments(obj):
    """Discard only tiny, detached fragments left at a stripe cut edge."""
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    pending = set(mesh.faces)
    pieces = []
    while pending:
        first = pending.pop()
        part = [first]
        for face in part:
            for edge in face.edges:
                for neighbor in edge.link_faces:
                    if neighbor in pending:
                        pending.remove(neighbor)
                        part.append(neighbor)
        if sum(face.calc_area() for face in part) < .0007:
            pieces.extend(part)
    if pieces:
        bmesh.ops.delete(mesh, geom=pieces, context="FACES")
        mesh.to_mesh(obj.data)
    mesh.free()


def relieve_k7_wheel_apertures():
    """Open only the fixed deck and belt faces crossed by the tyres."""
    affected = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"
                and obj.name.startswith(BODY_APERTURE_PARTS)]
    changes = {}
    for name, anchor in anchors().items():
        cutter = swept_clearance_cutter(anchor, name)
        mesh = cutter.data
        bpy.context.view_layer.update()
        try:
            targets = []
            for obj in affected:
                if not intersects_meshes(obj, cutter):
                    continue
                modifier = obj.modifiers.new("K7 tyre envelope relief", "BOOLEAN")
                modifier.object = cutter
                modifier.operation = "DIFFERENCE"
                modifier.solver = "EXACT"
                modifier.use_hole_tolerant = True
                graph = bpy.context.evaluated_depsgraph_get()
                replacement = bpy.data.meshes.new_from_object(obj.evaluated_get(graph), preserve_all_data_layers=True,
                                                               depsgraph=graph)
                if not replacement.polygons:
                    bpy.data.meshes.remove(replacement)
                    obj.modifiers.remove(modifier)
                    raise ValueError(f"Wheel relief would remove all visible geometry from {obj.name}")
                obj.modifiers.clear()
                obj.data = replacement
                if obj.name.startswith("Silver belt stripe"):
                    drop_trim_fragments(obj)
                targets.append(obj.name)
            changes[name] = targets
        finally:
            bpy.data.objects.remove(cutter, do_unlink=True)
            bpy.data.meshes.remove(mesh)
    bpy.context.view_layer.update()
    return {"body_surfaces_trimmed": changes, "steer_clearance_deg": STEERING_CLEARANCE_DEG,
            "suspension_clearance_m": SUSPENSION_CLEARANCE_M}


def rebuild_k7_wheels():
    """Fit the real wheel layers to the existing four independent axle pivots."""
    finishes = (
        (finish("K7 wheel / tread rubber", (.033, .034, .034), .86),
         finish("K7 wheel / tyre sidewall", (.024, .025, .025), .77),
         finish("K7 wheel / recessed tread rubber", (.018, .019, .018), .90)),
        finish("K7 wheel / painted stamped steel", (.325, .339, .344), .45, .43),
        finish("K7 wheel / rolled rim bead", (.425, .437, .442), .39, .59),
        finish("K7 wheel / dark cast hub", (.095, .099, .103), .58, .35),
        finish("K7 wheel / dull lug hardware", (.37, .38, .38), .41, .51),
        finish("K7 wheel / brake shadow", (.055, .058, .062), .66, .31),
    )
    for name, anchor in anchors().items():
        side = 1 if anchor.location.y > 0 else -1
        for obj in tuple(anchor.children_recursive):
            bpy.data.objects.remove(obj, do_unlink=True)
        build_road_wheel(anchor, name, side, name.startswith("Rear"), finishes)
    bpy.context.view_layer.update()
    receipt = verify_k7_wheels()
    receipt["aperture_clearance"] = relieve_k7_wheel_apertures()
    receipt["bonded_arch_flares"] = fit_k7_arch_flares()
    return receipt


def verify_k7_wheels():
    """Verify tyre count, closed surfaces, pivot coordinates and rear dual gaps."""
    wheels = {}
    source_anchors = anchors()
    for name, anchor in source_anchors.items():
        tyres = []
        side = 1 if anchor.location.y > 0 else -1
        for obj in anchor.children_recursive:
            if not obj.get("k7_tyre"):
                continue
            carcass = bmesh.new()
            carcass.from_mesh(obj.data)
            closed = all(edge.is_manifold for edge in carcass.edges) and carcass.calc_volume(signed=True) > 0
            carcass.free()
            if not closed:
                raise ValueError(f"K7 tyre is not a closed single carcass: {obj.name}")
            radius = max(math.hypot(vertex.co.x, vertex.co.z) for vertex in obj.data.vertices)
            if not math.isclose(radius, TYRE_RADIUS, abs_tol=.00001):
                raise ValueError(f"Unexpected K7 tyre radius: {obj.name} {radius:.5f} m")
            lateral = [vertex.co.y * side for vertex in obj.data.vertices]
            tyres.append((min(lateral), max(lateral)))
        tyres.sort()
        rear = name.startswith("Rear")
        if len(tyres) != (2 if rear else 1):
            raise ValueError(f"Unexpected K7 tyre count at {name}: {len(tyres)}")
        widths = [end - start for start, end in tyres]
        if any(not math.isclose(width, REAR_WIDTH if rear else FRONT_WIDTH, abs_tol=.00001) for width in widths):
            raise ValueError(f"Unexpected K7 tyre section width at {name}: {widths}")
        gap = tyres[1][0] - tyres[0][1] if rear else None
        if gap is not None and not math.isclose(gap, REAR_TYRE_SPACING - REAR_WIDTH, abs_tol=.00001):
            raise ValueError(f"Unexpected K7 rear tyre gap at {name}: {gap:.5f} m")
        vent_disc = bpy.data.objects[name + " | pressed disc with eight open vents"]
        tree = BVHTree.FromPolygons([vertex.co for vertex in vent_disc.data.vertices],
                                    [polygon.vertices for polygon in vent_disc.data.polygons])
        for vent in range(VENT_COUNT):
            theta = math.tau * (vent + .5) / VENT_COUNT
            opening = Vector(axial_point(side, 0.32, .202, theta))
            bridge = Vector(axial_point(side, 0.32, .202, theta + math.pi / VENT_COUNT - .035))
            inward = Vector((0, -side, 0))
            if tree.ray_cast(opening, inward, 0.4)[0] is not None or tree.ray_cast(bridge, inward, 0.4)[0] is None:
                raise ValueError(f"K7 stamped disc has a blocked vent or missing bridge at {name}.")
        wheels[name] = {
            "pivot_blender_m": [round(float(v), 6) for v in anchor.location],
            "radius_m": TYRE_RADIUS,
            "tyre_width_m": round(widths[0], 6),
            "tyres_per_assembly": len(tyres),
            "minimum_rear_gap_m": round(gap, 6) if rear else None,
            "ventilated_steel_face": VENT_COUNT,
        }
    wheelbase = source_anchors["FrontLeftWheel"].location.x - source_anchors["RearLeftWheel"].location.x
    if not math.isclose(wheelbase, 4.4, abs_tol=.002):
        raise ValueError(f"Unexpected K7 wheelbase: {wheelbase:.5f} m")
    return {"wheelbase_m": round(wheelbase, 6), "wheels": wheels, "reference_links": list(REFERENCES),
            "tread": {"crown_channels": len(TREAD_CHANNELS), "crown_depth_m": TREAD_DEPTH_M,
                      "shoulder_slot_pitches_per_side": TREAD_PITCHES}}
