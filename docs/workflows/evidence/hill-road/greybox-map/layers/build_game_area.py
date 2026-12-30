"""Create a batchable Ranwar area from the reviewed Blender stack.

Run Blender in background mode with this file as --python. The input scene and
authored gameplay scripts are read-only. The pack is written under layers/out.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon


LAYERS = Path(__file__).resolve().parent
sys.path.insert(0, str(LAYERS))
from annie_villa_frontage import (FOOTPRINT as ANNIE_FOOTPRINT, build as build_annie_villa,
                                  facade_mask as annie_facade_mask)
from anzar_villa_frontage import WAY_ID as ANZAR_WAY, build as build_anzar, facade_mask as anzar_facade_mask
from aryan_villa_frontage import WAY_ID as ARYAN_WAY, build as build_aryan, facade_mask as aryan_facade_mask
from bandra_junction import VIRENDRA, build as build_bandra_junction
from bazar_131_east import build as build_bazar_131_east, facade_mask as bazar_131_east_mask
from bazar_131_goods import build as build_bazar_131_goods
from bazar_131_laxmi import build as build_bazar_131_laxmi, facade_mask as bazar_131_laxmi_mask
from bazar_131_variety import build as build_bazar_131_variety, facade_mask as bazar_131_variety_mask
from bazar_opening_hoarding import build_hoarding as build_bazar_opening_hoarding
from bazar_opening_market import build as build_bazar_opening_market
from bazar_opening_shops import build as build_bazar_opening_shops, obsolete_shop_faces as bazar_shop_facade_mask
from bazar_door_trim import finish_door_trim
from deja_vu_passage import (
    ACCESS_HEADING as DEJA_VU_ACCESS_HEADING,
    ACCESS_POINT as DEJA_VU_ACCESS_POINT,
    REPLACEMENT_FOOTPRINT,
    WAY_ID as DEJA_VU_WAY,
    build_replacement,
    obsolete_facade_mask,
)
from st_paul_frontage import (CURB_HEIGHT, CURB_MATERIAL, CURB_REPEAT, LEGACY_ST_PAUL_OVERLAP,
                              build_wall_joins, weather_painted_curbs)
from royal_manor import (
    WAY_ID as ROYAL_MANOR_WAY, PAVEMENT as ROYAL_MANOR_PAVEMENT,
    build as build_royal_manor, facade_mask as royal_manor_facade_mask,
)
from st_roque_pavement import ST_ROQUE_APRONS, apply_st_roque_clips, build_st_roque_frontages
from road_frontage_caps import CAPS, append_frontage_caps, clearance_digest
from ranwar_ground_surfaces import (ASTRO_TURF, INTRUDING_LANE_PROPS, SURFACE_ROAD_CLIPS, SYNTHETIC_TURF,
                                    SOMNATH_WAYSIDE_CROSS, build_astro_turf, build_somnath_lane,
                                    VERONICA_FEEDER_CENTER_XZ, VERONICA_FEEDER_MOVE_XZ,
                                    coordinates, foundation_roads, game_xz, side_road_stubs, somnath_lane_fit,
                                    veronica_street_paths)
from carmel_campus import COURT as CARMEL_COURT, WALL as CARMEL_WALL, build as build_carmel
from chapel_aryan_neighbor import (FOOTPRINT as CHAPEL_HIP_FOOTPRINT, WAY_ID as CHAPEL_HIP_WAY,
                                   build as build_chapel_hip, facade_mask as chapel_hip_mask)
from chapel_crosses import LEGACY_FIXTURES as LEGACY_CHAPEL_CROSSES, build as build_chapel_crosses
from chapel_dental_frontage import build as build_chapel_dental_frontage
from chapel_frontages import (WAY_IDS as CHAPEL_WAYS, build as build_chapel_frontages,
                              edges as frontage_edges, facade_mask as chapel_facade_mask)
from chapel_west_gallery import (FOOTPRINT as CHAPEL_WEST_FOOTPRINT, WAY_ID as CHAPEL_WEST_WAY,
                                 build as build_chapel_west, facade_mask as chapel_west_mask)
from hearsch_frontage import WAY_ID as HEARSCH_WAY, build as build_hearsch_frontage, facade_mask as hearsch_facade_mask
from hill113_frontage import WAY_IDS as HILL113_WAYS, build as build_hill113, facade_mask as hill113_facade_mask
from old_street_frontage import WAY_IDS as OLD_STREET_WAYS, build as build_old_street, facade_mask as old_street_facade_mask
from reviewed_access import (CHAPEL_WINDOW_DOOR, with_chapel_market_return, with_relocated_annie_villa,
                             with_reviewed_shop_access, with_scarlett_gate,
                             without_chapel_window_access)
from ranwar_location_landmarks import (
    PETERS_SHELTER_RECESS, build_peters_shelter_recess, read_layout, remove_peters_gate_arch_fragments,
    replace_school, revise_hall_geometry, school_facade_mask,
)
from ranwar_bank_frontages import build_bank_frontages
from ranwar_office_frontages import build as build_ranwar_office_frontages
from ranwar_east_retail_frontages import (
    MISU_WAY, build as build_east_retail, facade_mask as east_retail_facade_mask, prepare_public_interiors,
)
from ranwar_junction_shop_signs import (
    JUNCTION_REPLACEMENT_WAYS, build_junction_shop_signs, junction_shop_facade_mask,
)
from ranwar_mural_sites import build as build_mural_sites, facade_mask as mural_sites_facade_mask, host_ways as mural_site_ways
from ranwar_residential_timber import facade_mask as scarlett_stock_facade_mask
from scarlett_heritage import WAY_ID as SCARLETT_WAY, build as build_scarlett_heritage, gate_anchor as scarlett_gate_anchor
from ranwar_square_cottage import WAY_IDS as SQUARE_COTTAGE_WAYS, build as build_square_cottage, facade_mask as square_cottage_facade_mask
from ranwar_village_frontage import WAY_IDS as VILLAGE_WAYS, build as build_village_frontage, facade_mask as village_facade_mask
from ranwar_village_lanes import build as build_village_lanes
from ranwar_village_mural import CECILIA_VILLA, build as build_village_mural, facade_mask as village_mural_facade_mask
from ranwar_village_square import build as build_village_square
from v1_facade_details import enhance_frontages
from vaidya_frontages import build as build_vaidya
from vaidya_roads import VERGE_WIDTH
from waroda_junction_context import build as build_junction_context, facade_mask as junction_context_mask
from waroda_junction_frontage import (
    WAY_IDS as WARODA_JUNCTION_WAYS, build as build_waroda_junction, build_corner_house,
    facade_mask as waroda_junction_facade_mask,
)
from waroda_junction_landscape import build as build_junction_landscape, replaces_stock_tree
from waroda_junction_surface import build as build_junction_surface
from waroda_mosque_approach import build_mosque_approach, fit_bazar_frontage, mosque_frontage_mask
from hill_road_east_connection import build_hill_road_east_connection
from hill_crossing_street_props import build as build_hill_crossing_street_props
from hill_crossing_shopfronts import (balaji_wall_setback, build as build_hill_crossing_shopfronts,
                                     facade_mask as hill_crossing_facade_mask, replaces_stock_finish)
from hill_market_bus_stop import build as build_hill_market_bus_stop
from hill_road_photo_sites import build as build_hill_road_photo_sites, current_masks as hill_photo_masks
from hill_road_photo_sites import remove_stock as remove_hill_photo_stock
from district_street_repairs import compact_stock_headers
from district_review_paint import bazar_frontage_material
from ranwar_footprint_infill import build_footprint_infill
from olpers_frontage import replace_olpers, facade_mask as olpers_facade_mask

GREYBOX = LAYERS.parent
GAME = LAYERS.parents[5]
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
INSET_ST_PETERS = "--inset-st-peters" in ARGS
REPAIR_VISIBILITY = "--repair-visibility" in ARGS or INSET_ST_PETERS
PACK = "game-area-v1-visibility-inset" if INSET_ST_PETERS else "game-area-v1-visibility" if REPAIR_VISIBILITY else "game-area-v1"
OUT = LAYERS / "out" / PACK
WORLD = GAME / "prototype" / "world"
SIZE = 100
SEED = 20261127
SOURCE_HASH = "33b95a77c3224c7af82a9aea138ebbc44461002e66a15ecea8a04b6a2b2dd2a2"
SOURCE_BLEND_HASH = "031f654fdb5f1082f4147c00e81f78a33509ab3c913d312d81dc027b67b9228b"
SHOPS = {357472313, 360291657}
PHOTO_FRONTAGE_WAYS = {CHAPEL_HIP_WAY, CHAPEL_WEST_WAY}
PHOTO_FRONTAGE_CANOPIES = (
    (ANNIE_FOOTPRINT, 2.60, 2.72, 0.56),
    (CHAPEL_HIP_FOOTPRINT, 3.22, 3.34, 1.01),
    (CHAPEL_WEST_FOOTPRINT, 3.22, 3.34, 1.01),
)
# The road-side cut leaves this building's tank platform unsupported.
UNSUPPORTED_TANK_ROOFS = {792086692}
PLANAR = (0, 1)
FIXTURE_PREFIXES = ("L3_lamp_", "L3_signal_", "L3_site_floodlight_", "lamp_")
SOLID_STREET_PROPS = ("L3_bench_", "L3_bollard_", "L3_bin_", "L3_feeder_", "L3_drums_")
TRUNK_MATERIALS = ("mat_V1_ranwar_broadleaf_bark", "mat_V1_ranwar_palm_bark")
KIT_SIGNALS = "kit_traffic_signals_signal"
# The photo-derived St Peter's plinth, piers and rails replace this gray
# church-side slab at the BEST lay-by. Keep the parking parcel's return wall.
LEGACY_ST_PETERS_ARRIVAL_WALL = ((16.27, -359.85), (17.75, -322.75))
# Replaced school frontage, the redundant Back Ground partition, and the
# old inner pitch enclosure. Use their full centerlines so neither side of
# the former x=64 m clearance can leave fragments behind.
LEGACY_ST_STANISLAUS_WALLS = (
    ((17.45, -327.20), (17.86, -322.70)),
    ((22.02, -251.15), (46.40, -242.23), (63.40, -277.55)),
    ((72.31, -332.52), (53.50, -333.85), (27.26, -334.07),
     (25.76, -298.49), (59.50, -286.66), (81.21, -285.52)),
    ((24.54, -259.86), (38.49, -253.75), (50.23, -280.50),
     (36.29, -286.61), (24.54, -259.86)),
)
# Three original scene.json walls share the cemetery boundary with the
# detailed junction masonry. The first endpoint also joins a retained wall.
LEGACY_BANDRA_CEMETERY = ((5.56, 155.51), (13.89, 159.93), (25.43, 172.39), (18.59, 213.72))
# The inferred rear of the cemetery parcel forms a pale band behind the
# red-coped frontage from Hill Road. Its existing barrier still has collision.
BANDRA_CEMETERY_REAR = ((-39.08, 181.81), (-19.62, 209.03), (-8.26, 207.37), (18.59, 213.72))
# Replace the inherited studio frontage and trim the adjoining walls outside the public approach.
LEGACY_STUDIO_FRONTAGE = ((237.542, 217.43), (237.44, 230.4), (256.10, 235.12), (257.753, 232.22))
# Public Chimbai Road (OSM 31193497), alongside the St Andrew's gate apron.
CHIMBAI_GATE_APPROACH = ((-58.0211, 83.1626), (-62.0871, 92.0243))
CHIMBAI_GATE_HALF_WIDTH = 2.15
LANDMARK_LAYOUT = read_layout() if INSET_ST_PETERS else {}
SITE_INSETS = {
    "kit_st_peters_hall_": tuple(LANDMARK_LAYOUT["hall_offset_xz"]),
    "kit_st_peters_frontage_": tuple(LANDMARK_LAYOUT["frontage_offset_xz"]),
} if INSET_ST_PETERS else {}
SITE_ACCESS_INSETS = {
    "kit_st_peters_hall": SITE_INSETS["kit_st_peters_hall_"],
    "st_peters_frontage": SITE_INSETS["kit_st_peters_frontage_"],
} if SITE_INSETS else {}
if INSET_ST_PETERS:
    SITE_ACCESS_INSETS[str(DEJA_VU_WAY)] = tuple(round(new - old, 2) for new, old in zip(DEJA_VU_ACCESS_POINT, (32.98, -174.93)))
SITE_ACCESS_HEADINGS = {str(DEJA_VU_WAY): DEJA_VU_ACCESS_HEADING} if INSET_ST_PETERS else {}


def point_in_ring(points, ring):
    x, z = points.T
    inside = np.zeros(len(points), dtype=bool)
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        if a[1] != b[1]:
            crosses = (z > a[1]) != (z > b[1])
            intersects = x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0]
            inside ^= crosses & intersects
    return inside


class KeepOut:
    def __init__(self, scene, *, include_vaidya=INSET_ST_PETERS):
        self.vaidya_path = WORLD / "areas" / "ranwar_v1" / "vaidya-roads.json"
        self.vaidya = json.loads(self.vaidya_path.read_bytes()) if include_vaidya and self.vaidya_path.is_file() else {}
        game_source = (WORLD / "phase1_world.gd").read_text(encoding="utf-8")
        self.roads, self.widths = foundation_roads(game_source)
        hill = json.loads((WORLD / "areas" / "ranwar_v1" / "hill-road.json").read_text(encoding="utf-8"))
        self.hill_layout = hill
        if self.widths[0] != hill["width_m"]:
            raise ValueError("The Hill Road traffic and carriageway widths differ.")
        self.paths = [(path, width / 2 + (0.0 if index == 3 else 2.45))
                      for index, (path, width) in enumerate(zip(self.roads, self.widths))]
        self.paths[0] = (np.asarray(hill["westbound"]), hill["width_m"] / 2)
        self.path_half_widths = [width / 2 for width in self.widths]
        self.round_paths = {0, 1, 2, 3}
        self.path_names = ["Hill Road westbound", "St Peter's Road", "Waroda Road east", "Waroda Road west"]
        footway = next(line for line in scene["road_lines"] if line["name"] == "Nagrana Lane")
        lane_text = game_source.split("const V1_GULLY_XZ: Array[Vector2] = [", 1)[1].split("\n]", 1)[0]
        path = np.asarray(coordinates(lane_text))
        if not np.array_equal(path, np.asarray(footway["xz"])):
            raise ValueError("The gameplay Nagrana footway differs from the mapped v1 passage.")
        self.paths.append((path, float(footway["w"]) / 2))
        self.path_half_widths.append(float(footway["w"]) / 2)
        self.path_names.append("Nagrana footway")
        self.round_paths.add(4)

        district_source = (WORLD / "ranwar_district_edges.gd").read_text(encoding="utf-8")
        for name, path, width in side_road_stubs(district_source, self.roads, include_chapel=not self.vaidya):
            if include_vaidya and name == "Bazar Road":
                # The expanded map has the public road and both rows of parcels.
                # Its inherited eight-metre stub cut back the mapped façades.
                continue
            self.paths.append((path, width / 2 + 1.35))
            self.path_half_widths.append(width / 2)
            self.path_names.append(f"{name} closure")
        for lane in [{"points": hill["eastbound"], "width_m": hill["width_m"]},
                     *hill["junction_connectors"], hill["stop_layby"]]:
            half = lane["width_m"] / 2
            self.round_paths.add(len(self.paths))
            self.paths.append((np.asarray(lane["points"]), half))
            self.path_half_widths.append(half)
        self.path_names.extend(["Hill Road eastbound", *[f"Hill Road link {lane['osm_way']}"
                                                        for lane in hill["junction_connectors"]], "BEST stop lay-by"])
        # Keep this scenic street separate from Veronica Road and the authored
        # route foundations. Its measured alignment also drives the cap plan.
        self.veronica_street = list(veronica_street_paths(scene))
        self.vaidya_path_start = len(self.paths)
        for lane in [*self.vaidya.get("roads", []), *self.vaidya.get("footways", [])]:
            half = lane["width_m"] / 2
            self.round_paths.add(len(self.paths))
            self.paths.append((np.asarray(lane["points"]), half))
            self.path_half_widths.append(half)
            self.path_names.append(f"{lane['name']} ({lane['osm_way']})")
        self.vaidya_flares = [(np.asarray(flare["center"]), flare["radius_m"])
                              for flare in self.vaidya.get("junction_flares", [])]
        self.path_min = np.asarray([np.min(path, axis=0) - radius for path, radius in self.paths])
        self.path_max = np.asarray([np.max(path, axis=0) + radius for path, radius in self.paths])

        arrival_line = next(
            line for line in (WORLD / "bandra_facilities.gd").read_text(encoding="utf-8").splitlines()
            if line.startswith("const ARRIVAL")
        )
        arrival = game_xz(coordinates(arrival_line)[0])
        center, tangent = self.nearest(arrival, self.roads[0])
        outward = np.array((-tangent[1], tangent[0]))
        shelter = center + outward * 10.35 - tangent * 3.9
        self.shelter = shelter, tangent
        cross_line = next(
            line for line in (WORLD / "bandra_landmarks.gd").read_text(encoding="utf-8").splitlines()
            if line.startswith("const WARODA_CROSS")
        )
        cross = game_xz(coordinates(cross_line)[0])
        cross_road = self.nearest(cross, self.roads[3])[0]
        cross_direction = cross - cross_road
        cross_actual = cross_road + cross_direction * (7.22 / np.linalg.norm(cross_direction))
        self.circles = [(shelter, 5.0), (cross, 2.5), (cross_actual, 2.5)]
        self.shops = [np.array(b['fp']) for b in scene['buildings'] if b['way'] in SHOPS]
        if len(self.shops) != len(SHOPS):
            raise ValueError("Required shop footprints missing from the source map.")

    @staticmethod
    def nearest(point, path):
        nearest = None
        best = math.inf
        for a, b in zip(path, path[1:]):
            direction = b - a
            length = np.linalg.norm(direction)
            t = direction / length
            hit = a + t * np.clip((point - a) @ t, 0.0, length)
            dist = np.linalg.norm(hit - point)
            if dist < best:
                best = dist
                nearest = (hit, t)
        return nearest

    @staticmethod
    def segment_mask(points, a, b, radius):
        indices = np.flatnonzero(np.all(points >= np.minimum(a, b) - radius, axis=1)
                                 & np.all(points <= np.maximum(a, b) + radius, axis=1))
        if not len(indices):
            return indices
        delta = b - a
        relative = points[indices] - a
        pos = np.clip((relative @ delta) / (delta @ delta), 0, 1)
        distance = relative - pos[:, None] * delta
        return indices[np.einsum("ij,ij->i", distance, distance) < radius * radius]

    def mask(self, points, *, include_route=True, shop_margin=1.4):
        blocked = np.zeros(len(points), dtype=bool)
        if not len(points):
            return blocked
        for ring in self.shops:
            blocked |= point_in_ring(points, ring)
            for a, b in zip(ring, np.roll(ring, -1, axis=0)):
                blocked[self.segment_mask(points, a, b, shop_margin)] = True
        if include_route:
            low, high = points.min(axis=0), points.max(axis=0)
            nearby = np.flatnonzero(((self.path_min <= high) & (self.path_max >= low)).all(axis=1))
            for index in nearby:
                path, radius = self.paths[index]
                for a, b in zip(path, path[1:]):
                    blocked[self.segment_mask(points, a, b, radius)] = True
            for center, radius in [*self.circles, *self.vaidya_flares]:
                distance = points - center
                blocked |= np.einsum("ij,ij->i", distance, distance) < radius * radius
        return blocked


class VisualClearance:
    """Exact planar subtraction at the authored travel surfaces and foreground structures."""

    def __init__(self, keep_out):
        self.areas = []
        self.rings = []
        for index, (path, _) in enumerate(keep_out.paths):
            half = keep_out.path_half_widths[index] + (0.04 if index < 4 else 0.0)
            for a, b in zip(path, path[1:]):
                self._strip(a, b, half)
            for vertex in path:
                if index not in keep_out.round_paths:
                    x, z = vertex
                    self._ring([(x - half, z - half), (x + half, z - half),
                                (x + half, z + half), (x - half, z + half)])
                else:
                    self._disc(vertex, half, 48)
        self.protect_veronica_street(keep_out.veronica_street)
        self.protect_gameplay_sites(keep_out)

    def protect_veronica_street(self, paths):
        for path, half in paths:
            for a, b in zip(path, path[1:]):
                self._strip(a, b, half)
            for vertex in path[1:-1]:
                self._disc(vertex, half, 48)

    def contains_point(self, point):
        return any(np.all(lo <= point) and np.all(point <= hi) and np.all(inward @ point >= distance)
                   for lo, hi, inward, distance in self.areas)

    def unsupported_window_faces(self, name, triangles):
        # Legacy decor is a few centimetres proud of the source wall. Check
        # its anchor so a road cut cannot leave a pane or frame in mid-air.
        offsets = {"L2_window_glass_": 0.065, "L2_frames_and_balconies_": 0.060,
                   "L2_wooden_shutters_": 0.040, "L2_facades_": 0.030}
        depth = next((d for prefix, d in offsets.items() if name.startswith(prefix)), 0.0)
        if depth == 0.0:
            return np.zeros(len(triangles), dtype=bool)
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        horizontal = normals[:, :2]
        length = np.linalg.norm(horizontal, axis=1)
        vertical = (np.abs(normals[:, 2]) < length * 0.06) & (length > 1e-6)
        anchors = triangles.mean(axis=1)[:, :2] - horizontal * (depth / np.maximum(length, 1e-6))[:, None]
        anchors[:, 1] *= -1
        unsupported = np.zeros(len(triangles), dtype=bool)
        for lo, hi, inward, distance in self.areas:
            index = np.flatnonzero(vertical & ~unsupported & np.all(lo <= anchors, axis=1)
                                   & np.all(anchors <= hi, axis=1))
            unsupported[index] = (anchors[index] @ inward.T >= distance).all(axis=1)
        return unsupported

    def protect_gameplay_sites(self, keep_out):
        center, along = keep_out.shelter
        self._strip(center - 3.15 * along, center + 3.15 * along, 1.85)
        for center, _ in keep_out.circles[1:]:
            self._disc(center, 1.15)
        for center, radius in keep_out.vaidya_flares:
            self._disc(center, radius, 48)
        for shop in keep_out.shops:
            a, b = shop.min(axis=0) - 1.3, shop.max(axis=0) + 1.3
            self._ring([(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])])

    def _ring(self, points):
        ring = np.asarray(points)
        self.rings.append(ring)
        edges = np.roll(ring, -1, axis=0) - ring
        inward = edges[:, ::-1].copy()
        inward[:, 0] *= -1
        self.areas.append((ring.min(axis=0), ring.max(axis=0), inward, np.einsum("ij,ij->i", inward, ring)))

    def _strip(self, a, b, half):
        direction = b - a
        length = np.linalg.norm(direction)
        if length <= 0:
            return
        offset = np.array((-direction[1], direction[0])) * (half / length)
        self._ring([a - offset, b - offset, b + offset, a + offset])

    def _disc(self, center, radius, sides=12):
        angles = np.linspace(0, math.tau, sides, endpoint=False)
        self._ring(center + radius * np.column_stack((np.cos(angles), np.sin(angles))))

    def candidates(self, triangles, areas=None):
        xz = triangles[:, :, PLANAR].copy()
        xz[:, :, 1] *= -1
        lo, hi = xz.min(axis=1), xz.max(axis=1)
        partial = defaultdict(list)
        removed = np.zeros(len(triangles), dtype=bool)
        if not len(triangles):
            return removed, partial
        object_min = lo.min(axis=0)
        object_max = hi.max(axis=0)
        for area in self.areas if areas is None else areas:
            minimum, maximum, inward, offset = area
            if maximum[0] < object_min[0] or minimum[0] > object_max[0] \
                    or maximum[1] < object_min[1] or minimum[1] > object_max[1]:
                continue
            selected = np.flatnonzero(~removed & (hi >= minimum).all(axis=1) & (lo <= maximum).all(axis=1))
            if not len(selected):
                continue
            distances = xz[selected] @ inward.T - offset
            entirely_inside = (distances >= 0).all(axis=(1, 2))
            removed[selected[entirely_inside]] = True
            may_intersect = ~(distances < 0).all(axis=1).any(axis=1)
            for i in selected[may_intersect & ~entirely_inside]:
                partial[i].append(area)
        return removed, {i: areas for i, areas in partial.items() if not removed[i]}

    @staticmethod
    def exterior(polygon, region):
        """Split off exterior pieces along the convex mask, preserving vertex attributes."""
        _, _, normals, offsets = region
        result = []
        for normal, offset in zip(normals, offsets):
            distances = polygon[:, 0] * normal[0] - polygon[:, 1] * normal[1] - offset
            inside = distances >= 0
            if not inside.any():
                result.append(polygon)
                break
            if inside.all():
                continue
            retained, remaining = [], []
            for i, point in enumerate(polygon):
                previous = i - 1
                if inside[i] != inside[previous]:
                    fraction = distances[previous] / (distances[previous] - distances[i])
                    cut = polygon[previous] + fraction * (point - polygon[previous])
                    retained.append(cut)
                    remaining.append(cut)
                if inside[i]:
                    remaining.append(point)
                else:
                    retained.append(point)
            if len(retained) >= 3:
                result.append(np.asarray(retained))
            if len(remaining) < 3:
                break
            polygon = np.asarray(remaining)
        return result


class PedestrianClearance(VisualClearance):
    """Trim reconstructed pavement to the same drive surfaces and parcels as the game."""

    def __init__(self, keep_out, buildings, *, reserve_sidewalks):
        self.areas = []
        self.rings = []
        for index, (path, _) in enumerate(keep_out.paths):
            if index == 4:
                continue  # The reconstructed Nagrana paving owns this passage.
            if keep_out.path_names[index] == "Bazar Road closure":
                continue  # The mapped surface replaces the wider foundation strip.
            half = keep_out.path_half_widths[index]
            if index >= keep_out.vaidya_path_start:
                # The authored extension owns both the paved carriageway and its verge.
                half += VERGE_WIDTH
            for a, b in zip(path, path[1:]):
                direction = b - a
                length = np.linalg.norm(direction)
                if length > 0:
                    overlap = direction * (0.06 / length)
                    self._strip(a - overlap, b + overlap, half)
            for x, z in path:
                if index in keep_out.round_paths:
                    self._disc(np.array((x, z)), half, 48)
                else:
                    self._ring([(x - half, z - half), (x + half, z - half),
                                (x + half, z + half), (x - half, z + half)])
        # The old asphalt must also yield to the outside of each curved Vaidya verge.
        for center, radius in keep_out.vaidya_flares:
            self._disc(center, radius + VERGE_WIDTH, 48)
        self.protect_gameplay_sites(keep_out)
        if reserve_sidewalks:
            self.protect_veronica_street(keep_out.veronica_street)
            self.reserve_hill_approaches(keep_out)
            self.reserve_hill_separator(keep_out.hill_layout)
            self.remove_waroda_sidewalk_remnants()
        for building in buildings:
            footprint = REPLACEMENT_FOOTPRINT if building["way"] == DEJA_VU_WAY else building["fp"]
            outline = [Vector((x, z, 0.0)) for x, z in footprint]
            for triangle in tessellate_polygon([outline]):
                ring = np.asarray([footprint[index] for index in triangle])
                u, v = ring[1:] - ring[0]
                area = u[0] * v[1] - u[1] * v[0]
                if abs(area) > 1e-8:
                    self._ring(ring if area > 0 else ring[::-1])

    def reserve_hill_approaches(self, keep_out):
        source = (WORLD / "phase1_world.gd").read_text(encoding="utf-8")
        dimensions = dict(re.findall(
            r"^const (SIDEWALK_WIDTH|SIDEWALK_END_GAP|V1_HILL_PRACTICE_END|V1_HILL_STOP_BEFORE|V1_HILL_STOP_AFTER) "
            r":= ([\d.]+)$", source, re.MULTILINE
        ))
        sidewalk_width = float(dimensions["SIDEWALK_WIDTH"])
        half = 7.0  # The short church-side lay-by preserves the existing stop curb and start.
        gap = float(dimensions["SIDEWALK_END_GAP"])
        hill_road = keep_out.roads[0]
        shelter, tangent = keep_out.shelter
        outward = np.array((-tangent[1], tangent[0]))
        stop = shelter - outward * 10.35 + tangent * 3.9
        start, end = min(zip(hill_road, hill_road[1:]),
                         key=lambda segment: np.linalg.norm(keep_out.nearest(stop, segment)[0] - stop))
        length = np.linalg.norm(end - start)
        at = np.linalg.norm(stop - start)
        first = max(gap, at - float(dimensions["V1_HILL_STOP_BEFORE"]))
        last = min(length - gap, at + float(dimensions["V1_HILL_STOP_AFTER"]))
        if last > first:
            along = (end - start) / length
            church_side = np.array((-along[1], along[0]))
            curb_start = start + church_side * (half + sidewalk_width / 2.0)
            self._strip(curb_start + along * (first - 0.06), curb_start + along * (last + 0.06),
                        sidewalk_width / 2.0 + 0.16)

    def reserve_hill_separator(self, hill):
        # The generated roadside paving also filled the space between the
        # paired lanes. The foundation owns this central band, including gaps.
        half = hill["median_separator_apron_width_m"] * 0.5
        east = np.asarray(hill["eastbound"])[::-1]
        west = np.asarray(hill["westbound"])[::-1]
        first, last = max(east[0, 1], west[0, 1]), min(east[-1, 1], west[-1, 1])
        stations = np.unique(np.concatenate((east[:, 1], west[:, 1], [first, last])))
        stations = stations[(stations >= first) & (stations <= last)]
        centers = (np.interp(stations, east[:, 1], east[:, 0])
                   + np.interp(stations, west[:, 1], west[:, 0])) * 0.5
        for (a, start), (b, end) in zip(zip(centers, stations), zip(centers[1:], stations[1:])):
            self._ring(((a - half, start), (a + half, start),
                        (b + half, end), (b - half, end)))

    def remove_waroda_sidewalk_remnants(self):
        # The restored Church Street junction left detached pieces of the old raised Waroda pavement.
        # These surveyed bounds clip both the paver tops and the painted kerb faces on the source slab.
        for min_x, min_z, max_x, max_z in (
            (132.410, -338.600, 133.590, -336.190),
            (143.770, -351.440, 145.600, -347.900),
            (147.200, -360.520, 149.350, -357.870),
        ):
            self._ring(((min_x, min_z), (max_x, min_z), (max_x, max_z), (min_x, max_z)))


class WallClearance(VisualClearance):
    def __init__(self, gates):
        self.areas = []
        self.rings = []
        self.render_only_areas = []
        for gate in gates:
            theta = math.radians(gate["heading_deg"])
            outward = np.array((-math.sin(theta), -math.cos(theta)))
            center = np.array((gate["x"], gate["z"]))
            center += SITE_ACCESS_INSETS.get(gate["owner"], (0.0, 0.0))
            self._strip(center - 2.45 * outward, center + 2.45 * outward, gate["width"] * 0.45)

    def replace_runs(self, path, *, preserve_collision=False):
        for a, b in zip(path, path[1:]):
            start, end = np.asarray((a, b))
            along = end - start
            cap = along * (0.006 / np.linalg.norm(along))
            # The legacy wall is 22 cm thick. Keep the adjacent old spans.
            self._strip(start - cap, end + cap, 0.12)
            if preserve_collision:
                self.render_only_areas.append(self.areas.pop())


def trim_vaidya_gate_plinth(obj, gate):
    """Meet the entrance pier with the shared garden fence's existing end cap."""
    mesh = obj.data
    if not obj.matrix_world.is_identity:
        raise ValueError("The Vaidya gate plinth is expected in world coordinates.")
    coords = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get("co", coords.ravel())
    theta = math.radians(gate["heading_deg"])
    along = np.array((math.cos(theta), -math.sin(theta)))
    outward = np.array((-math.sin(theta), -math.cos(theta)))
    position = coords[:, :2] * (1.0, -1.0) - (gate["x"], gate["z"])
    station = position @ along
    depth = position @ outward
    # The old capped box intrudes 1.19 m into the opening. Retain its cap
    # and move only those four positions to the inside edge of the steel pier.
    cap = np.isclose(station, -0.711, atol=0.02) & (np.abs(depth) < 0.16) & (coords[:, 2] < 0.36)
    if len(np.unique(coords[cap], axis=0)) != 4:
        raise ValueError("The inherited Vaidya gate plinth end differs from the surveyed mesh.")
    coords[cap, :2] += (-0.5 * gate["width"] - station[cap, None]) * along * (1.0, -1.0)
    mesh.vertices.foreach_set("co", coords.ravel())
    mesh.update()


