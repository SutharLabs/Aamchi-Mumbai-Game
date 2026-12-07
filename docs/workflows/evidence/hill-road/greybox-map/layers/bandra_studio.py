"""Build original Hill Road frontage around the February 2026 Street View survey.

The OSM wide extract supplies footprints and the private studio driveway. The
camera references supply elevations, shop bands, glass, walls and planting cues.
Unmapped façade heights and fixture positions are estimates in game metres.
"""

import math
import random

from hill_road_devanagari_art import PLATE_TEXTURE
from vaidya_context import WIDE, load_map, pieces


PATEL = 356284931
DAMIAN = 255363717
STUDIO_DRIVEWAY = 1133109515
STUDIO_CURB_CUT = ((236.1, 227.2), (243.6, 228.9), (243.55, 234.1), (236.4, 232.42))
GATE_SETBACK_M = 2.5
GATE_WIDTH_M = 4.8
# The mapped corner of this apartment leaves only 0.57 m for a public footway.
FOOTWAY_INSETS = {255363779: (0.0, 1.55)}
REFERENCE_PANOS = (
    ("Damian House", "CK03xrOW2_1kMCJGyHXOxw", 201, 73),
    ("6 Hill Road", "xq3UweqSQblMO-P5ebafOQ", 187, 70),
    ("16 Hill Road", "u4PdoptRe23CuMAyNwQ4Gw", 188, 74),
    ("Mehboob Studios gate", "B0DuZV_lqnNuZlRbnGJlQw", 95, 64),
    ("Mehboob Studios reverse", "E-wDga2ESqv3SJp4s5fjAg", 55, 72),
)
# Background footprints retain their real positions and vary by observed use.
BUILDINGS = (
    (DAMIAN, "damian", 4, (114.5, 215.4)),
    (PATEL, "patel", 3, (231.5, 218.7)),
    (1415665081, "residential", 3, (125.0, 189.5)),
    (360448412, "residential", 2, (133.3, 228.7)),
    (360330482, "tower", 12, (155.1, 206.5)),
    (255363734, "tower", 12, (160.4, 247.0)),
    (360448447, "bank", 4, (181.8, 210.5)),
    (255363760, "tower", 11, (188.0, 246.8)),
    (360448421, "residential", 5, (205.0, 214.1)),
    (255363779, "residential", 5, (230.3, 244.8)),
    (356284921, "residential", 8, (263.5, 258.9)),
    (756558641, "residential", 5, (104.4, 178.0)),
    (356284794, "residential", 3, (214.5, 194.0)),
)
# Visible blocks and road traces around the five-legged junction beyond the
# playable studio apron. Ordered by their mapped way ID for reproducible export.
# Level defaults are only used where the extract does not record a count.
JUNCTION_BUILDINGS = (
    (280020712, 6), (281153152, 4), (281243333, 5), (356284927, 8),
    (356284982, 6), (356284987, 10), (356285007, 8), (358887800, 3),
    (360246338, 2), (360246339, 5), (360246341, 4), (360330481, 6),
    (360448407, 5), (541760153, 4), (1414318014, 2),
)
JUNCTION_ROADS = (
    (31151528, 6.0), (31151934, 5.4), (152629599, 6.5), (215382428, 5.0),
    (1053511382, 5.4), (1053511383, 5.4), (1053511384, 5.4),
    (1137489456, 6.5), (1148423997, 5.5), (1148423998, 5.8),
    (1148423999, 4.8), (1148424000, 4.8),
)
COMPOUND_WALLS = (
    # Low white Damian balustrade on brick with an open drive at the first end.
    ("damian", ((104.2, 207.8), (116.55, 214.9), (121.35, 217.3))),
    ("stone", ((126.2, 218.0), (136.4, 222.8), (147.0, 228.2))),
    ("stone", ((156.1, 231.7), (167.0, 234.35), (173.4, 236.10))),
    ("plaster", ((184.6, 237.0), (197.2, 240.6), (210.3, 242.9))),
    ("garden", ((102.2, 181.9), (111.1, 186.5), (117.1, 189.3))),
    ("garden", ((127.3, 192.4), (136.6, 197.35), (146.0, 201.45))),
    ("stone", ((149.4, 228.5), (156.0, 230.5), (161.2, 231.8))),
    ("garden", ((190.2, 212.18), (198.4, 215.5), (203.0, 216.6))),
    ("garden", ((213.1, 241.0), (218.2, 242.4), (223.2, 243.75))),
    ("stone", ((232.8, 247.15), (238.0, 248.6), (247.6, 250.7), (251.8, 249.1))),
)
SHELTER = ((176.5, 234.75), (181.0, 235.95))
HUT = ((243.65, 225.15), (247.95, 226.23))
STUDIO_TREES = (
    (243.8, 220.0, "mature", 12.9, 5.1),
    (250.2, 226.1, "spreading", 11.8, 5.8),
    (255.7, 227.0, "mature", 14.5, 6.1),
    (253.5, 215.9, "palm", 11.7, 2.6),
    (141.0, 228.6, "mature", 11.8, 4.3),
    (164.1, 238.6, "spreading", 10.2, 4.0),
    (188.4, 214.3, "ornamental", 7.4, 3.2),
    (219.3, 219.0, "mature", 9.6, 3.8),
    (98.3, 184.0, "mature", 11.0, 4.6),
    (109.1, 186.0, "spreading", 12.8, 5.0),
    (116.6, 190.7, "airy", 9.7, 4.0),
    (123.7, 193.38, "mature", 13.2, 5.4),
    (131.8, 197.5, "spreading", 13.6, 5.5),
    (142.9, 203.25, "palm", 15.1, 2.7),
    (148.8, 204.1, "spreading", 11.8, 5.2),
    (160.3, 209.0, "mature", 12.8, 4.8),
    (174.3, 209.95, "spreading", 9.1, 4.2),
    (198.9, 215.7, "mature", 12.3, 5.1),
    (211.7, 218.1, "palm", 14.4, 2.9),
    (227.5, 223.0, "spreading", 9.8, 4.3),
    (122.0, 217.9, "palm", 15.8, 2.9),
    (132.5, 225.0, "spreading", 12.8, 5.6),
    (148.0, 231.75, "mature", 14.1, 5.9),
    (158.5, 235.4, "airy", 11.9, 4.6),
    (175.0, 233.15, "spreading", 14.2, 5.7),
    (182.5, 235.35, "mature", 13.5, 5.1),
    (193.4, 238.55, "spreading", 12.6, 5.5),
    (204.6, 240.1, "mature", 15.2, 5.4),
    (216.7, 244.2, "palm", 15.6, 2.7),
    (227.7, 243.2, "spreading", 12.2, 4.9),
    (240.0, 249.1, "mature", 15.0, 5.6),
    (249.3, 252.6, "spreading", 13.8, 5.5),
    (255.3, 252.32, "palm", 14.8, 2.6),
)


