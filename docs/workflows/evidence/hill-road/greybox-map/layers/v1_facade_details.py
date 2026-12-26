"""Improve visible storefront depth and rail glazing in the pinned Ranwar L5 scene."""

from collections import defaultdict
from dataclasses import dataclass
import math
import re

import bmesh
from mathutils import Vector
import numpy as np

import common as C
from L2_facades import Bucket, Frame, Grid, M, area, clip_rect, planar_uv, ring_of
from ranwar_mural_sites import reserved_point
from residential_window_interiors import ROOM_STYLES, RoomBays, room_seed


PROTECTED_WAYS = {357472313, 360291657, 1227731049, 255362025}
FRONTAGE_ROADS = {"Hill Road westbound", "Hill Road eastbound", "St Peter's Road", "Waroda Road east", "Waroda Road west"}
HOME_ROADS = ("Waroda Road east", "Waroda Road west", "Hill Road westbound",
              "Hill Road eastbound", "St Peter's Road")
HOME_ROOM_LIMIT = 90


@dataclass(frozen=True)
class Panel:
    actor: object
    index: int
    center: np.ndarray
    normal: np.ndarray
    width: float
    bottom: float
    top: float

    def frame(self, depth=0.0):
        nx, nz = self.normal
        return Frame(self.center - self.normal * depth, (-nz, nx), (nx, nz))


def pane_faces(objects, prefix, min_width=1.0):
    """The pinned layer builds each panel as one independent vertical quad."""
    for actor in objects:
        if not actor.name.startswith(prefix):
            continue
        transform = actor.matrix_world
        normal_transform = transform.to_3x3().inverted().transposed()
        for face in actor.data.polygons:
            if len(face.vertices) != 4 or abs(face.normal.z) > 0.015:
                continue
            points = [transform @ actor.data.vertices[index].co for index in face.vertices]
            bottom, top = min(point.z for point in points), max(point.z for point in points)
            low = [point for point in points if abs(point.z - bottom) < 0.002]
            if len(low) != 2:
                continue
            width = (low[0] - low[1]).length
            if width < min_width:
                continue
            cx, cy = sum(point.x for point in points) / 4, sum(point.y for point in points) / 4
            normal = (normal_transform @ face.normal).normalized()
            yield Panel(actor, face.index, np.array((cx, -cy)), np.array((normal.x, -normal.y)), width, bottom, top)


def facing_drive(pane, keep_out, drive_paths):
    for points, half_width in drive_paths:
        near, _ = keep_out.nearest(pane.center, points)
        view = near - pane.center
        distance = np.linalg.norm(view)
        if 0.6 < distance < half_width + 13.0 and view @ pane.normal > distance * 0.45:
            return True
    return False


def inside_clearance(pane, clearance):
    for offset in (-pane.width * 0.46, 0.0, pane.width * 0.46):
        x, z = pane.center + offset * np.array((-pane.normal[1], pane.normal[0]))
        for lo, hi, inward, distance in clearance.areas:
            if lo[0] <= x <= hi[0] and lo[1] <= z <= hi[1] and np.all(inward @ (x, z) >= distance):
                return True
    return False


def wall_index(scene, originals):
    shells = {int(obj["osm_way"]): obj for obj in originals
              if obj.get("osm_way") and re.fullmatch(r"T\d+_\d+", obj.name)}
    index = Grid(8.0)
    for building in scene["buildings"]:
        way = building["way"]
        if way in PROTECTED_WAYS or way not in shells:
            continue
        ring = ring_of(building)
        sign = 1 if area(ring) > 0 else -1
        for left, right in zip(ring, ring[1:] + ring[:1]):
            start = np.array(left)
            delta = np.array(right) - start
            length = np.linalg.norm(delta)
            if length < 1.2:
                continue
            tangent = delta / length
            normal = sign * np.array((tangent[1], -tangent[0]))
            data = (shells[way], building, ring, start, tangent, normal, length)
            index.add(data, min(left[0], right[0]), min(left[1], right[1]), max(left[0], right[0]), max(left[1], right[1]))
    return index


