"""Recreate the outlines of Wanton House's wall-mounted restaurant lettering."""

from functools import partial
import math
from pathlib import Path

import bpy

from bandra_studio import write_sign


# The reference lettering is irregular and tapered with individual brush tips.
# Draw each stroke around a normalized centerline and weighted width.
STROKES = {
    "W": (.79, (((.08, .87, .12), (.21, .17, .15), (.38, .59, .14), (.48, .16, .13), (.70, .96, .14)),)),
    "A": (.70, (((.05, .13, .15), (.30, .80, .16), (.49, .94, .15), (.62, .12, .15)),
                ((.18, .38, .13), (.48, .44, .11), (.56, .52, .075)))),
    "N": (.68, (((.08, .11, .14), (.17, .83, .15), (.27, .90, .14), (.49, .23, .16), (.59, .87, .15)),)),
    "T": (.63, (((.03, .82, .15), (.21, .88, .13), (.56, .90, .15)),
                ((.34, .88, .13), (.29, .36, .13), (.21, .13, .135)))),
    "O": (.65, (((.47, .89, .16), (.28, .89, .153), (.11, .70, .16), (.075, .43, .16), (.19, .20, .15),
                (.41, .13, .15), (.55, .36, .145), (.58, .66, .155), (.47, .89, .17)),)),
    "H": (.69, (((.20, .90, .16), (.16, .47, .15), (.07, .14, .16)),
                ((.58, .91, .155), (.51, .55, .15), (.46, .12, .15)),
                ((.13, .51, .12), (.46, .48, .14), (.55, .55, .09)))),
    "U": (.68, (((.16, .91, .15), (.10, .62, .16), (.09, .37, .16), (.19, .18, .15), (.37, .14, .155),
                (.50, .28, .16), (.54, .56, .15), (.61, .93, .155)),)),
    "S": (.64, (((.57, .86, .14), (.40, .90, .14), (.19, .82, .15), (.15, .66, .16), (.34, .50, .18),
                (.50, .38, .16), (.44, .22, .14), (.25, .14, .15), (.08, .24, .145)),)),
    "E": (.61, (((.56, .89, .13), (.35, .88, .145), (.21, .82, .14), (.18, .54, .153),
                (.11, .26, .17), (.20, .16, .16), (.47, .22, .14)),
                ((.18, .55, .145), (.33, .54, .14), (.49, .61, .12)))),
}


def brush_lettering(frame, ink, label, center, bottom, depth, width, height):
    advance = sum(STROKES[letter][0] if letter != " " else .28 for letter in label)
    reading = 1 if frame.tb[1] * frame.nb[0] >= frame.tb[0] * frame.nb[1] else -1
    scale = min(width / advance, height * 1.28)
    cursor = -advance / 2

    def point(x, y):
        return frame.p(center + (cursor + x) * reading * scale, bottom + y * height, depth)

    for letter in label:
        if letter == " ":
            cursor += .28
            continue
        cell, lines = STROKES[letter]
        for line in lines:
            if line[0][:2] != line[-1][:2]:
                start, next_point = line[:2]
                end, previous = line[-1], line[-2]
                line = ((start[0] + .19 * (start[0] - next_point[0]),
                         start[1] + .19 * (start[1] - next_point[1]), .018), *line,
                        (end[0] + .15 * (end[0] - previous[0]),
                         end[1] + .15 * (end[1] - previous[1]), .014))
            shoulders = []
            for i, (x, y, thickness) in enumerate(line):
                previous = line[max(0, i - 1)]
                following = line[min(len(line) - 1, i + 1)]
                dx, dy = following[0] - previous[0], following[1] - previous[1]
                half = .5 * thickness / math.hypot(dx, dy)
                shoulders.append((point(x - dy * half, y + dx * half), point(x + dy * half, y - dx * half)))
            for (a, b), (c, d) in zip(shoulders, shoulders[1:]):
                ink.face([a, b, d, c], frame.nb)
        cursor += cell


def script_lettering():
    file = Path(__file__).with_name("open-fonts") / "Lobster-Regular.ttf"
    return partial(write_sign, font=bpy.data.fonts.load(str(file), check_existing=True))
