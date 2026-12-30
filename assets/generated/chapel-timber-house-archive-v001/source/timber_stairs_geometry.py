"""Metric, engine-independent geometry for a Mumbai timber stair and veranda kit.

Use +X to ascend, +Y across the stair and +Z up. The first tread starts at X=0
and its top is at Z=rise. The landing anchors at (run, 0, total_rise).
"""

from dataclasses import dataclass
from math import ceil, cos, isfinite, pi, sin, sqrt


RAIL_WIDTH = 0.086
RAIL_HEIGHT = 0.98
NEWEL_WIDTH = 0.094
TREAD_THICKNESS = 0.054
TREAD_NOSING = 0.028


def _positive(*values):
    if any(not isfinite(value) or value <= 0 for value in values):
        raise ValueError("Timber kit dimensions must be finite and positive.")


@dataclass(frozen=True)
class StairSpec:
    steps: int = 8
    rise: float = 0.17
    going: float = 0.27
    clear_width: float = 1.10

    def __post_init__(self):
        if type(self.steps) is not int or self.steps < 1:
            raise ValueError("A flight requires a positive integer number of treads.")
        _positive(self.rise, self.going, self.clear_width)

    @property
    def run(self):
        return self.steps * self.going

    @property
    def total_rise(self):
        return self.steps * self.rise

    @property
    def rail_center(self):
        # Keep the widest guard member outside the measured clear opening.
        return (self.clear_width + NEWEL_WIDTH) / 2


@dataclass(frozen=True)
class MeshPart:
    name: str
    vertices: tuple
    faces: tuple
    finish: str
    grain_axis: tuple = (1.0, 0.0, 0.0)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _normal(a):
    length = sqrt(sum(item * item for item in a))
    return tuple(item / length for item in a)


def _beam(name, a, b, width, depth, finish, chamfer=0.003):
    """A closed, eight-edged timber with grain along its length."""
    delta = tuple(stop - start for start, stop in zip(a, b))
    u = _normal(delta)
    v = _normal(_cross((0.0, 0.0, 1.0) if abs(u[2]) < 0.99 else (1.0, 0.0, 0.0), u))
    w = _cross(u, v)
    y, z = width / 2, depth / 2
    c = min(chamfer, y * 0.35, z * 0.35)
    cross_section = ((-y+c, -z), (y-c, -z), (y, -z+c), (y, z-c),
                     (y-c, z), (-y+c, z), (-y, z-c), (-y, -z+c))
    vertices = tuple(tuple(p[i] + v[i] * sy + w[i] * sz for i in range(3))
                     for p in (a, b) for sy, sz in cross_section)
    faces = (tuple(reversed(range(8))), tuple(range(8, 16)))
    faces += tuple((i, (i + 1) % 8, (i + 1) % 8 + 8, i + 8) for i in range(8))
    return MeshPart(name, vertices, faces, finish, u)


def tread_part(going=0.27, clear_width=1.10, *, nosing=TREAD_NOSING):
    """Standalone upper-face anchor at Z=0, front edge X=0."""
    _positive(going, clear_width)
    width = clear_width + 0.035
    x = (going + nosing) / 2
    return _beam("Tread", (x, -width/2, -TREAD_THICKNESS/2), (x, width/2, -TREAD_THICKNESS/2),
                 going + nosing, TREAD_THICKNESS, "tread", 0.004)


def _translated(part, label, offset):
    return MeshPart(label, tuple(tuple(a + b for a, b in zip(p, offset)) for p in part.vertices),
                    part.faces, part.finish, part.grain_axis)


def stringer_part(spec=StairSpec()):
    """Standalone stringer on the Y=0 centre plane for either side."""
    a = (0.036, 0.0, min(0.090, spec.rise * 0.60))
    b = (spec.run, 0.0, spec.total_rise - min(0.128, spec.rise * 0.75))
    return _beam("Stringer", a, b, 0.078, 0.174, "frame", 0.004)


def flight_parts(spec=StairSpec()):
    """Build an open-riser timber flight with independently editable members."""
    tread = tread_part(spec.going, spec.clear_width)
    stringer = stringer_part(spec)
    parts = []
    for step in range(spec.steps):
        # Let each intermediate board extend beneath the one above it. Keep the
        # final rear edge exactly at the landing seam.
        part = tread if step < spec.steps - 1 else tread_part(spec.going, spec.clear_width, nosing=0.0)
        x, z = step * spec.going, (step + 1) * spec.rise
        parts.append(_translated(part, f"Tread_{step + 1:02}", (x, 0, z)))
    for side in (-1, 1):
        y = side * (spec.clear_width / 2 + 0.028)
        parts.append(_translated(stringer, f"Stringer_{side:+d}", (0, y, 0)))
        parts.append(_beam(f"Foot_Block_{side:+d}", (0.015, y, 0.043), (0.165, y, 0.043),
                           0.084, 0.086, "frame"))
    for step in range(spec.steps):
        x = step * spec.going + min(0.135, spec.going / 2)
        z = (step + 1) * spec.rise - TREAD_THICKNESS - 0.022
        parts.append(_beam(f"Tread_Bearer_{step + 1:02}", (x, -spec.clear_width/2 - 0.03, z),
                           (x, spec.clear_width/2 + 0.03, z), 0.075, 0.044, "frame"))
    return tuple(parts)