def world_geometry(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", coords)
    transform = np.asarray(obj.matrix_world, dtype=np.float32)
    coords = coords.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3]
    corner_vertex = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", corner_vertex)
    triangles = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("loops", triangles)
    triangles = triangles.reshape(-1, 3)
    if np.linalg.det(transform[:3, :3]) < 0:
        triangles[:, [1, 2]] = triangles[:, [2, 1]]
    return coords, corner_vertex, triangles, transform


def source_section(obj):
    collections = {c.name for c in obj.users_collection}
    name = obj.name
    if INSET_ST_PETERS and (name == KIT_SIGNALS or name.startswith(("L3_signal_", "L3_lamp_", "lamp_"))):
        return None
    if obj.get("st_paul_boundary"):
        return "architecture"
    if obj.get("vaidya_section"):
        return obj["vaidya_section"]
    if obj.get("bandra_section"):
        return obj["bandra_section"]
    if obj.get("village_section"):
        return obj["village_section"]
    if obj.get("ranwar_square_section"):
        return obj["ranwar_square_section"]
    if obj.get("osm_way") in SHOPS or any(name.startswith(f"L3_tank_{way}_") for way in SHOPS):
        return None
    if INSET_ST_PETERS and any(name.startswith(f"L3_tank_{way}_") for way in UNSUPPORTED_TANK_ROOFS):
        return None
    if INSET_ST_PETERS and name.startswith("open_25_pitch_"):
        return None
    if name in {ASTRO_TURF, CARMEL_COURT, ST_ROQUE_APRONS, ROYAL_MANOR_PAVEMENT}:
        return "ground"
    if name == "grass_lawn_study" or collections & {"Trees", "L3_Trees", "L4_People", "L4_Vehicles"}:
        return None
    if name.startswith(("L3_kitflora_", "L3_site_tree_", "L4_")):
        return None
    if obj.get("lod") == 1:
        return "far"
    if obj.get("lod") == 0:
        return "near"
    if collections & {"Ground", "Grass", "Streets", "L1_RoadDetail", "L1_Site", "L1_Markings"}:
        return "ground"
    if name.startswith(("V1_tree_", "L3_tree_")):
        return "vegetation"
    if name == KIT_SIGNALS or collections & {"L3_Props", "L3_StPetersSite", "L3_StreetLights", "StreetLights"}:
        return "props"
    return "architecture"


