"""Archival timber gallery at the mapped Chapel Road house site."""

import math

import numpy as np
from mathutils import Vector

from L2_facades import Bucket, Frame, M
from chapel_timber_site import (
    DOOR_PANEL_OFFSET,
    DOOR_STATION,
    DOOR_WIDTH,
    EAVE,
    ENTRY_APPROACH,
    ENTRY_STATION,
    ENTRY_WIDTH,
    FOOTPRINT,
    GALLERY_HEIGHT,
    PLINTH,
    PORCH_DEPTH,
    PORCH_LEFT,
    PORCH_RIGHT,
    PORCH_WIDTH,
    RIDGE_HEIGHT,
    SHELL_FOOTPRINT,
    TURN_LENGTH,
    TURN_STATION,
    WAY_ID,
)
from ranwar_timber_access import (
    TimberPlacement,
    append_flight,
    append_landing,
    append_level_guard,
    append_level_guard_collision,
    append_parts,
    tag_collision,
    timber_grain_uv,
    timber_kit,
)


PREVIOUS_TOP = 13.20
LOWER_INBOARD, UPPER_INBOARD = 0.75, 1.93
RUN_CLEAR_WIDTH = 0.94
GALLERY_EDGE, STAIRWELL_EDGE = 0.13, 1.34


def _wall(start, end):
    length = math.dist(start, end)
    tangent = tuple((b - a) / length for a, b in zip(start, end, strict=True))
    return Frame(start, tangent, (-tangent[1], tangent[0])), length


def _walls(outline=FOOTPRINT):
    return [_wall(a, b) for a, b in zip(outline, (*outline[1:], outline[0]), strict=True)]


def facade_mask(vertices_xz, heights, *, front_extent=1.25):
    """Retire batched generic dressing belonging to the replaced house only."""
    centers = vertices_xz.mean(axis=1)
    result = np.zeros(len(centers), dtype=bool)
    for index, (frame, length) in enumerate(_walls()):
        delta = centers - frame.o
        station, outward = delta @ frame.t, delta @ frame.n
        maximum_outward = front_extent if index == 0 else 0.72
        result |= ((station >= -0.12) & (station <= length + 0.12) &
                   (outward >= -0.235) & (outward <= maximum_outward) & (heights.min(axis=1) <= PREVIOUS_TOP))
    return result


class _GrainBucket(Bucket):
    def face(self, vertices, normal, uv=None):
        super().face(vertices, normal, timber_grain_uv(vertices, normal) if uv is None else uv)


def _buckets():
    materials = {
        "plaster": M("chapel_timber_limewash", (1.0, 1.0, 1.0), 0.94, tex="chapel_timber_limewash_painted.png"),
        "recess": M("chapel_timber_recess_limewash", (0.91, 0.90, 0.86), 0.94, tex="chapel_timber_limewash_painted.png"),
        "stone": M("chapel_timber_battered_plinth", (0.41, 0.38, 0.33), 0.96, tex="concrete.jpg"),
        "tread": M("chapel_timber_worn_tread", (1.0, 1.0, 1.0), 0.86, tex="chapel_timber_timber_painted.png"),
        "frame": M("chapel_timber_dark_sawn_timber", (0.94, 0.94, 0.94), 0.89, tex="chapel_timber_timber_painted.png"),
        "rail": M("chapel_timber_old_painted_iron_timber", (0.97, 0.97, 0.96), 0.88,
                  tex="chapel_timber_rail_painted.png"),
        "panel": M("chapel_timber_worn_sage_door", (1.0, 1.0, 1.0), 0.92, tex="chapel_timber_sage_painted.png"),
        "glass": M("chapel_timber_transom_dark_glass", (0.16, 0.20, 0.19), 0.40),
        "tile": M("chapel_timber_clay_roof", (0.90, 0.92, 0.94), 0.88, tex="bandra_clay_tile.png",
                  normal="bandra_clay_tile_normal.png", normal_strength=0.72),
        "ridge": M("chapel_timber_aged_clay_ridge", (0.46, 0.252, 0.169), 0.92),
        "roof_board": M("chapel_timber_eave_board", (0.73, 0.70, 0.65), 0.94,
                        tex="chapel_timber_timber_painted.png"),
    }
    materials["collision"] = materials["stone"]
    scales = {"plaster": 5.6, "recess": 4.8, "panel": 1.75}
    return {name: (_GrainBucket if name in ("frame", "roof_board") else Bucket)(
                f"V1_ChapelTimber_{name}", mat, uv=scales.get(name, 3.0))
            for name, mat in materials.items()}


