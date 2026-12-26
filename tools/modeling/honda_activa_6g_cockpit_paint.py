"""Original painted vector artwork for the 2020 Activa 6G analog instruments."""

from math import copysign, cos, hypot, radians, sin

import bpy
import numpy as np

from two_wheeler_load_profiles import build_load_profile


DIAL_WIDTH = 768
DIAL_HEIGHT = 480
DIAL_WIDTH_M = .202
DIAL_HEIGHT_M = .098
DIAL_CENTER_X = .202
DIAL_CENTER_Z = 1.083
DIAL_UV_BASE = -.047
DIAL_RAKE = 1.52
DIAL_SLOPE = hypot(1, DIAL_RAKE)
# Keep the painted dial's physical height when reclining it in the handle cover.
DIAL_ART_SLOPE = hypot(1, .64)
DIAL_VERTICAL_SCALE = DIAL_ART_SLOPE / DIAL_SLOPE
SPEED_ARC = (384, 273, .048, 178, 29)
FUEL_ARC = (384, 418, .016, 133, 47)
ODOMETER = (384, 198)
DIAL_PRINT_DEPTH = .012
NEEDLE_DEPTH = .0155


def dial(u, w, depth=0):
    shoulder = min(1.0, max(0.0, (abs(u) - .062) / .039))
    wrap = .004 * shoulder * shoulder
    height = DIAL_VERTICAL_SCALE * w
    # Widen the molded ends of the cluster around the existing dial travel.
    outer = min(1.0, max(0.0, (abs(u) - .054) / .045))
    shoulder_width = copysign(.008 * shoulder ** 2 + .017 * outer * outer * (3 - 2 * outer), u)
    return (DIAL_CENTER_X + DIAL_RAKE * height + wrap - depth / DIAL_SLOPE, u + shoulder_width,
            DIAL_CENTER_Z + height + depth * DIAL_RAKE / DIAL_SLOPE)


def dial_uv(u, w):
    return (.5 + u / DIAL_WIDTH_M, (w - DIAL_UV_BASE) / DIAL_HEIGHT_M)


def arc_pixel(arc, fraction, inset=0):
    x, y, radius, start, end = arc
    angle = radians(start + (end - start) * fraction)
    return (x + (radius - inset) * cos(angle) * DIAL_WIDTH / DIAL_WIDTH_M,
            y - (radius - inset) * sin(angle) * DIAL_HEIGHT / (DIAL_HEIGHT_M * DIAL_ART_SLOPE))


def dial_origin(pixel, depth):
    x, y = pixel[:2]
    return dial((x / DIAL_WIDTH - .5) * DIAL_WIDTH_M,
                (1 - y / DIAL_HEIGHT) * DIAL_HEIGHT_M + DIAL_UV_BASE, depth)


def instrument_profile():
    normal = [-1 / DIAL_SLOPE, DIAL_RAKE / DIAL_SLOPE, 0]
    up = [DIAL_RAKE / DIAL_SLOPE, 1 / DIAL_SLOPE, 0]

    def gltf(point):
        x, rider_right, z = point
        return [x, z, rider_right]

    def needle(arc, width, color):
        origin = gltf(dial_origin(arc, NEEDLE_DEPTH))
        length = arc[2] - .002
        angle = radians(arc[3])
        tip = [origin[0] + up[0] * length * sin(angle),
               origin[1] + up[1] * length * sin(angle),
               origin[2] + length * cos(angle)]
        return {"center_gltf_m": origin, "tip_gltf_m": tip, "axis_gltf": normal,
                "sweep_degrees_gltf": arc[4] - arc[3], "width_m": width, "color_rgb": color}

    return {
        "physics": build_load_profile("honda-activa-6g-dlx"),
        "instruments": {
            "max_speed_kph": 100,
            "speed_needle_pose": needle(SPEED_ARC, .0023, [.86, .84, .76]),
            "fuel_needle_pose": needle(FUEL_ARC, .00165, [.86, .84, .76]),
            "odometer_digit_count": 6,
            "odometer_units_per_kilometre": 10,
            "odometer_center_fork_gltf_m": gltf(dial_origin(ODOMETER, DIAL_PRINT_DEPTH + .0012)),
            "odometer_normal_gltf": normal,
            "needle_axis_gltf": normal,
            "odometer_up_gltf": up,
            "odometer_digit_spacing_m": .0048,
            "odometer_glyph_height_m": .00315,
            "odometer_ink_rgb": [.85, .85, .80],
        },
    }