def prepare_studio_context(mapped, pavement, active_buildings, playable):
    """Build scenery behind the five-leg junction using the real parcel rings."""
    from shapely import constrained_delaunay_triangles
    from shapely.geometry import LineString, Polygon, box
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    in_view = Polygon(((242, 180.42), (358, 180.42), (390, 199), (395, 267),
                       (387, 339), (354, 361), (268, 338), (243, 275)))

    def triangles(shape):
        return [list(face.exterior.coords)[:-1]
                for part in pieces(shape, "Polygon")
                for face in constrained_delaunay_triangles(part).geoms if face.area > 0.00001]

    blocks = []
    footprints = []
    for way, default_levels in JUNCTION_BUILDINGS:
        tags, coordinates = mapped[way]
        footprint = orient(Polygon(coordinates), sign=1.0)
        if not footprint.is_valid:
            raise ValueError(f"Studio scenery footprint {way} is invalid.")
        if footprint.distance(playable) < 0.04 or not in_view.covers(footprint):
            continue
        levels = tags.get("building:levels", "")
        known_height = levels.isdecimal() and 1 <= int(levels) <= 18
        count = int(levels) if known_height else default_levels
        record = {
            "way": way, "name": tags.get("name", ""), "levels": count,
            "levels_from_map": known_height,
            "ring": list(footprint.exterior.coords)[:-1], "roof": triangles(footprint),
        }
        blocks.append(record)
        footprints.append(footprint)

    if len(blocks) < 9:
        raise ValueError("The mapped studio scenery lost its junction frontage.")
    shells = unary_union(footprints)
    active = pavement.union(active_buildings)
    if shells.intersection(active).area > 0.001:
        raise ValueError("Studio junction scenery must not cross the playable frontage.")
    road_lines = [LineString(mapped[way][1]).intersection(in_view) for way, _ in JUNCTION_ROADS]
    patched = unary_union([line.buffer(width / 2, quad_segs=3)
                           for line, (_, width) in zip(road_lines, JUNCTION_ROADS)])
    road = patched.intersection(in_view).difference(active.union(shells).buffer(0.014))
    verge = road.buffer(1.10, quad_segs=3).intersection(in_view)
    verge = verge.difference(road.union(active).union(shells).buffer(0.009))
    backing = in_view.difference(playable).difference(box(0, 0, 500, 180.42))
    return {"ground": triangles(backing), "road": triangles(road), "verge": triangles(verge),
            "buildings": blocks, "road_area_m2": round(road.area, 3)}