def fixture_assignment(obj, centers, transform):
    """Keep each complete street fixture or tree in the tile at its base."""
    if obj.name.startswith((*FIXTURE_PREFIXES, "V1_tree_")):
        return np.array(((transform[0, 3], -transform[1, 3]),)), np.zeros(len(centers), dtype=int)
    if obj.name == KIT_SIGNALS:
        kits = json.loads((GREYBOX / "kits.json").read_text(encoding="utf-8"))
        group = next(group for group in kits["groups"] if group["name"] == "traffic_signals")
        bases = np.asarray([(pole["a"][0], pole["a"][2]) for pole in group["prims"] if pole["p"] == "beam"])
        distance = np.linalg.norm(centers[:, None] - bases[None], axis=2)
        if (distance.min(axis=1) > 0.55).any():
            raise ValueError("The traffic signal mesh differs from its authored pole placements.")
        return bases, distance.argmin(axis=1)
    return None


def is_waroda_school_service_gate(obj):
    return obj.get("gate_kind") == "service_gate" and obj.get("enclosure") == "St. Stanislaus High School"


def collision_source(obj):
    name = obj.name
    if name == "L2_gate_kit_vaidya_ground_leaves":
        return False
    return bool(
        obj.get("bandra_collision")
        or obj.get("bank_frontage") or obj.get("vaidya_collision") or obj.get("ranwar_square_collision") or obj.get("carmel_collision") or obj.get("osm_way")
        or name in {"L2_gate_walls", "boundary_walls_and_fences", "L2_st_andrews_gate", CARMEL_WALL}
        or name == SOMNATH_WAYSIDE_CROSS
        or is_waroda_school_service_gate(obj)
        or name.startswith("L2_gate_")
        or name.startswith(SOLID_STREET_PROPS)
        or INSET_ST_PETERS and name.startswith("kit_st_peters_frontage_")
        or name.startswith(("L3_site_fence_", "kit_st_andrews_church_", "kit_st_peters_church_",
                            "kit_st_peters_hall_", "kit_st_andrews_gate_and_wall_", "L2_kit_vaidya_ground_wall"))
        or "wall" in name and name.startswith(("kit_", "L2_kit_"))
    )