def exact_wall(pane, index, offset=0.02):
    center = pane.center - pane.normal * offset
    for shell, building, ring, start, tangent, normal, length in index.near(*center, 0.07):
        along = (center - start) @ tangent
        if abs((center - start) @ normal) > 0.018 or normal @ pane.normal < 0.995:
            continue
        if pane.width / 2 <= along <= length - pane.width / 2:
            return shell, building, ring, center
    return None


def cut_wall(bm, actor, frame, width, sill, head):
    """Remove the opening from the wall itself, retaining the surrounding wall pieces."""
    world = actor.matrix_world
    inverse = world.inverted()
    origin = np.asarray(frame.p(0.0, 0.0, 0.0))
    across = np.asarray(frame.tb)
    normal = np.asarray(frame.nb)
    half = width / 2
    replacements = []
    cut_area = 0.0
    for face in bm.faces:
        points = np.asarray([tuple(world @ vertex.co) for vertex in face.verts])
        if np.any(abs((points - origin) @ normal) > 0.018):
            continue
        coordinates = list(zip((points - origin) @ across, points[:, 2]))
        cut = clip_rect(coordinates, -half, half, sill, head)
        covered = abs(area(cut)) if cut else 0.0
        if covered < 1.0e-6:
            continue
        cut_area += covered
        limits = ((-1000, -half, -1000, 1000), (half, 1000, -1000, 1000),
                  (-half, half, -1000, sill), (-half, half, head, 1000))
        remaining = [clip_rect(coordinates, *bounds) for bounds in limits]
        replacements.append((face, face.material_index, remaining))
    if cut_area < width * (head - sill) * 0.99:
        return False
    for face, material, pieces in replacements:
        bm.faces.remove(face)
        for piece in pieces:
            if not piece or abs(area(piece)) < 1.0e-6:
                continue
            vertices = []
            for a, y in piece:
                point = inverse @ Vector(frame.p(a, y, 0.0))
                if not vertices or (vertices[-1].co - point).length > 1.0e-6:
                    vertices.append(bm.verts.new(point))
            if len(vertices) > 2 and (vertices[0].co - vertices[-1].co).length <= 1.0e-6:
                bm.verts.remove(vertices.pop())
            if len(vertices) >= 3:
                bm.faces.new(vertices).material_index = material
    return True


def room_geometry(frame, pane, roll, depth, shell, floor, cabinet, stock):
    half = pane.width / 2 - 0.006
    low, high = -half, half
    sill, ceiling = 0.12, roll + 0.01
    frame.box(shell, low, high, sill, ceiling, -depth - 0.04, -depth, "F")
    frame.box(shell, low - 0.04, low, sill, ceiling, -depth, 0.0, "R")
    frame.box(shell, high, high + 0.04, sill, ceiling, -depth, 0.0, "L")
    frame.box(shell, low, high, ceiling, ceiling + 0.04, -depth, 0.0, "B")
    frame.box(floor, low, high, sill - 0.04, sill, -depth, 0.012, "TF")
    # Furnish the rear of the aperture without projecting a queue into the street.
    counter_top = min(0.82, ceiling - 0.16)
    frame.box(cabinet, 0.10, high - 0.10, sill, counter_top, -depth + 0.10, -depth + 0.50, "FLRT")
    for shelf_height in (0.45, 0.91, 1.30):
        if shelf_height + 0.22 >= ceiling:
            continue
        frame.box(cabinet, low + 0.12, -0.06, shelf_height - 0.035, shelf_height, -depth, -depth + 0.20, "FTB")
        for fraction, size in ((0.18, 0.12), (0.43, 0.18), (0.68, 0.15)):
            middle = low + 0.18 + (half - 0.26) * fraction
            frame.box(stock, middle - 0.045, middle + 0.045, shelf_height, shelf_height + size,
                      -depth + 0.04, -depth + 0.14, "FLRT")