def prepare_studio(asphalt, walks, playable):
    from shapely import constrained_delaunay_triangles
    from shapely.affinity import translate
    from shapely.geometry import LineString, Point, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    roads_and_walks = asphalt.union(walks)
    mapped = load_map(WIDE)
    buildings = []
    shells = []
    for way_id, style, floors, frontage in BUILDINGS:
        tags, coords = mapped[way_id]
        shell = orient(Polygon(coords), sign=1)
        inset = FOOTWAY_INSETS.get(way_id, (0.0, 0.0))
        shell = translate(shell, *inset)
        if not shell.is_valid:
            raise ValueError(f"Invalid Hill Road building footprint {way_id}")
        if shell.intersection(roads_and_walks).area > 0.01:
            raise ValueError(f"Hill Road building {way_id} overlaps the public street or footway")
        shells.append(shell)
        heights = {"damian": 3.45, "patel": 3.08, "bank": 3.05, "tower": 2.95, "residential": 3.05}
        buildings.append({"way": way_id, "name": tags.get("name"), "style": style,
                          "floors": floors, "height": heights[style], "frontage": frontage,
                          "ring": list(shell.exterior.coords)[:-1], "inset_xz": inset,
                          "roof": [list(t.exterior.coords)[:-1]
                                   for t in constrained_delaunay_triangles(shell).geoms]})

    _, drive = mapped[STUDIO_DRIVEWAY]
    road_join, gate_node = drive[:2]
    gate_center = (gate_node[0], gate_node[1] - GATE_SETBACK_M)
    along = (math.cos(0.23), math.sin(0.23))
    gate = tuple(tuple(center + relative * component * GATE_WIDTH_M / 2
                       for center, component in zip(gate_center, along)) for relative in (-1, 1))
    # Follow the mapped sides of the studio parcel beyond the playable edge.
    # The driveway and the pavement in front of the gate stay open.
    left_return = (gate[0], (237.47, 225.85), (237.61, 208.50))
    right_return = (gate[1], (246.25, 228.92), (250.40, 229.57), (255.70, 231.20),
                    (258.90, 228.00), (260.33, 227.73), (266.63, 216.65))
    building_mask = unary_union(shells)
    gate_area = LineString(gate).buffer(0.42)
    shelter_area = LineString(SHELTER).buffer(0.70)
    walls = []
    for style, path in (*COMPOUND_WALLS, ("studio", left_return), ("studio", right_return)):
        # Clip the masonry itself against the entire public clearance. Extra
        # clearance leaves room for caps and the outer face of each pier.
        clearance = roads_and_walks.buffer(0.46).union(building_mask.buffer(0.48)).union(shelter_area.buffer(0.46))
        allowed = LineString(path).difference(clearance)
        walls.extend((style, list(segment.coords)) for segment in pieces(allowed, "LineString")
                     if segment.length > 0.60)

    for label, fixture in (("Mehboob Studios gate", gate_area), ("Hill Road shelter", shelter_area)):
        if fixture.intersection(roads_and_walks).area > 0.01:
            raise ValueError(f"{label} overlaps the public street or footway")

    landings = (
        Polygon(((226.65, 218.43), (237.35, 218.66), (244.35, 226.7), (244.04, 232.9),
                 (238.26, 233.04), (226.56, 229.78))),
        Polygon(STUDIO_CURB_CUT),
        Polygon(((103.2, 205.35), (107.45, 207.56), (105.54, 212.55), (101.52, 210.26))),
    )
    apron = unary_union(landings).intersection(playable).difference(
        roads_and_walks.union(building_mask).union(gate_area))
    apron_faces = [list(triangle.exterior.coords)[:-1]
                   for part in pieces(apron, "Polygon")
                   for triangle in constrained_delaunay_triangles(part).geoms
                   if triangle.area > 0.00001]
    property_edges = unary_union([LineString(points) for _, points in walls])
    planting_reserve = unary_union((roads_and_walks.buffer(0.55), building_mask.buffer(0.60),
                                    property_edges.buffer(0.50), gate_area.buffer(1.2), shelter_area.buffer(0.8),
                                    unary_union(landings).buffer(0.30)))
    trees = [tree for index, tree in enumerate(STUDIO_TREES)
             if (index < 8 and roads_and_walks.distance(Point(tree[:2])) >= 0.50
                 and building_mask.distance(Point(tree[:2])) >= 0.60)
             or (playable.covers(Point(tree[:2])) and not planting_reserve.covers(Point(tree[:2])))]
    shrubs = []
    for style, points in walls:
        if style == "damian":
            continue
        line = LineString(points)
        for index in range(1, math.floor(line.length / 2.0)):
            station = line.interpolate(index * 2.0)
            ahead = line.interpolate(index * 2.0 + 0.25)
            dx, dz = ahead.x - station.x, ahead.y - station.y
            scale = 0.90 / math.hypot(dx, dz)
            sides = (Point(station.x - scale * dz, station.y + scale * dx),
                     Point(station.x + scale * dz, station.y - scale * dx))
            center = max(sides, key=roads_and_walks.distance)
            radius = min(0.92, roads_and_walks.distance(center) - 0.21)
            if radius >= 0.45 and playable.covers(center) and not planting_reserve.covers(center):
                shrubs.append((center.x, center.y, radius, 0.90 + 0.16 * (index % 4), index % 5 == 2))
    context = prepare_studio_context(mapped, roads_and_walks, building_mask, playable)
    return {
        "buildings": buildings, "walls": walls, "apron": apron_faces, "gate": gate,
        "junction_context": context,
        "shelter": SHELTER, "hut": HUT, "trees": trees, "shrubs": shrubs,
        "gate_reference": {"osm_driveway": STUDIO_DRIVEWAY, "gate_node": gate_node, "road_join": road_join,
                           "model_setback_m": GATE_SETBACK_M, "panos": REFERENCE_PANOS},
        "clearance": {"min_building_from_road_m": min(asphalt.distance(shell) for shell in shells),
                      "gate_from_road_m": asphalt.distance(gate_area),
                      "shelter_from_road_m": asphalt.distance(shelter_area),
                      "apron_area_m2": apron.area},
    }