def _door(frame, mats, station, floor, d, *, width=DOOR_WIDTH):
    left, right = station - width / 2, station + width / 2
    top = floor + 1.99
    timber, panel = mats["frame"], mats["panel"]
    paint_bottom = floor + 0.055

    def paint_uv(s0, s1, y0, y1):
        return [((s - left) / width, (y - paint_bottom) / (top - paint_bottom))
                for s, y in ((s0, y0), (s1, y0), (s1, y1), (s0, y1))]

    frame.box(timber, left - 0.045, right + 0.045, floor + 0.035, top + 0.30, d, d + 0.054)
    frame.quad(panel, left, right, paint_bottom, top, d + DOOR_PANEL_OFFSET,
               uv=paint_uv(left, right, paint_bottom, top))
    frame.quad(mats["glass"], left + 0.026, right - 0.026, top + 0.055, top + 0.255, d + 0.059)
    frame.box(timber, station - 0.023, station + 0.023, floor + 0.055, top, d + 0.063, d + 0.091)
    for mullion in (0.17, 0.34, 0.50, 0.66, 0.83):
        at = left + width * mullion
        frame.box(timber, at - 0.011, at + 0.011, top + 0.049, top + 0.266, d + 0.063, d + 0.087)
    for panel_center in (station - width / 4, station + width / 4):
        for y0, y1 in ((0.19, 0.72), (0.81, 1.81)):
            half = width * 0.156
            frame.box(timber, panel_center - half, panel_center + half, floor + y0, floor + y1,
                      d + 0.064, d + 0.074)
            s0, s1 = panel_center - half + 0.021, panel_center + half - 0.021
            bottom, high = floor + y0 + 0.022, floor + y1 - 0.022
            frame.quad(panel, s0, s1, bottom, high, d + 0.079, uv=paint_uv(s0, s1, bottom, high))


def _window(frame, mats, station, low, d, width=0.85):
    left, right, high = station - width / 2, station + width / 2, low + 0.96
    frame.box(mats["frame"], left - 0.038, right + 0.038, low - 0.045, high + 0.039, d, d + 0.059)
    frame.quad(mats["glass"], left + 0.02, right - 0.02, high - 0.21, high - 0.023, d + 0.067)
    for s0, s1 in ((left + 0.028, station - 0.015), (station + 0.015, right - 0.028)):
        frame.box(mats["panel"], s0, s1, low + 0.02, high - 0.25, d + 0.060, d + 0.083)
        for y in np.arange(low + 0.135, high - 0.315, 0.093):
            frame.box(mats["frame"], s0 + 0.038, s1 - 0.038, y, y + 0.012, d + 0.085, d + 0.094)
    frame.box(mats["stone"], left - 0.068, right + 0.068, low - 0.09, low - 0.042, d, d + 0.10)


def _shell(front, length, walls, mats):
    collision = mats["collision"]
    for target in (mats["plaster"], collision):
        front.quad(target, 0.0, PORCH_LEFT, 0.015, EAVE, 0.0)
        front.quad(target, PORCH_RIGHT, length, 0.015, EAVE, 0.0)
        front.box(target, PORCH_LEFT - 0.055, PORCH_LEFT, PLINTH, EAVE, -PORCH_DEPTH, 0.0, faces="R")
        front.box(target, PORCH_RIGHT, PORCH_RIGHT + 0.055, PLINTH, EAVE, -PORCH_DEPTH, 0.0, faces="L")
        for side, span in walls[1:]:
            side.quad(target, 0.0, span, 0.015, EAVE, 0.0)
    for target in (mats["recess"], collision):
        front.quad(target, PORCH_LEFT, PORCH_RIGHT, PLINTH, EAVE, -PORCH_DEPTH)

    _door(front, mats, DOOR_STATION, PLINTH, -PORCH_DEPTH)
    _window(front, mats, PORCH_LEFT + 4.73, PLINTH + 0.67, -PORCH_DEPTH, 0.80)
    _door(front, mats, DOOR_STATION, GALLERY_HEIGHT, -PORCH_DEPTH, width=0.94)
    for station, width in ((1.09, 0.85), (4.80, 0.78), (7.36, 0.78)):
        _window(front, mats, PORCH_LEFT + station, GALLERY_HEIGHT + 0.70, -PORCH_DEPTH, width)