def landing_parts(width=1.10, depth=1.20):
    """Level deck from X=0 to depth, with its walking surface at Z=0."""
    _positive(width, depth)
    count = ceil(depth / 0.20)
    plank = depth / count
    seam = min(0.003, plank * 0.025)
    parts = []
    for index in range(count):
        start = index * plank + (seam/2 if index else 0)
        stop = (index + 1) * plank - (seam/2 if index < count-1 else 0)
        x = (start + stop)/2
        parts.append(_beam(f"Landing_Plank_{index + 1:02}", (x, -width/2, -0.028), (x, width/2, -0.028),
                           stop - start, 0.056, "tread"))
    for index, y in enumerate((-width*0.40, 0.0, width*0.40), start=1):
        parts.append(_beam(f"Landing_Joist_{index:02}", (0.0, y, -0.117), (depth, y, -0.117),
                           0.078, 0.122, "frame"))
    for index, x in enumerate((min(0.040, depth/4), depth-min(0.040, depth/4)), start=1):
        parts.append(_beam(f"Landing_End_Fascia_{index:02}", (x, -width/2, -0.117), (x, width/2, -0.117),
                           min(0.078, depth/2), 0.122, "frame"))
    # Rail posts bear on matching rim joists outside the clear walk opening.
    for side in (-1, 1):
        y = side * (width + NEWEL_WIDTH) / 2
        parts.append(_beam(f"Landing_Rim_{side:+d}", (0.0, y, -0.089), (depth, y, -0.089),
                           NEWEL_WIDTH, 0.178, "frame"))
    return tuple(parts)


def _spindle(name, x, y, bottom, top, *, turned):
    shape = ((0, .022), (.13, .022), (.18, .016), (.40, .014), (.50, .022), (.64, .017),
             (.82, .014), (.88, .022), (1, .022)) if turned else ((0, .020), (.17, .020),
             (.23, .014), (.77, .014), (.83, .020), (1, .020))
    sides = 6
    vertices = tuple((x + r*cos(2*pi*i/sides), y + r*sin(2*pi*i/sides), bottom + t*(top-bottom))
                     for t, r in shape for i in range(sides))
    faces = (tuple(reversed(range(sides))), tuple(range(len(vertices)-sides, len(vertices))))
    faces += tuple((row*sides+i, row*sides+(i+1)%sides, (row+1)*sides+(i+1)%sides, (row+1)*sides+i)
                   for row in range(len(shape)-1) for i in range(sides))
    return MeshPart(name, vertices, faces, "rail", (0, 0, 1))


def _railing_parts(length, rise, y, top_height, decorative):
    _positive(length, top_height)
    slope = rise / length
    foot = min(0.045, length/6)
    pitch_count = max(1, ceil((length - 2*foot) / 0.108))
    pitch = (length - 2*foot) / pitch_count
    parts = [
        _beam("Handrail", (0, y, top_height), (length, y, rise+top_height), RAIL_WIDTH, 0.066, "rail", 0.012),
        _beam("Bottom_Shoe", (0, y, 0.112), (length, y, rise+0.112), 0.064, 0.060, "frame", 0.004),
    ]
    for end, x in enumerate((foot, length-foot), start=1):
        base = x * slope
        parts.append(_beam(f"Newel_{end:02}", (x, y, base), (x, y, base + top_height + 0.065),
                           NEWEL_WIDTH, NEWEL_WIDTH, "frame", 0.008))
        parts.append(_beam(f"Newel_Cap_{end:02}", (x, y, base + top_height + 0.065),
                           (x, y, base + top_height + 0.097), 0.082, 0.082, "rail", 0.013))
    for index in range(1, pitch_count):
        x = foot + pitch*index
        base = x*slope
        parts.append(_spindle(f"Baluster_{index:02}", x, y, base+0.13, base+top_height-0.025,
                              turned=decorative))
        if decorative and index % 2:
            z = base + top_height*0.51
            radius = min(pitch * 0.37, .042)
            diamond = ((x, y-.026, z+.075), (x+radius, y-.026, z),
                       (x, y-.026, z-.075), (x-radius, y-.026, z))
            for edge, (a, b) in enumerate(zip(diamond, diamond[1:]+diamond[:1]), start=1):
                parts.append(_beam(f"Diamond_{index:02}_{edge:02}", a, b, .012, .012, "rail", 0.002))
    return tuple(parts)


def sloped_railing_parts(spec=StairSpec(), side=1):
    """One side of the flight, with vertical spindles and fixed clear width."""
    if side not in (-1, 1):
        raise ValueError("Use -1 or 1 to choose a stair side.")
    return _railing_parts(spec.run, spec.total_rise, side * spec.rail_center, RAIL_HEIGHT, False)


def level_railing_parts(length=1.20):
    """A decorated veranda panel along +X, anchored on the rail centre plane."""
    return _railing_parts(length, 0.0, 0.0, RAIL_HEIGHT, True)


def walking_surfaces(spec=StairSpec()):
    """Return (min_xyz, max_xyz) bounds for the individual tread colliders.

    The visible scaffold remains separate. Use continuous guard prisms and a
    separate top-aligned landing collider in a consuming game.
    """
    half = spec.clear_width / 2
    return tuple(((index * spec.going, -half, (index + 1)*spec.rise - TREAD_THICKNESS),
                  ((index + 1)*spec.going, half, (index + 1)*spec.rise))
                 for index in range(spec.steps))


def ramp_walk_surface(spec=StairSpec()):
    """Return the upward-facing collision quad for smooth capsule travel."""
    half = spec.clear_width / 2
    return ((0.0, -half, 0.0), (spec.run, -half, spec.total_rise),
            (spec.run, half, spec.total_rise), (0.0, half, 0.0))
