"""Original painted vector artwork for the 2020 Activa 6G analog instruments."""

from math import cos, pi, sin

import bpy
import numpy as np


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
    'Y': ('10001', '01010', '00100', '00100', '00100'),
    '-': ('00000', '00000', '01110', '00000', '00000'),
    '/': ('00001', '00010', '00100', '01000', '10000'),
}


def paint_cluster(vehicle, directory):
    """Paint the dial in its own UV space and pack its albedo for exchange."""
    directory.mkdir(parents=True, exist_ok=True)
    width, height = 768, 480
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    rgb = np.zeros((height, width, 3), dtype=np.float32)
    rgb[:] = np.array((29, 34, 39))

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

    white, silver, blue = (230, 233, 227), (150, 163, 169), (63, 103, 139)
    shape([(35, 148), (143, 80), (310, 36), (455, 36), (625, 82), (734, 148),
           (700, 230), (507, 282), (452, 358), (315, 358), (262, 282), (69, 230)], (47, 55, 63))
    shape([(38, 225), (199, 256), (282, 291), (320, 410), (222, 384), (101, 326)], blue)
    shape([(730, 225), (569, 256), (486, 291), (448, 410), (546, 384), (667, 326)], blue)
    shape([(270, 283), (327, 303), (441, 303), (498, 283), (449, 405), (319, 405)], (111, 121, 125))
    line([(48, 176), (71, 218), (235, 250), (305, 284), (463, 284),
          (533, 250), (697, 218), (720, 176)], (91, 140, 178), 8)
    line([(56, 234), (238, 275), (281, 295), (323, 415), (445, 415), (487, 295),
          (530, 275), (712, 234)], white, 5)
    shape([(297, 162), (470, 162), (526, 216), (506, 259), (262, 259), (241, 216)], (119, 128, 131))
    shape([(311, 186), (460, 186), (460, 210), (311, 210)], (22, 24, 24))
    label('000482', 385, 188, 3.5, white)
    label('ECONOMY', 384, 169, 2, white)
    label('PGM-FI', 384, 268, 4.5, white)
    label('KM/H', 567, 232, 2.7, white)
    for i in range(26):
        angle = pi - i * pi / 25
        x, y = 384 + cos(angle) * 217, 220 - sin(angle) * 128
        dx, dy = cos(angle), -sin(angle)
        length = 32 if i % 5 == 0 else 13
        color = (183, 50, 43) if i > 22 else white
        line([(x, y), (x - length * dx, y - length * dy)], color, 4.1 if i % 5 == 0 else 2.5)
        if i % 5 == 0:
            label(str(i * 4), x + dx * 28, y + dy * 25 - 10, 3.8, white)
    for side in (-1, 1):
        x = 384 + side * 278
        shape([(x - side * 16, 199), (x + side * 4, 199), (x + side * 4, 190),
               (x + side * 18, 204), (x + side * 4, 218), (x + side * 4, 209),
               (x - side * 16, 209)], (88, 119, 104))
    label('E', 333, 333, 4, (186, 52, 41))
    label('F', 435, 333, 4, white)
    line([(351, 343), (370, 334), (398, 334), (418, 343)], silver, 5)
    line([(149, 315), (154, 301), (178, 301), (193, 310), (192, 319), (149, 319)], silver, 3)
    line([(570, 317), (578, 310), (584, 298), (602, 298), (608, 309), (625, 309),
          (625, 323), (602, 323), (595, 331), (578, 331), (570, 317)], (150, 124, 74), 3)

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
    shader.inputs['Roughness'].default_value = .31
    shader.inputs['Coat Weight'].default_value = .20
    paint = material.node_tree.nodes.new('ShaderNodeTexImage')
    paint.image = image
    material.node_tree.links.new(paint.outputs['Color'], shader.inputs['Base Color'])
    vehicle.finish['cluster_dial'] = material
