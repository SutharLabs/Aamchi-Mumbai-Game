"""Repair the St Andrew's roadside joins and finish the painted sidewalk curbs."""

import math

import bpy
import numpy as np

from L2_facades import Bucket, Frame, jali


# Game X/Z values measured on the existing decorative wings and retained cemetery wall.
LEGACY_ST_PAUL_OVERLAP = ((-36.986, 78.416), (-41.14, 78.77), (-50.51, 83.39), (-56.29, 94.56))
ST_PAUL_WALL_JOINS = (
    ((-36.986, 76.276), (-36.986, 78.416)),
    ((-48.738, 79.449), (-49.412, 81.230)),
)
CURB_MATERIAL = "mat_L1_kerb"
CURB_HEIGHT = 0.15
CURB_REPEAT = 1.30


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
    return objects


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

