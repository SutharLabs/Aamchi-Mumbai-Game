"""Pave the open pocket at the mapped Ranwar Village Square (Hetwadi)."""

import bpy
from mathutils import Matrix
import numpy as np

from common import pbr, value_noise


# Game X/Z metres, winding clockwise around the clear pocket. The outline follows
# the three adjacent building footprints and leaves the unmapped approaches open.
PAVING_RING = (
    (120.8, -143.5), (128.4, -142.7), (131.9, -146.0), (130.8, -154.1),
    (122.0, -154.7), (117.7, -152.7), (117.1, -145.0),
)
SURFACE_Y = 0.052
LABEL_XZ = (119.45, -148.8)
TEXTURE_NAME = "Ranwar Square hand-set stone"
REPEAT_M = 3.84


def paving_material():
    material = pbr("ranwar_square_stone_setts", (0.55, 0.52, 0.47), rough=0.91)
    nodes = material.node_tree.nodes
    if nodes.get(TEXTURE_NAME) is not None:
        return material

    # The square's ~11 cm setts follow shallow, interlocking fan courses.
    # Both the stone shapes and their weathering are generated here.
    size = 512
    rows, fans, stones_per_fan = 36, 3, 12
    columns = fans * stones_per_fan
    width = REPEAT_M / fans
    radius = 0.94
    rng = np.random.default_rng(9404702300)
    y, x = np.indices((size, size), dtype=np.float32)
    fan = x * fans / size
    across = (fan % 1.0 - 0.5) * width
    rise = radius - np.sqrt(radius**2 - across**2)
    row = (y / size + rise / REPEAT_M) * rows
    row_idx = row.astype(np.intp) % rows
    half_arc = np.arcsin(width / (2.0 * radius))
    along_arc = 0.5 + np.arcsin(across / radius) / (2.0 * half_arc)
    col = (np.floor(fan) + along_arc) * stones_per_fan + (row_idx % 2) * 0.5
    col_idx = col.astype(np.intp) % columns
    u = col % 1.0
    v = row % 1.0
    edge = np.minimum(np.minimum(u, 1.0 - u), np.minimum(v, 1.0 - v)) * REPEAT_M / rows
    noise = value_noise(np, size, rng, 6)
    pit = value_noise(np, size, rng, 28, octaves=3)
    edge += (pit - 0.5) * 0.004
    bevel = np.clip((edge - 0.003) / 0.004, 0.0, 1.0)
    tint = rng.uniform(-0.12, 0.11, (rows, columns))[row_idx, col_idx]
    stains = np.maximum(noise - 0.49, 0.0) * 0.29
    stone = 0.58 + tint - stains + (pit - 0.5) * 0.12
    joint = 0.37 - stains * 0.6 + (pit - 0.5) * 0.08
    tone = (joint + bevel * (stone - joint))[..., None]
    pixels = np.ones((size, size, 4), dtype=np.float32)
    pixels[..., :3] = np.clip(tone * np.array((1.034, 0.995, 0.925)), 0.0, 1.0)

    image = bpy.data.images.new(TEXTURE_NAME, width=size, height=size, alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    texture = nodes.new("ShaderNodeTexImage")
    texture.name = TEXTURE_NAME
    texture.image = image
    material.node_tree.links.new(texture.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return material


def surface(collection, name, ring, height, material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x, -z, height) for x, z in ring], [], [tuple(range(len(ring)))])
    mesh.materials.append(material)
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        x, z = ring[loop.vertex_index]
        # Turn the stone courses to follow the long courtyard frontage.
        uv.data[loop.index].uv = ((-z + 0.073 * x) / REPEAT_M, (x + 0.073 * z) / REPEAT_M)
    mesh.update()
    mesh.calc_loop_triangles()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def label(collection):
    x, z = LABEL_XZ
    height = SURFACE_Y + 0.002
    marker = pbr("ranwar_square_marker", (0.28, 0.27, 0.25), rough=0.87)
    lettering = pbr("ranwar_square_lettering", (0.88, 0.83, 0.71), rough=0.84)
    corners = ((x - 0.45, z + 0.83), (x + 0.45, z + 0.83),
               (x + 0.45, z - 0.83), (x - 0.45, z - 0.83))
    plate = surface(collection, "V1_RanwarSquare_Marker", corners, height, marker)
    plate["ranwar_square_section"] = "ground"

    curve = bpy.data.curves.new("Ranwar Village Square lettering", type="FONT")
    curve.body = "RANWAR\nVILLAGE SQUARE"
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = 0.192
    curve.space_line = 1.16
    guide = bpy.data.objects.new("Ranwar Square temporary lettering", curve)
    collection.objects.link(guide)
    bpy.context.view_layer.update()
    evaluated = guide.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(evaluated)
    bpy.data.objects.remove(guide, do_unlink=True)
    bpy.data.curves.remove(curve)
    mesh.materials.append(lettering)

    text = bpy.data.objects.new("V1_RanwarSquare_Letters", mesh)
    collection.objects.link(text)
    # Readable from the open west approach. The text faces up from a flush inset.
    text.matrix_world = Matrix(((0, 1, 0, x), (-1, 0, 0, -z),
                                (0, 0, 1, height + 0.002), (0, 0, 0, 1)))
    text["ranwar_square_section"] = "ground"
    return plate, text


def build(collection):
    """Return the walkable courtyard and its flush, geometry-based place marker."""
    pavement = surface(collection, "V1_RanwarSquare_Paving", PAVING_RING, SURFACE_Y, paving_material())
    pavement["ranwar_square_section"] = "ground"
    pavement["ranwar_square_collision"] = True
    return [pavement, *label(collection)]