def _plinth(front, mats):
    stone, collision = mats["stone"], mats["collision"]
    left = ENTRY_STATION - ENTRY_WIDTH / 2
    right = ENTRY_STATION + ENTRY_WIDTH / 2
    front.box(stone, PORCH_LEFT, PORCH_RIGHT, 0.0, PLINTH, -PORCH_DEPTH, 0.0, faces="FLRT")
    front.box(stone, left, right, 0.0, PLINTH / 2, 0.0, ENTRY_APPROACH, faces="FLRT")
    front.box(stone, left, right, PLINTH / 2, PLINTH, 0.0, ENTRY_APPROACH / 2, faces="FLRT")
    front.box(collision, PORCH_LEFT, PORCH_RIGHT, 0.0, PLINTH, -PORCH_DEPTH, 0.0, faces="T")
    for a, b in ((PORCH_LEFT, left), (right, PORCH_RIGHT)):
        front.quad(collision, a, b, 0.0, PLINTH, 0.0)
    collision.face([front.p(left, 0.0, ENTRY_APPROACH), front.p(right, 0.0, ENTRY_APPROACH),
                    front.p(right, PLINTH, 0.0), front.p(left, PLINTH, 0.0)], (0, 0, 1))


def _plain_guard(anchor, length, mats):
    dx, dz = anchor.uphill
    line = Frame(anchor.xz, anchor.uphill, (dz, -dx))
    height = 0.97
    rail = mats["frame"]
    line.box(rail, 0.0, length, anchor.height + 0.93, anchor.height + height, -0.043, 0.043, faces="FLRTKB")
    for x in np.linspace(0.028, length - 0.028, math.ceil(length / 0.105) + 1):
        line.box(rail, x - 0.012, x + 0.012, anchor.height, anchor.height + 0.93, -0.015, 0.015, faces="FLRTKB")
    append_level_guard_collision(anchor, length, height, 0.086, mats["collision"])


