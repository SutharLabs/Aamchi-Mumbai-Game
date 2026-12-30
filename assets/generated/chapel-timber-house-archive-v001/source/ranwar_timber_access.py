"""Place the shared timber access kit and its gameplay support in the Ranwar map."""

from dataclasses import dataclass
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
import math
from pathlib import Path
import sys


@lru_cache(maxsize=1)
def timber_kit():
    game = Path(__file__).resolve().parents[6]
    source = game / "assets/generated/mumbai-timber-stairs-v001/source/timber_stairs_geometry.py"
    spec = spec_from_file_location("timber_stairs_geometry", source)
    if spec is None or spec.loader is None or not source.is_file():
        raise FileNotFoundError(f"The shared Mumbai timber stair source is required at {source}")
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True)
class TimberPlacement:
    """Map-frame anchor, unit uphill bearing and deck elevation in metres."""

    xz: tuple
    uphill: tuple
    height: float

    def __post_init__(self):
        if not math.isclose(math.hypot(*self.uphill), 1.0, abs_tol=1e-5):
            raise ValueError("Timber placement requires a unit uphill bearing.")

    def point(self, along, across, up):
        x, z = self.xz
        dx, dz = self.uphill
        return (x + dx * along + dz * across, -(z + dz * along - dx * across), self.height + up)

    def direction(self, along, across, up):
        dx, dz = self.uphill
        return (dx * along + dz * across, -dz * along + dx * across, up)

    def at(self, along, across, up=0.0, *, heading=None):
        x, y, z = self.point(along, across, up)
        return TimberPlacement((x, -y), self.uphill if heading is None else heading, z)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _sub(a, b):
    return tuple(a_value - b_value for a_value, b_value in zip(a, b, strict=True))


def _unit(vector):
    norm = math.hypot(*vector)
    return tuple(value / norm for value in vector)


def timber_grain_uv(vertices, normal):
    """Run the painted grain along the long edge of the actual board or post."""
    edges = [_sub(b, a) for a, b in zip(vertices, (*vertices[1:], vertices[0]), strict=True)]
    grain = _unit(max(edges, key=lambda edge: math.hypot(*edge)))
    side = _unit(_cross(normal, grain))
    return [(sum(a * b for a, b in zip(point, grain, strict=True)) / 2.4,
             sum(a * b for a, b in zip(point, side, strict=True)) / 0.42)
            for point in vertices]


def append_parts(parts, placement, finishes, *, height_scale=1.0):
    """Emit kit parts into the site's existing timber material buckets."""
    for part in parts:
        bucket = finishes[part.finish]
        for face in part.faces:
            local = [part.vertices[index] for index in face]
            edge = _sub(local[1], local[0])
            normal = _unit(_cross(edge, _sub(local[2], local[0])))
            grain = part.grain_axis
            side = _cross(normal, grain)
            # The end grain is perpendicular to the timber axis. Use the face's
            # own edge there, so the map bucket always receives a valid UV basis.
            if math.hypot(*side) < 1e-8:
                grain = _unit(edge)
                side = _cross(normal, grain)
            side = _unit(side)
            uvs = [(sum(a * b for a, b in zip(point, grain, strict=True)) / 1.8,
                    sum(a * b for a, b in zip(point, side, strict=True)) / 0.60)
                   for point in local]
            vertices = [placement.point(x, y, z * height_scale) for x, y, z in local]
            world_normal = _unit(_cross(_sub(vertices[1], vertices[0]), _sub(vertices[2], vertices[0])))
            bucket.face(vertices, world_normal, uvs)


def _face(bucket, placement, points, normal):
    bucket.face([placement.point(*point) for point in points], placement.direction(*normal))


def append_level_guard(placement, length, finishes, collision, *, rail_height=None):
    kit = timber_kit()
    scale = rail_height / kit.RAIL_HEIGHT if rail_height is not None else 1.0
    append_parts(kit.level_railing_parts(length), placement, finishes, height_scale=scale)
    append_level_guard_collision(placement, length, kit.RAIL_HEIGHT * scale, kit.RAIL_WIDTH, collision)


def append_level_guard_collision(placement, length, height, thickness, collision):
    # The two sides of a continuous guard are centred on the visible rail.
    # Keeping the support between its visible faces also keeps the opening clear.
    half = thickness / 2
    for side in (-1, 1):
        across = side * half
        _face(collision, placement, [(0, across, 0), (length, across, 0),
                                    (length, across, height), (0, across, height)], (0, side, 0))


def append_landing(placement, width, depth, finishes, collision):
    append_parts(timber_kit().landing_parts(width, depth), placement, finishes)
    half = width / 2
    _face(collision, placement, [(0, -half, 0), (depth, -half, 0),
                                (depth, half, 0), (0, half, 0)], (0, 0, 1))