def entrance_step_faces(triangles):
    """Identify stock entrance treads, sides and risers in the legacy sill mesh."""
    heights = triangles[:, :, 2]
    tops = heights.max(axis=1)
    # L2 facade steps all start at grade and end at one of these tread heights.
    step_tops = np.isclose(tops[:, None], (0.15, 0.16, 0.30, 0.45), atol=1e-5).any(axis=1)
    return step_tops & (np.isclose(heights, 0.0, atol=1e-5)
                        | np.isclose(heights, tops[:, None], atol=1e-5)).all(axis=1)


def add_fragments(partial, triangles, faces, tile_indices, uv, normals, names, section, batches,
                  seal_step_cuts=False):
    groups = defaultdict(list)
    source_retained = 0
    for index, regions in partial.items():
        face = faces[index]
        vertices = triangles[index]
        if uv is not None:
            vertices = np.column_stack((vertices, uv[face], normals[face]))
        pieces = [vertices]
        for region in regions:
            pieces = [piece for polygon in pieces for piece in VisualClearance.exterior(polygon, region)]
        available = False
        tile = tuple(map(int, tile_indices[index]))
        for polygon in pieces:
            for edge in range(1, len(polygon) - 1):
                tri = polygon[[0, edge, edge + 1]]
                if np.linalg.norm(np.cross(tri[1, :3] - tri[0, :3], tri[2, :3] - tri[0, :3])) > 1e-6:
                    name = names[index] if uv is not None else None
                    groups[tile].append((tri, name))
                    available = True
            if seal_step_cuts and np.ptp(vertices[:, 2]) < 1e-5:
                groups[tile].extend((cap, None) for cap in step_cut_faces(vertices, polygon, regions))
        source_retained += int(available)

    count = 0
    for key, group in groups.items():
        arrays, materials = zip(*group)
        vertices = np.concatenate(arrays)
        indices = np.arange(len(vertices), dtype=np.int32)
        batch = batches[(*key, section)]
        if uv is None:
            batch.add(vertices, indices, indices.reshape(-1, 3), None, None, None)
        else:
            norm = vertices[:, 5:8]
            norm /= np.maximum(np.linalg.norm(norm, axis=1, keepdims=True), 1e-9)
            batch.add(vertices[:, :3], indices, indices.reshape(-1, 3), vertices[:, 3:5], norm, materials)
        count += len(materials)
    return source_retained, count


def step_cut_faces(original, fragment, clearances):
    """Seal the new vertical boundary of a tread cut to clear a street."""
    corners = original[:, :2]
    original_edges = np.roll(corners, -1, axis=0) - corners
    lengths = np.linalg.norm(original_edges, axis=1)
    for start, end in zip(fragment, np.roll(fragment, -1, axis=0), strict=True):
        edge = end[:2] - start[:2]
        length = np.linalg.norm(edge)
        if length < 1e-5:
            continue
        endpoints = np.stack((start[:2], end[:2])) - corners[:, None]
        offsets = np.abs(original_edges[:, 0, None] * endpoints[:, :, 1]
                         - original_edges[:, 1, None] * endpoints[:, :, 0])
        if np.any((offsets <= lengths[:, None] * 1e-5).all(axis=1)):
            continue
        outward = np.array((edge[1], -edge[0])) / length
        probe = ((start[:2] + end[:2]) * 0.5 + outward * 0.001) * (1, -1)
        if not any((probe @ inward.T >= offset).all() for _, _, inward, offset in clearances):
            continue
        low_start = (start[0], start[1], 0.0)
        low_end = (end[0], end[1], 0.0)
        yield np.asarray((start, low_start, low_end))
        yield np.asarray((start, low_end, end))


def add_low_fixture_faces(candidates, triangles, tile_indices, max_height, batches):
    """Clip solid bark and pole surfaces at pedestrian height to leave crowns and lamps clear."""
    groups = defaultdict(list)
    for index in np.flatnonzero(candidates & (triangles[:, :, 2].min(axis=1) < max_height)):
        triangle = triangles[index]
        tile = tuple(map(int, tile_indices[index]))
        if np.all(triangle[:, 2] <= max_height):
            groups[tile].append(triangle)
            continue
        polygon = []
        for start, end in zip(triangle, np.roll(triangle, -1, axis=0), strict=True):
            if start[2] <= max_height:
                polygon.append(start)
            if (start[2] < max_height < end[2]) or (end[2] < max_height < start[2]):
                polygon.append(start + ((max_height - start[2]) / (end[2] - start[2])) * (end - start))
        for edge in range(1, len(polygon) - 1):
            groups[tile].append((polygon[0], polygon[edge], polygon[edge + 1]))
    for key, faces in groups.items():
        vertices = np.reshape(faces, (-1, 3))
        indices = np.arange(len(vertices), dtype=np.int32)
        batches[(*key, "collision")].add(vertices, indices, indices.reshape(-1, 3), None, None, None)


@dataclass
class Batch:
    vertices: list = field(default_factory=list)
    faces: list = field(default_factory=list)
    normals: list = field(default_factory=list)
    uvs: list = field(default_factory=list)
    material_ids: list = field(default_factory=list)
    materials: dict = field(default_factory=dict)
    cursor: int = 0

    def add(self, coords, corners, faces, uv, norms, material_names):
        source_vertices, target_faces = np.unique(corners[faces], return_inverse=True)
        self.vertices.append(coords[source_vertices])
        self.faces.append(target_faces.reshape(-1, 3) + self.cursor)
        self.cursor += len(source_vertices)
        if uv is not None:
            self.uvs.append(uv[faces].reshape(-1, 2))
            self.normals.append(norms[faces].reshape(-1, 3))
            self.material_ids.append(np.asarray(
                [self.materials.setdefault(str(name), len(self.materials)) for name in material_names],
                dtype=np.int32,
            ))

    def build(self, name, origin):
        vertices = np.concatenate(self.vertices) - origin
        faces = np.concatenate(self.faces)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices.tolist(), [], faces.tolist())
        if self.materials:
            for material in self.materials:
                mesh.materials.append(bpy.data.materials[material])
            mesh.polygons.foreach_set("material_index", np.concatenate(self.material_ids))
            mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
            texcoords = mesh.uv_layers.new(name="UVMap")
            texcoords.data.foreach_set("uv", np.concatenate(self.uvs).ravel())
            mesh.normals_split_custom_set(np.concatenate(self.normals).tolist())
        mesh.update()
        return mesh, len(faces)


