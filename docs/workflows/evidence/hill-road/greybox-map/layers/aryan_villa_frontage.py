"""Aryan Villa's mapped Chapel Road footprint and street-facing terrace stack."""

from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
import math
from pathlib import Path
import sys

import numpy as np

from L2_facades import Bucket, Frame, M, WEA
from chapel_frontages import edges, wall_with_openings
from ranwar_timber_access import tag_collision


WAY_ID = 357472219
# Projected OSM wall line, beginning at the corner nearest the timber house.
FOOTPRINT = ((182.82, -410.89), (182.34, -416.28), (170.77, -414.45), (170.99, -408.34))
DECK = 5.46


@lru_cache(maxsize=1)
def terrace_kit():
    game = Path(__file__).resolve().parents[6]
    source = game / "assets/generated/mumbai-metal-terrace-v001/source/metal_terrace_geometry.py"
    spec = spec_from_file_location("metal_terrace_geometry", source)
    if spec is None or spec.loader is None or not source.is_file():
        raise FileNotFoundError(f"The pinned metal terrace geometry is required at {source}")
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def facade_mask(vertices_xz, heights):
    """Retire the shallow batched facade dressing on the original villa walls."""
    centers = vertices_xz.mean(axis=1)
    matched = np.zeros(len(centers), dtype=bool)
    for index, (start, length, along, normal) in enumerate(edges(FOOTPRINT)):
        delta = centers - start
        station, depth = delta @ along, delta @ normal
        width = 0.62 if index == 0 else 0.25
        matched |= ((station >= -0.07) & (station <= length + 0.07)
                    & (depth >= -0.12) & (depth <= width) & (heights.min(axis=1) <= 3.6))
    return matched


def _corrugated_cover(frame, sheet, trim, left, right, back, front, back_y, front_y):
    """A shallow folded sheet bounded by the villa's facade stations."""
    panels = round((right - left) / 0.15)
    pitch = (right - left) / panels
    profile = ((0.0, 0.0), (0.23, 0.021), (0.66, 0.021), (0.89, 0.0), (1.0, 0.0))
    p = frame.p
    for i in range(panels):
        station = left + i * pitch
        for (a, u), (b, v) in zip(profile, profile[1:]):
            x, y = station + a * pitch, station + b * pitch
            for inset, normal in ((0.0, (0, 0, 1)), (-0.022, (0, 0, -1))):
                sheet.face((p(x, back_y + u + inset, back), p(y, back_y + v + inset, back),
                            p(y, front_y + v + inset, front), p(x, front_y + u + inset, front)), normal)
            trim.face((p(x, front_y + u - 0.022, front), p(y, front_y + v - 0.022, front),
                       p(y, front_y + v, front), p(x, front_y + u, front)), frame.nb)


def _grille(frame, iron, left, right, sill, head, depth):
    for y in (sill, head - 0.035):
        frame.box(iron, left, right, y, y + 0.035, depth - 0.017, depth + 0.017)
    count = max(2, math.ceil((right - left) / 0.18))
    p = frame.p
    for i in range(count + 1):
        a = left + (right - left) * i / count
        b = a + 0.022
        iron.face((p(a, sill, depth), p(b, sill, depth), p(b, head, depth), p(a, head, depth)), frame.nb)


def _terrace_guard_returns(front, width, side_walls, guard):
    """Join the raised front grille to the side parapets at the terrace corners."""
    left, right = side_walls
    # Tie in past the front deck chamfer so the rail feet stay over the slab.
    attachment = .19
    for station, (wall, _), wall_station in ((.33, left, left[1] - attachment),
                                           (width - .34, right, attachment)):
        px, py, _ = front.p(station, 0.0, .23)
        qx, qy, _ = wall.p(wall_station, 0.0, -.080)
        length = math.hypot(qx - px, py - qy)
        tangent = ((qx - px) / length, (py - qy) / length)
        side = Frame((px, -py), tangent, (tangent[1], -tangent[0]))
        for low in (DECK, DECK + .925):
            side.box(guard, 0.0, length, low, low + .035, -.017, .017, "FKLRTB")
        count = math.ceil(length / .13)
        for index in range(count + 1):
            a = index * length / count
            side.box(guard, a - .011, a + .011, DECK, DECK + .96, -.011, .011, "FKLRTB")