def balcony_geometry(pane, glass, metal):
    frame = pane.frame()
    width = pane.width
    first, last = -width / 2, width / 2
    bottom, top = pane.bottom + 0.055, pane.top - 0.035
    count = max(2, math.ceil(width / 1.20))
    step = width / count
    for i in range(count):
        left = first + step * i
        frame.quad(glass, left + 0.025, left + step - 0.025, bottom, top, -0.035)
    for i in range(count + 1):
        x = first + step * i
        frame.box(metal, x - 0.023, x + 0.023, pane.bottom, pane.top + 0.018, -0.07, 0.008, "FLRT")
    for y in (bottom - 0.03, top):
        frame.box(metal, first, last, y, y + 0.047, -0.075, 0.012, "FLRTB")


def remove_panels(removals):
    for actor, indices in removals.items():
        bm = bmesh.new()
        bm.from_mesh(actor.data)
        bm.faces.ensure_lookup_table()
        faces = [bm.faces[index] for index in sorted(indices)]
        bmesh.ops.delete(bm, geom=faces, context="FACES_ONLY")
        bm.to_mesh(actor.data)
        bm.free()


def fit_furnished_homes(originals, walls, keep_out, clearance, edited_shells, removals):
    """Fit only backed residential apertures outside road and playable-room clearances."""
    rooms = RoomBays()
    facades = Grid(2.0)
    for backing in pane_faces(originals, "L2_frames_and_balconies_", min_width=.78):
        facades.add(backing, *backing.center, *backing.center)
    public = C.access_points({"public_shop_door", "scheduled_bank_door", "landmark_door"})
    public_ways = {point["owner"] for point in public}
    public_xz = np.asarray([(point["x"], point["z"]) for point in public] +
                           [(74, -70), (127.49, -470.83), (115.38, -286.79), (-41.65, -104.55)])
    capped_ways = {actor.get("osm_way") for actor in originals if actor.name.startswith("V1_RoadEdge_")}
    roads = [(name, [(path, half) for (path, _), half, path_name in zip(
        keep_out.paths, keep_out.path_half_widths, keep_out.path_names, strict=True) if path_name == name])
             for name in HOME_ROADS]
    window_offset = .065
    candidates = defaultdict(list)
    for pane in pane_faces(originals, "L2_window_glass_", min_width=.72):
        if not (.62 <= pane.bottom and .85 <= pane.top - pane.bottom <= 1.9
                and pane.width <= 2.4 and pane.index not in removals.get(pane.actor, ())):
            continue
        wall = exact_wall(pane, walls, offset=window_offset)
        if wall is None:
            continue
        shell, building, ring, center = wall
        way = building["way"]
        if (way in capped_ways or way in public_ways or building["type"] not in {"T1", "T2", "T3", "T4"}
                or not building.get("in_game") or pane.top > building["h"] - .32
                or np.linalg.norm(public_xz - center, axis=1).min() < 14.0
                or reserved_point(*pane.center, pane.bottom) or inside_clearance(pane, clearance)):
            continue
        road = next((name for name, paths in roads if facing_drive(pane, keep_out, paths)), None)
        if road is None:
            continue
        backing = next((panel for panel in facades.near(*pane.center, .04)
                        if abs(panel.width - pane.width - .16) < .012
                        and abs(panel.bottom - pane.bottom + .08) < .008
                        and abs(panel.top - pane.top - .08) < .008
                        and panel.normal @ pane.normal > .995
                        and np.linalg.norm(panel.center - pane.center) < .012), None)
        if backing is None:
            continue
        frame = pane.frame(window_offset)
        frame.o = center
        along = np.asarray(frame.t)
        half = pane.width / 2 + .27
        d = next((depth for depth in (1.75, 1.42, 1.15) if all(
            C.inside(center + along * station - pane.normal * setback, ring)
            for station in (-half, 0.0, half) for setback in (.10, depth * .55, depth + .03)
        )), None)
        if d is None:
            continue
        frontage = np.array([center + along * station + pane.normal * depth
                            for station in (-half, 0.0, half) for depth in (window_offset, -.10, -d)])
        if keep_out.mask(frontage).any() or any(clearance.contains_point(point) for point in frontage):
            continue
        station = float(center @ along)
        candidates[road].append((room_seed(way, station, pane.bottom), pane, backing, frame, d,
                                 shell, building, station))

    # Interleave the roads so a dense apartment block cannot use the district budget.
    queues = [iter(sorted(candidates[name], key=lambda entry: entry[0])) for name in HOME_ROADS]
    fitted = defaultdict(list)
    while queues and len(rooms.records) < HOME_ROOM_LIMIT:
        active = []
        for queue in queues:
            candidate = next(queue, None)
            if candidate is None:
                continue
            active.append(queue)
            seed, pane, backing, frame, depth, shell, building, station = candidate
            way = building["way"]
            previous = fitted[way]
            if (len(rooms.records) >= HOME_ROOM_LIMIT or len(previous) >= 4
                    or backing.index in removals.get(backing.actor, ())
                    or any(abs(pane.bottom - height) < 1.75
                           and np.linalg.norm(frame.o - center) < (pane.width + width) / 2 + .60
                           for height, center, width in previous)):
                continue
            if shell not in edited_shells:
                bm = bmesh.new()
                bm.from_mesh(shell.data)
                edited_shells[shell] = (bm, building)
            bm, _ = edited_shells[shell]
            if cut_wall(bm, shell, frame, pane.width - .018, pane.bottom + .009, pane.top - .009):
                rooms.add(pane, backing, frame, depth, way, station, (seed >> 12) % len(ROOM_STYLES))
                previous.append((pane.bottom, frame.o, pane.width))
                removals[pane.actor].add(pane.index)
                removals[backing.actor].add(backing.index)
        queues = active
    return rooms


