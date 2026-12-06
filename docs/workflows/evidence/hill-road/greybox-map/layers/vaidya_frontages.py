"""Build the playable Vaidya Marg corridor and its original reference façades."""

import json
import math
from pathlib import Path
from ranwar_office_frontages import build_met_identity
from vaidya_roads import at_z, ground, prepare as prepare_roads, source

HERE = Path(__file__).resolve().parent
PLAN = HERE / "out/vaidya-frontages.json"
MET_WAY = 237027564
HOSPITAL_WAY = 635504469
MET_ATRIUM_Z = -303.3
MET_ATRIUM_HALF_WIDTH = 5.10
PREFIX = "V1_Vaidya"
CONTEXT_LEVEL = -0.016
ROAD_LEVEL = 0.029
PAVEMENT_LEVEL = 0.149
FORECOURT_LEVEL = 0.017


def prepare():
    from shapely import constrained_delaunay_triangles
    from shapely.geometry import Point, Polygon, box

    nodes, ways = source()

    def points(way):
        return [nodes[node] for node in ways[way][0]]

    def triangles(shape):
        return [list(triangle.exterior.coords)[:-1]
                for triangle in constrained_delaunay_triangles(shape).geoms if triangle.area > 0.0001]

    met = Polygon(points(MET_WAY))
    hospital = Polygon(points(HOSPITAL_WAY))
    tower = hospital.buffer(-2.15, join_style="mitre")
    if not all(poly.is_valid and poly.geom_type == "Polygon" for poly in (met, hospital, tower)):
        raise ValueError("The reference building footprints do not form valid single polygons.")
    route_plan = prepare_roads((nodes, ways))
    buildings = []
    # The context model clips these two mapped corners to the approach road
    # profiles and closes their resulting walls and roofs.
    trimmed_context = {356414936, 440051795}
    for way, (ids, tags) in ways.items():
        if way in trimmed_context or "building" not in tags or len(ids) < 4 or ids[0] != ids[-1]:
            continue
        if any(node not in nodes for node in ids):
            continue
        outline = Polygon(points(way))
        if outline.is_valid and not outline.is_empty:
            buildings.append(outline)
    road, concrete, walk, islands, notch = ground(route_plan, buildings, ways, nodes)
    context = box(382.20, -348, 510, -204).union(notch)
    forecourt = Polygon(points(31144296)).intersection(context).difference(road).difference(walk).difference(hospital)

    # The street-side planting and wall follow the hospital-side edge of the
    # mapped carriageway. Leave the entrance gap seen in the dated reference.
    south_lane = points(1145066140)
    fence = [[(at_z(south_lane, z)[0] + 6.10, z) for z in zs]
             for zs in ((-300, -288, -277, -268), (-263, -254, -243, -234))]
    divider = []
    for island in islands:
        min_x, min_z, max_x, max_z = island.bounds
        start = math.floor(min_z / 1.20)
        end = math.ceil(max_z / 1.20)
        divider.append({"ring": list(island.exterior.coords), "bands": [
            (index % 2, triangles(island.intersection(box(min_x, index * 1.20, max_x, (index + 1) * 1.20))))
            for index in range(start, end)]})
    trees = []
    for z, offset, style, height, radius in (
        (-297.5, 5.55, "upright", 12.6, 3.9),
        (-290.0, 5.20, "mature", 14.0, 5.7),
        (-280.0, 5.30, "mature", 15.6, 6.5),
        (-267.0, 5.75, "palm", 11.9, 3.4),
        (-255.5, 5.50, "mature", 12.3, 5.2),
        (-243.2, 5.70, "upright", 10.6, 3.7),
    ):
        x = at_z(south_lane, z)[0] + offset
        anchor = Point(x, z)
        support_height = max(level for shape, level in (
            (context, CONTEXT_LEVEL), (walk, PAVEMENT_LEVEL), (forecourt, FORECOURT_LEVEL),
        ) if shape.covers(anchor))
        trees.append((x, z, style, height, radius, support_height - 0.01))
    camera = Point(381.3, -294.0)
    if road.distance(camera) > 2.0:
        raise ValueError("The Vaidya validation camera no longer aligns with the mapped road.")
    walk_edges = []
    for poly in getattr(walk, "geoms", (walk,)):
        walk_edges.append((list(poly.exterior.coords)[:-1], False))
        walk_edges.extend((list(ring.coords)[:-1], True) for ring in poly.interiors)
    plan = {
        "met": list(met.exterior.coords)[:-1], "met_roof": triangles(met),
        "hospital": list(hospital.exterior.coords)[:-1], "hospital_roof": triangles(hospital),
        "tower": list(tower.exterior.coords)[:-1], "tower_roof": triangles(tower),
        "road": triangles(road), "concrete": triangles(concrete), "asphalt": triangles(road.difference(concrete)),
        "walk": triangles(walk), "walk_edges": walk_edges, "context": triangles(context),
        "forecourt": triangles(forecourt), "divider": divider, "fence": fence, "trees": trees,
    }
    PLAN.parent.mkdir(exist_ok=True)
    PLAN.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"Vaidya Marg: MET {met.area:.1f} m², Lilavati {hospital.area:.1f} m², play roads {road.area:.1f} m².")