def _place_modules(frame, finishes, parts, station, depth, elevation):
    mirrored = frame.tb[0] * frame.nb[1] - frame.tb[1] * frame.nb[0] < 0
    for part in parts:
        bucket = finishes[part.finish]
        vertices = [np.array(frame.p(station + x, elevation + z, depth + y))
                    for x, y, z in part.vertices]
        for face in part.faces:
            points = [vertices[index] for index in (face[::-1] if mirrored else face)]
            normal = np.cross(points[1] - points[0], points[2] - points[0])
            bucket.face(points, normal / np.linalg.norm(normal))


def _first_floor_grilles(frame, bucket, left, right, sill, head):
    kit = terrace_kit()
    panel_width = (right - left - 0.024) / 3
    for bay in range(3):
        station = left + bay * (panel_width + 0.012)
        parts = kit.flat_window_grille(panel_width, head - sill, clip_left=bay == 0, clip_right=bay == 2)
        _place_modules(frame, {"grille": bucket}, parts, station, 0.023, sill)


def _terrace_cover(frame, mesh, width):
    kit = terrace_kit()
    left, right = 0.30, width - 0.30
    back, edge, fall = -2.20, 0.21, 0.20
    depth = edge - back
    length = right - left
    finishes = {"sheet": mesh["cover"], "frame": mesh["roof_frame"], "trim": mesh["roof_trim"]}

    def underside(distance):
        return 7.78 - fall * (distance - back) / depth

    def place(parts, x, y, z):
        _place_modules(frame, finishes, parts, x, y, z)

    # The same bearing line seats the slab's posts, both beams and the rafters.
    rear_bearing, front_bearing = -2.14, 0.075
    purlin_height, rafter_height, beam_height = 0.032, 0.062, 0.095
    rear_beam_top = underside(rear_bearing) - purlin_height - rafter_height
    front_beam_top = underside(front_bearing) - purlin_height - rafter_height
    frame.box(mesh["dark"], left + 0.015, right - 0.015, DECK, rear_beam_top,
              -2.37, -2.12, "FKLRTB")
    for bearing, top in ((rear_bearing, rear_beam_top), (front_bearing, front_beam_top)):
        place(kit.beam(length, height=beam_height), left, bearing, top - beam_height)
    for station in (left + 0.15, right - 0.15):
        place(kit.support_post(front_beam_top - beam_height - DECK), station, front_bearing, DECK)
    for fraction in (0.03, 0.26, 0.50, 0.74, 0.97):
        place(kit.sloped_rafter(depth, fall), left + length * fraction, back, underside(back) - purlin_height)
    for station in (rear_bearing, -1.43, -0.70, front_bearing):
        place(kit.purlin(length), left, station, underside(station) - purlin_height)
    for index in range(4):
        place(kit.corrugated_panel(length / 4, depth, fall=fall), left + index * length / 4, back, underside(back))
    place(kit.wall_flashing(length), left, back, underside(back))
    place(kit.drip_edge(length), left, edge, underside(edge))


