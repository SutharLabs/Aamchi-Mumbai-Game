"""Fit the front glass, stampings and weatherstrip to one aperture."""

from math import cos, radians, sin

from mumbai_street_vehicles import grid, mix
from padmini_taxi_body import skin, wrap_glass_rows


HALF_WIDTH = .555
SHOULDER = .478
CORNER_BASE = 1.365
CORNER_HEIGHT = .051
CREST = 1.436


def upper_edge():
    """Broad shallow crown, with the sharper fall confined to the corners."""
    inner = [(y, CREST - .020 * (y / SHOULDER) ** 2)
             for y in (0., .180, .346, SHOULDER)]
    corner = [(SHOULDER + (HALF_WIDTH - SHOULDER) * sin(radians(angle)),
               CORNER_BASE + CORNER_HEIGHT * cos(radians(angle)))
              for angle in (30, 60, 90)]
    right = inner + corner
    return [(.410 - .043 * (y / HALF_WIDTH) ** 2, y, z)
            for y, z in [(-y, z) for y, z in reversed(right[1:])] + right]


def pane_rows():
    legacy = wrap_glass_rows(True)
    rows = legacy[:8]
    crest = upper_edge()
    for step in range(1, 7):
        fraction = step / 6
        blend = fraction * fraction * (3 - 2 * fraction)
        row = []
        for lower, former, target in zip(rows[7], legacy[-1], crest):
            interpolated = mix(lower, former, fraction)
            row.append(tuple(value + (new - old) * blend
                             for value, new, old in zip(interpolated, target, former)))
        rows.append(row)
    return rows


def formed_roof(v, stations, rail):
    across = [point[1] / HALF_WIDTH for point in rail]
    rows = [[(x, u * width, z + rise * (1 - u * u)) for u in across]
            for x, width, z, rise in stations]
    forward = [(x + .003, y * 1.022, z + .019) for x, y, z in rail]
    rows.append([mix(a, b, .63) for a, b in zip(rows[-1], forward)])
    rows.append(forward)
    rows.append([(x + .007, y * 1.024, z + .006) for x, y, z in rail])
    skin(v, "Roof pressing with integrated rolled windscreen header", rows, "roof_yellow", .014)


def front_pillars(v, rows):
    for column, sign in ((0, -1), (-1, 1)):
        pillar = []
        for x, y, z in (row[column] for row in rows):
            t = (z - .875) / (CORNER_BASE - .875)
            width = .038 - .014 * t
            pillar.append([(x - .003, y + sign * .005, z),
                           (x - .004, y + sign * .015, z),
                           (x - .020, y + sign * width, z + .003),
                           (x - .033, y + sign * (width + .002), z + .003)])
        skin(v, "Pressed windscreen A-pillar flange", pillar, "frame_yellow", .011, reverse=sign > 0)


def build(v, roof_stations):
    rows = pane_rows()
    formed_roof(v, roof_stations, rows[-1])
    front_pillars(v, rows)
    grid(v, "Windshield", rows, "glass", reverse=True)
    outline = (rows[0] + [row[-1] for row in rows[1:]] + rows[-1][-2::-1]
               + [row[0] for row in rows[-2:0:-1]])
    v.tube("Continuous molded windshield gasket", outline, "glass_edge", .0085,
           closed=True, smooth=False)
    v.tube("Single narrow windshield insert", [(x + .0078, y, z) for x, y, z in outline],
           "chrome", .0021, closed=True, smooth=False)