GLYPHS = {
    '0': ('01110', '11011', '11011', '11011', '01110'),
    '1': ('01100', '00100', '00100', '00100', '01110'),
    '2': ('01110', '10001', '00110', '01000', '11111'),
    '3': ('11110', '00001', '01110', '00001', '11110'),
    '4': ('00110', '01010', '10010', '11111', '00010'),
    '5': ('11111', '10000', '11110', '00001', '11110'),
    '6': ('01111', '10000', '11110', '10001', '01110'),
    '7': ('11111', '00001', '00010', '00100', '01000'),
    '8': ('01110', '10001', '01110', '10001', '01110'),
    '9': ('01110', '10001', '01111', '00001', '11110'),
    'C': ('01111', '10000', '10000', '10000', '01111'),
    'E': ('11111', '10000', '11110', '10000', '11111'),
    'F': ('11111', '10000', '11110', '10000', '10000'),
    'G': ('01111', '10000', '10111', '10001', '01110'),
    'H': ('10001', '10001', '11111', '10001', '10001'),
    'I': ('01110', '00100', '00100', '00100', '01110'),
    'K': ('10001', '10010', '11100', '10010', '10001'),
    'M': ('10001', '11011', '10101', '10001', '10001'),
    'N': ('10001', '11001', '10101', '10011', '10001'),
    'O': ('01110', '10001', '10001', '10001', '01110'),
    'P': ('11110', '10001', '11110', '10000', '10000'),
    'J': ('00111', '00010', '00010', '10010', '01100'),
    'L': ('10000', '10000', '10000', '10000', '11111'),
    'T': ('11111', '00100', '00100', '00100', '00100'),
    'U': ('10001', '10001', '10001', '10001', '01110'),
    'Y': ('10001', '01010', '00100', '00100', '00100'),
    '-': ('00000', '00000', '01110', '00000', '00000'),
    '/': ('00001', '00010', '00100', '01000', '10000'),
}