def build(collection):
    """Build the two plaster floors, recessed terrace and shallow covers."""
    materials = {
        "plaster": M("aryan_villa_worn_rose", (0.74, 0.51, 0.51), 0.92, **WEA),
        "fascia": M("aryan_villa_rose_fascia", (0.70, 0.42, 0.46), 0.88, **WEA),
        "teal": M("aryan_villa_teal_concrete", (0.31, 0.53, 0.53), 0.88, **WEA),
        "stone": M("aryan_villa_slab", (0.50, 0.47, 0.43), 0.91, tex="concrete.jpg"),
        "dark": M("aryan_villa_recess", (0.17, 0.20, 0.19), 0.88),
        "glass": M("aryan_villa_dark_glass", (0.21, 0.25, 0.25), 0.44),
        "iron": M("aryan_villa_dark_iron", (0.22, 0.22, 0.21), 0.69),
        "guard": M("aryan_villa_pale_guard", (0.68, 0.67, 0.60), 0.81),
        "awning": M("aryan_villa_rust_red_sheet", (0.47, 0.23, 0.18), 0.81, **WEA),
        "cover": M("aryan_villa_weathered_terrace_sheet", (0.34, 0.27, 0.21), 0.88, **WEA),
        "roof_frame": M("aryan_villa_terrace_frame", (0.34, 0.46, 0.43), 0.79, metal=0.28, **WEA),
        "roof_trim": M("aryan_villa_terrace_flashing", (0.27, 0.26, 0.23), 0.79, metal=0.48, **WEA),
        "flat_grille": M("aryan_villa_flat_first_floor_grilles", (0.18, 0.22, 0.20), 0.69, metal=0.40),
    }
    materials["collision"] = materials["stone"]
    mesh = {name: Bucket(f"V1_AryanVilla_{name}", material, 2.65) for name, material in materials.items()}
    walls = [(Frame(start, along, normal), span) for start, span, along, normal in edges(FOOTPRINT)]
    front, width = walls[0]
    plaster, stone, collision = mesh["plaster"], mesh["stone"], mesh["collision"]

    for index, (frame, span) in enumerate(walls):
        if index:
            frame.quad(plaster, 0, span, 0, DECK, 0.0)
            frame.box(plaster, 0.05, span - 0.05, DECK, DECK + 0.84, -0.17, 0.0)
        frame.quad(collision, 0, span, 0, DECK, -0.14 if index == 0 else 0.0)
    for deck in (stone, collision):
        deck.face([(x, -z, DECK) for x, z in FOOTPRINT], (0, 0, 1))

    door_left, door_right = width / 2 - 0.50, width / 2 + 0.50
    openings = ((0.48, 1.85, 0.64, 2.17), (door_left, door_right, 0.07, 2.29),
                (3.56, width - 0.48, 0.64, 2.17), (0.46, width - 0.46, 3.12, 4.72))
    wall_with_openings(front, plaster, width, DECK, openings)
    for left, right, sill, head in openings:
        front.box(mesh["dark"], left, right, sill, head, -0.30, -0.21, "FLRTB")
        front.box(mesh["teal"], left + 0.045, right - 0.045, sill + 0.045, head - 0.045,
                  -0.21, -0.177, "FLRT")
        for a, b in ((left + 0.075, (left + right) / 2 - 0.017), ((left + right) / 2 + 0.017, right - 0.075)):
            front.quad(mesh["glass"], a, b, sill + 0.10, head - 0.09, -0.161)
        if sill > 3.0:
            _first_floor_grilles(front, mesh["flat_grille"], left + 0.004, right - 0.004, sill, head)
        elif sill != 0.07:
            _grille(front, mesh["iron"], left + 0.035, right - 0.05, sill + 0.045, head - 0.05, 0.022)
    front.box(stone, door_left - 0.05, door_right + 0.05, 0.0, 0.08, -0.18, 0.16)

    front.box(mesh["fascia"], 0.29, width - 0.29, 2.72, 3.15, -0.03, 0.32, "FKLRTB")
    for back_y, front_y, projection in ((2.60, 2.38, 0.64), (4.96, 4.70, 0.62)):
        _corrugated_cover(front, mesh["awning"], mesh["iron"], 0.26, width - 0.26, -0.05,
                           projection, back_y, front_y)

    front.box(mesh["teal"], 0.17, width - 0.17, DECK - 0.28, DECK, -0.15, 0.37, "FKLRTB")
    _grille(front, mesh["guard"], 0.32, width - 0.35, DECK, DECK + 0.96, 0.23)
    _terrace_guard_returns(front, width, (walls[-1], walls[1]), mesh["guard"])
    _terrace_cover(front, mesh, width)

    result = []
    for name, bucket in mesh.items():
        obj = bucket.build(collection)
        if name == "collision":
            tag_collision(obj)
        else:
            obj["bandra_section"] = "architecture"
        obj["aryan_villa_site"] = WAY_ID
        result.append(obj)
    return result