def _stairs_and_gallery(front, pose, mats, posts):
    kit = timber_kit()
    solid = mats["collision"]
    lower = kit.StairSpec(steps=6, rise=0.18, going=0.28, clear_width=RUN_CLEAR_WIDTH)
    turn_y = PLINTH + lower.total_rise
    upper = kit.StairSpec(steps=11, rise=(GALLERY_HEIGHT - turn_y) / 11, going=0.27,
                          clear_width=RUN_CLEAR_WIDTH)
    reverse = tuple(-value for value in pose.uphill)
    inward = pose.uphill[1], -pose.uphill[0]
    append_flight(pose.at(TURN_STATION - lower.run, LOWER_INBOARD, PLINTH), lower, mats, solid)
    append_flight(pose.at(TURN_STATION, UPPER_INBOARD, turn_y, heading=reverse), upper, mats, solid)
    end = TURN_STATION + TURN_LENGTH
    turn_left, turn_right = 0.20, 2.48
    append_landing(pose.at(TURN_STATION, (turn_left + turn_right) / 2, turn_y),
                   turn_right - turn_left, TURN_LENGTH, mats, solid)
    _plain_guard(pose.at(end, turn_left, turn_y, heading=inward), turn_right - turn_left, mats)
    append_level_guard(pose.at(TURN_STATION, turn_left, turn_y), TURN_LENGTH, mats, solid, rail_height=0.97)
    _plain_guard(pose.at(TURN_STATION, turn_right, turn_y), TURN_LENGTH, mats)
    for depth in (turn_left + 0.075, turn_right - 0.075):
        for target in (mats["frame"], solid):
            front.box(target, end - 0.20, end - 0.065, PLINTH, turn_y - 0.055,
                      -depth - 0.068, -depth + 0.068, faces="FLRTKB")

    run_top = TURN_STATION - upper.run
    strip = STAIRWELL_EDGE - GALLERY_EDGE
    append_landing(pose.at(PORCH_LEFT, (STAIRWELL_EDGE + GALLERY_EDGE) / 2, GALLERY_HEIGHT),
                   strip, PORCH_RIGHT - PORCH_LEFT, mats, solid)
    inner = PORCH_DEPTH - STAIRWELL_EDGE
    append_landing(pose.at(PORCH_LEFT, (PORCH_DEPTH + STAIRWELL_EDGE) / 2, GALLERY_HEIGHT),
                   inner, run_top - PORCH_LEFT, mats, solid)
    _plain_guard(pose.at(run_top, STAIRWELL_EDGE, GALLERY_HEIGHT), PORCH_RIGHT - run_top, mats)
    # The floor and rail end beside the return wall. Leave the stair mouth open.
    _plain_guard(pose.at(PORCH_RIGHT, GALLERY_EDGE, GALLERY_HEIGHT, heading=inward), strip, mats)
    soffit = GALLERY_HEIGHT - 0.178
    front.box(solid, PORCH_LEFT, PORCH_RIGHT, soffit, GALLERY_HEIGHT,
              -STAIRWELL_EDGE, -GALLERY_EDGE, faces="B")
    front.box(solid, PORCH_LEFT, run_top, soffit, GALLERY_HEIGHT,
              -PORCH_DEPTH, -STAIRWELL_EDGE, faces="B")

    for left, right in zip(posts, posts[1:]):
        start, stop = left + 0.091, right - 0.091
        parts = kit.level_railing_parts(stop - start)
        append_parts(parts, pose.at(start, GALLERY_EDGE, GALLERY_HEIGHT), mats, height_scale=1.13)
    append_level_guard_collision(pose.at(PORCH_LEFT, GALLERY_EDGE, GALLERY_HEIGHT),
                                 PORCH_RIGHT - PORCH_LEFT, kit.RAIL_HEIGHT * 1.13, kit.RAIL_WIDTH, solid)


def _timber_framing(front, mats, posts):
    frame, collision = mats["frame"], mats["collision"]
    front.box(frame, PORCH_LEFT, PORCH_RIGHT, GALLERY_HEIGHT - 0.25, GALLERY_HEIGHT + 0.030,
              -0.345, -0.040, faces="FLRTKB")
    front.box(frame, PORCH_LEFT, PORCH_RIGHT, EAVE - 0.22, EAVE - 0.04, -0.33, -0.03, faces="FLRTKB")
    for station in posts:
        foot = 0.109
        front.box(mats["stone"], station - 0.15, station + 0.15, PLINTH, PLINTH + 0.19,
                  -0.32, -0.054, faces="FLRTK")
        for target in (frame, collision):
            front.box(target, station - foot, station + foot, PLINTH + 0.14, EAVE,
                      -0.291, -0.071, faces="FLRTKB")
        front.box(frame, station - 0.127, station + 0.127, GALLERY_HEIGHT - 0.26, GALLERY_HEIGHT - 0.13,
                  -0.341, -0.045, faces="FLRTKB")
    for station in np.arange(PORCH_LEFT + 0.16, PORCH_RIGHT - 0.10, 0.36):
        front.box(frame, station - 0.033, station + 0.033, GALLERY_HEIGHT - 0.178, GALLERY_HEIGHT - 0.045,
                  -STAIRWELL_EDGE, -0.105, faces="FLRTKB")