def build(collection):
    import bpy
    from mathutils import Matrix, Vector
    from L2_facades import Bucket, Frame, M

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    made = []

    def bucket(name, color, rough=0.86, metal=0.0, world_uv=2.5):
        return Bucket(f"{PREFIX}_{name}", M(f"vaidya_{name}", color, rough, metal=metal), uv=world_uv)

    def add(b, category, way=None, solid=False):
        if not b.f:
            return None
        obj = b.build(collection)
        obj["vaidya_section"] = category
        if solid:
            obj["vaidya_collision"] = True
        if way:
            obj["osm_way"] = way
        made.append(obj)
        return obj

    def surface(b, triangles, height):
        for triangle in triangles:
            b.face([(x, -z, height) for x, z in triangle], (0.0, 0.0, 1.0))

    def frames(ring, inward=False):
        signed = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(ring, ring[1:] + ring[:1]))
        hand = 1 if signed > 0 else -1
        if inward:
            hand = -hand
        for a, b in zip(ring, ring[1:] + ring[:1]):
            length = math.dist(a, b)
            if length < 0.00001:
                continue
            along = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
            yield Frame(a, along, (hand * along[1], -hand * along[0])), length

    def letters(text, frame, position, height, material, *, centered=False):
        curve = bpy.data.curves.new(f"{PREFIX}_Lettering", "FONT")
        curve.body, curve.size, curve.extrude = text, height, 0.012
        if centered:
            curve.align_x = "CENTER"
        obj = bpy.data.objects.new(curve.name, curve)
        collection.objects.link(obj)
        obj.data.materials.append(material)
        normal = Vector((frame.n[0], -frame.n[1], 0))
        right = Vector((frame.t[0], -frame.t[1], 0))
        if right.cross(Vector((0, 0, 1))).dot(normal) < 0:
            right.negate()
            if not centered:
                curve.align_x = "RIGHT"
        obj.rotation_euler = Matrix((right, Vector((0, 0, 1)), normal)).transposed().to_euler()
        obj.location = frame.p(*position)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.convert(target="MESH")
        obj["vaidya_section"] = "props"
        made.append(obj)

    def round_column(bucket, frame, a, depth, radius, low, high):
        points = [(a + math.cos(i * math.tau / 12) * radius,
                   depth + math.sin(i * math.tau / 12) * radius) for i in range(12)]
        for first, second in zip(points, points[1:] + points[:1]):
            along = (first[0] + second[0] - 2 * a) * 0.5
            outward = (first[1] + second[1] - 2 * depth) * 0.5
            normal = tuple(t * along + n * outward for t, n in zip(frame.tb, frame.nb))
            bucket.face([frame.p(first[0], low, first[1]), frame.p(second[0], low, second[1]),
                         frame.p(second[0], high, second[1]), frame.p(first[0], high, first[1])], normal)
        for height, sign in ((low, -1.0), (high, 1.0)):
            bucket.face([frame.p(x, height, d) for x, d in points], (0.0, 0.0, sign))

    offwhite = bucket("MET_Concrete", (0.87, 0.855, 0.81), 0.88)
    met_spandrels = Bucket(f"{PREFIX}_MET_Spandrels", offwhite.mat, uv=2.5)
    met_glass = bucket("MET_Recessed_Glazing", (0.092, 0.17, 0.20), 0.25, 0.19)
    atrium_glass = bucket("MET_Atrium_Glazing", (0.25, 0.37, 0.43), 0.18, 0.23)
    met_trim = bucket("MET_Central_Cladding", (0.36, 0.23, 0.16), 0.75)
    mullion = bucket("Window_Mullions", (0.09, 0.098, 0.096), 0.56, 0.35)
    met_sign = M("vaidya_met_sign", (0.53, 0.042, 0.035), 0.56)
    met_cladding = bucket("MET_End_Cladding", (0.82, 0.81, 0.76), 0.71, 0.12)
    met_seams = bucket("MET_Cladding_Joints", (0.33, 0.33, 0.31), 0.89)
    met_service = bucket("MET_Service_Recess", (0.24, 0.26, 0.255), 0.82)
    met_terrace = bucket("MET_Roof_Terrace", (0.13, 0.21, 0.185), 0.93)
    met_entry_panes = Bucket(f"{PREFIX}_MET_Entry_Panes", atrium_glass.mat, uv=2.5)
    met_entry_shell = bucket("MET_Atrium_Plaster", (0.86, 0.84, 0.77), 0.86)
    met_entry_stone = bucket("MET_Atrium_Stone", (0.68, 0.65, 0.56), 0.55)
    met_entry_band = bucket("MET_Atrium_Floor_Bands", (0.30, 0.28, 0.23), 0.54)
    met_entry_steel = bucket("MET_Atrium_Steel_Shafts", (0.52, 0.55, 0.56), 0.40, 0.56)
    met_lift_leaf = bucket("MET_Lift_Polished_Metal", (0.45, 0.47, 0.46), 0.29, 0.63)
    met_lift_recess = bucket("MET_Lift_Frames", (0.31, 0.33, 0.32), 0.56, 0.25)
    met_lift_recess_lime = bucket("MET_Ceiling_Chartreuse", (0.64, 0.66, 0.21), 0.76)
    met_lift_recess_teal = bucket("MET_Ceiling_Teal", (0.31, 0.55, 0.43), 0.76)
    met_height = 35.60
    met_entrance = None

    def ribbon(frame, lo, hi, y, street_face):
        sill, head = y + 1.73, y + 2.84
        depth = 0.62 if street_face else 0.29
        frame.box(offwhite, lo, hi, y, y + 0.67, 0.04, depth, "FLRTB")
        frame.box(met_spandrels, lo, hi, y + 0.65, sill, 0.04, depth - 0.055, "FLRT")
        frame.box(met_spandrels, lo, hi, head, y + 3.12, 0.035, depth - 0.15, "FLRB")
        for x in (lo + 0.12, hi - 0.12):
            frame.box(met_spandrels, x - 0.12, x + 0.12, sill, head, 0.035, depth - 0.095, "FLR")
        bays = math.ceil((hi - lo - 0.48) / 2.50)
        for index in range(bays):
            a = lo + 0.24 + (hi - lo - 0.48) * index / bays
            b = lo + 0.24 + (hi - lo - 0.48) * (index + 1) / bays
            frame.quad(met_glass, a, b, sill, head, 0.045)
            if index:
                frame.box(mullion, a - 0.028, a + 0.028, sill, head, 0.049, 0.102, "FLR")

    def curved_atrium(frame, lo, hi, entry_a, entry_b):
        verticals = sorted({entry_a, entry_b, *(lo + (hi - lo) * i / 8 for i in range(9))})
        transoms = [PAVEMENT_LEVEL + 0.02, *[float(y) for y in range(3, 35, 3)], met_height - 0.82]

        def glass_depth(a):
            normalized = 2.0 * (a - lo) / (hi - lo) - 1.0
            return 0.115 + 0.445 * (1.0 - normalized * normalized)

        for a, b in zip(verticals, verticals[1:]):
            front_a, front_b = glass_depth(a), glass_depth(b)
            for bottom, top in zip(transoms, transoms[1:]):
                if top == 3.0 and entry_a <= a and b <= entry_b:
                    continue
                glazing = met_entry_panes if top == 3.0 else atrium_glass
                glazing.face(
                    [frame.p(a, bottom, front_a), frame.p(b, bottom, front_b),
                     frame.p(b, top, front_b), frame.p(a, top, front_a)], frame.nb)
            for y in transoms[1:-1]:
                mullion.face(
                    [frame.p(a, y - 0.033, front_a + 0.029), frame.p(b, y - 0.033, front_b + 0.029),
                     frame.p(b, y + 0.033, front_b + 0.029), frame.p(a, y + 0.033, front_a + 0.029)], frame.nb)
        for a in verticals[1:-1]:
            depth = glass_depth(a)
            base = 3.0 if entry_a < a < entry_b else transoms[0]
            frame.box(mullion, a - 0.031, a + 0.031, base, met_height - 0.82,
                      depth + 0.015, depth + 0.065, "FLR")

    def met_public_atrium(frame, lo, hi):
        # The published lobby photos establish finish and the pair of steel shafts.
        # Keep the reconstructed entry inside the surveyed shell.
        floor = PAVEMENT_LEVEL + 0.008
        ceiling, back = 11.1, -6.45
        frame.box(met_entry_stone, lo, hi, floor - 0.09, floor, back, 0.54, "FKLRT")
        frame.box(met_entry_shell, lo, lo + 0.18, floor, ceiling, back, 0.0, "FKLRTB")
        frame.box(met_entry_shell, hi - 0.18, hi, floor, ceiling, back, 0.0, "FKLRTB")
        frame.box(met_entry_shell, lo, hi, floor, ceiling, back - 0.18, back, "FKLRTB")
        frame.box(met_entry_shell, lo, hi, ceiling, ceiling + 0.15, back, 0.0, "FKLRTB")
        for depth in (-5.47, -3.53, -1.59):
            frame.box(met_entry_band, lo + 0.22, hi - 0.22, floor, floor + 0.004,
                      depth - 0.11, depth + 0.11, "T")
        # The public MET photo shows three steel lift doors, two low marble treads
        # and tinted ceiling recesses. These are closed fixtures within the short lobby.
        frame.box(met_entry_stone, lo + 0.20, hi - 0.20, floor, floor + 0.11, back, -5.28, "FLRT")
        frame.box(met_entry_stone, lo + 0.20, hi - 0.20, floor + 0.11, floor + 0.22, back, -5.62, "FLRT")
        frame.box(met_entry_shell, lo + 0.18, hi - 0.18, 3.30, 3.49, back, -4.61, "FLRTB")
        center = (lo + hi) * 0.5
        for offset, color in ((-2.10, met_lift_recess_lime), (0.0, met_lift_recess_lime),
                              (2.10, met_lift_recess_teal)):
            a = center + offset
            frame.box(met_lift_recess, a - 0.76, a + 0.76, floor + 0.22, 2.86,
                      back, back + 0.13, "FLRTB")
            frame.box(met_lift_leaf, a - 0.64, a - 0.018, floor + 0.23, 2.57, back, back + 0.148, "F")
            frame.box(met_lift_leaf, a + 0.018, a + 0.64, floor + 0.23, 2.57, back, back + 0.148, "F")
            frame.box(met_entry_steel, a + 0.89, a + 0.97, 1.00, 1.26, back, back + 0.042, "FLRTB")
            frame.box(color, a - 0.73, a + 0.73, 3.292, 3.30, -6.07, -4.96, "B")
        for a in (lo + 1.70, hi - 1.70):
            frame.box(met_entry_steel, a - 0.42, a + 0.42, floor, ceiling - 0.19,
                      -4.78, -3.65, "FKLRTB")
            for y in (1.52, 3.13, 4.74, 6.35, 7.96, 9.57):
                frame.box(mullion, a - 0.42, a + 0.42, y, y + 0.021, -4.78, -3.645, "F")

    def met_end_tower(frame, lo, hi, height):
        depth = 0.13
        frame.box(met_cladding, lo, hi, 0.16, height, -1.50, depth, "FLRTB")
        for index in range(1, 4):
            at = lo + (hi - lo) * index / 4
            frame.quad(met_seams, at - 0.014, at + 0.014, 0.33, height - 0.11, depth + 0.005)
        for index in range(1, math.floor(height / 1.48)):
            y = index * 1.48
            frame.quad(met_seams, lo + 0.035, hi - 0.035, y - 0.012, y + 0.012, depth + 0.004)

    for frame, length in frames(plan["met"]):
        facing = frame.n[0] > 0.60
        end_z = frame.o[1] + frame.t[1] * length
        atrium = facing and min(frame.o[1], end_z) < MET_ATRIUM_Z < max(frame.o[1], end_z)
        atrium_center = (MET_ATRIUM_Z - frame.o[1]) / frame.t[1] if atrium else length
        atrium_a, atrium_b = atrium_center - MET_ATRIUM_HALF_WIDTH, atrium_center + MET_ATRIUM_HALF_WIDTH
        if atrium and not 0.27 < atrium_a < atrium_b < length - 0.27:
            raise ValueError("The MET atrium no longer fits on the mapped frontage.")
        if atrium:
            frame.quad(offwhite, 0, atrium_a, 0, met_height, 0.0)
            frame.quad(offwhite, atrium_b, length, 0, met_height, 0.0)
            frame.quad(offwhite, atrium_a, atrium_b, 11.1, met_height, 0.0)
        else:
            frame.quad(offwhite, 0, length, 0, met_height, 0.0)
        if length < 4.0:
            continue
        start, stop = 0.0, length
        if facing and frame.o[1] < -343.5:
            start = 4.70
            met_end_tower(frame, 0.0, start, met_height + 2.46)
        elif facing and end_z > -244.5:
            stop = length - 3.70
            met_end_tower(frame, stop, length, met_height + 1.34)
        spans = [(start, atrium_a), (atrium_b, stop)] if atrium else [(start, stop)]
        for floor in range(10):
            y = 2.35 + floor * 3.17
            for lo, hi in spans:
                if hi - lo >= 2.0:
                    ribbon(frame, lo, hi, y, facing)
        if facing:
            for lo, hi in spans:
                if hi - lo < 2.0:
                    continue
                frame.quad(met_service, lo, hi, met_height - 1.39, met_height - 0.70, 0.07)
                for index in range(1, math.ceil((hi - lo) / 2.05)):
                    at = lo + index * (hi - lo) / math.ceil((hi - lo) / 2.05)
                    frame.box(met_cladding, at - 0.026, at + 0.026, met_height - 1.39,
                              met_height - 0.70, 0.07, 0.17, "FLR")
        frame.box(offwhite, start, stop, met_height - 0.70, met_height + 0.10, 0.04, 0.67, "FLRTB")
        if atrium:
            entry_a, entry_b = atrium_center - 1.16, atrium_center + 1.16
            curved_atrium(frame, atrium_a, atrium_b, entry_a, entry_b)
            met_public_atrium(frame, atrium_a, atrium_b)
            for a in (entry_a, entry_b):
                frame.box(mullion, a - 0.067, a + 0.067, PAVEMENT_LEVEL, 3.00, 0.29, 0.66, "FLRTB")
            frame.box(mullion, entry_a, entry_b, 2.91, 3.01, 0.32, 0.66, "FKLRTB")
            frame.box(met_terrace, start + 1.90, atrium_a - 0.50, met_height, met_height + 0.025,
                      -14.3, -3.27, "FLRTB")
            frame.box(met_service, start + 2.50, atrium_a - 1.40, met_height, met_height + 0.46,
                      -16.80, -15.40, "FKLRTB")
            frame.box(met_cladding, atrium_b + 0.45, atrium_b + 3.25, met_height, met_height + 0.94,
                      -10.24, -7.35, "FKLRTB")
            for x in (atrium_a, atrium_b):
                frame.box(met_trim, x - 0.27, x + 0.27, 0.0, met_height - 0.46, 0.015, 0.19, "FLRTB")
            frame.box(met_spandrels, atrium_a, atrium_b, 4.42, 5.30, 0.09, 0.63, "FLRTB")
            # The road approaches the wall at the corner. Keep the entrance
            # hood shallow and centered in the wider part of the verge.
            frame.box(met_spandrels, atrium_center - 2.80, atrium_center + 2.80, 3.65, 3.99,
                      0.12, 0.66, "FLRTB")
            met_entrance = (frame, (atrium_a, atrium_b))
    if met_entrance is None:
        raise ValueError("The mapped MET frontage no longer intersects the atrium anchor.")
    surface(offwhite, plan["met_roof"], met_height)
    add(offwhite, "architecture", MET_WAY, solid=True)
    for b in (met_spandrels, met_glass, atrium_glass, met_trim, met_cladding, met_seams, met_service,
              met_terrace, met_entry_band, met_lift_leaf, met_lift_recess, met_lift_recess_lime, met_lift_recess_teal):
        add(b, "architecture")
    for b in (met_entry_panes, met_entry_shell, met_entry_stone, met_entry_steel):
        add(b, "architecture", solid=True)
    frame, (lo, hi) = met_entrance
    middle = (lo + hi) * 0.5
    mark = bucket("MET_Roof_Lettering_Base", (0.75, 0.74, 0.68), 0.87)
    frame.box(mark, middle - 2.1, middle + 1.6, met_height, met_height + 0.40, -2.02, -0.85, "FKLRTB")
    add(mark, "architecture")
    letters("MET", frame, (middle, met_height + 0.40, -0.82), 1.31, met_sign, centered=True)
    made.extend(build_met_identity(collection, frame, middle))

    podium = bucket("Lilavati_Podium", (0.77, 0.665, 0.487), 0.92)
    tower = bucket("Lilavati_Tower", (0.80, 0.714, 0.548), 0.91)
    band = bucket("Lilavati_Horizontal_Bands", (0.255, 0.238, 0.172))
    glazing = bucket("Lilavati_Window_Glass", (0.10, 0.15, 0.15), 0.33, 0.06)
    pale = bucket("Lilavati_Window_Surrounds", (0.864, 0.792, 0.628))
    hospital_lobby = bucket("Lilavati_Lobby_Plaster", (0.81, 0.76, 0.65), 0.86)
    hospital_stone = bucket("Lilavati_Lobby_Stone", (0.52, 0.50, 0.47), 0.51)
    hospital_stone_dark = bucket("Lilavati_Lobby_Floor_Bands", (0.16, 0.145, 0.131), 0.56)
    hospital_oak = bucket("Lilavati_Lobby_Oak", (0.55, 0.32, 0.15), 0.72)
    hospital_trim = bucket("Lilavati_Porch_Platform", (0.45, 0.24, 0.17), 0.85)
    hospital_ramp = bucket("Lilavati_Entry_Ramp", (0.23, 0.33, 0.19), 0.88)
    hospital_glass = Bucket(f"{PREFIX}_Lilavati_Entry_Panes", glazing.mat, uv=2.5)
    hospital_sign = M("vaidya_Lilavati_Sign", (0.061, 0.38, 0.32), 0.65)
    hospital_front = None
    hospital_gallery_front = None

    def main_forecourt(frame, length):
        # The eastern forecourt is reached from KC Marg. The north elevation faces Vaidya Marg.
        return 10.0 < length < 16.0 and frame.n[0] > 0.18 and frame.n[1] < -0.90

    def sash(frame, a, b, low, high, full_reveal):
        frame.quad(glazing, a, b, low, high, 0.044)
        center = (a + b) * 0.5
        frame.box(mullion, center - 0.028, center + 0.028, low, high, 0.045, 0.098, "FLR")
        frame.box(pale, a - 0.086, b + 0.086, low - 0.105, low, 0.027, 0.245, "FT")
        if full_reveal:
            frame.box(pale, a - 0.073, a, low, high, 0.030, 0.155, "FR")
            frame.box(pale, b, b + 0.073, low, high, 0.030, 0.155, "FL")
            frame.box(pale, a - 0.073, b + 0.073, high, high + 0.073, 0.030, 0.155, "FB")

    def cornice(frame, length, y, depth):
        frame.box(pale, 0, length, y - 0.068, y, 0.02, depth - 0.105, "FLRB")
        frame.box(band, 0, length, y, y + 0.112, 0.025, depth - 0.055, "FLRTB")
        frame.box(pale, 0, length, y + 0.112, y + 0.185, 0.025, depth, "FLRTB")

    def hospital_public_entry(frame, width):
        middle = width * 0.5
        lo, hi = middle - 4.78, middle + 4.78
        opening_a, opening_b = middle - 1.30, middle + 1.30
        floor, ceiling, back = 0.176, 3.06, -5.12
        frame.quad(podium, 0, lo, 0.0, 7.30, 0.0)
        frame.quad(podium, hi, width, 0.0, 7.30, 0.0)
        frame.quad(podium, lo, hi, ceiling, 7.30, 0.0)
        frame.box(hospital_stone, lo, hi, floor - 0.09, floor, back, 0.04, "FKLRT")
        frame.box(hospital_lobby, lo, lo + 0.16, floor, ceiling, back, 0.0, "FKLRTB")
        frame.box(hospital_lobby, hi - 0.16, hi, floor, ceiling, back, 0.0, "FKLRTB")
        frame.box(hospital_lobby, lo, hi, floor, ceiling, back - 0.16, back, "FKLRTB")
        frame.box(hospital_lobby, lo, hi, ceiling, ceiling + 0.16, back, 0.02, "FKLRTB")
        for depth in (-4.14, -2.16, -0.62):
            frame.box(hospital_stone_dark, lo + 0.20, hi - 0.20, floor, floor + 0.004,
                      depth - 0.15, depth + 0.15, "T")
        for a, b in ((lo + 0.16, opening_a), (opening_b, hi - 0.16)):
            frame.quad(hospital_glass, a, b, floor, ceiling - 0.08, 0.075)
            frame.box(mullion, a - 0.031, a + 0.031, floor, ceiling, 0.06, 0.11, "FLR")
            frame.box(mullion, b - 0.031, b + 0.031, floor, ceiling, 0.06, 0.11, "FLR")
            mid = (a + b) * 0.5
            frame.box(mullion, mid - 0.028, mid + 0.028, floor, ceiling, 0.07, 0.105, "FLR")
            frame.box(mullion, a, b, ceiling - 0.26, ceiling - 0.21, 0.065, 0.11, "FLRTB")
        round_column(hospital_oak, frame, middle, -3.52, 1.12, floor, floor + 0.96)
        round_column(hospital_oak, frame, middle, -3.52, 1.20, floor + 0.96, floor + 1.02)
        frame.box(hospital_oak, middle - 0.34, middle + 0.34, floor, floor + 2.31,
                  -3.86, -3.18, "FKLRTB")
        frame.box(hospital_stone_dark, middle - 0.39, middle + 0.39, floor, floor + 0.10,
                  -3.91, -3.13, "FKLRT")
        # A short entrance ramp joins the existing forecourt. No interior wing layout is implied.
        frame.box(hospital_trim, lo - 0.19, hi + 0.19, 0.017, floor, 0.0, 1.30, "FLRT")
        frame.box(hospital_trim, lo - 0.19, opening_a, 0.017, 0.103, 1.30, 1.80, "FLRT")
        frame.box(hospital_trim, opening_b, hi + 0.19, 0.017, 0.103, 1.30, 1.80, "FLRT")
        hospital_ramp.face([frame.p(opening_a, floor, 1.30),
                            frame.p(opening_b, floor, 1.30),
                            frame.p(opening_b, 0.024, 2.95),
                            frame.p(opening_a, 0.024, 2.95)], (0.0, 0.0, 1.0))
        frame.box(podium, lo - 0.55, hi + 0.55, 3.12, 3.67, 0.0, 3.02, "FLRTB")
        frame.box(pale, lo - 0.61, hi + 0.61, 3.62, 3.74, 0.0, 3.08, "FLRTB")
        frame.box(band, lo - 0.56, hi + 0.56, 3.60, 3.68, 0.0, 3.09, "FLRTB")
        for a in (lo + 0.36, opening_a - 0.33, opening_b + 0.33, hi - 0.36):
            round_column(hospital_lobby, frame, a, 1.09, 0.17, floor, 3.12)
        letters("LILAVATI HOSPITAL AND RESEARCH CENTRE", frame, (middle, 3.27, 3.045),
                0.37, hospital_sign, centered=True)

    for frame, length in frames(plan["hospital"]):
        on_forecourt = main_forecourt(frame, length)
        if on_forecourt:
            hospital_public_entry(frame, length)
            hospital_front = (frame, length)
        else:
            frame.quad(podium, 0, length, 0, 7.30, 0.0)
        for level in ((6.78, 7.13) if on_forecourt else (0.52, 3.30, 6.78, 7.13)):
            cornice(frame, length, level, 0.31 if level < 6.7 else 0.40)
        count = max(1, int(length / 2.75))
        step = length / count
        if length >= 3.4:
            for index in range(count):
                x = (index + 0.5) * step
                for y in ((4.38,) if on_forecourt else (1.18, 4.38)):
                    sash(frame, x - 0.73, x + 0.73, y, y + 1.08, True)
    surface(podium, plan["hospital_roof"], 7.33)
    for frame, length in frames(plan["tower"]):
        gallery = main_forecourt(frame, length)
        if gallery:
            hospital_gallery_front = (frame, length)
        frame.quad(tower, 0, length, 7.28, 42.25, -1.26 if gallery else 0.0)
        if gallery:
            for a in (0.0, length - 0.22):
                frame.box(pale, a, a + 0.22, 7.28, 42.25, -1.26, 0.0, "FLRT")
        if length < 2.5:
            continue
        count = max(1, int(length / 3.15))
        step = length / count
        for floor in range(10):
            y = 8.1 + floor * 3.32
            cornice(frame, length, y, 0.39)
            if gallery:
                frame.box(pale, 0.0, length, y - 0.10, y + 0.12, -1.26, 0.16, "FLRTB")
                frame.box(band, 0.14, length - 0.14, y + 0.56, y + 0.66, 0.045, 0.10, "FLRTB")
            for index in range(count):
                x = (index + 0.5) * step
                if gallery:
                    frame.quad(glazing, x - 0.37 * step, x + 0.37 * step, y + 0.65, y + 2.34, -1.25)
                    frame.box(pale, x - 0.115, x + 0.115, y + 0.11, y + 3.22,
                              -0.16, 0.21, "FLRTB")
                else:
                    sash(frame, x - 0.32 * step, x + 0.32 * step, y + 0.59, y + 2.18, frame.n[0] < -0.60)
        cornice(frame, length, 41.77, 0.37)
        cornice(frame, length, 42.13, 0.60)
    if hospital_front is None or hospital_gallery_front is None:
        raise ValueError("The mapped hospital entrance or gallery no longer matches the forecourt.")
    surface(tower, plan["tower_roof"], 42.25)
    frame, length = hospital_gallery_front
    frame.box(pale, 0.10, length - 0.10, 42.22, 42.66, -0.70, -0.13, "FLRTB")
    letters("LILAVATI  HOSPITAL", frame, (length * 0.5, 42.63, -0.10), 1.12, hospital_sign, centered=True)
    for b in (podium, tower, band, glazing, pale, mullion, hospital_lobby, hospital_stone,
              hospital_stone_dark, hospital_oak, hospital_trim, hospital_ramp, hospital_glass):
        solid = b in (podium, tower, hospital_lobby, hospital_stone, hospital_oak, hospital_trim,
                      hospital_ramp, hospital_glass)
        add(b, "architecture", solid=solid)

    asphalt = Bucket(f"{PREFIX}_Asphalt", bpy.data.materials["mat_L1_asphalt_lane"], 2.9)
    concrete = Bucket(f"{PREFIX}_Concrete_Road", bpy.data.materials["mat_L1_concrete"], 2.3)
    sidewalk = Bucket(f"{PREFIX}_Walk", bpy.data.materials["mat_L1_pavers"], 1.4)
    sidewalk_kerb = Bucket(f"{PREFIX}_Walk_Kerb", bpy.data.materials["mat_L1_concrete"], 1.4)
    soil = bucket("Context_Ground", (0.253, 0.240, 0.188), 0.96)
    forecourt = bucket("Forecourt", (0.35, 0.33, 0.25), 0.96)
    dark_curb = bucket("Median_Curb_Dark", (0.14, 0.13, 0.10), 0.94)
    yellow_curb = bucket("Median_Curb_Yellow", (0.54, 0.38, 0.13), 0.94)
    surface(soil, plan["context"], CONTEXT_LEVEL)
    surface(asphalt, plan["asphalt"], ROAD_LEVEL)
    surface(concrete, plan["concrete"], ROAD_LEVEL)
    surface(sidewalk, plan["walk"], PAVEMENT_LEVEL)
    for ring, inward in plan["walk_edges"]:
        for frame, length in frames(ring, inward):
            frame.quad(sidewalk_kerb, 0, length, CONTEXT_LEVEL, PAVEMENT_LEVEL, 0.0)
    surface(forecourt, plan["forecourt"], FORECOURT_LEVEL)
    for island in plan["divider"]:
        for color, triangles in island["bands"]:
            surface((dark_curb, yellow_curb)[color], triangles, 0.111)
        for frame, length in frames(island["ring"][:-1]):
            frame.quad(dark_curb, 0, length, 0.018, 0.111, 0.0)
    add(soil, "ground")
    for b in (asphalt, concrete, sidewalk, sidewalk_kerb, forecourt, dark_curb, yellow_curb):
        add(b, "ground", solid=True)

    plaster = bucket("Lilavati_Boundary", (0.75, 0.62, 0.35))
    coping = bucket("Lilavati_Coping", (0.32, 0.13, 0.105))
    rail = bucket("Lilavati_Rail", (0.095, 0.088, 0.075), 0.63, 0.33)
    for row in plan["fence"]:
        for a, b in zip(row[:-1], row[1:]):
            width = math.dist(a, b)
            t = ((b[0] - a[0]) / width, (b[1] - a[1]) / width)
            frame = Frame(a, t, (t[1], -t[0]))
            frame.box(plaster, 0, width, CONTEXT_LEVEL, 1.06, -0.09, 0.09, "FKLRTB")
            frame.box(coping, 0, width, 1.06, 1.15, -0.12, 0.12, "FLRTB")
            for y in (1.19, 1.76):
                frame.box(rail, 0, width, y, y + 0.028, -0.021, 0.021, "FLRTB")
            for index in range(math.ceil(width / 0.17)):
                x = (index + 0.5) * width / math.ceil(width / 0.17)
                frame.box(rail, x - 0.016, x + 0.016, 1.13, 1.90, -0.017, 0.017, "FLRT")
            for index in range(math.ceil(width / 4.20)):
                x = width * index / math.ceil(width / 4.20)
                frame.box(coping, x - 0.15, x + 0.15, 0.025, 1.88, -0.17, 0.17, "FLRTB")
    add(plaster, "props", solid=True)
    for b in (coping, rail):
        add(b, "props")

    from ranwar_v1_trees import plant_tree
    for index, (x, z, style, height, radius, ground) in enumerate(plan["trees"]):
        obj = plant_tree(collection, f"V1_tree_Vaidya_{index}", (x, z), style, height, radius,
                         yaw=index * 0.83 - (1.0 if index == 4 else 0.0), ground_y=ground)
        obj["vaidya_section"] = "vegetation"
        made.append(obj)

    from vaidya_context import build as build_context
    made.extend(build_context(collection))
    return made


if __name__ == "__main__":
    prepare()
