"""Fit new entrance leaves to the visible legacy door geometry in the Ranwar bake."""

from collections import Counter, defaultdict
import json
import math
import zlib

import numpy as np

from L2_facades import Bucket, Frame, M, WEA, planar_uv
from ranwar_entry_models import build_entry, build_movable_leaf, entry_buckets
from ranwar_entry_rooms import ROOM_STYLES, build_room, fit_room
from residential_window_interiors import RoomBays


LEGACY = "mat_L2_door_timber"
STOCK_KINDS = {"building_door", "shop_stair_door", "society_door", "landmark_door"}

# Stable, physically distinct storefront and residential door combinations.
# Keep low village houses separate from later flats and utility stair entries.
VILLAGE = (("panel", "sage"), ("fanlight", "blue"), ("panel", "teak"),
           ("grille", "green"), ("fanlight", "cream"), ("louvre", "oxblood"),
           ("panel", "blue"), ("fanlight", "walnut"))
RESIDENTIAL = (("panel", "teak"), ("grille", "grey"), ("fanlight", "green"),
               ("panel", "oxblood"), ("louvre", "sage"), ("steel", "blue"),
               ("fanlight", "cream"), ("panel", "walnut"))
STAIR = (("louvre", "green"), ("steel", "grey"), ("grille", "charcoal"),
         ("panel", "blue"), ("steel", "sage"), ("louvre", "oxblood"))
LOBBY = (("lobby", "charcoal"), ("lobby", "grey"), ("lobby", "blue"),
         ("lobby", "green"), ("lobby", "cream"), ("lobby", "walnut"))
CIVIC = (("civic", "teak"), ("civic", "walnut"), ("civic", "oxblood"))
BAZAR_STREET_DOORS = {
    ("792086692", "main"): ("bandra_service", "bandra_red"),
    ("792086691", "side"): ("salon_glass", "charcoal"),
    ("1422164507", "main"): ("laxmi_timber", "laxmi_timber"),
    ("792086713", "side"): ("bazar_stair_gate", "stair_brown"),
    ("356425952", "main"): ("lobby", "charcoal"),
    ("1422164506", "main"): ("variety_gate", "variety_iron"),
}