def paint_cluster(vehicle, directory):
    """Paint the dial in its own UV space and pack its albedo for exchange."""
    directory.mkdir(parents=True, exist_ok=True)
    width, height = DIAL_WIDTH, DIAL_HEIGHT
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    rgb = np.zeros((height, width, 3), dtype=np.float32)
    shade = 22.0 + 6.0 * np.clip(1 - (yy / height), 0, 1)
    rgb[:] = np.stack((shade, shade + 3.0, shade + 7.0), axis=2)

    def shape(vertices, color):
        inside = np.zeros((height, width), dtype=bool)
        for (x0, y0), (x1, y1) in zip(vertices, vertices[1:] + vertices[:1]):
            if y0 == y1:
                continue
            inside ^= ((yy > y0) != (yy > y1)) & (xx < (x1 - x0) * (yy - y0) / (y1 - y0) + x0)
        rgb[inside] = color

    def line(points, color, size):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            min_x = max(0, int(min(x0, x1) - size - 2))
            max_x = min(width, int(max(x0, x1) + size + 3))
            min_y = max(0, int(min(y0, y1) - size - 2))
            max_y = min(height, int(max(y0, y1) + size + 3))
            region = np.s_[min_y:max_y, min_x:max_x]
            dx, dy = x1 - x0, y1 - y0
            tx, ty = xx[region] - x0, yy[region] - y0
            projection = np.clip((tx * dx + ty * dy) / (dx * dx + dy * dy), 0, 1)
            weight = np.clip(size * .5 + .55 - np.hypot(tx - projection * dx, ty - projection * dy), 0, 1)
            rgb[region] += (np.array(color) - rgb[region]) * weight[..., None]

    def label(phrase, x, y, scale, color):
        x -= (len(phrase) * 6 - 1) * scale * .5
        for letter in phrase:
            for row, cells in enumerate(GLYPHS.get(letter, ())):
                for column, value in enumerate(cells):
                    if value == '1':
                        sx = round(x + column * scale)
                        sy = round(y + row * scale)
                        rgb[sy:sy + round(scale), sx:sx + round(scale)] = color
            x += scale * 6

    white, silver, blue = (224, 224, 212), (155, 158, 153), (53, 83, 112)
    shade_border = [(35, 139), (77, 119), (154, 85), (291, 46), (384, 39), (477, 46),
                    (614, 85), (691, 119), (733, 139), (724, 189), (686, 217), (581, 254),
                    (485, 293), (283, 293), (187, 254), (82, 217), (44, 189)]
    shape(shade_border, (52, 56, 59))
    line([*shade_border, shade_border[0]], (87, 91, 91), 2.1)
    shape([(177, 87), (264, 62), (384, 51), (504, 62), (591, 87),
           (559, 183), (516, 245), (251, 245), (202, 170)], (90, 91, 87))
    for side in (-1, 1):
        def mirrored(outline):
            return [(384 + side * x, y) for x, y in outline]

        shape(mirrored([(134, 259), (193, 241), (317, 218), (282, 314),
                        (196, 352), (98, 398), (110, 335)]), blue)
        line(mirrored([(16, 316), (71, 315), (126, 294), (181, 270), (316, 231)]), (76, 111, 141), 8)
        line(mirrored([(72, 440), (99, 418), (132, 351), (151, 315), (178, 292),
                       (267, 253), (320, 234)]), silver, 6)

    shape([(281, 306), (334, 325), (434, 325), (487, 306),
           (462, 357), (447, 438), (321, 438), (306, 357)], (111, 116, 116))
    shape([(339, 365), (434, 365), (413, 399), (400, 437), (366, 437)], (46, 50, 49))
    shape([(249, 181), (277, 164), (488, 164), (518, 182), (540, 260),
           (502, 287), (269, 287), (227, 263)], (147, 147, 135))
    x, y = ODOMETER
    shape([(x-58, y-10), (x+58, y-10), (x+58, y+10), (x-58, y+10)], (20, 20, 18))
    shape([(x+41, y-9), (x+57, y-9), (x+57, y+9), (x+41, y+9)], (78, 78, 69))
    label('ECONOMY', x-60, y-27, 1.65, (40, 43, 39))
    label('KM', x+82, y-5, 1.9, (70, 72, 65))
    label('PGM-FI', 384, 296, 3.85, white)
    label('FUEL INJECTION', 384, 317, 1.2, silver)
    label('KM/H', 574, 248, 2.55, white)
    for i in range(26):
        outer = arc_pixel(SPEED_ARC, i / 25)
        inner = arc_pixel(SPEED_ARC, i / 25, .005 if i % 5 == 0 else .002)
        color = (192, 59, 45) if i >= 20 and i % 5 else white
        line([outer, inner], color, 4.1 if i % 5 == 0 else 2.5)
        if i % 5 == 0:
            x, y = arc_pixel(SPEED_ARC, i / 25, -.007)
            label(str(i * 4), x, y - 8, 3.2, white)
    for side in (-1, 1):
        x = 384 + side * 268
        shape([(x - side * 13, 170), (x + side * 1, 170), (x + side * 1, 163),
               (x + side * 14, 176), (x + side * 1, 189), (x + side * 1, 182),
               (x - side * 13, 182)], (161, 169, 153))
    for mark, t, color in (('E', 0, (186, 52, 41)), ('F', 1, white)):
        x, y = arc_pixel(FUEL_ARC, t, -.004)
        label(mark, x, y - 11, 4, color)
    line([arc_pixel(FUEL_ARC, i / 20) for i in range(21)], silver, 5)
    line([arc_pixel(FUEL_ARC, (1.2 / 5.3) * i / 8) for i in range(9)], (186, 52, 41), 6)
    line([(157, 344), (158, 332), (171, 332), (180, 340), (179, 349), (158, 349), (157, 344)], silver, 2.7)
    for y in (335, 340, 345):
        line([(149, y), (154, y)], silver, 2)
    line([(586, 343), (594, 343), (600, 336), (614, 336), (619, 340), (626, 340),
          (626, 355), (619, 355), (614, 359), (598, 359), (594, 354), (586, 354), (586, 343)], (175, 146, 88), 2.5)
    line([(430, 401), (430, 382), (440, 382), (440, 401), (430, 401)], (45, 48, 45), 2.5)
    line([(432, 389), (438, 389), (438, 384), (432, 384), (432, 389)], (45, 48, 45), 1.2)
    line([(440, 396), (444, 396), (444, 387), (442, 385)], (45, 48, 45), 1.3)

    path = directory / 'activa_analog_cluster_painted_basecolor.png'
    pixels = np.ones((height, width, 4), dtype=np.float32)
    pixels[:, :, :3] = rgb / 255
    image = bpy.data.images.new('Activa analog cluster hand-painted albedo', width, height, alpha=False)
    image.pixels.foreach_set(pixels[::-1].reshape(-1))
    image.filepath_raw = str(path)
    image.file_format = 'PNG'
    image.save()
    image.pack()
    material = bpy.data.materials.new('Activa analog cluster hand-painted print')
    material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = .52
    shader.inputs['Coat Weight'].default_value = .035
    paint = material.node_tree.nodes.new('ShaderNodeTexImage')
    paint.image = image
    material.node_tree.links.new(paint.outputs['Color'], shader.inputs['Base Color'])
    vehicle.finish['cluster_dial'] = material

    cover = bpy.data.materials.new('Instruments | clear molded polycarbonate meter cover')
    cover.use_nodes = True
    cover.surface_render_method = 'BLENDED'
    cover.use_backface_culling = True
    cover_shader = cover.node_tree.nodes.get('Principled BSDF')
    cover_shader.inputs['Base Color'].default_value = (.51, .54, .55, 1)
    cover_shader.inputs['Alpha'].default_value = .040
    cover_shader.inputs['Roughness'].default_value = .45
    vehicle.finish['meter_lens'] = cover

    connector = bpy.data.materials.new('Instruments | dark green molded socket connector')
    connector.use_nodes = True
    connector.diffuse_color = (.018, .15, .075, 1)
    plug = connector.node_tree.nodes.get('Principled BSDF')
    plug.inputs['Base Color'].default_value = connector.diffuse_color
    plug.inputs['Roughness'].default_value = .63
    vehicle.finish['meter_connector'] = connector