def write_sign(frame, ink, label, center, bottom, depth, width, height, font=None):
    import bpy

    # Use the same temporary-font evaluation as nearby Anzar Villa. Bake
    # lettering into the shared material bucket to avoid a draw call per word.
    curve = bpy.data.curves.new("Hill Road lettering guide", "FONT")
    curve.body = label
    curve.resolution_u = 2
    if font is not None:
        curve.font = font
    guide = bpy.data.objects.new(curve.name, curve)
    bpy.context.scene.collection.objects.link(guide)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    evaluated = guide.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        left = min(vertex.co.x for vertex in mesh.vertices)
        right = max(vertex.co.x for vertex in mesh.vertices)
        low = min(vertex.co.y for vertex in mesh.vertices)
        high = max(vertex.co.y for vertex in mesh.vertices)
        scale = min(width / (right - left), height / (high - low))
        reading = 1 if frame.tb[1] * frame.nb[0] >= frame.tb[0] * frame.nb[1] else -1
        for polygon in mesh.polygons:
            ink.face([frame.p(center + reading * (mesh.vertices[i].co.x - (left + right) / 2) * scale,
                              bottom + (mesh.vertices[i].co.y - low) * scale, depth)
                      for i in polygon.vertices], frame.nb)
    finally:
        evaluated.to_mesh_clear()
        bpy.data.objects.remove(guide, do_unlink=True)
        bpy.data.curves.remove(curve)



def build_patel_displays(frame, bays, shell, shelves, dark, ochre, red, white, green):
    """The February 2026 shop view reveals merchandise to the depth of the front display."""
    shop_floor = 0.145
    first_left, first_right = bays[0][0:2]
    last_left, last_right = bays[-1][0:2]
    frame.box(shell, first_left, last_right, -0.025, shop_floor, -1.72, 0.0, "FKLRTB")
    frame.box(shell, first_left, last_right, shop_floor, 3.05, -1.79, -1.72, "FKLRTB")
    for left, right in ((0.0, first_left), (first_right, last_left), (last_right, last_right + 0.08)):
        frame.box(shell, left, right, -0.025, 3.11, -1.75, 0.035, "FKLRTB")

    # Coils hang across the small Patel Enterprise bay nearest the studio piers.
    for index in range(5):
        center = first_left + 0.42 + 0.53 * index
        outer = 0.13 + 0.025 * (index % 3)
        bucket = (green, ochre, red)[index % 3]
        for side in range(12):
            start = math.tau * side / 12
            stop = math.tau * (side + 1) / 12
            ring = ((outer, start), (outer, stop), (outer - 0.039, stop), (outer - 0.039, start))
            bucket.face([frame.p(center + radius * math.cos(angle), 1.91 + 1.18 * radius * math.sin(angle),
                                 -0.091 - 0.02 * (index % 2)) for radius, angle in ring], frame.nb)
        frame.box(dark, center - 0.014, center + 0.014, 1.93 + outer, 2.42, -0.105, -0.093, "FKLR")

    # Provision Stores shows horizontal rows of boxes and jars through the open front.
    display_left, display_right = last_left + 0.21, last_right - 0.16
    slot_count = max(1, int((display_right - display_left) / 0.28))
    for row in range(5):
        y = 0.32 + 0.37 * row
        frame.box(shelves, display_left, display_right, y, y + 0.038, -1.63, -1.09, "FKLRTB")
        for index in range(slot_count):
            a = display_left + (index + 0.13) * (display_right - display_left) / slot_count
            width = 0.11 + 0.026 * ((index + 2 * row) % 4)
            height = 0.13 + 0.031 * ((index + row) % 5)
            color = (ochre, red, dark, white, green)[(3 * index + row) % 5]
            frame.box(color, a, a + width, y + 0.041, y + 0.04 + height, -1.57, -1.26, "FKLRTB")
            if (index + row) % 2 == 0:
                frame.quad(white, a + 0.018, a + width - 0.012, y + 0.083, y + 0.122, -1.257)
    frame.box(shelves, display_left, display_left + 0.49, shop_floor, 0.78, -0.91, -0.30, "FKLRTB")
    frame.box(shelves, display_right - 0.67, display_right, shop_floor, 0.94, -1.02, -0.47, "FKLRTB")
    for index in range(4):
        a = display_right - 0.63 + 0.14 * index
        frame.box(green if index % 2 else ochre, a, a + 0.108, 0.94, 1.09, -0.96, -0.56, "FKLRTB")