def _roof(walls, mats):
    tile, board, solid = mats["tile"], mats["roof_board"], mats["collision"]
    up = Vector((0.0, 0.0, 1.0))
    deck = up * 0.078
    texture_span = 3.60  # 15 tiles across and 14 courses along the slope.
    fl, fr, br, bl = (Vector((x, -z, EAVE)) for x, z in SHELL_FOOTPRINT)
    rl, rr = (front.lerp(back, 0.5) + up * (RIDGE_HEIGHT - EAVE)
              for front, back in ((fl, bl), (fr, br)))
    left_wall, right_wall = walls[3][0].nb, walls[1][0].nb

    def eave(wall_point, ridge_point, overhang):
        tile_at_wall = wall_point + deck
        run = ridge_point - tile_at_wall
        # Extend along the existing verge line, clear of both side parcels.
        tip = tile_at_wall - run * (overhang / run.xy.length)
        bearing = tile_at_wall + run * (0.12 / run.xy.length)
        return tip, bearing

    for left, right, overhang, edge in ((fl, fr, 0.26, walls[0][0]), (bl, br, 0.16, walls[2][0])):
        al, wl = eave(left, rl, overhang)
        ar, wr = eave(right, rr, overhang)
        upper = (al, ar, rr, rl)
        lower = tuple(corner - deck for corner in upper)
        uv = [(0.0, 0.0), ((ar - al).length / texture_span, 0.0),
              ((rr - rl).length / texture_span, (rr - ar).length / texture_span),
              (0.0, (rl - al).length / texture_span)]
        tile.face(upper, up, uv)
        board.face(lower, -up)
        solid.face(upper, up)
        solid.face(lower, -up)
        board.face((al, rl, lower[3], lower[0]), left_wall)
        board.face((ar, rr, lower[2], lower[1]), right_wall)

        # The fascia seats on a closed return that overlaps the header at d = -0.03 to -0.33 m.
        fascia_drop = up * 0.148
        bottom_left, bottom_right = al - fascia_drop, ar - fascia_drop
        bearing_left = Vector((wl.x, wl.y, bottom_left.z))
        bearing_right = Vector((wr.x, wr.y, bottom_right.z))
        board.face((al, ar, bottom_right, bottom_left), edge.nb)
        board.face((bottom_left, bottom_right, bearing_right, bearing_left), -up)
        board.face((bottom_left, bearing_left, wl - deck, lower[0]), left_wall)
        board.face((bottom_right, bearing_right, wr - deck, lower[1]), right_wall)
        solid.face((al, ar, bottom_right, bottom_left), edge.nb)
        solid.face((bottom_left, bottom_right, bearing_right, bearing_left), -up)

    for wall, heading in (((fl, bl, rl - deck), left_wall), ((fr, br, rr - deck), right_wall)):
        mats["plaster"].face(wall, heading)
        solid.face(wall, heading)

    # Separate tapered ridge tiles lap one another and cover the joint between the slopes.
    axis = (rr - rl).normalized()
    across_ridge = up.cross(axis).normalized()
    profile = [across_ridge * width + up * height for width, height in (
        (-0.145, -0.036), (-0.106, 0.057), (-0.058, 0.098), (0.0, 0.112),
        (0.058, 0.098), (0.106, 0.057), (0.145, -0.036),
    )]
    ridge = mats["ridge"]
    span = (rr - rl).length
    courses = np.linspace(0.0, span, math.ceil(span / 0.34) + 1)
    for start, end in zip(courses, courses[1:]):
        head = tuple(rl + axis * max(0.0, start - 0.026) + point for point in profile)
        toe = tuple(rl + axis * end + point * 0.92 for point in profile)
        for index in range(len(profile) - 1):
            ridge.face((head[index], toe[index], toe[index + 1], head[index + 1]), up)
        ridge.face(head, -axis)
    ridge.face(toe, axis)


def build(collection):
    """Build a residential shell, covered veranda and walkable internal return stair."""
    mats = _buckets()
    walls = _walls(SHELL_FOOTPRINT)
    front, length = walls[0]
    pose = TimberPlacement(FOOTPRINT[0], tuple(front.t), 0.0)
    posts = tuple(PORCH_LEFT + station for station in (0.115, 3.36, 5.28, PORCH_WIDTH - 0.115))
    _shell(front, length, walls, mats)
    _plinth(front, mats)
    _stairs_and_gallery(front, pose, mats, posts)
    _timber_framing(front, mats, posts)
    _roof(walls, mats)
    result = []
    for name, bucket in mats.items():
        obj = bucket.build(collection)
        if obj is None:
            continue
        if name == "collision":
            tag_collision(obj)
        else:
            obj["bandra_section"] = "architecture"
        obj["chapel_timber_site"] = WAY_ID
        result.append(obj)
    return result
