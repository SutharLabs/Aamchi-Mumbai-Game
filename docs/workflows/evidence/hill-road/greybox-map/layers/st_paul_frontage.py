"""Repair the St Andrew's roadside joins and finish the painted sidewalk curbs."""

import math

import bmesh
import bpy
import numpy as np

from L2_facades import Bucket, Frame, M, jali
from bandra_studio import write_sign


# Game X/Z values measured on the existing decorative wings and retained cemetery wall.
LEGACY_ST_PAUL_OVERLAP = ((-36.986, 78.416), (-41.14, 78.77), (-50.51, 83.39), (-56.29, 94.56))
ST_PAUL_WALL_JOINS = (
    ((-36.986, 76.276), (-36.986, 78.416)),
    ((-48.738, 79.449), (-49.412, 81.230)),
)
CURB_MATERIAL = "mat_L1_kerb"
CURB_HEIGHT = 0.15
CURB_REPEAT = 1.30
ANDREWS_GATE_CENTER = (-54.835, 88.85)
ANDREWS_GATE_HEADING = 6.1645
ANDREWS_CLEAR_SPAN = 4.20
ANDREWS_PIER_DEPTH = 0.50


def build_andrews_portal(collection):
    """Fit a continuous faceted portal to the two photographed masonry piers."""
    heading = math.radians(ANDREWS_GATE_HEADING)
    along = math.cos(heading), -math.sin(heading)
    front = along[1], -along[0]
    frame = Frame(ANDREWS_GATE_CENTER, along, front)
    legacy = bpy.data.objects["L2_st_andrews_gate"]
    masonry = Bucket("st_andrews_portal", legacy.data.materials[0])
    paving = Bucket("st_andrews_threshold", bpy.data.materials["mat_L1_pavers"], 1.3)
    signage = Bucket("st_andrews_portal_lettering", M("st_andrews_gate_red_ink", (0.40, 0.105, 0.075), 0.80))
    mouth = ANDREWS_CLEAR_SPAN * .5
    end = 3.30
    depth = ANDREWS_PIER_DEPTH
    stations = (-end, -mouth, -1.55, 0.0, 1.55, mouth, end)
    soffit = (4.35, 4.78, 5.35, 5.72, 5.35, 4.78, 4.35)
    crown = (5.73, 6.13, 6.33, 6.48, 6.33, 6.13, 5.73)

    # The outer strips share a full-depth joint with the matching pier.
    last = len(stations) - 2
    for i, (left, right) in enumerate(zip(stations, stations[1:])):
        omitted = []
        if i != last:
            omitted.append(1)
        if i != 0:
            omitted.append(3)
        if i in (0, last):
            omitted.append(0)
            frame.prism(masonry, [(left, 0.0), (right, 0.0),
                                   (right, soffit[i + 1]), (left, soffit[i])], -depth, depth, (2,))
        frame.prism(masonry, [(left, soffit[i]), (right, soffit[i + 1]),
                               (right, crown[i + 1]), (left, crown[i])], -depth, depth, omitted)

    # Seat both ends of the saltire in the crown and mount lettering on the road face.
    frame.box(masonry, -.19, .19, 6.44, 6.63, -.19, .19, "FKLRTB")
    for angle in (0.60, -0.60):
        cosine, sine = math.cos(angle), math.sin(angle)
        stave = [(sine * y + cosine * x, 7.15 + cosine * y - sine * x)
                 for x, y in ((-.07, -.88), (.07, -.88), (.07, .76), (-.07, .76))]
        frame.prism(masonry, stave, -.08, .08)

    write_sign(frame, signage, "SAINT ANDREW CHURCH", 0.0, 5.80, depth + .002, 5.34, .31)
    for i, point in enumerate(signage.v):
        delta = (point[0] - frame.o[0], -point[1] - frame.o[1])
        station = sum(a * b for a, b in zip(delta, along))
        baseline = np.interp(station, stations, soffit) + .13
        signage.v[i] = point[0], point[1], point[2] + baseline - 5.80

    # Tie the forecourt to the existing approach paving through the clipped band under the gate.
    grade = ((-4.20, .037), (-.45, .062), (.53, .0782))
    for (back, lower), (front, upper) in zip(grade, grade[1:]):
        paving.face([frame.p(-end, lower, back), frame.p(end, lower, back),
                     frame.p(end, upper, front), frame.p(-end, upper, front)], (0.0, 0.0, 1.0))

    replace_legacy_andrews_portal(legacy, frame, mouth, end, depth)
    bpy.data.objects["L2_st_andrews_name_board"]["superseded_by"] = "St Andrew's fitted portal"
    portal = masonry.build(collection)
    lettering = signage.build(collection)
    threshold = paving.build(collection)
    portal["st_paul_boundary"] = "solid"
    lettering["st_paul_boundary"] = "lattice"
    threshold["st_paul_boundary"] = "solid"
    return portal, lettering, threshold


def replace_legacy_andrews_portal(obj, frame, mouth, end, depth):
    """Retire only the legacy piers and header, including their clipped fragments."""
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        remove = []
        for face in bm.faces:
            local = []
            for vertex in face.verts:
                x, y, height = obj.matrix_world @ vertex.co
                dx, dz = x - frame.o[0], -y - frame.o[1]
                local.append((dx * frame.t[0] + dz * frame.t[1], height,
                              dx * frame.n[0] + dz * frame.n[1]))
            across, height, forward = zip(*local)
            inside = max(map(abs, across)) < end + .075 and max(map(abs, forward)) < depth + .065
            upper = min(height) >= 4.65
            pier = min(map(abs, across)) >= mouth - .045
            if inside and (upper or pier):
                remove.append(face)
        if len(remove) < 70:
            raise ValueError("The legacy St Andrew's portal no longer matches the fitted gate footprint.")
        bmesh.ops.delete(bm, geom=remove, context="FACES")
        bm.to_mesh(obj.data)
    finally:
        bm.free()