def build_studio_context(plan, bucket, add, edge):
    """Bake distant plaster masses and recesses without collision or navigation."""
    ground = bucket("Studio_Junction_Dry_Plots", (0.275, 0.255, 0.213), 0.97)
    road = bucket("Studio_Junction_Asphalt", (0.132, 0.132, 0.126), 0.94)
    verge = bucket("Studio_Junction_Footway", (0.37, 0.343, 0.295), 0.93)
    for material, key, height in ((ground, "ground", -0.025), (road, "road", 0.041),
                                  (verge, "verge", 0.068)):
        for triangle in plan[key]:
            material.face([(x, -z, height) for x, z in triangle], (0, 0, 1))
        add(material, "ground")

    plaster = [bucket(f"Studio_Junction_Plaster_{index}", color, 0.89)
               for index, color in enumerate(((0.56, 0.54, 0.483), (0.63, 0.592, 0.516),
                                              (0.62, 0.615, 0.575), (0.51, 0.516, 0.490)))]
    coping = bucket("Studio_Junction_Concrete_Bands", (0.43, 0.424, 0.380), 0.91)
    glazing = bucket("Studio_Junction_Shaded_Windows", (0.095, 0.135, 0.148), 0.53, 0.10)
    store_glazing = bucket("Studio_Junction_Shops", (0.15, 0.18, 0.174), 0.56, 0.12)
    fill = bucket("Studio_Junction_Roofs", (0.38, 0.37, 0.337), 0.92)
    for block in plan["buildings"]:
        ring = block["ring"]
        levels = block["levels"]
        height = levels * 3.05
        wall = plaster[block["way"] % len(plaster)]
        for triangle in block["roof"]:
            fill.face([(x, -z, height) for x, z in triangle], (0, 0, 1))
        for a, b in zip(ring, ring[1:] + ring[:1]):
            frame, span = edge(a, b)
            frame.quad(wall, 0.0, span, 0.0, height, 0.0)
            frame.box(coping, 0.0, span, height - 0.08, height + 0.17, -0.12, 0.12, "FLRT")
            if span < 4.0:
                continue
            columns = max(1, round(span / 3.0))
            cell = span / columns
            for level in range(levels):
                floor = level * 3.05
                frame.quad(coping, 0, span, floor + 0.12, floor + 0.25, 0.013)
                for column in range(columns):
                    left = (column + 0.17) * cell
                    right = (column + 0.79) * cell
                    pane = store_glazing if level == 0 and block["way"] == 280020712 else glazing
                    frame.quad(pane, left, right, floor + 0.78, floor + 2.43, 0.016)
    for material in (*plaster, coping, glazing, store_glazing, fill):
        add(material, "architecture")