class EntranceRework:
    def __init__(self, access, buildings):
        self.access = access
        self.buildings = {str(row["way"]): row for row in buildings}
        self.anchors = defaultdict(list)
        for row in access:
            if row["kind"] not in STOCK_KINDS:
                continue
            position = np.asarray((row["x"], row["z"]))
            self.anchors[tuple(np.floor(position).astype(int))].append((position, row))
        self.buckets = entry_buckets()
        self.fallback = M("entry_painted_return", (0.20, 0.24, 0.23), 0.78, **WEA).name
        self.entries = []
        self.open_thresholds = []
        self.movable_doors = []
        self.finished = set()
        self.fitted_anchors = set()
        self.counts = Counter()

    def anchor_at(self, center, normal):
        tile_x, tile_z = np.floor(center).astype(int)
        nearest = None
        best = 0.30
        for x in range(tile_x - 1, tile_x + 2):
            for z in range(tile_z - 1, tile_z + 2):
                for position, anchor in self.anchors.get((x, z), ()):
                    heading = math.radians(anchor["heading_deg"])
                    outward = (-math.sin(heading), -math.cos(heading))
                    distance = float(np.linalg.norm(center - position))
                    if distance < best and normal @ outward > 0.985:
                        best, nearest = distance, anchor
        return nearest

    def style_for(self, kind, center, anchor):
        owner = str(anchor["owner"]) if anchor else ""
        if anchor:
            fitted_style = BAZAR_STREET_DOORS.get((owner, anchor.get("entrance", "main")))
            if fitted_style:
                return fitted_style
        building = self.buildings.get(owner, {})
        type_code = building.get("type", "")
        profile = {
            "society_door": LOBBY,
            "shop_stair_door": STAIR,
            "landmark_door": CIVIC,
            "building_door": VILLAGE if type_code in {"T1", "T3"} else RESIDENTIAL,
        }[kind]
        seed = zlib.crc32(f"{owner}:{center[0]:.2f}:{center[1]:.2f}".encode())
        return profile[seed % len(profile)]

    def install(self, center, normal, tangent, width, bottom, top, kind, anchor, fitted_cap=False):
        key = tuple(np.round(center, 2))
        if key in self.finished:
            return False
        style, palette = self.style_for(kind, center, anchor)
        frame = Frame(tuple(center - tangent * width * .5), tuple(tangent), tuple(normal))
        build_entry(frame, width, bottom, top, style, palette, self.buckets)
        self.finished.add(key)
        if anchor:
            self.fitted_anchors.add((anchor["owner"], anchor["x"], anchor["z"]))
        self.counts[style] += 1
        self.entries.append({"x": round(float(center[0]), 3), "z": round(float(center[1]), 3),
                             "heading_deg": round(math.degrees(math.atan2(-normal[0], -normal[1])), 2),
                             "owner": anchor["owner"] if anchor else None,
                             "entrance": anchor.get("entrance", "main") if anchor else None,
                             "kind": kind, "style": style, "finish": palette, "fitted_cap": fitted_cap})
        return True

    def fit_recesses(self, originals, scene, keep_out, clearance, outline, collection):
        """Fit enclosed walk-in rooms and retain the fitted, operable street doors."""
        import bmesh
        from shapely import LineString, Point, Polygon, STRtree
        from ranwar_mural_sites import reserved_point
        from v1_facade_details import cut_wall, exact_wall, inside_clearance, pane_faces, remove_panels, wall_index

        walls = wall_index(scene, originals)
        playable = Polygon(outline).buffer(0)
        public_roads = [road for road in scene["road_lines"] if road["hw"] in {
            "secondary", "tertiary", "residential", "living_street", "unclassified", "service", "footway",
        }]
        paths = [LineString(road["xz"]) for road in public_roads]
        roads = STRtree(paths)
        caps = {obj.get("osm_way") for obj in originals if obj.name.startswith("V1_RoadEdge_")}
        candidates = defaultdict(list)
        for pane in pane_faces(originals, "L2_doors_", min_width=.98):
            if not (.12 < pane.bottom < .24 and pane.top - pane.bottom > 2.0 and pane.width < 1.05):
                continue
            anchor = self.anchor_at(pane.center, pane.normal)
            if not anchor or anchor["kind"] != "building_door" or anchor.get("entrance") != "main":
                continue
            wall = exact_wall(pane, walls, offset=.03)
            if (wall is None or inside_clearance(pane, clearance)
                    or reserved_point(*pane.center, pane.bottom) or not playable.covers(Point(pane.center))):
                continue
            actor, building, ring, center = wall
            if building["type"] not in {"T1", "T2", "T3", "T4"} or building["way"] in caps:
                continue
            point = Point(center)
            nearest = roads.query(point, predicate="dwithin", distance=6.5)
            road = next((public_roads[i]["name"] for i in sorted(nearest, key=lambda i: paths[i].distance(point))
                         if (np.asarray(paths[i].interpolate(paths[i].project(point)).coords[0])
                             - center) @ pane.normal > .65), None)
            if not road or road.startswith("("):
                continue
            frame = pane.frame(.03)
            half, depth = pane.width * .5, 1.12
            tangent = np.asarray(frame.t)
            footprint = Polygon(ring).buffer(0)
            samples = [center + tangent * s - pane.normal * d
                       for s in (-half - .055, 0, half + .055) for d in (.075, depth + .07)]
            if (not all(footprint.covers(Point(p)) for p in samples)
                    or keep_out.mask(np.asarray(samples)).any()):
                continue
            seed = zlib.crc32(f"recess:{building['way']}".encode())
            room = fit_room(center, tangent, pane.normal, footprint, seed)
            if room is None:
                continue
            candidates[road].append((seed, pane, anchor, actor, frame, room, road, building["roof"]))

        room_finishes = {key: bucket.mat for key, bucket in RoomBays().parts.items()}
        room_finishes["entry_foyer_limewash"] = M("entry_foyer_limewash", (.56, .49, .38), .85, **WEA)
        room_finishes["entry_foyer_stone"] = M("entry_foyer_stone", (.35, .31, .26), .79, **WEA)
        room_surfaces = {}
        leaf_geometry = {}
        removals = defaultdict(set)
        edited = set()
        road_groups = [iter(sorted(rows, key=lambda row: row[0])) for rows in candidates.values()]
        while road_groups and len(edited) < 14:
            active = []
            for queue in road_groups:
                record = next(queue, None)
                if record is None or len(edited) >= 14:
                    continue
                active.append(queue)
                seed, pane, anchor, actor, frame, room, road, roof = record
                if actor in edited:
                    continue
                half = pane.width * .5
                low, high = pane.bottom, pane.top
                mesh = bmesh.new()
                mesh.from_mesh(actor.data)
                cut = cut_wall(mesh, actor, frame, pane.width - .018, low - .012, high + .01)
                if cut:
                    mesh.normal_update()
                    mesh.to_mesh(actor.data)
                    planar_uv(actor, {0: 3.0, 1: 2.5 if roof == "gable" else 10.0})
                mesh.free()
                if not cut:
                    continue

                def add_room_box(material, left, right, bottom, top, far, near, faces, solid):
                    surface = material, solid
                    if surface not in room_surfaces:
                        name = f"entry_room_{material}_{'solid' if solid else 'detail'}"
                        room_surfaces[surface] = Bucket(name, room_finishes[material], uv=1.0)
                    frame.box(room_surfaces[surface], left, right, bottom, top, far, near, faces)

                build_room(room, half, low, high, add_room_box)

                # The engines build the door on this hinge and swing it inward.
                # Only the surrounding structure belongs in the static export.
                tangent, outward = np.asarray(frame.t), np.asarray(frame.n)
                leaf_width = pane.width - .064
                leaf_height = high - low - .035
                hinge = frame.o - tangent * (half - .028) - outward * .039
                fallback = (("panel", "sage"), ("fanlight", "blue"), ("panel", "oxblood"),
                            ("panel", "teak"))[seed % 4]
                style, palette = BAZAR_STREET_DOORS.get((anchor["owner"], "main"), fallback)
                key = (round(leaf_width, 6), round(leaf_height, 6), style, palette)
                if key not in leaf_geometry:
                    leaf_geometry[key] = build_movable_leaf(*key)
                owner = anchor["owner"]
                self.movable_doors.append({"id": f"ranwar_entry_{owner}", "owner": owner, "street": road,
                                           "hinge": [float(hinge[0]), low, float(hinge[1])],
                                           "along_xz": tangent.tolist(), "outward_xz": outward.tolist(),
                                           "width_m": leaf_width, "height_m": leaf_height, "swing_degrees": 85,
                                           "sections": leaf_geometry[key]})
                removals[pane.actor].add(pane.index)
                edited.add(actor)
                self.open_thresholds.append((frame.o, outward, half - .009))
                self.counts["open_recess"] += 1
                self.fitted_anchors.add((anchor["owner"], anchor["x"], anchor["z"]))
                self.entries.append({"x": anchor["x"], "z": anchor["z"], "heading_deg": anchor["heading_deg"],
                                     "owner": anchor["owner"], "entrance": "main", "kind": anchor["kind"],
                                     "style": "open_recess", "finish": palette,
                                     "depth_m": room.depth, "room_width_m": room.half_width * 2,
                                     "room_style": ROOM_STYLES[room.style], "street": road})
            road_groups = active

        remove_panels(removals)
        results = []
        for (_, solid), bucket in room_surfaces.items():
            obj = bucket.build(collection)
            if obj is not None:
                obj["bandra_section"] = "architecture"
                obj["bandra_collision"] = solid
                results.append(obj)
        return results

    def fit_caps(self, originals, plan):
        """Re-seat eligible legacy entrances whose original wall was cropped."""
        from L2_facades import Grid
        from ranwar_mural_sites import reserved_point
        from v1_facade_details import pane_faces

        existing = {str(obj.get("osm_way")) for obj in originals if obj.name.startswith("V1_RoadEdge_")}
        windows = Grid(3.0)
        for pane in pane_faces(originals, "L2_RoadEdgeWindow", min_width=.5):
            if pane.bottom < 2.55:
                windows.add(pane, *pane.center, *pane.center)
        fitted_owners = set()
        for anchor in self.access:
            owner = anchor["owner"]
            kind = anchor["kind"]
            key = (owner, anchor["x"], anchor["z"])
            if (owner not in existing or owner not in plan or owner in fitted_owners
                    or anchor.get("entrance") != "main" or kind not in {"building_door", "society_door"}
                    or key in self.fitted_anchors):
                continue
            position = np.asarray((anchor["x"], anchor["z"]))
            heading = math.radians(anchor["heading_deg"])
            outward = np.asarray((-math.sin(heading), -math.cos(heading)))
            width = anchor["width"]
            best = None
            for left, right in plan[owner]["segments"]:
                start = np.asarray(left)
                segment = np.asarray(right) - start
                length = np.linalg.norm(segment)
                if length < width + .36:
                    continue
                tangent = segment / length
                normal = np.asarray((tangent[1], -tangent[0]))
                if normal @ outward < 0:
                    normal = -normal
                at = (position - start) @ tangent
                if (not width / 2 + .16 <= at <= length - width / 2 - .16
                        or normal @ outward < .87):
                    continue
                center = start + at * tangent + normal * .015
                offset = (position - center) @ normal
                if not .07 < offset < 2.35 or reserved_point(*center, 1.0):
                    continue
                if any(abs((pane.center - center) @ normal) < .22
                       and abs((pane.center - center) @ tangent) < (width + pane.width) / 2 + .08
                       for pane in windows.near(*center, 2.25)):
                    continue
                if best is None or offset < best[0]:
                    best = (offset, center, normal, tangent)
            if best is not None:
                _, center, normal, tangent = best
                top = 2.27 if kind == "building_door" else 2.52
                if self.install(center, normal, tangent, width, .12, top, kind, anchor, fitted_cap=True):
                    fitted_owners.add(owner)

    def replace_faces(self, triangles, polygon_ids, names, visible):
        """Replace finished stock panels after all existing façade and road clipping."""
        legacy = names == LEGACY
        if not legacy.any():
            return names
        for polygon in np.unique(polygon_ids[legacy & visible]):
            members = np.flatnonzero((polygon_ids == polygon) & legacy)
            if not visible[members].all():
                continue
            first = triangles[members[0]]
            n3 = np.cross(first[1] - first[0], first[2] - first[0])
            length = np.linalg.norm(n3)
            if length < 1e-5 or abs(n3[2]) > 0.1 * length:
                continue
            points = np.unique(triangles[members].reshape(-1, 3), axis=0)
            if len(points) != 4:
                continue
            normal = np.array((n3[0], -n3[1])) / math.hypot(n3[0], n3[1])
            tangent = np.array((normal[1], -normal[0]))
            xy = points[:, :2] * (1, -1)
            center = xy.mean(axis=0)
            stations = xy @ tangent
            width = float(np.ptp(stations))
            bottom, top = map(float, (points[:, 2].min(), points[:, 2].max()))
            if not (0.82 <= width <= 2.1 and 0.0 < bottom < 0.65):
                continue
            anchor = self.anchor_at(center, normal)
            if top - bottom < 0.37 and width > 1.57 and anchor and anchor["kind"] == "society_door":
                kind, top = "society_door", bottom + 2.4
            elif top - bottom > 1.8:
                kind = anchor["kind"] if anchor else ("landmark_door" if width > 1.5 else
                                                       "shop_stair_door" if width > 1.05 else "building_door")
            else:
                continue
            if self.install(center, normal, tangent, width, bottom, top, kind, anchor):
                visible[members] = False
        # Trim fragments and the side/top faces of old kick rails use matte
        # paint instead of bringing the stock horizontal plank sheet back.
        return np.where(legacy, self.fallback, names)

    def build(self, collection):
        objects = []
        for bucket in self.buckets.values():
            obj = bucket.build(collection)
            if obj is not None:
                obj["bandra_section"] = "near"
                objects.append(obj)
        return objects

    def write_report(self, path):
        path.write_text(json.dumps({"styles": self.counts, "entry_count": len(self.entries),
                                    "registered_owners": len({row["owner"] for row in self.entries if row["owner"]}),
                                    "entrances": self.entries}, indent=2) + "\n", encoding="utf-8")

    def write_movable_doors(self, path):
        path.write_text(json.dumps({"doors": self.movable_doors}, separators=(",", ":")) + "\n",
                        encoding="utf-8", newline="\n")