def enhance_frontages(originals, scene, keep_out, clearance, collection):
    """Return newly built meshes and measured counts without rewriting the pinned blend."""
    room_material = M("shop_room_limewash", (0.63, 0.54, 0.45), 0.90)
    node = room_material.node_tree.nodes.get("Principled BSDF")
    node.inputs["Emission Color"].default_value = (0.06, 0.038, 0.023, 1.0)
    node.inputs["Emission Strength"].default_value = 0.14
    floor_material = M("shop_room_floor", (0.38, 0.35, 0.31), 0.85)
    glazing = M("balcony_glass", (0.46, 0.61, 0.63), 0.25)
    glazing.surface_render_method = "BLENDED"
    glazing.node_tree.nodes.get("Principled BSDF").inputs["Alpha"].default_value = 0.34
    metal = Bucket("balcony_edge_profiles", M("balcony_edge_metal", (0.23, 0.26, 0.27), 0.48, metal=0.35))
    panes = Bucket("balcony_glass_panes", glazing)
    cabinet = Bucket("shop_room_counter", M("shop_room_cabinet", (0.33, 0.28, 0.23), 0.76))
    stock = Bucket("shop_room_stock", M("shop_room_stock", (0.61, 0.53, 0.38), 0.78))
    shutters = Grid(2.0)
    for shutter in pane_faces(originals, "L2_rolling_shutters_"):
        if 0.115 <= shutter.bottom <= 2.5 and shutter.top <= 2.76:
            x, z = shutter.center
            shutters.add(shutter, x, z, x, z)

    walls = wall_index(scene, originals)
    protected = [ring_of(building) for building in scene["buildings"] if building["way"] in PROTECTED_WAYS]
    drive_paths = [(path, half_width) for (path, _), half_width, name in
                   zip(keep_out.paths, keep_out.path_half_widths, keep_out.path_names, strict=True)
                   if name in FRONTAGE_ROADS]
    room_meshes = []
    edited_shells = {}
    closed_shutters = {}
    removals = defaultdict(set)
    shop_count = balcony_count = closed_count = 0
    for pane in pane_faces(originals, "L2_window_glass_"):
        if abs(pane.bottom - 0.12) > 0.002:
            continue
        match = next((shutter for shutter in shutters.near(*pane.center, 0.1)
                      if np.linalg.norm(shutter.center - pane.center) < 0.055
                      and pane.normal @ shutter.normal > 0.995
                      and abs(shutter.top - pane.top) < 0.002
                      and abs(shutter.width - pane.width) < 0.002), None)
        if match is None or match.bottom <= pane.bottom + 0.002:
            continue
        if any(C.inside(pane.center - pane.normal * 0.08, ring) for ring in protected):
            continue
        # A surveyed street painting covers this wall; the exporter masks the pane.
        if reserved_point(*pane.center, pane.bottom):
            continue
        wall = exact_wall(pane, walls) if (match.bottom > 1.0 and facing_drive(pane, keep_out, drive_paths)
                                           and not inside_clearance(pane, clearance)) else None
        room_built = False
        if wall is not None:
            actor, building, ring, center = wall
            frame = pane.frame()
            frame.o = center
            depth = next((d for d in (1.35, 1.05, 0.80) if all(
                C.inside((point[0], -point[1]), ring)
                for point in (frame.p(sign * (pane.width / 2 + 0.04), 0.0, -d - 0.06) for sign in (-1, 1))
            )), None)
            if depth is not None:
                if actor not in edited_shells:
                    bm = bmesh.new()
                    bm.from_mesh(actor.data)
                    edited_shells[actor] = (bm, building)
                bm, _ = edited_shells[actor]
                # The shutter overlaps the upper edge by 1 cm and hides the wall join.
                room_built = cut_wall(bm, actor, frame, pane.width - 0.012, pane.bottom, match.bottom + 0.01)
                if room_built:
                    way = building["way"]
                    shop_count += 1
                    shell = Bucket(f"shop_room_{way}_{shop_count}", room_material)
                    floor = Bucket(f"shop_floor_{way}_{shop_count}", floor_material)
                    room_geometry(frame, pane, match.bottom, depth, shell, floor, cabinet, stock)
                    for bucket in (shell, floor):
                        obj = bucket.build(collection)
                        obj["osm_way"] = way
                        room_meshes.append(obj)
        if not room_built:
            material = match.actor.data.materials[match.actor.data.polygons[match.index].material_index]
            if material not in closed_shutters:
                closed_shutters[material] = Bucket(f"closed_shop_shutters_{material.name}", material, uv=1.0)
            half = match.width * 0.5
            match.frame().quad(closed_shutters[material], -half, half, pane.bottom, match.bottom, 0.0)
            closed_count += 1
        removals[pane.actor].add(pane.index)

    home_rooms = fit_furnished_homes(originals, walls, keep_out, clearance, edited_shells, removals)
    for actor, (bm, building) in edited_shells.items():
        bm.normal_update()
        bm.to_mesh(actor.data)
        bm.free()
        planar_uv(actor, {0: 3.0, 1: 2.5 if building["roof"] == "gable" else 10.0})

    for pane in pane_faces(originals, "L2_frames_and_balconies_"):
        if (pane.bottom > 2.25 and pane.width > 1.80 and abs(pane.top - pane.bottom - 0.98) < 0.002
                and facing_drive(pane, keep_out, drive_paths) and not inside_clearance(pane, clearance)):
            balcony_geometry(pane, panes, metal)
            removals[pane.actor].add(pane.index)
            balcony_count += 1
    remove_panels(removals)
    for bucket in (cabinet, stock, panes, metal, *closed_shutters.values()):
        obj = bucket.build(collection)
        if obj is not None:
            obj["lod"] = 0
            room_meshes.append(obj)
    homes, home_report = home_rooms.build(collection)
    room_meshes.extend(homes)
    return room_meshes, {"recessed_storefronts": shop_count, "closed_shutters": closed_count,
                         "glazed_balconies": balcony_count, **home_report}