def collect_mesh(obj, section, bounds, keep_out, clearance, gate_clearances, ground_clearances,
                 batches, omitted, accounting, entry_rework=None, entry_trim=None, context_mask=None):
    mesh = obj.data
    coords, corners, faces, transform = world_geometry(obj)
    if LANDMARK_LAYOUT:
        revise_hall_geometry(obj.name, coords, LANDMARK_LAYOUT)
    if not len(faces):
        return
    inset = None
    for prefix, offset in SITE_INSETS.items():
        if obj.name.startswith(prefix):
            inset = offset
            coords += np.asarray((offset[0], -offset[1], 0.0), dtype=np.float32)
            break
    triangles = coords[corners[faces]]
    mosque_removed = None
    if INSET_ST_PETERS:
        mosque_removed = mosque_frontage_mask(obj.name, triangles)
        if fit_bazar_frontage(obj.name, coords):
            triangles = coords[corners[faces]]
    centroid = triangles.mean(axis=1)
    xz = centroid[:, PLANAR].copy()
    xz[:, 1] *= -1
    planted_tree = obj.name.startswith("V1_tree_")
    fixture = fixture_assignment(obj, xz, transform) if section == "props" or planted_tree else None
    tile_position = np.clip(fixture[0][fixture[1]] if fixture else xz, bounds[:2], bounds[2:])
    tile_indices = np.floor(tile_position / SIZE).astype(int)

    if obj.name == "ground" or obj.get("bandra_section"):
        kept = np.ones(len(faces), dtype=bool)
    elif planted_tree:
        # Branches above roadway clearance can shade the road. Discard the
        # whole tree if a low branch fails rather than detaching its canopy.
        low = triangles[:, :, 2].min(axis=1) < 4.5
        ground_samples = triangles[low][:, :, PLANAR].copy().reshape(-1, 2)
        ground_samples[:, 1] *= -1
        blocked = (keep_out.mask(xz[low]).any() or keep_out.mask(ground_samples).any())
        kept = np.full(len(faces), not blocked, dtype=bool)
    else:
        # Sample triangle centroids as well as all vertices near gameplay assets.
        # Keep overhead props and facade elements above the walking clearance.
        vertices_xz = triangles[:, :, PLANAR].copy()
        vertices_xz[:, :, 1] *= -1
        inside = keep_out.mask(xz)
        if section in {"architecture", "props", "ground"}:
            inside |= keep_out.mask(vertices_xz.reshape(-1, 2)).reshape(-1, 3).any(axis=1)
        under_ceiling = triangles[:, :, 2].min(axis=1) < 4.5
        if section in {"near", "far", "props"}:
            inside = (inside & under_ceiling) | keep_out.mask(xz, include_route=False)
        if fixture:
            # A clipped support leaves a head suspended. Keep an assembly
            # whole and assign all of its parts to the tile at the pole.
            groups = fixture[1]
            inside = np.isin(groups, np.unique(groups[inside]))
        if section == "props" and obj.name == "L3_tarp_1421889468":
            # Bharmal House loses the roof below its retained upper tarp.
            inside[:] = inside.any()
        kept = ~inside
    previous_loss = len(faces) - int(np.count_nonzero(kept))
    if inset is not None:
        old_center = xz - np.asarray(inset)
        old_vertices = vertices_xz - np.asarray(inset)
        old_mask = keep_out.mask(old_center) | keep_out.mask(old_vertices.reshape(-1, 2)).reshape(-1, 3).any(axis=1)
        previous_loss = int(np.count_nonzero(old_mask))
    obsolete = np.zeros(len(faces), dtype=bool)
    if section in {"near", "far"} and obj.name.startswith("L2_"):
        facade_vertices = triangles[:, :, PLANAR].copy()
        facade_vertices[:, :, 1] *= -1
        obsolete = obsolete_facade_mask(facade_vertices)
        if clearance is not None:
            obsolete |= clearance.unsupported_window_faces(obj.name, triangles)
        if LANDMARK_LAYOUT:
            obsolete |= school_facade_mask(facade_vertices, triangles[:, :, 2], LANDMARK_LAYOUT)
            for facade_mask in (hill113_facade_mask, old_street_facade_mask, chapel_facade_mask,
                                waroda_junction_facade_mask, anzar_facade_mask, aryan_facade_mask, village_facade_mask,
                                village_mural_facade_mask, mural_sites_facade_mask,
                                square_cottage_facade_mask, hearsch_facade_mask, east_retail_facade_mask,
                                royal_manor_facade_mask, scarlett_stock_facade_mask,
                                annie_facade_mask, chapel_hip_mask, chapel_west_mask, olpers_facade_mask,
                                junction_shop_facade_mask, bazar_131_laxmi_mask, bazar_131_variety_mask):
                obsolete |= facade_mask(facade_vertices, triangles[:, :, 2])
            if context_mask is not None:
                obsolete |= context_mask(facade_vertices, triangles[:, :, 2])
                obsolete |= bazar_shop_facade_mask(mesh, facade_vertices, triangles[:, :, 2])
            if obj.name.startswith("L2_sills_and_chajjas"):
                # These stock awnings project farther than the old wall-dressing masks.
                for ring, lower, upper, projection in PHOTO_FRONTAGE_CANOPIES:
                    start, width, along, outward = next(frontage_edges(ring))
                    relative = facade_vertices - start
                    station, depth = relative @ along, relative @ outward
                    height = triangles[:, :, 2]
                    obsolete |= ((station.min(axis=1) >= 0.07) & (station.max(axis=1) <= width - 0.07)
                                 & (depth.min(axis=1) >= -0.01) & (depth.max(axis=1) <= projection)
                                 & (height.min(axis=1) >= lower) & (height.max(axis=1) <= upper))
    if INSET_ST_PETERS and obj.name == "grass_turf_osm":
        # Keep the site's other grass. The separately bounded pitch owns the
        # synthetic-turf faces that were baked into this mixed source mesh.
        slots = {index for index, slot in enumerate(obj.material_slots)
                 if slot.material and slot.material.name == SYNTHETIC_TURF}
        obsolete |= np.asarray([mesh.polygons[t.polygon_index].material_index in slots for t in mesh.loop_triangles])
    collision_kept = kept.copy() if collision_source(obj) else np.zeros(len(faces), dtype=bool)
    partial = {}
    collision_partial = {}
    wholly_inside = np.zeros(len(faces), dtype=bool)
    paving_clearance = ground_clearances.get(obj.name)
    if paving_clearance is None and section == "ground" and obj.name.startswith("open_"):
        paving_clearance = ground_clearances.get("open_")
    if obj.get("bandra_section") and not obj.get("clip_to_frontage"):
        # This layer is laid out and checked against the junction's own lanes.
        render_kept = np.zeros(len(faces), dtype=bool) if section == "collision" else np.ones(len(faces), dtype=bool)
        # Mapped wall and building bodies are solid by default. A layer may
        # explicitly turn collision off for a detail or supply its own proxy.
        solid = obj.get("bandra_collision", section == "architecture" and bool(obj.get("osm_way")))
        collision_kept = np.full(len(faces), bool(solid), dtype=bool)
    elif obj.get("st_paul_boundary"):
        render_kept = np.ones(len(faces), dtype=bool)
        collision_kept = render_kept.copy() if obj["st_paul_boundary"] == "solid" else np.zeros(len(faces), dtype=bool)
    elif obj.get("vaidya_section") and not planted_tree:
        # The extension planner positions its own surfaces and parcel boundaries.
        render_kept = np.ones(len(faces), dtype=bool)
        collision_kept = render_kept.copy() if obj.get("vaidya_collision") else np.zeros(len(faces), dtype=bool)
    elif section == "architecture" and obj.get("east_retail_way") == MISU_WAY:
        # The facing stays inside the Blue Nile cap's visual road margin.
        # The established wall still provides the site's collision.
        render_kept = np.ones(len(faces), dtype=bool)
    elif section == "architecture" and obj.name.startswith("V1_RoadEdge_"):
        render_kept = np.ones(len(faces), dtype=bool)
        collision_kept = render_kept.copy()
    elif paving_clearance is not None:
        wholly_inside, partial = paving_clearance.candidates(triangles)
        partial = {face: masks for face, masks in partial.items() if not obsolete[face]}
        render_kept = ~wholly_inside & ~obsolete
        render_kept[list(partial)] = False
        if obj.name in {"footways", "sidewalks"}:
            collision_kept = render_kept.copy()
            collision_partial = partial
    elif clearance is not None and section in {"architecture", "near", "far"}:
        openings = next((gate for prefix, gate in gate_clearances.items() if obj.name.startswith(prefix)), None)
        if openings is None:
            wholly_inside, partial = clearance.candidates(triangles)
        else:
            wholly_inside, partial = clearance.candidates(
                triangles, clearance.areas + openings.areas + openings.render_only_areas
            )
            collision_removed, collision_partial = openings.candidates(triangles)
            collision_partial = {i: areas for i, areas in collision_partial.items() if collision_kept[i]}
            collision_kept &= ~collision_removed
            collision_kept[list(collision_partial)] = False
        overhang_height = obj.get("frontage_overhang_clearance_m")
        if overhang_height is not None:
            above_travel = triangles[:, :, 2].min(axis=1) >= float(overhang_height)
            wholly_inside &= ~above_travel
            partial = {face: masks for face, masks in partial.items() if not above_travel[face]}
        partial = {face: masks for face, masks in partial.items() if not obsolete[face]}
        render_kept = ~wholly_inside & ~obsolete
        render_kept[list(partial)] = False
        if obj.name in {"L2_gate_walls", "boundary_walls_and_fences", "L2_st_andrews_gate"} or (
            obj.name.startswith("L2_gate_") and obj.name != "L2_gate_kit_vaidya_ground_leaves"
        ):
            # Phase 3 Fix #4: Broad route KeepOut dropped visible boundary walls & gates from collision!
            # Keep exact 1:1 collision on every visible rendered wall/gate face (open gate_clearances
            # apertures are already cut out of render_kept, while preserve_collision walls keep theirs).
            collision_kept |= render_kept
            for face, masks in partial.items():
                if face not in collision_partial:
                    collision_partial[face] = masks
        if (section == "architecture" and obj.get("osm_way") and re.match(r"^T\d+_\d+", obj.name)
                or obj.get("clip_to_frontage") and obj.get("bandra_collision")
                or is_waroda_school_service_gate(obj)):
            collision_kept = render_kept.copy()
            collision_partial = partial
    else:
        render_kept = kept & ~obsolete
    if obj.name.startswith("L2_sills_and_chajjas_"):
        # Keep collision on the exact retained tread and riser, including any
        # fragments left by road clearance. The same mesh also carries awnings.
        step_faces = entrance_step_faces(triangles)
        collision_kept |= render_kept & step_faces
        collision_partial.update({face: masks for face, masks in partial.items() if step_faces[face]})
    if section == "collision" or obj.get("east_retail_collision_only"):
        render_kept[:] = False
        partial.clear()
    if mosque_removed is not None:
        render_kept &= ~mosque_removed
        collision_kept &= ~mosque_removed
        partial = {face: regions for face, regions in partial.items() if not mosque_removed[face]}
        collision_partial = {face: regions for face, regions in collision_partial.items() if not mosque_removed[face]}
    if not (render_kept.any() or collision_kept.any() or partial or collision_partial):
        omitted[section] += len(faces)
        if previous_loss or wholly_inside.any():
            accounting.append({"name": obj.name, "section": section, "source_triangles": len(faces),
                               "prior_removed": previous_loss, "source_triangles_retained": 0, "fragments": 0})
        return

    uv = np.zeros((len(mesh.loops), 2), dtype=np.float32)
    if mesh.uv_layers.active:
        mesh.uv_layers.active.data.foreach_get("uv", uv.ravel())
    normals = np.empty((len(mesh.loops), 3), dtype=np.float32)
    mesh.corner_normals.foreach_get("vector", normals.ravel())
    normals = normals @ np.linalg.inv(transform[:3, :3])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
    default = bpy.data.materials.get("V1_Default") or bpy.data.materials.new("V1_Default")
    material_slots = [slot.material.name if slot.material else default.name for slot in obj.material_slots] or [default.name]
    if INSET_ST_PETERS and section == "architecture":
        for way in (792086687, 792086694):
            if obj.name.startswith((f"T2_{way}", f"V1_RoadEdge_{way}")):
                paint = bazar_frontage_material(way).name
                material_slots = [paint if name.startswith("mat_L2_wall_") else name for name in material_slots]
    material_slots = np.asarray(material_slots)
    poly_ids = np.empty(len(faces), dtype=np.int32)
    mesh.loop_triangles.foreach_get("polygon_index", poly_ids)
    polygon_materials = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("material_index", polygon_materials)
    names = material_slots[np.minimum(polygon_materials[poly_ids], len(material_slots) - 1)]
    if INSET_ST_PETERS:
        remove_hill_photo_stock(obj, section, triangles, names, render_kept, collision_kept, partial,
                                collision_partial, hill_photo_masks())
    if INSET_ST_PETERS and section in {"near", "far"} and obj.name.startswith(("L2_", "V1_Bandra")):
        candidate_slots = [name for name in material_slots if replaces_stock_finish(name)]
        candidates = np.flatnonzero(np.isin(names, candidate_slots) & (xz[:, 0] < 18.0) & (xz[:, 0] > 0.0)
                                    & (xz[:, 1] > -498.0) & (xz[:, 1] < -468.0))
        if len(candidates):
            local = triangles[candidates][:, :, PLANAR].copy()
            local[:, :, 1] *= -1
            retired = candidates[hill_crossing_facade_mask(local, triangles[candidates, :, 2])]
            render_kept[retired] = False
            for face in retired:
                partial.pop(face, None)
    if entry_rework is not None and section == "near":
        names = entry_rework.replace_faces(triangles, poly_ids, names, render_kept)
        if context_mask is not None and obj.name.startswith("L2_"):
            names = finish_door_trim(facade_vertices, triangles[:, :, 2], names)
    if entry_trim is not None and obj.name.startswith(("V1_BandraFacadeKits", "V1_BandraAlleyMicroDetails")):
        skirting = np.isin(names, ("mat_V1_mat_bandra_plinth_dark", "mat_V1_mat_alley_moss_skirt"))
        visible = render_kept.copy()
        visible[list(partial)] = True
        candidates = np.flatnonzero(visible & skirting)
        removed, clipped = entry_trim.candidates(triangles[candidates])
        render_kept[candidates[removed]] = False
        for face in candidates[removed]:
            partial.pop(face, None)
        for index, masks in clipped.items():
            face = candidates[index]
            render_kept[face] = False
            partial.setdefault(face, []).extend(masks)

    if planted_tree:
        add_low_fixture_faces(render_kept & np.isin(names, TRUNK_MATERIALS), triangles, tile_indices,
                              transform[2, 3] + 2.45, batches)
    elif obj.name.startswith(FIXTURE_PREFIXES) or obj.name == KIT_SIGNALS:
        # The same complete assembly check controls the visible mesh and its solid base.
        add_low_fixture_faces(render_kept, triangles, tile_indices, transform[2, 3] + 2.45, batches)
    elif obj.name.startswith("L3_pots_"):
        pot_parts = np.asarray(["leaf" not in name and "bloom" not in name for name in names])
        add_low_fixture_faces(render_kept & pot_parts, triangles, tile_indices, transform[2, 3] + 0.45, batches)

    if INSET_ST_PETERS and obj.name == "sidewalks":
        # Keep each painted curb face in the existing stripe phase and unwrap its full vertical surface.
        curb_loops = np.unique(faces[names == CURB_MATERIAL])
        uv[curb_loops, 1] *= CURB_REPEAT / CURB_HEIGHT

    render_coords = coords
    if INSET_ST_PETERS and obj.name == "V1_RoadEdge_255363746":
        render_coords = coords.copy()
        render_coords[:, 0] += balaji_wall_setback(coords[:, :2] * (1.0, -1.0), coords[:, 2])
    for tile in np.unique(tile_indices[render_kept | collision_kept], axis=0):
        in_tile = np.all(tile_indices == tile, axis=1)
        visible = render_kept & in_tile
        solid = collision_kept & in_tile
        key = tuple(map(int, tile))
        if visible.any():
            batches[(*key, section)].add(render_coords, corners, faces[visible], uv, normals, names[visible])
        if solid.any():
            batches[(*key, "collision")].add(coords, corners, faces[solid], None, None, None)

    fragment_source_retained, fragments = add_fragments(partial, triangles, faces, tile_indices, uv, normals, names, section, batches)
    add_fragments(collision_partial, triangles, faces, tile_indices, None, None, None, "collision", batches,
                  seal_step_cuts=obj.name.startswith("L2_sills_and_chajjas_"))
    originals_retained = int(np.count_nonzero(render_kept)) + fragment_source_retained
    omitted[section] += len(faces) - originals_retained
    if previous_loss or partial or wholly_inside.any() or inset is not None:
        record = {"name": obj.name, "section": section, "source_triangles": len(faces),
                  "prior_removed": previous_loss, "source_triangles_retained": originals_retained,
                  "fragments": fragments}
        if inset is not None:
            record["site_inset_xz"] = inset
        accounting.append(record)