def append_flight(placement, spec, finishes, collision, *, guards=(-1, 1)):
    kit = timber_kit()
    append_parts(kit.flight_parts(spec), placement, finishes)
    for side in guards:
        append_parts(kit.sloped_railing_parts(spec, side), placement, finishes)

    half = spec.clear_width / 2
    high = spec.total_rise
    _face(collision, placement, kit.ramp_walk_surface(spec), (0, 0, 1))
    for side in guards:
        across = side * half
        # Two opposed faces at the rail's inner edge prevent pushing through
        # the balusters, while the rail openings remain unobstructed.
        points = [(0, across, 0), (spec.run, across, high),
                  (spec.run, across, high + kit.RAIL_HEIGHT), (0, across, kit.RAIL_HEIGHT)]
        _face(collision, placement, points, (0, -side, 0))
        outer = side * (half + kit.RAIL_WIDTH)
        _face(collision, placement, [(x, outer, z) for x, _, z in points], (0, side, 0))


RETURN_LENGTH = 1.20
RETURN_WIDTH = 2.30
LOWER_ACROSS = 1.82
UPPER_ACROSS = 0.64
RETURN_CENTER = 1.23
WALK_WIDTH = 0.94
TOP_LANDING_LENGTH = 1.24
TOP_LANDING_WIDTH = 1.10


def append_return_stair(placement, total_rise, finishes, collision):
    """Two separate flights turn on a supported, open-ended timber landing."""
    kit = timber_kit()
    lower = kit.StairSpec(steps=6, rise=0.18, going=0.28, clear_width=WALK_WIDTH)
    upper = kit.StairSpec(steps=11, rise=(total_rise - lower.total_rise) / 11, going=0.27, clear_width=WALK_WIDTH)
    reverse = tuple(-value for value in placement.uphill)
    across = placement.uphill[1], -placement.uphill[0]
    append_flight(placement.at(lower.run, LOWER_ACROSS, heading=reverse), lower, finishes, collision)
    mid = lower.total_rise
    append_landing(placement.at(-RETURN_LENGTH, RETURN_CENTER, mid), RETURN_WIDTH, RETURN_LENGTH, finishes, collision)
    append_flight(placement.at(0, UPPER_ACROSS, mid), upper, finishes, collision)

    inner, outer = RETURN_CENTER - RETURN_WIDTH / 2, RETURN_CENTER + RETURN_WIDTH / 2
    append_level_guard(placement.at(-RETURN_LENGTH, inner, mid, heading=across), RETURN_WIDTH, finishes, collision)
    for edge in (inner, outer):
        append_level_guard(placement.at(-RETURN_LENGTH, edge, mid), RETURN_LENGTH, finishes, collision)
        _landing_post(placement.at(-RETURN_LENGTH + 0.12, edge), mid, finishes["frame"], collision)

    top = upper.run
    append_landing(placement.at(top, UPPER_ACROSS, total_rise), TOP_LANDING_WIDTH, TOP_LANDING_LENGTH,
                   finishes, collision)
    inner, outer = UPPER_ACROSS - TOP_LANDING_WIDTH / 2, UPPER_ACROSS + TOP_LANDING_WIDTH / 2
    append_level_guard(placement.at(top, outer, total_rise), TOP_LANDING_LENGTH, finishes, collision)
    append_level_guard(placement.at(top + TOP_LANDING_LENGTH, inner, total_rise, heading=across),
                       TOP_LANDING_WIDTH, finishes, collision)
    for along in (top + 0.085, top + TOP_LANDING_LENGTH - 0.10):
        _landing_post(placement.at(along, outer - 0.08), total_rise, finishes["frame"], collision)


def _landing_post(placement, height, visual, collision):
    half = 0.061
    top = height - 0.055
    for bucket in (visual, collision):
        for side in (-1, 1):
            edge = side * half
            _face(bucket, placement, [(edge, -half, 0), (edge, half, 0), (edge, half, top), (edge, -half, top)],
                  (side, 0, 0))
            _face(bucket, placement, [(-half, edge, 0), (half, edge, 0), (half, edge, top), (-half, edge, top)],
                  (0, side, 0))


def append_ground_approach(placement, base_height, depth, visual, collision):
    support = [(1.65, 1.25, 0), (2.75, 1.25, 0), (2.75, 2.36, 0), (1.65, 2.36, 0)]
    apron = [(2.75, 1.25, 0), (2.75 + depth, 1.25, -base_height),
             (2.75 + depth, 2.36, -base_height), (2.75, 2.36, 0)]
    for bucket in (visual, collision):
        _face(bucket, placement, support, (0, 0, 1))
        _face(bucket, placement, apron, (0, 0, 1))


def tag_collision(obj):
    obj["bandra_section"] = "collision"
    obj["bandra_collision"] = True