def build_studio(plan, bucket, add, edge):
    from L2_facades import Bucket, M, clip_rect

    build_studio_context(plan["junction_context"], bucket, add, edge)
    cream = bucket("Studio_Cream_Render", (0.65, 0.61, 0.49))
    white = bucket("Studio_Pale_Cement", (0.79, 0.764, 0.688))
    sand = bucket("Studio_Warm_Render", (0.67, 0.61, 0.51))
    gray = bucket("Studio_Cool_Render", (0.60, 0.60, 0.535))
    shells = [bucket(f"Studio_Building_Shell_{index}", color)
              for index, color in enumerate(((0.65, 0.61, 0.49), (0.79, 0.764, 0.688),
                                             (0.67, 0.61, 0.51), (0.60, 0.60, 0.535)))]
    recess = bucket("Studio_Shaded_Bays", (0.10, 0.123, 0.121))
    sill = bucket("Studio_Slabs_and_Coping", (0.47, 0.461, 0.394))
    dark = bucket("Studio_Metal_Frames", (0.072, 0.080, 0.069), 0.61, 0.28)
    gate_iron = bucket("Studio_Gate_Solid_Iron", (0.072, 0.080, 0.069), 0.65, 0.28)
    brass = bucket("Studio_Gate_Diagonals", (0.40, 0.34, 0.19), 0.70, 0.20)
    stone = bucket("Studio_Basalt_Base", (0.214, 0.202, 0.165))
    stone_high = bucket("Studio_Basalt_Faces", (0.294, 0.27, 0.208))
    brick = bucket("Damian_Red_Brick_Base", (0.37, 0.19, 0.133))
    retail_shelves = bucket("Patel_Timber_Display", (0.32, 0.244, 0.167), 0.84)
    tile = bucket("Studio_Weathered_Tile", (0.325, 0.192, 0.131))
    red = bucket("Studio_Shop_Oxide_Red", (0.54, 0.108, 0.060))
    bank_blue = bucket("Studio_HDFC_Fascia", (0.018, 0.088, 0.285), 0.62)
    ochre = bucket("Studio_Shop_Ochre", (0.79, 0.51, 0.20))
    plaque = Bucket("V1_Bandra_Studio_Gate_Nameplate",
                    M("bandra_Studio_Gate_Nameplate", (1, 1, 1), 0.65, tex=PLATE_TEXTURE))
    shelter_green = bucket("Hill_Shelter_Deep_Green", (0.064, 0.19, 0.132), 0.66, 0.12)
    apron = bucket("Studio_Concrete_Apron", (0.44, 0.403, 0.337), 0.94)
    glass = [bucket(f"Studio_Glazing_{index}", tint, 0.28 + 0.065 * index, 0.14)
             for index, tint in enumerate(((0.15, 0.265, 0.291), (0.206, 0.329, 0.341),
                                          (0.121, 0.198, 0.216), (0.196, 0.244, 0.226)))]

    for points in plan["apron"]:
        apron.face([(x, -z, 0.042) for x, z in points], (0, 0, 1))
    add(apron, "ground", solid=True)

    for index, building in enumerate(plan["buildings"]):
        style, ring = building["style"], building["ring"]
        floors, story = building["floors"], building["height"]
        height = floors * story
        for points in building["roof"]:
            sill.face([(x, -z, height - 0.07) for x, z in points], (0, 0, 1))
        render_index = {"patel": 0, "damian": 1, "bank": 1}.get(style, (2, 3, 0)[index % 3])
        render = (cream, white, sand, gray)[render_index]
        edges = list(zip(ring, ring[1:] + ring[:1]))
        street = min(edges, key=lambda pair: math.dist(
            tuple((a + b) / 2 for a, b in zip(*pair)), building["frontage"]))
        for a, b in edges:
            frame, run = edge(a, b)
            front = (a, b) == street
            wall_bottom = story if front and style == "patel" else -0.02
            frame.quad(shells[render_index], 0, run, wall_bottom, height, 0)
            frame.box(sill, 0, run, height - 0.10, height + 0.26, -0.28, 0.15, "FLRTB")
            if style == "damian" and (front or run > 13.0):
                for level in range(floors):
                    y = level * story
                    frame.box(white, 0, run, y + 0.12, y + (0.32 if level == 0 else 0.68),
                              -0.02, 0.36 if front else 0.18, "FLRTB")
                    opening_top = y + story - 0.28
                    pane_count = max(3, round(run / 1.58))
                    for bay in range(pane_count):
                        lo, hi = (bay + 0.025) * run / pane_count, (bay + 0.975) * run / pane_count
                        frame.quad(glass[(bay + level) % 3], lo, hi, y + 0.66, opening_top, 0.045)
                        frame.quad(dark, lo - 0.048, lo + 0.018, y + 0.66, opening_top, 0.055)
                        frame.quad(glass[0 if level == 0 else 2], lo, hi, y + 0.71, y + 0.91, 0.052)
                        frame.quad(dark, lo, hi, opening_top - 0.13, opening_top - 0.094, 0.060)
                    frame.box(white, 0, run, opening_top, y + story, -0.02, 0.24, "FLRTB")
                if front:
                    frame.box(white, 0.45, run * 0.63, story - 0.12, story + 0.46, 0.1, 0.41, "FLRTB")
                    write_sign(frame, red, "Damian", run * 0.33, story + 0.01, 0.423, run * 0.55, 0.34)
                    # The showroom's published elevation places Royal China
                    # above the highest glazing and the department list just
                    # below the furniture showroom's red nameplate.
                    frame.box(white, 0.21, run - 0.21, height - 0.67, height - 0.14,
                              0.025, 0.29, "FLRTB")
                    write_sign(frame, dark, "Royal China", run * 0.50, height - 0.55, 0.295,
                               run * 0.31, 0.29)
                    frame.box(recess, run * 0.16, run * 0.84, story - 0.51, story - 0.27,
                              0.061, 0.10, "FLRTB")
                    write_sign(frame, white, "DESIGN CONSULTANTS  /  INTERIORS  /  FURNITURE",
                               run * 0.50, story - 0.464, 0.104, run * 0.61, 0.11)
                continue
            if front and style in ("patel", "bank"):
                bands = ((0.08, run * 0.34, ochre, "PATEL ENTERPRISE", dark),
                         (run * 0.35, run - 0.08, red, "PATEL PROVISION STORES", white))
                if style == "bank":
                    bands = ((0.08, run - 0.08, bank_blue, "HDFC BANK", white),)
                if style == "patel":
                    build_patel_displays(frame, bands, shells[render_index], retail_shelves,
                                         dark, ochre, red, white, shelter_green)
                for lo, hi, sign, label, text in bands:
                    if style == "bank":
                        frame.quad(recess, lo, hi, 0.08, 2.66, 0.035)
                    frame.box(sign, lo, hi, 2.45, 3.02, 0.03, 0.33, "FLRTB")
                    write_sign(frame, text, label, (lo + hi) / 2, 2.60, 0.345, (hi - lo) * 0.90, 0.24)
                    if style == "bank":
                        panels = max(1, round((hi - lo) / 1.4))
                        for bay in range(panels):
                            p0 = lo + (hi - lo) * bay / panels
                            p1 = lo + (hi - lo) * (bay + 1) / panels
                            frame.quad(glass[(bay + 1) % len(glass)], p0 + 0.055, p1 - 0.055,
                                       0.38, 2.39, 0.054)
                            frame.quad(dark, p0, p0 + 0.063, 0.08, 2.48, 0.073)
            for level in range(floors):
                if level == 0 and front and style in ("patel", "bank"):
                    continue
                y = level * story
                continuous = style == "patel" and front
                count = max(1, round(run / (2.34 if continuous else 2.8)))
                if continuous:
                    frame.box(sill, 0.06, run - 0.06, y + 0.02, y + 0.19, -0.015, 0.58, "FLRTB")
                    frame.box(cream, 0.08, run - 0.08, y + 0.19, y + 0.52, 0.36, 0.545, "FLRTB")
                    frame.box(sill, 0.08, run - 0.08, y + 1.31, y + 1.355, 0.51, 0.55, "FLRTB")
                    for slot in range(1, max(2, round(run / 0.20))):
                        x = slot * run / max(2, round(run / 0.20))
                        frame.quad(dark, x - 0.021, x + 0.021, y + 0.51, y + 1.31, 0.542)
                    frame.box(sill, 0.06, run - 0.06, y + story - 0.24, y + story - 0.08,
                              0.01, 0.51, "FLRTB")
                for bay in range(count):
                    x = (bay + 0.5) * run / count
                    half = min(0.91, run * 0.34 / count)
                    front_plane = 0.52 if continuous else 0.13
                    window_base = 0.52 if continuous else 0.88
                    frame.quad(recess, x - half - 0.09, x + half + 0.09, y + window_base,
                               y + story - 0.46, 0.018)
                    frame.quad(glass[(bay + level + index) % len(glass)], x - half, x + half,
                               y + window_base + 0.07, y + story - 0.54, 0.037)
                    frame.quad(sill, x - 0.028, x + 0.028, y + window_base + 0.04,
                               y + story - 0.52, 0.049)
                    if not front:
                        continue
                    frame.box(sill, x - half - 0.09, x + half + 0.09, y + window_base - 0.055,
                              y + window_base + 0.029, -0.01, front_plane, "FLRT")
                    frame.box(render, x - half - 0.12, x + half + 0.12, y + story - 0.49,
                              y + story - 0.39, -0.01, front_plane, "FLRTB")
                    if style in ("tower", "residential") and level > 0 and (bay + index) % 3 != 1:
                        lo, hi = x - half - 0.08, x + half + 0.08
                        frame.box(sill, lo, hi, y + 0.52, y + 0.64, 0.024, 0.42, "FLRT")
                        frame.box(dark, lo, hi, y + 1.29, y + 1.34, 0.405, 0.442, "FLRT")
                        for pole in range(5):
                            pos = lo + (hi - lo) * pole / 4.0
                            frame.quad(dark, pos, pos + 0.021, y + 0.64, y + 1.30, 0.432)

    for style, path in plan["walls"]:
        for a, b in zip(path, path[1:]):
            frame, run = edge(a, b)
            if style == "damian":
                frame.box(brick, 0, run, 0.03, 0.49, -0.17, 0.17, "FKLRT")
                frame.box(white, 0, run, 1.04, 1.12, -0.12, 0.12, "FKLRT")
                count = max(2, round(run / 0.31))
                for index in range(count):
                    x = (index + 0.5) * run / count
                    frame.prism(white, [(x - 0.043, .47), (x + 0.043, .47), (x + 0.032, .68),
                                        (x + 0.062, .90), (x + 0.037, 1.06), (x - 0.037, 1.06),
                                        (x - 0.062, .90), (x - 0.032, .68)], -.041, .041)
                continue
            textured = style in ("studio", "stone", "garden")
            finish = stone if textured else shells[0]
            top = 0.83 if style == "garden" else 1.03
            frame.box(finish, 0, run, -0.018, top, -0.17, 0.17, "FKLRT")
            frame.box(sill, 0, run, top - 0.01, top + 0.08, -0.215, 0.215, "FKLRT")
            count = max(1, round(run / 0.47))
            for index in range(count):
                pos = (index + 0.5) * run / count
                if textured:
                    for row in range(3):
                        lo, hi = max(0.025, pos - 0.16), min(run - 0.025, pos + 0.16)
                        frame.quad(stone_high, lo, hi, 0.10 + row * (top - 0.14) / 3,
                                   0.27 + row * (top - 0.14) / 3, -0.173)
                        frame.quad(stone_high, lo, hi, 0.13 + row * (top - 0.16) / 3,
                                   0.28 + row * (top - 0.16) / 3, 0.173)
                frame.box(dark, pos - 0.015, pos + 0.015, top + 0.075, top + 0.80, -0.02, 0.02, "FKLRT")
            frame.box(dark, 0, run, top + 0.74, top + 0.78, -0.024, 0.024, "FKLRT")
            if style == "garden":
                for pos in (0.20, run - 0.20):
                    frame.box(finish, pos - 0.14, pos + 0.14, -0.015, top + 0.83, -0.22, 0.22, "FKLRT")
                    frame.box(sill, pos - 0.19, pos + 0.19, top + 0.83, top + 0.905, -0.23, 0.23, "FKLRT")

    # Reverse the studio gate and guardroom frames so positive depth faces
    # the street, toward positive game z.
    gate_frame, width = edge(*reversed(plan["gate"]))
    frame = gate_frame
    for x in (0, width):
        frame.box(shells[0], x - 0.235, x + 0.235, -0.025, 2.58, -0.27, 0.27, "FKLRT")
        frame.box(white, x - 0.28, x + 0.28, 2.52, 2.68, -0.31, 0.31, "FKLRTB")
        frame.box(dark, x - 0.093, x + 0.093, 2.68, 2.98, -0.096, 0.096, "FKLRT")
        frame.box(glass[3], x - 0.076, x + 0.076, 2.76, 2.92, -0.103, 0.103, "FKLRT")
    for start, end in ((0.206, width / 2 - 0.032), (width / 2 + 0.032, width - 0.206)):
        frame.box(dark, start, end, 0.09, 0.245, -0.076, 0.076, "FKLRTB")
        frame.box(dark, start, end, 2.31, 2.42, -0.076, 0.076, "FKLRTB")
        frame.box(dark, start, start + 0.058, 0.09, 2.42, -0.072, 0.072, "FKLRT")
        frame.box(dark, end - 0.058, end, 0.09, 2.42, -0.072, 0.072, "FKLRT")
        frame.box(gate_iron, start, end, 0.24, 2.31, -0.05, -0.021, "FKLRT")
        for stripe in range(-17, 18):
            x = start + stripe * 0.145
            points = clip_rect([(x, 0.25), (x + 0.027, 0.25), (x + 1.47, 2.31),
                                (x + 1.443, 2.31)], start + 0.063, end - 0.063, 0.25, 2.30)
            if points:
                brass.face([frame.p(a, y, 0.013) for a, y in points], frame.nb)
    frame.box(white, -1.72, -0.25, 1.06, 1.87, 0.210, 0.262, "FKLRTB")
    frame.quad(plaque, -1.72, -0.25, 1.06, 1.87, 0.264, uv=((1, 0), (0, 0), (0, 1), (1, 1)))

    frame, run = edge(*reversed(plan["hut"]))
    frame.box(shells[0], 0.18, run - 0.18, -0.02, 2.48, -2.69, -0.06, "FKLRT")
    frame.quad(recess, 0.72, run - 0.68, 0.91, 2.03, -0.047)
    for index in range(3):
        x = 0.72 + index * (run - 1.44) / 3
        frame.quad(glass[index], x + 0.045, x + (run - 1.44) / 3 - 0.04, 0.94, 2.0, -0.034)
    roof_ends = (-0.05, run + 0.05)
    for d0, y0, d1, y1 in ((0.12, 2.42, -1.42, 3.08), (-1.42, 3.08, -2.91, 2.42)):
        tile.face([frame.p(x, y, d) for x, y, d in
                   ((roof_ends[0], y0, d0), (roof_ends[1], y0, d0),
                    (roof_ends[1], y1, d1), (roof_ends[0], y1, d1))], (0, 0, 1))
        for index in range(max(1, round(run / 0.22))):
            x = min(run, index * 0.22)
            sill.face([frame.p(a, y, d) for a, y, d in
                       ((x, y0 + .013, d0), (x + .032, y0 + .013, d0),
                        (x + .032, y1 + .013, d1), (x, y1 + .013, d1))], (0, 0, 1))

    frame, run = edge(*plan["shelter"])
    frame.box(shelter_green, 0, run, 2.27, 2.53, -0.70, 0.60, "FKLRTB")
    frame.box(shelter_green, 0.20, run - 0.20, 0.50, 0.66, -0.58, -0.13, "FKLRTB")
    for x in (0.16, run / 2, run - 0.16):
        frame.box(shelter_green, x - 0.045, x + 0.045, 0.02, 2.37, -0.65, -0.56, "FKLRT")
    for lo, hi in ((0.20, run / 2 - 0.06), (run / 2 + 0.06, run - 0.20)):
        frame.box(glass[3], lo, hi, 0.70, 2.27, -0.63, -0.60, "FKLRT")
    frame.box(shelter_green, 0.07, 0.18, 0.02, 2.37, 0.47, 0.56, "FKLRT")
    frame.box(shelter_green, run - 0.18, run - 0.07, 0.02, 2.37, 0.47, 0.56, "FKLRT")

    for material in (cream, white, gray, sand, recess, sill, dark, brass, stone_high, tile, red, bank_blue, ochre, plaque, *glass):
        add(material, "architecture")
    for material in (*shells, stone, brick, gate_iron, shelter_green, retail_shelves):
        add(material, "architecture", solid=True)