def replace_reference_frontages(originals, collection):
    ways = (HILL113_WAYS | {ANZAR_WAY, ARYAN_WAY} | OLD_STREET_WAYS | CHAPEL_WAYS | WARODA_JUNCTION_WAYS
            | VILLAGE_WAYS | SQUARE_COTTAGE_WAYS | {HEARSCH_WAY, ROYAL_MANOR_WAY, SCARLETT_WAY}
            | PHOTO_FRONTAGE_WAYS | JUNCTION_REPLACEMENT_WAYS)
    prefixes = tuple(prefix for way in sorted(ways)
                     for prefix in (f"L3_tank_{way}_", f"V1_RoadEdge_{way}_"))
    # The Chapel market corner uses the existing road-fit wall along its cut edge.
    junction_caps = {f"V1_RoadEdge_{way}" for way in JUNCTION_REPLACEMENT_WAYS}
    retained = [obj for obj in originals
                if obj.name in junction_caps or (obj.get("osm_way") not in ways and not obj.name.startswith(prefixes))]
    for build in (build_hill113, build_old_street, build_chapel_frontages, build_waroda_junction,
                  build_anzar, build_aryan, build_village_frontage, build_square_cottage, build_scarlett_heritage,
                  build_hearsch_frontage, build_east_retail, build_annie_villa, build_chapel_hip, build_chapel_west):
        retained.extend(build(collection))
    return retained


def roadside_light_sites(scene, keep_out, outline, access):
    references = json.loads((GREYBOX / "street-lights.json").read_text(encoding="utf-8"))
    walls = [np.asarray(building["fp"]) for building in scene["buildings"]]
    outline = np.asarray(outline)
    play_paths = [(path, half) for (path, _), half in zip(keep_out.paths, keep_out.path_half_widths, strict=True)]
    veronica_lanes = [(a, b, half + 0.23) for path, half in keep_out.veronica_street for a, b in zip(path, path[1:])]
    lanes = ([(a, b, half + 0.23) for path, half in play_paths for a, b in zip(path, path[1:])] + veronica_lanes)
    entrances = np.asarray([(door["x"], door["z"]) for door in access]).reshape(-1, 2)
    pavements = np.asarray(scene["roads"]["sidewalk"])
    pavement_min, pavement_max = pavements.min(axis=1), pavements.max(axis=1)
    sites = []

    def near_wall(point):
        return any(point_in_ring(point, ring).item()
                   or any(len(KeepOut.segment_mask(point, a, b, 0.34))
                          for a, b in zip(ring, np.roll(ring, -1, axis=0))) for ring in walls
                   if np.all(point[0] >= ring.min(axis=0) - 0.34) and np.all(point[0] <= ring.max(axis=0) + 0.34))

    for item in references["lights"]:
        if item["kind"] != "pole" or item["street"].startswith("("):
            continue
        point = np.asarray([item["xz"]])
        if not point_in_ring(point, outline).item() or keep_out.mask(point).item():
            continue
        if any(len(KeepOut.segment_mask(point, a, b, clearance)) for a, b, clearance in veronica_lanes):
            continue
        if any(np.linalg.norm(point[0] - prior["xz"]) < 26.0 for prior in sites):
            continue
        if near_wall(point):
            continue
        sites.append({key: item[key] for key in ("xz", "arm_dir", "street")})

    # Fill the internal street gaps left by the district-wide pole spacing and the broad road reserve.
    # Test each pole against the mapped pavement, exact active lane widths and entrance clearance.
    for item in references["lights"]:
        street = item["street"]
        if item["kind"] != "pole" or item["hw"] not in {"residential", "tertiary", "living_street"}:
            continue
        street = "Local lane" if street.startswith("(") else street
        origin = np.asarray(item["xz"])
        aim = np.asarray(item["arm_dir"])
        along = np.array((-aim[1], aim[0]))
        for lateral, slide in ((0, 0), (0.35, 0), (-0.35, 0), (0.35, 2.0), (0.35, -2.0),
                               (0.65, 0), (0.65, 3.5), (0.65, -3.5)):
            location = origin - lateral * aim + slide * along
            point = location.reshape(1, 2)
            if any(np.linalg.norm(location - prior["xz"]) < (25.0 if street == prior["street"] else 12.0)
                   for prior in sites):
                continue
            if not point_in_ring(point, outline).item() or keep_out.mask(point, include_route=False).item():
                continue
            if any(len(KeepOut.segment_mask(point, a, b, clearance)) for a, b, clearance in lanes):
                continue
            if np.any(np.linalg.norm(entrances - location, axis=1) < 1.65) or near_wall(point):
                continue
            nearby = ((location >= pavement_min) & (location <= pavement_max)).all(axis=1)
            if not any(point_in_ring(point, triangle).item() for triangle in pavements[nearby]):
                continue
            sites.append({"xz": location.round(3).tolist(), "arm_dir": item["arm_dir"], "street": street})
            break
    return sites