def build_wall_joins(collection):
    red = bpy.data.objects["kit_st_andrews_gate_and_wall_redwall"].data.materials[0]
    iron = bpy.data.objects["kit_st_andrews_gate_and_wall_iron"].data.materials[0]
    white = bpy.data.objects["L2_st_andrews_gate"].data.materials[0]
    masonry = Bucket("st_paul_wall_joins_red", red)
    lattice = Bucket("st_paul_wall_joins_lattice", white)
    railing = Bucket("st_paul_wall_joins_iron", iron)

    for index, (start, end) in enumerate(ST_PAUL_WALL_JOINS):
        dx, dz = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dz)
        along = dx / length, dz / length
        normal = -along[1], along[0]
        wall = Frame(start, along, normal)
        wall.box(masonry, -0.04, length + 0.04, -0.04, 0.95, -0.12, 0.12, "FKLRTB")
        for side in (-1, 1):
            screen = Frame(start, along, (normal[0] * side, normal[1] * side))
            jali(screen, lattice, 0.07, length - 0.07, 0.36, 0.85, 0.126)

        # Join the two existing rail courses across each bend. The east tie ends at solid masonry.
        for elevation in (1.10, 1.76):
            wall.box(railing, -0.025, length + 0.025, elevation, elevation + 0.042, -0.025, 0.025, "FKLRTB")
        for distance in (0.0, length):
            if index == 0 and distance == length:
                continue
            wall.box(railing, distance - 0.05, distance + 0.05, 0.91, 1.81, -0.05, 0.05, "FKLRTB")

    objects = [masonry.build(collection), lattice.build(collection), railing.build(collection)]
    for obj in objects:
        # This reviewed group sits outside the road. Export the plinth and rail collision without the broad road mask.
        obj["st_paul_boundary"] = "solid" if obj != objects[1] else "lattice"
    return [*objects, *build_andrews_portal(collection)]


def _noise(rng, width, height, cells_x, cells_y):
    grid = rng.random((cells_y, cells_x), dtype=np.float32)
    x = np.arange(width) * cells_x / width
    y = np.arange(height) * cells_y / height
    ix, iy = x.astype(int), y.astype(int)
    u, v = x % 1.0, y % 1.0
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    def row(j):
        return grid[j[:, None], ix] * (1 - u) + grid[j[:, None], (ix + 1) % cells_x] * u
    return row(iy) * (1 - v[:, None]) + row((iy + 1) % cells_y) * v[:, None]


def _image(name, pixels, *, normal=False):
    h, w, _ = pixels.shape
    image = bpy.data.images.new(name, width=w, height=h, alpha=False)
    if normal:
        image.colorspace_settings.name = "Non-Color"
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(pixels, 0, 1)
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    return image


def weather_painted_curbs():
    material = bpy.data.materials[CURB_MATERIAL]
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    old = next(node for node in nodes if node.type == "TEX_IMAGE" and node.image.name.startswith("gen_L1_kerb"))

    width, height = 1024, 256
    rng = np.random.default_rng(20261203)
    broad = _noise(rng, width, height, 19, 6)
    grains = _noise(rng, width, height, 188, 46)
    mottles = _noise(rng, width, height, 57, 19)
    x = (np.arange(width)[None, :] + 0.5) / width
    y = (np.arange(height)[:, None] + 0.5) / height
    joint_distance = np.abs((x + 0.25) % 0.5 - 0.25)
    joint = np.exp(-np.square(joint_distance / 0.004))
    edge = np.exp(-np.minimum(y, 1 - y) / 0.063)
    worn = np.clip((mottles + 0.35 * broad - 0.94) * 2.25 + edge * 0.20 - 0.025, 0, 0.92)
    paint = np.where((x < 0.5)[:, :, None], (0.64, 0.46, 0.15), (0.115, 0.11, 0.095))
    aggregate = np.array((0.315, 0.288, 0.244))
    variation = (broad - 0.5) * 0.125 + (grains - 0.5) * 0.074
    albedo = (paint * (1 - worn[:, :, None]) + aggregate * worn[:, :, None]) * (1 - 0.30 * joint[:, :, None])
    albedo += variation[:, :, None] - 0.037 * edge[:, :, None]

    relief = grains * 0.20 + mottles * 0.26 + broad * 0.12 - 0.38 * joint - 0.15 * worn
    dx = (np.roll(relief, -1, axis=1) - np.roll(relief, 1, axis=1)) * 1.4
    dy = (np.roll(relief, -1, axis=0) - np.roll(relief, 1, axis=0)) * 1.15
    vectors = np.stack((-dx, -dy, np.ones_like(dx)), axis=2)
    normals = vectors / np.linalg.norm(vectors, axis=2, keepdims=True) * 0.5 + 0.5

    old.image = _image("Ranwar_Painted_Curb_Albedo", albedo)
    shader.inputs["Roughness"].default_value = 0.9
    normal_image = nodes.new("ShaderNodeTexImage")
    normal_image.image = _image("Ranwar_Painted_Curb_Normal", normals, normal=True)
    links.new(old.inputs["Vector"].links[0].from_socket, normal_image.inputs["Vector"])
    normal = nodes.new("ShaderNodeNormalMap")
    normal.inputs["Strength"].default_value = 0.7
    links.new(normal_image.outputs["Color"], normal.inputs["Color"])
    links.new(normal.outputs["Normal"], shader.inputs["Normal"])