def build_hill_planting(shrubs, median, median_height, bucket, add):
    from bandra_promenade import build_shrub

    rng = random.Random(398)
    bark = bucket("Hill_Garden_Stems", (0.13, 0.09, 0.054), 0.94)
    leaves = [bucket(f"Hill_Hedge_Leaf_{index}", color, 0.92) for index, color in enumerate(
        ((0.052, 0.145, 0.04), (0.093, 0.211, 0.055), (0.14, 0.253, 0.071)))]
    blooms = {"pink": [bucket("Hill_Pink_Flowers", (0.55, 0.145, 0.29), 0.89)]}
    for x, z, radius, height, blooming in shrubs:
        build_shrub((x, z, radius, height, "pink" if blooming else "", -0.018), rng, bark, leaves, blooms)
    for index, (x, z, radius) in enumerate(median):
        build_shrub((x, z, radius, 0.25 + 0.055 * (index % 3), "", median_height), rng, bark, leaves, blooms)
        if index % 12 == 5 and radius > 0.32:
            build_shrub((x, z, radius, 0.64 + 0.04 * (index % 4), "pink", median_height),
                        rng, bark, leaves, blooms)
    for material in (bark, *leaves, *blooms["pink"]):
        material.mat.use_backface_culling = False
        add(material, "vegetation")