def main():
    from ranwar_v1_trees import roadside_trees

    source_glb = LAYERS / "out" / "ranwar-L5.glb"
    source_blend = LAYERS / "out" / "ranwar-L5.blend"
    if source_glb.is_file():
        with source_glb.open("rb") as stream:
            actual_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual_hash != SOURCE_HASH:
            raise ValueError("L5 GLB identity differs from the reviewed source.")
    else:
        with source_blend.open("rb") as stream:
            blend_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        if blend_hash != SOURCE_BLEND_HASH:
            raise ValueError("L5 BLEND identity differs from the reviewed source.")
        actual_hash = SOURCE_HASH
    bpy.ops.wm.open_mainfile(filepath=str(source_blend))
    active_scene = bpy.context.scene
    if INSET_ST_PETERS:
        weather_painted_curbs()
    access = json.loads(active_scene["access_points"])
    if len(access) != 602:
        raise ValueError("L5 access records differ from the reviewed model.")
    if INSET_ST_PETERS:
        access = with_reviewed_shop_access(access)
        main_playground_gate = next(point for point in access if point["owner"] == "vaidya_ground")
        trim_vaidya_gate_plinth(active_scene.objects["L2_kit_vaidya_ground_wall"], main_playground_gate)
    scene = json.loads((GREYBOX / "scene.json").read_text(encoding="utf-8"))
    source_bounds = np.asarray(scene["bounds_xz"])
    bounds = source_bounds.copy()
    keep_out = KeepOut(scene)
    playable_outline = []
    if keep_out.vaidya:
        west_x, north_z, east_x, south_z = source_bounds.tolist()
        east_boundary = keep_out.vaidya["east_boundary"]
        playable_outline = [[west_x, north_z], [east_x, north_z], *east_boundary,
                            [east_x, south_z], [west_x, south_z]]
        bounds[2] = max(x for x, _ in east_boundary)
    visual_clearance = VisualClearance(keep_out) if REPAIR_VISIBILITY else None
    gate_clearances = {}
    ground_clearances = {}
    if INSET_ST_PETERS:
        scenery_clearance = PedestrianClearance(keep_out, scene["buildings"], reserve_sidewalks=False)
        road_clearance = PedestrianClearance(keep_out, scene["buildings"], reserve_sidewalks=False)
        sidewalk_clearance = PedestrianClearance(keep_out, scene["buildings"], reserve_sidewalks=True)
        road_clearance._ring(somnath_lane_fit(scene)["old_surface"])
        surface_road_clips = json.loads(SURFACE_ROAD_CLIPS.read_text(encoding="utf-8"))
        for mode, clearance in (("road", road_clearance), ("sidewalk", sidewalk_clearance)):
            for triangle in surface_road_clips[mode]:
                clearance._ring(triangle)
        st_roque_plan = surface_road_clips["st_roque"]
        marking_clearance = apply_st_roque_clips(road_clearance, sidewalk_clearance, st_roque_plan)
        ground_clearances = {
            "footways": scenery_clearance,
            "open_": scenery_clearance,
            "sidewalks": sidewalk_clearance,
            "carriageway": road_clearance,
            "L1_road_markings": marking_clearance,
            "L1_asphalt_patches": road_clearance,
            "L1_manhole_covers": road_clearance,
            ASTRO_TURF: scenery_clearance,
            CARMEL_COURT: scenery_clearance,
        }
        gates = {point["owner"]: point for point in access if point["kind"].endswith("_gate")}
        gate_clearances = {"L2_gate_walls": WallClearance([gates["st_peters_frontage"]]),
                           "kit_st_peters_frontage_": WallClearance([gates["511068768"]])}
        # Clip only the old wall crossing the BEST canopy. The new returns seal both cut ends.
        shelter_wall_ends = np.asarray((PETERS_SHELTER_RECESS[0], PETERS_SHELTER_RECESS[-1]))
        gate_clearances["kit_st_peters_frontage_"]._strip(*shelter_wall_ends, 0.32)
        # The inferred apron wing crosses the public road on the aerial plan.
        # Trim the plinth, railing and decorative lattice to the roadway edge.
        chimbai = WallClearance([])
        chimbai._strip(*np.asarray(CHIMBAI_GATE_APPROACH), CHIMBAI_GATE_HALF_WIDTH)
        gate_clearances.update({prefix: chimbai for prefix in (
            "kit_st_andrews_gate_and_wall_redwall", "kit_st_andrews_gate_and_wall_iron", "L2_st_andrews_gate",
        )})
        gate_clearances["L2_gate_walls"].replace_runs(LEGACY_ST_PETERS_ARRIVAL_WALL)
        gate_clearances["L2_gate_walls"].replace_runs(LEGACY_ST_PAUL_OVERLAP)
        from bandra_realism_kit import ST_STANISLAUS_WARODA_RETURN
        gate_clearances["boundary_walls_and_fences"] = WallClearance([])
        for key in ("L2_gate_walls", "boundary_walls_and_fences"):
            for path in (*LEGACY_ST_STANISLAUS_WALLS, ST_STANISLAUS_WARODA_RETURN):
                gate_clearances[key].replace_runs(path)
        # The inherited 22 cm partition crosses the new MET public doorway.
        # Cut the 2.28 m aperture from the old rendered wall and retain both returns.
        gate_clearances["L2_gate_walls"].replace_runs(
            ((367.13763, -304.35601), (367.99657, -302.24399)), preserve_collision=True)
    result = bpy.data.collections.new("Ranwar Game Area")
    active_scene.collection.children.link(result)
    # Omit the redundant inner & secondary north Back Ground gates directly behind/beside
    # St. Stanislaus's main Hill Road gate (L2_gate_school_gate_03) so the campus opens naturally!
    originals = sorted(
        (obj for obj in active_scene.objects if obj.name not in {"L2_gate_playground_gate_19", "L2_gate_playground_gate_25"}),
        key=lambda obj: obj.name,
    )
    frontage_count = 0
    facade_appearance = {}
    carmel_gates = {}
    bandra_junction = None
    footprint_infill_ways = []
    context_mask = None
    if INSET_ST_PETERS:
        old_shell = next(obj for obj in originals if obj.get("osm_way") == DEJA_VU_WAY)
        originals = [obj for obj in originals if obj != old_shell and obj.name != f"L3_tank_{DEJA_VU_WAY}_1"]
        originals.extend(build_replacement(old_shell, result))
        originals.append(build_astro_turf(result))
        originals.extend(build_somnath_lane(scene, result))
        originals.append(build_st_roque_frontages(result, st_roque_plan))
        carmel_objects, carmel_gates = build_carmel(result)
        originals.extend(carmel_objects)
        vaidya_objects = build_vaidya(result)
        replaced_ways = {obj.get("osm_way") for obj in vaidya_objects if obj.get("osm_way")}
        originals = [obj for obj in originals if obj.get("osm_way") not in replaced_ways]
        originals.extend(vaidya_objects)
        if playable_outline:
            originals = [obj for obj in originals if obj.name not in LEGACY_CHAPEL_CROSSES]
            originals.extend(build_chapel_crosses(result))
        frontage_plan = json.loads(CAPS.read_text(encoding="utf-8"))
        if frontage_plan.get("clearance_sha256") != clearance_digest(visual_clearance.rings):
            raise ValueError("Regenerate the road-frontage cap plan for the current clearance.")
        originals.extend(append_frontage_caps(originals, frontage_plan, result, visual_clearance))
        originals = replace_olpers(originals, scene, result)
        originals = prepare_public_interiors(originals, result)
        remove_peters_gate_arch_fragments()
        originals.extend(build_peters_shelter_recess(result))
        originals = replace_school(originals, result, scene)
        retired_shop_shells = [obj for obj in originals if obj.get("osm_way") in PHOTO_FRONTAGE_WAYS]
        originals = replace_reference_frontages(originals, result)
        originals.extend(build_royal_manor(result, st_roque_plan["royal_manor"]))
        originals.extend(build_junction_shop_signs(result, scene))
        for obj in originals:
            if obj.name.startswith("V1_RoadEdge_") and obj.get("osm_way") in JUNCTION_REPLACEMENT_WAYS:
                obj.data.materials[0] = bpy.data.materials["mat_L2_chapel_market_wall"]
        originals.extend(build_corner_house(result, scene["road_lines"]))
        originals.extend(build_junction_context(result, scene))
        originals.extend(build_bazar_opening_hoarding(result, scene, keep_out))
        originals.extend(build_bazar_opening_shops(result, scene))
        originals.extend(build_bazar_opening_market(result, scene, keep_out))
        originals.extend(build_bazar_131_east(result, scene, keep_out))
        originals.extend(build_bazar_131_laxmi(result, scene, keep_out))
        originals.extend(build_bazar_131_variety(result, scene, keep_out))
        originals.extend(build_bazar_131_goods(result, scene, keep_out))
        originals.extend(build_junction_surface(result))
        originals.extend(build_hill_crossing_shopfronts(result, scene, keep_out))
        junction_mask = junction_context_mask(scene["buildings"])
        market_mask = bazar_131_east_mask(scene["buildings"])

        def context_mask(vertices_xz, heights):
            return junction_mask(vertices_xz, heights) | market_mask(vertices_xz, heights)

        originals.extend(build_wall_joins(result))
        originals.extend(build_mosque_approach(scene, result))
        originals.append(build_hill_road_east_connection(scene, result))
        originals.extend(build_village_lanes(result, scene))
        originals.extend(build_village_square(result))
        if CECILIA_VILLA not in mural_site_ways():
            # The surveyed 62A Chapel Road site repaints this same wall when it is registered.
            originals.extend(build_village_mural(result, scene))
        originals.extend(build_mural_sites(result, scene))
        frontage_count = sum(obj.name.startswith("V1_RoadEdge_") for obj in originals)
        # FIX #14: Run spatial balcony repair BEFORE enhance_frontages so v1_facade_details generates
        # L2_balcony_glass_panes & L2_balcony_edge_profiles at the ALREADY-LIFTED z=3.72m height!
        from bandra_realism_kit import load_profiles as _load_bprofiles
        from bandra_shopfront_3d_kit import repair_all_balconies_geometry
        balcony_side_objs, _ = repair_all_balconies_geometry(originals, scene, _load_bprofiles(), result)
        originals.extend(balcony_side_objs)
        from reviewed_hybrid_balcony_ends import build_reviewed_hybrid_ends
        originals.extend(build_reviewed_hybrid_ends(result))
        new_frontages, facade_appearance = enhance_frontages(originals, scene, keep_out, visual_clearance, result)
        originals.extend(new_frontages)
        if playable_outline:
            junction_objects, bandra_junction, junction_asphalt = build_bandra_junction(result)
            originals = [obj for obj in originals if str(obj.get("osm_way")) != str(VIRENDRA)]
            originals.extend(junction_objects)
            gate_clearances["L2_gate_walls"].replace_runs(LEGACY_BANDRA_CEMETERY)
            gate_clearances["L2_gate_walls"].replace_runs(BANDRA_CEMETERY_REAR, preserve_collision=True)
            gate_clearances["L2_gate_walls"].replace_runs(LEGACY_STUDIO_FRONTAGE)
            playable_outline[-1:-1] = bandra_junction["outline_xz"]
            bounds[3] = max(z for _, z in bandra_junction["outline_xz"])
            infill_objects = build_footprint_infill(
                scene, keep_out, bandra_junction, playable_outline, access, result)
            originals.extend(infill_objects)
            footprint_infill_ways = sorted(int(obj["osm_way"]) for obj in infill_objects if obj.get("osm_way"))
            # Relieve the source paving along the restored approach, including
            # the inherited sidewalk where it crosses the eastbound lane.
            for triangle in junction_asphalt:
                a, b, c = triangle
                winding = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
                for clearance in {ground_clearances["footways"], ground_clearances["sidewalks"]}:
                    clearance._ring(triangle if winding > 0 else triangle[::-1])
    if INSET_ST_PETERS:
        originals.extend(build_ranwar_office_frontages(result))
        originals.extend(build_bank_frontages(originals, result, source_section))
    parking_layout = json.loads((WORLD / "areas" / "ranwar_v1" / "parking.json").read_text(encoding="utf-8"))
    parking = [tuple(item[:2]) for item in parking_layout["roadside"]]
    parking.extend(tuple(parking_layout[key][:2]) for key in ("job_board", "recovery"))
    trees = roadside_trees(scene, keep_out, access, result, SEED, parking)
    if INSET_ST_PETERS:
        from all_roads_clearance import AllRoadsClearance
        from bandra_realism_kit import RETIRED_ST_STANISLAUS_PITCH_GATES, apply_bandra_realism_kit, load_profiles
        from bandra_roads_and_shoreline_kit import apply_roads_and_shoreline_kit
        from bandra_mural_and_alley_kit import build_bandra_murals_and_alleys
        from bandra_shopfront_3d_kit import build_3d_shopfronts_and_reused_assets
        from bazar_chapel import build_bazar_chapel
        from bazar_frontages import build_bazar_frontages, remove_bazar_stock_frontages
        from best_bus_stop_kit import build_all_best_bus_stops
        all_roads = AllRoadsClearance(scene, keep_out, bandra_junction)
        # Drop the reviewed lane props before exporting either visuals or collision.
        cleaned_originals = []
        l3_road_removed = 0
        for o in originals:
            if o.type == "MESH" and o.name in INTRUDING_LANE_PROPS:
                l3_road_removed += 1
                continue
            if o.type == "MESH" and o.name.startswith("L3_") and any(k in o.name for k in ("lamp", "feeder", "bin", "bench", "bollard", "signal")):
                gx_o, gz_o = o.matrix_world.translation.x, -o.matrix_world.translation.y
                if o.name.startswith("L3_feeder_") and math.dist((gx_o, gz_o), VERONICA_FEEDER_CENTER_XZ) < 0.15:
                    shift_x, shift_z = VERONICA_FEEDER_MOVE_XZ
                    o.location += Vector((shift_x, -shift_z, 0.0))
                    gx_o, gz_o = gx_o + shift_x, gz_o + shift_z
                if all_roads.is_on_any_road(gx_o, gz_o, margin=0.25):
                    l3_road_removed += 1
                    continue
            cleaned_originals.append(o)
        originals = cleaned_originals
        if l3_road_removed:
            print(f"[AllRoadsClearance] Removed {l3_road_removed} road-intruding legacy L3 street-furniture objects", flush=True)
        profiles = load_profiles()
        road_shore_objs, _ = apply_roads_and_shoreline_kit(originals, scene, keep_out, bandra_junction, result)
        originals.extend(road_shore_objs)
        realism_objs, compound_trees, _ = apply_bandra_realism_kit(originals, scene, keep_out, access, result, trees, all_roads=all_roads)
        originals.extend(realism_objs)
        trees.extend(compound_trees)
        trees = [tree for tree in trees if not replaces_stock_tree(tree)]
        originals = [obj for obj in originals if not replaces_stock_tree(obj)]
        originals.extend(build_junction_landscape(result, keep_out))
        shop3d_objs, _ = build_3d_shopfronts_and_reused_assets(
            originals, scene, profiles, keep_out, access, result, all_roads=all_roads, roof_clearance=visual_clearance,
            retired_shop_shells=retired_shop_shells)
        originals.extend(shop3d_objs)
        bus_stop_objs = build_all_best_bus_stops(result, keep_out)
        originals.extend(bus_stop_objs)
        originals.extend(build_hill_crossing_street_props(result, keep_out))
        originals.extend(build_hill_market_bus_stop(result, keep_out))
        originals.extend(build_hill_road_photo_sites(result, scene, keep_out))
        originals.extend(build_chapel_dental_frontage(result, scene))
        from waroda_crossing_fixtures import build_waroda_crossing_fixtures

        originals.extend(build_waroda_crossing_fixtures(result))
        mural_alley_objs, _ = build_bandra_murals_and_alleys(originals, scene, profiles, keep_out, access, result, all_roads=all_roads)
        originals.extend(mural_alley_objs)
        from bandra_compound_lights_kit import build_compound_light_fixtures
        # The photographed chapel frontage supersedes this inferred garden gate.
        chapel_gate = "L2_gate_garden_gate_28"
        originals = [obj for obj in originals if obj.name != chapel_gate]
        compound_gate_access = [
            point for point in access if str(point.get("owner", "")) not in RETIRED_ST_STANISLAUS_PITCH_GATES
            and point.get("gate_object") != chapel_gate
        ]
        compound_light_objs, _ = build_compound_light_fixtures(
            scene, keep_out, compound_gate_access, result, all_roads=all_roads)
        originals.extend(compound_light_objs)
        fitted_headers = compact_stock_headers(originals, scene)
        print(f"[DistrictStreets] Fitted stock frontage vertices by OSM way: {fitted_headers}", flush=True)
        bazar_retired = remove_bazar_stock_frontages(originals, scene)
        originals.extend(build_bazar_frontages(result, scene, all_roads))
        originals.extend(build_bazar_chapel(result, scene))
        print(f"[BazarRoad] Retired {bazar_retired} stock frontage polygons on the two photographed parcels", flush=True)
    bpy.context.view_layer.update()
    batches = defaultdict(Batch)
    excluded = Counter()
    omitted = Counter()
    accounting = []
    entry_rework = None
    entry_trim = None
    if INSET_ST_PETERS:
        from ranwar_entry_rework import EntranceRework
        entry_rework = EntranceRework(access, scene["buildings"])
        originals.extend(entry_rework.fit_recesses(originals, scene, keep_out, visual_clearance,
                                                    playable_outline, result))
        entry_trim = WallClearance(())
        # Stop the visual-only façade skirting at each open jamb.
        for center, outward, half_width in entry_rework.open_thresholds:
            entry_trim._strip(center - .03 * outward, center + .10 * outward, half_width)
        bpy.context.view_layer.update()
    scenic_bounds = np.array((*bounds[:2], 710.0 if playable_outline else 510.0, source_bounds[3]))
    bandra_bounds = np.array((*bounds[:2], bounds[2], max(bounds[3], 246.0)))
    peninsula_bounds = np.asarray(bandra_junction["peninsula"]["scenery_bounds_xz"]) if bandra_junction else bandra_bounds
    for obj in [*originals, *trees]:
        if obj.type != "MESH" or obj.get("superseded_by") or obj.hide_render and obj.get("lod") != 1:
            continue
        section = source_section(obj)
        if section is None:
            excluded[obj.users_collection[0].name] += 1
            continue
        tile_bounds = (peninsula_bounds if obj.get("bandra_scenery") else
                       bandra_bounds if obj.get("bandra_section") else
                       scenic_bounds if obj.get("vaidya_section") else source_bounds)
        collect_mesh(obj, section, tile_bounds, keep_out, visual_clearance, gate_clearances, ground_clearances,
                     batches, omitted, accounting, entry_rework, entry_trim, context_mask)

    if entry_rework is not None:
        entry_rework.fit_caps(originals, frontage_plan["buildings"])
        entries = entry_rework.build(result)
        bpy.context.view_layer.update()
        for obj in entries:
            collect_mesh(obj, "near", bandra_bounds, keep_out, visual_clearance, gate_clearances,
                         ground_clearances, batches, omitted, accounting)
        print(f"[RanwarEntries] Built {len(entry_rework.entries)} fitted doors: {dict(entry_rework.counts)}", flush=True)

    bpy.ops.object.select_all(action="DESELECT")
    tile_records = {}
    counts = defaultdict(Counter)
    for (x, z, section), batch in sorted(batches.items()):
        name = f"V1_Tile_{x}_{z}_{section}"
        center = np.array(((x + 0.5) * SIZE, (z + 0.5) * SIZE))
        origin = np.array((center[0], -center[1], 0))
        mesh, triangles = batch.build(name, origin)
        obj = bpy.data.objects.new(name, mesh)
        result.objects.link(obj)
        obj.location = origin
        obj.select_set(True)
        obj["section"] = section
        obj["tile_xz"] = [x, z]
        if section in {"near", "far"}:
            obj["lod_switch_m"] = 120.0
        record = tile_records.setdefault((x, z), {"x": x, "z": z, "center_xz": center.tolist(), "sections": []})
        record["sections"].append(section)
        counts[section].update({"nodes": 1, "triangles": triangles, "primitive_proxy": max(1, len(batch.materials))})
        del batches[x, z, section]

    OUT.mkdir(parents=True, exist_ok=True)
    glb = OUT / "ranwar-v1.glb"
    if bpy.ops.export_scene.gltf(
        filepath=str(glb), export_format="GLB", use_selection=True, export_cameras=False,
        export_lights=False, export_yup=True, export_extras=True, export_image_format="AUTO",
    ) != {"FINISHED"}:
        raise RuntimeError("Optimized GLB export failed.")
    if INSET_ST_PETERS:
        from waroda_crossing_grade import regrade_waroda_export

        regrade_waroda_export(glb)
    manifest = {
        "schema_version": 1, "asset": glb.name, "bounds_xz": bounds.tolist(),
        "source_glb_sha256": actual_hash, "tiles": list(tile_records.values()), "access_points": access,
    }
    if playable_outline:
        manifest["playable_outline_xz"] = playable_outline
        manifest["vaidya_layout_sha256"] = hashlib.sha256(keep_out.vaidya_path.read_bytes()).hexdigest()
    if bandra_junction:
        manifest["bandra_junction"] = bandra_junction
        manifest["roadside_lights"] = roadside_light_sites(scene, keep_out, playable_outline, access)
        manifest["footprint_infill_ways"] = footprint_infill_ways
    if carmel_gates:
        manifest["carmel_gate_anchors_xz"] = carmel_gates
    if SITE_INSETS:
        manifest["site_insets_xz"] = SITE_INSETS
        manifest["site_access_insets_xz"] = SITE_ACCESS_INSETS
        manifest["site_access_headings_deg"] = SITE_ACCESS_HEADINGS
        manifest["original_site_access_points"] = [point for point in access if point["owner"] in SITE_ACCESS_INSETS]
        manifest["access_points"] = []
        for point in access:
            if point["owner"] in SITE_ACCESS_INSETS:
                x, z = SITE_ACCESS_INSETS[point["owner"]]
                point = dict(point, x=round(point["x"] + x, 2), z=round(point["z"] + z, 2))
                if point["owner"] in SITE_ACCESS_HEADINGS:
                    point["heading_deg"] = SITE_ACCESS_HEADINGS[point["owner"]]
            manifest["access_points"].append(point)
    if INSET_ST_PETERS:
        manifest["access_points"] = with_scarlett_gate(manifest["access_points"])
        manifest["access_points"] = with_relocated_annie_villa(manifest["access_points"])
        from waroda_neighbor_alignment import shift_neighbor_access
        shift_neighbor_access(manifest["access_points"])
        manifest["scarlett_heritage_gate_anchor"] = scarlett_gate_anchor()
    if entry_rework is not None and entry_rework.movable_doors:
        from chapel_access_doors import chapel_access_doors
        from chapel_junction_lane_shops import fern_access_anchor

        manifest["access_points"] = without_chapel_window_access(manifest["access_points"])
        manifest["chapel_window_replacement"] = True
        anchor = fern_access_anchor()
        manifest["access_points"] = with_chapel_market_return(manifest["access_points"], anchor)
        manifest["chapel_market_return_anchor"] = anchor
        entry_rework.movable_doors = [leaf for leaf in entry_rework.movable_doors if leaf["id"] != CHAPEL_WINDOW_DOOR]
        entry_rework.movable_doors.extend(chapel_access_doors())
        door_geometry = OUT / "vestibule-doors.json"
        entry_rework.write_movable_doors(door_geometry)
        manifest["vestibule_doors_sha256"] = hashlib.sha256(door_geometry.read_bytes()).hexdigest()
    (OUT / "area.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (OUT / "source-omissions.json").write_text(json.dumps(accounting, indent=2) + "\n", encoding="utf-8")
    if entry_rework is not None:
        entry_rework.write_report(OUT / "entrance-rework.json")
    report = {
        "bounds_xz": bounds.tolist(), "bytes": glb.stat().st_size, "tiles": len(tile_records),
        "sections": counts, "protected_triangles_removed": omitted,
        "source_objects_excluded": excluded, "authored_osm_tree_count": len(trees),
        "closed_road_frontages": frontage_count,
        "facade_appearance": facade_appearance,
    }
    if LANDMARK_LAYOUT:
        report["landmark_layout"] = {key: LANDMARK_LAYOUT[key] for key in (
            "hall_wing_depth_m", "hall_eave_to_turf_m", "frontage_to_asphalt_m", "school_area_m2",
        )}
    (OUT / "stats-game-area-v1.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("GAME_AREA_READY", json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
