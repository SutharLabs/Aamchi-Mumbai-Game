"""Bake original streetscape around the Vaidya Marg gameplay extension.

November 2026 mapped footprints and routes supply the near frontage. The July
2026 wide extract supplies the C-type ONGC parcel and its five apartment blocks.
The MHADA area plan and the IES campus record establish adjacent land uses.
Marian Terrace uses the municipal survey recorded in the 2024 High Court order
and the contemporary street photograph. The observed near façades use the
February 2026 Street View survey. Other unmapped heights are estimates.
"""

import hashlib
import json
import math
from pathlib import Path

from marathi_sign_art import SAMATA_FASCIA, SAMATA_FASCIA_SIZE
import random
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
REFERENCE = ROOT / "assets/maps/reference"
MODERN = REFERENCE / "bandra-ranwar-modern-osm-2026-11-20/bandra-ranwar-modern.osm"
WIDE = REFERENCE / "bandra-ranwar-wide-osm-2026-07-15/bandra-wide.osm"
ROUTE = ROOT / "prototype/world/areas/ranwar_v1/vaidya-roads.json"
PLAN = HERE / "out/vaidya-context.json"
FRONTAGE_PLAN = HERE / "out/vaidya-frontages.json"
PREFIX = "V1_VaidyaContext"
MARIAN_TERRACE = 440051795
# Style, midpoint of the observed face in game metres, and wall colour.
STREET_FRONTS = {
    356414913: ("Kinara", (393.58, -320.36), (0.78, 0.76, 0.70)),
    356414936: ("Phalshruti", (414.86, -330.39), (0.72, 0.63, 0.50)),
    440050421: ("Rukhsana", (362.45, -219.21), (0.75, 0.69, 0.57)),
    356425945: ("Chapel_Avenue", (377.15, -200.84), (0.79, 0.76, 0.66)),
    519421207: ("Parijat_B", (369.23, -361.74), (0.75, 0.73, 0.66)),
    519421216: ("Kamal_Pushpa_B", (353.07, -402.37), (0.71, 0.71, 0.64)),
}
# The mapped shop pins project to these bays on Chapel Avenue's surveyed face.
CHAPEL_AVENUE_SHOPS = {
    3: ("MAMTA MEDICAL", "GENERAL STORE", 0.22),  # OSM node 5245907849
    5: ("RETROZ THE CAFE", None, 0.22),           # OSM node 12307927827, Shop 2
    6: ("DIMSUM WŪ", None, 0.25),                # OSM node 11339568160, Shop 1
}

# (OSM way, fallback floors, material group, facade type)
BUILDINGS = (
    (356414913, 4, "sand", "balcony"),       # Kinara
    (356414936, 5, "stone", "banded"),       # Phalshruti
    (356414925, 7, "rose", "balcony"),       # Swayam Siddha
    (356414944, 4, "sand", "balcony"),       # Nisarg Datta
    (519421198, 6, "stone", "banded"),       # Parijat and Kamal Pushpa
    (519421203, 7, "sand", "balcony"),
    (519421207, 7, "rose", "balcony"),
    (519421212, 8, "stone", "banded"),
    (519421216, 8, "sand", "banded"),
    (356425945, 5, "sand", "balcony"),       # Chapel Avenue
    (440050421, 4, "rose", "balcony"),       # Rukhsana Manor
    (MARIAN_TERRACE, 3, "sand", "masonry"), # G+2 with a light roof shed, Marian Terrace
    (356426004, 2, "rose", "balcony"),       # Patel House
    (255363714, 3, "sand", "campus"),        # St Aloysius High School
    (356414965, 6, "stone", "banded"),       # Apartment block northeast of the hospital
    (356414975, 5, "stone", "banded"),       # MTNL quarters on the wide map
    (542730547, 5, "sand", "estate"),        # C-2 Geleki
    (542730548, 5, "sand", "estate"),
    (542730549, 5, "stone", "estate"),
    (542730550, 5, "sand", "estate"),
    (542730551, 5, "stone", "estate"),       # C-1 Ankleshwar
)
PLOTS = (
    (1335347046, "court", 3, True),          # Parijat
    (1335347047, "court", 3, True),          # Kamal Pushpa
    (31144296, "hospital", 3, False),        # Lilavati campus, behind the hero frontage
    (431058178, "lawn", 2, False),           # Mount Carmel cemetery edge
    (237027561, "court", 4, True),           # IES campus
    (1413259195, "lawn", 6, True),           # ONGC C-type colony
)
PLAYABLE_ROADS = {
    411094964: 3.0, 31217228: 2.7, 1145066138: 2.25, 571791047: 3.30,
    1145066140: 3.30, 1472187612: 2.85, 1145066139: 2.85,
    1502741460: 2.55, 1545067173: 2.55, 1502741459: 2.45, 31151958: 2.45,
    31151962: 2.45, 31217225: 1.05,
}
SCENIC_ROADS = {
    1145063878: 3.3, 1145063879: 3.3, 22859779: 3.25, 1081349388: 3.25,
    771929848: 3.25, 1564730828: 3.25, 1564730829: 3.25, 1140711299: 3.25,
    1081349387: 3.25, 1493792224: 3.25,
    1472191787: 1.65, 1472191788: 1.65, 1472191789: 1.65, 1472191790: 1.65,
    1472191791: 1.60, 1472191792: 1.60, 1473512475: 1.65, 1473512476: 1.65,
    1473512477: 1.65, 1473512478: 1.60, 1473512479: 1.60, 1472002710: 1.7,
    1472002711: 0.95, 1472025703: 2.05, 1472025704: 1.70, 1472025705: 1.7,
    1472025706: 1.65, 1472025707: 1.65, 1472025708: 1.65, 793812626: 1.8,
}
SOURCE_LINKS = (
    "https://mhada.gov.in/sites/default/files/Fig.%202-CRZ%20Map-MHADA-Bandra%20location.pdf",
    "https://www.ies.edu/architecture/contact-us/",
    "https://www.lilavatihospital.com/contact-us",
    "https://indiankanoon.org/doc/48730362/",
    "https://www.hindustantimes.com/cities/mumbai-news/hc-restrains-bmc-from-demolishing-bandra-building-101708193515158.html",
    "https://www.samatabank.com/branches",
    "https://pinkcowfashions.com/",
    "https://www.district.in/dining/mumbai/retroz-the-cafe-reclamation-bandra-west",
    "https://www.district.in/dining/mumbai/dimsum-w-reclamation-bandra-west",
    # February 2026 Street View. Survey input only.
    "https://www.google.com/maps/@?api=1&map_action=pano&pano=ho-ZVbYefDj8wLUGt7SN7w&heading=60",
    "https://www.google.com/maps/@?api=1&map_action=pano&pano=A4z4KXA9cpblcH9ExMn3kA&heading=60",
    "https://www.google.com/maps/@?api=1&map_action=pano&pano=NfcVqGh0C2uhKnjHKwccJQ&heading=271",
    "https://www.google.com/maps/@?api=1&map_action=pano&pano=yXGh0wyNU2FHlrtQGlys7Q&heading=101",
    "https://www.google.com/maps/@?api=1&map_action=pano&pano=zb76a3DC3uSoOq14ERoEPA&heading=283",
    "https://www.google.com/maps/@?api=1&map_action=pano&pano=5bFmw5BIWZi06kAQ3LwTcw&heading=151",
    "https://www.google.com/maps/@?api=1&map_action=pano&pano=cr966J018tK2T6pHjg102A&heading=151",
    "https://etenders.gov.in/eprocure/app?component=%24DirectLink&page=FrontEndViewTender"
    "&service=direct&sp=SGNDNF3CFlKvG6vE%2FMibBaA%3D%3D",
)


def load_map(path):
    xml = path.read_bytes()
    if len(xml) > 8_000_000 or b"<!DOCTYPE" in xml.upper():
        raise ValueError(f"Unexpected content in pinned OSM extract {path.name}")
    root = ET.fromstring(xml)
    nodes = {}
    for node in root.findall("node"):
        east = (float(node.attrib["lon"]) - 72.8260536) * 105220.0
        north = (float(node.attrib["lat"]) - 19.0546940) * 111320.0
        nodes[node.attrib["id"]] = (round(0.11401 * east - 0.99347 * north, 4),
                                    round(-0.99347 * east - 0.11401 * north, 4))
    return {
        int(way.attrib["id"]): ({tag.attrib["k"]: tag.attrib["v"] for tag in way.findall("tag")},
                                [nodes[node.attrib["ref"]] for node in way.findall("nd")])
        for way in root.findall("way")
    }


def pieces(shape, kind):
    if shape.is_empty:
        return
    if shape.geom_type == kind:
        yield shape
    elif hasattr(shape, "geoms"):
        for part in shape.geoms:
            yield from pieces(part, kind)


def prepare():
    from shapely import constrained_delaunay_triangles
    from shapely.affinity import rotate, translate
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.ops import unary_union

    modern, wide = load_map(MODERN), load_map(WIDE)
    merged = wide | modern
    land_scope = box(340, -462, 712, -148)
    original = json.loads((HERE.parent / "scene.json").read_text(encoding="utf-8"))
    previously_built = {b["way"] for b in original["buildings"]}

    def triangle_plan(shape):
        return [list(tri.exterior.coords)[:-1] for poly in pieces(shape, "Polygon")
                if poly.area >= 0.03 for tri in constrained_delaunay_triangles(poly).geoms if tri.area >= 0.0001]

    def polygon(way):
        result = Polygon(merged[way][1])
        if not result.is_valid or result.area < 0.5:
            raise ValueError(f"Invalid Vaidya context polygon {way}")
        return result

    frontage_bytes = FRONTAGE_PLAN.read_bytes()
    frontage = json.loads(frontage_bytes)
    actual_road = unary_union([Polygon(face) for face in frontage["road"]])
    actual_walk = unary_union([Polygon(face) for face in frontage["walk"]])

    route_rings = []
    for way, half in PLAYABLE_ROADS.items():
        if way in merged:
            route_rings.append(LineString(merged[way][1]).buffer(half))
    reserved_road = unary_union(route_rings)
    footpath_reserve = []
    route_digest = None
    if ROUTE.is_file():
        route_bytes = ROUTE.read_bytes()
        route = json.loads(route_bytes)
        route_digest = hashlib.sha256(route_bytes).hexdigest()
        game = [LineString(item["points"]).buffer(float(item["width_m"]) / 2)
                for item in route["roads"] if len(item["points"]) >= 2]
        if game:
            reserved_road = unary_union(game)
        footpath_reserve = [LineString(item["points"]).buffer(float(item["width_m"]) / 2 + 0.2)
                            for item in route["footways"] if len(item["points"]) >= 2]

    drive_axes = [LineString(merged[w][1]).buffer(half) for w, half in SCENIC_ROADS.items() if w in merged]
    drives = unary_union(drive_axes).intersection(land_scope)
    main_shells = [polygon(237027564), polygon(635504469)]
    buildings, exclusions, adaptations = [], [], []
    reserved_road = reserved_road.union(actual_road)
    traversal_space = reserved_road.union(actual_walk).union(unary_union(footpath_reserve))
    for way, fallback, palette, style in BUILDINGS:
        if way in previously_built:
            exclusions.append((way, "present in the original district scene"))
            continue
        outline = polygon(way)
        tags = merged[way][0]
        raw_level = tags.get("building:levels", "")
        floor_count = int(raw_level) if raw_level.isdecimal() else fallback
        interference = outline.intersection(traversal_space).area
        if interference > 0.05:
            free = list(pieces(outline.difference(traversal_space.buffer(0.30)), "Polygon"))
            repaired = max(free, key=lambda shape: shape.area) if free else None
            if repaired is None or repaired.area < outline.area * 0.76:
                raise ValueError(f"Mapped building {way} needs a site decision to keep traversal clear")
            adaptations.append({"way": way, "name": tags.get("name", ""),
                                "traversal_overlap_m2": round(interference, 2),
                                "footprint_trim_m2": round(outline.area - repaired.area, 2)})
            outline = repaired
        buildings.append({"way": way, "name": tags.get("name", ""),
                          "ring": list(outline.exterior.coords)[:-1], "roof": triangle_plan(outline),
                          "floors": min(12, max(1, floor_count)), "palette": palette, "style": style,
                          "snapshot": "November" if way in modern else "July"})
        main_shells.append(outline)

    # OSM maps the IES campus and internal service network as a parcel. A low
    # context mass follows the mapped parcel's long edge and leaves its drives open.
    ies = polygon(237027561)
    ies_available = ies.buffer(-6.8).difference(drives.buffer(2.0))
    wing = max(pieces(ies_available, "Polygon"), key=lambda shape: shape.area)
    anchor = wing.representative_point()
    envelope = list(ies.minimum_rotated_rectangle.exterior.coords)
    a, b = max(zip(envelope, envelope[1:]), key=lambda edge: math.dist(*edge))
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    radius = min(13.0, anchor.distance(wing.boundary) * 0.94)
    approximate_wing = translate(rotate(box(-radius * 0.86, -radius * 0.42, radius * 0.86, radius * 0.42),
                                        angle, origin=(0.0, 0.0), use_radians=True), anchor.x, anchor.y)
    if approximate_wing.area > 65.0:
        buildings.append({"way": None, "name": "IES campus context wing", "ring": list(approximate_wing.exterior.coords)[:-1],
                          "roof": triangle_plan(approximate_wing), "floors": 3, "palette": "sand", "style": "campus",
                          "snapshot": "Authored within OSM 237027561"})
        main_shells.append(approximate_wing)
    shells = unary_union(main_shells)
    paved_reserve = reserved_road.buffer(1.92).union(actual_walk).union(unary_union(footpath_reserve))
    backdrop_drives = drives.difference(paved_reserve).difference(shells.buffer(0.30))
    frontage_plants = [Point(row[:2]) for row in frontage.get("trees", [])]
    planting = []
    walls, grounds = [], []
    forest = frontage_plants.copy()

    for way, surface, amount, walled in PLOTS:
        site = polygon(way)
        if way == 31144296:
            site = site.intersection(box(434, -340, 516, -214))
        patch = site.intersection(land_scope).difference(paved_reserve).difference(drives).difference(shells)
        grounds.append({"site": way, "style": surface, "triangles": triangle_plan(patch)})
        free = patch.buffer(-2.8).difference(shells.buffer(2.5))
        if walled:
            edge = site.boundary.difference(paved_reserve.buffer(0.55)).difference(drives.buffer(1.12)).difference(shells.buffer(0.84))
            runs = [list(line.coords) for line in pieces(edge, "LineString") if line.length >= 1.6]
            walls.append({"site": way, "runs": runs})
        if free.is_empty:
            continue
        rng = random.Random(way)
        min_x, min_z, max_x, max_z = free.bounds
        count = 0
        for _ in range(120):
            point = Point(round(rng.uniform(min_x, max_x), 2), round(rng.uniform(min_z, max_z), 2))
            if free.covers(point) and all(point.distance(other) >= 6.6 for other in forest):
                style = "mature" if count % 3 else "upright"
                planting.append((point.x, point.y, style, round(rng.uniform(7.1, 10.8), 2),
                                 round(rng.uniform(2.6, 4.1), 2), round(rng.uniform(0, math.tau), 2)))
                forest.append(point)
                count += 1
                if count >= amount:
                    break

    context_ground = unary_union([polygon(way) for way, *_ in PLOTS] + [backdrop_drives, shells])
    context_ground = context_ground.buffer(15.0).intersection(land_scope).difference(box(-1000, -1000, 382.48, 1000))
    context_shell_overlap = sum(Polygon(entry["ring"]).intersection(traversal_space).area for entry in buildings)
    boundary_overlap = sum(LineString(line).buffer(0.155).intersection(traversal_space).area
                           for wall in walls for line in wall["runs"])
    plan = {"buildings": buildings, "building_exclusions": exclusions, "building_adaptations": adaptations,
            "walls": walls, "grounds": grounds,
            "terrain": triangle_plan(context_ground), "backdrop_drives": triangle_plan(backdrop_drives), "trees": planting,
            "source_links": SOURCE_LINKS, "playable_route_sha256": route_digest,
            "frontage_plan_sha256": hashlib.sha256(frontage_bytes).hexdigest(),
            "verified": {"route_overlap_m2": round(backdrop_drives.intersection(reserved_road).area, 4),
                         "building_overlap_m2": round(backdrop_drives.intersection(shells).area, 4),
                         "context_shell_traversal_overlap_m2": round(context_shell_overlap, 4),
                         "boundary_traversal_overlap_m2": round(boundary_overlap, 4),
                         "backdrop_drive_m2": round(backdrop_drives.area, 2)}}
    PLAN.parent.mkdir(exist_ok=True)
    PLAN.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"Vaidya context: {len(buildings)} buildings, {len(walls)} boundary parcels, {len(planting)} trees")
    print(plan["verified"])


def build(collection):
    import bpy
    from L2_facades import Bucket, Frame, M
    from ranwar_v1_trees import plant_tree

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    made = []

    def bucket(name, color, rough=0.88, metal=0.0):
        return Bucket(f"{PREFIX}_{name}", M(f"vaidya_context_{name}", color, rough, metal=metal), uv=2.5)

    def finish(mesh, section, way=None, solid=False):
        if not mesh.f:
            return
        obj = mesh.build(collection)
        obj["vaidya_section"] = section
        if way is not None:
            obj["osm_way"] = way
        if solid:
            obj["vaidya_collision"] = True
        made.append(obj)

    def flat(mesh, triangles, height):
        for triangle in triangles:
            mesh.face([(x, -z, height) for x, z in triangle], (0.0, 0.0, 1.0))

    def edges(ring, closed):
        ends = ring[1:] + ring[:1] if closed else ring[1:]
        area = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(ring, ends))
        hand = 1 if area >= 0 or not closed else -1
        for a, b in zip(ring, ends):
            length = math.dist(a, b)
            if length <= 0.025:
                continue
            along = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
            yield Frame(a, along, (hand * along[1], -hand * along[0])), length

    def marian_terrace(building):
        # Municipal survey, 68 Chapel Road. The trimmed public-walk seam reserves
        # 0.30 m beyond the facade. Bank and window details project up to 0.19 m.
        wall = bucket("Marian_Masonry", (0.58, 0.54, 0.45), 0.91)
        lime = bucket("Marian_Aged_Plaster", (0.75, 0.70, 0.57), 0.94)
        stone = bucket("Marian_Stone_Trim", (0.56, 0.51, 0.41), 0.89)
        glass = bucket("Marian_Deep_Glass", (0.23, 0.28, 0.25), 0.48)
        iron = bucket("Marian_Grilles", (0.25, 0.24, 0.21), 0.73, 0.22)
        roof = bucket("Marian_Sheet_Roof", (0.47, 0.48, 0.44), 0.76, 0.18)
        fascia = bucket("Marian_Bank_Fascia", (0.76, 0.75, 0.69), 0.86)
        bank_blue = Bucket("Marian_Bank_Shaped_Fascia", M("marian_bank_shaped_fascia", (1.0, 1.0, 1.0), .87, tex=SAMATA_FASCIA))
        bank_backing = bucket("Marian_Bank_Blue_Backplate", (37 / 255, 55 / 255, 109 / 255), .87)
        eave = 8.80
        ring = building["ring"]
        perimeter = list(edges(ring, closed=True))
        front, width = max(perimeter, key=lambda item: item[1] if item[0].n[1] < -0.8 else 0.0)

        for frame, length in perimeter:
            frame.quad(wall, 0.0, length, 0.02, eave, 0.0)
            frame.box(stone, 0.0, length, 0.02, 0.45, 0.005, 0.11)
            for y in (2.94, 5.90, 8.64):
                frame.box(stone, 0.0, length, y, y + 0.13, 0.01, 0.16, "FTB")
            if length < 3.15:
                continue
            bays = max(1, round(length / 2.7))
            for i in range(bays):
                at = (i + 0.5) * length / bays
                for floor in ((1, 2) if frame is front else (0, 1, 2)):
                    y = 0.98 + floor * 2.94
                    frame.box(lime, at - 0.68, at + 0.68, y - 0.11, y + 1.47, 0.01, 0.062)
                    frame.quad(glass, at - 0.55, at + 0.55, y, y + 1.34, 0.078)
                    frame.box(stone, at - 0.73, at + 0.73, y - 0.12, y - 0.022, 0.043, 0.145)
                    for offset in (-0.47, -0.23, 0.0, 0.23, 0.47):
                        frame.box(iron, at + offset - 0.018, at + offset + 0.018,
                                  y + 0.04, y + 1.31, 0.085, 0.115, "FT")
                    frame.box(iron, at - 0.52, at + 0.52, y + 0.70, y + 0.724, 0.097, 0.125, "F")
        front.box(stone, 0.17, width - 0.17, 0.10, 2.33, 0.015, 0.055)
        for fraction in (0.20, 0.49, 0.81):
            at = width * fraction
            half = min(0.84, width * 0.123)
            front.quad(fascia, at - half, at + half, 0.18, 2.31, 0.073)
            for y in (0.26 + i * 0.105 for i in range(19)):
                front.box(stone, at - half, at + half, y, y + 0.019, 0.068, 0.09, "F")
            for offset in (-0.85, -0.56, -0.28, 0.0, 0.28, 0.56, 0.85):
                post = at + half * offset
                front.box(iron, post - 0.018, post + 0.018, 0.20, 2.32, 0.084, 0.124)
            for y in (0.44, 1.12, 2.13):
                front.box(iron, at - half, at + half, y, y + 0.044, 0.092, 0.137, "F")
        front.box(fascia, 0.27, width - 0.27, 2.32, 2.79, 0.02, 0.147)
        front.box(lime, 0.25, width - 0.25, 2.79, 2.89, 0.04, 0.190)
        # Separate signs sit on the continuous blue backing as in the photo.
        # Keep their physical aspect ratio so shaping survives mesh projection.
        left_to_right = front.tb[1] * front.nb[0] >= front.tb[0] * front.nb[1]
        u0, u1 = (0, 1) if left_to_right else (1, 0)
        front.quad(bank_backing, 0.37, width - 0.37, 2.35, 2.77, 0.151)
        size_x, size_y = SAMATA_FASCIA_SIZE
        available = (width - 0.74) * 0.5
        panel_width = min(available - 0.045, 0.42 * size_x / size_y)
        for portion in (0.25, 0.75):
            at = 0.37 + (width - 0.74) * portion
            front.quad(bank_blue, at - panel_width * 0.5, at + panel_width * 0.5, 2.35, 2.77, 0.153,
                       uv=((u0, 0), (u1, 0), (u1, 1), (u0, 1)))

        south = min(z for _, z in ring)

        def roof_height(z):
            return eave + 0.51 + (z - south) * 0.037

        flat(wall, building["roof"], eave)
        for triangle in building["roof"]:
            roof.face([(x, -z, roof_height(z)) for x, z in triangle], (0, 0, 1))
        for frame, length in perimeter:
            a = frame.p(0, 0, 0)
            b = frame.p(length, 0, 0)
            roof.face([frame.p(0, eave + 0.08, 0), frame.p(length, eave + 0.08, 0),
                       frame.p(length, roof_height(-b[1]), 0), frame.p(0, roof_height(-a[1]), 0)], frame.nb)
            strips = max(1, round(length / 0.31))
            for i in range(strips):
                at = length * (i + 0.5) / strips
                level = roof_height(-frame.p(at, 0, 0)[1])
                frame.box(roof, at - 0.02, at + 0.02, eave + 0.09, level - 0.01, 0.0, 0.025, "F")

        finish(wall, "architecture", MARIAN_TERRACE, solid=True)
        for mesh in (lime, stone, glass, iron, roof, fascia, bank_backing, bank_blue):
            finish(mesh, "architecture")

    palette = {"sand": (0.62, 0.55, 0.41), "stone": (0.50, 0.51, 0.48), "rose": (0.59, 0.42, 0.36)}
    shells = {key: bucket(f"Building_{key}", paint) for key, paint in palette.items()}
    cream = bucket("Sunshades", (0.68, 0.63, 0.51))
    dusk = bucket("Stairwall", (0.36, 0.34, 0.30))
    glass = bucket("Glazing", (0.12, 0.20, 0.21), 0.36, 0.12)
    iron = bucket("Railing", (0.14, 0.15, 0.14), 0.67, 0.20)
    offwhite = bucket("Frontage_Off_White", (0.83, 0.815, 0.75))
    concrete = bucket("Frontage_Aged_Concrete", (0.65, 0.62, 0.54))
    steel = bucket("Frontage_Grille_Steel", (0.37, 0.39, 0.38), 0.73, 0.27)
    green = bucket("Frontage_Shutter_Green", (0.36, 0.43, 0.34))
    brown = bucket("Frontage_Shutter_Brown", (0.46, 0.35, 0.29))
    sign = bucket("Frontage_Dark_Fascia", (0.263, 0.30, 0.30))

    def lettering(frame, center, height, depth, text, material, *, size=0.18):
        from mathutils import Matrix

        shape = bpy.data.curves.new(text + " letters", "FONT")
        shape.body = text
        shape.align_x = "CENTER"
        shape.align_y = "CENTER"
        shape.size = size
        template = bpy.data.objects.new(text + " temporary", shape)
        collection.objects.link(template)
        bpy.context.view_layer.update()
        mesh = bpy.data.meshes.new_from_object(template.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(template, do_unlink=True)
        bpy.data.curves.remove(shape)
        mesh.materials.append(material)
        obj = bpy.data.objects.new(f"{PREFIX}_{text.replace(' ', '_')}", mesh)
        collection.objects.link(obj)
        x, y, z = frame.p(center, height, depth)
        reading = 1 if frame.tb[1] * frame.nb[0] - frame.tb[0] * frame.nb[1] >= 0 else -1
        obj.matrix_world = Matrix(((reading * frame.tb[0], 0, frame.nb[0], x),
                                   (reading * frame.tb[1], 0, frame.nb[1], y),
                                   (0, 1, 0, z),
                                   (0, 0, 0, 1)))
        obj["vaidya_section"] = "architecture"
        made.append(obj)

    private_frontage_base = Bucket(f"{PREFIX}_Private_Frontage_Base", concrete.mat, uv=2.5)
    private_frontage_wall = Bucket(f"{PREFIX}_Private_Frontage_Masonry", offwhite.mat, uv=2.5)
    private_frontage_gate = Bucket(f"{PREFIX}_Private_Frontage_Gates", steel.mat, uv=2.5)

    def frontage_fence(frame, length, style):
        private = style in {"Kinara", "Phalshruti"}
        gap = min(2.55, length * 0.24) if private else length * 0.23
        middle = length * 0.54
        first, last = middle - gap * 0.5, middle + gap * 0.5
        setback = 0.233 if style == "Kinara" else 0.0
        near, far = 0.16 - setback, 0.24 - setback
        base = private_frontage_base if private else concrete
        masonry = private_frontage_wall if private else offwhite
        end_margin = 0.0 if private else 0.20
        for left, right in ((end_margin, first), (last, length - end_margin)):
            frame.box(base, left, right, 0.02, 0.43, near, far)
            if style != "Phalshruti":
                frame.box(masonry, left, right, 0.43, 0.89, near, far)
                if style == "Kinara":
                    frame.box(masonry, left, right, 0.41, 0.54, near - 0.045, far + 0.061)
                continue
            count = max(1, round((right - left) / 0.42))
            for i in range(count + 1):
                x = left + (right - left) * i / count
                frame.box(masonry, x - 0.047, x + 0.047, 0.41, 0.80, near - 0.005, far + 0.007)
            frame.box(masonry, left, right, 0.79, 0.89, near - 0.01, far + 0.014)
        if not private:
            return

        # Fold both free ends back to the masonry shell, behind the frontage.
        # The patterned spans and the gate meet masonry piers on the same line.
        for left, right in ((0.0, 0.22), (length - 0.22, length)):
            frame.box(masonry, left, right, 0.02, 1.14, -0.49, far)
        for x in (first, last):
            frame.box(masonry, x - 0.095, x + 0.095, 0.02, 1.42, near - 0.05, far + 0.04)
        for i in range(11):
            x = first + gap * i / 10
            frame.box(private_frontage_gate, x - 0.019, x + 0.019, 0.12, 1.32,
                      0.212 - setback, 0.25 - setback)
        for y in (0.19, 0.75, 1.28):
            frame.box(private_frontage_gate, first, last, y, y + 0.039,
                      0.215 - setback, 0.251 - setback)

    def surveyed_frontage(frame, length, style, floor_count, pitch):
        middle = length * 0.5
        piers = max(3, round(length / 2.84))
        if style == "Parijat_B" and piers % 2 == 0:
            piers += 1
        bay = length / piers
        for floor in range(floor_count):
            y = 0.30 + floor * pitch
            if floor == 0:
                if style in {"Chapel_Avenue", "Rukhsana"}:
                    for i in range(piers):
                        a, b = i * bay + 0.30, (i + 1) * bay - 0.30
                        panel = (steel, green, brown)[i % 3]
                        frame.box(dusk, a - 0.07, b + 0.07, 0.34, 2.56, 0.01, 0.075)
                        frame.box(panel, a, b, 0.40, 2.32, 0.07, 0.104)
                        for slat in range(16):
                            h = 0.47 + 0.108 * slat
                            frame.box(concrete, a, b, h, h + 0.014, 0.10, 0.116, "F")
                        frame.box(offwhite, a - 0.16, b + 0.16, 0.03, 0.14, 0.017, 0.20)
                        frame.box(concrete, a - 0.10, b + 0.10, 0.14, 0.32, 0.02, 0.15)
                        shop = CHAPEL_AVENUE_SHOPS.get(i) if style == "Chapel_Avenue" else None
                        if shop:
                            name, subtitle, size = shop
                            center = (a + b) * 0.5
                            frame.box(sign, a, b, 2.33, 2.65, 0.075, 0.117)
                            lettering(frame, center, 2.53 if subtitle else 2.49, 0.122,
                                      name, offwhite.mat, size=size)
                            if subtitle:
                                lettering(frame, center, 2.397, 0.122, subtitle,
                                          offwhite.mat, size=0.115)
                elif style == "Kinara":
                    frame.quad(dusk, 0.08, length - 0.08, 0.16, 2.73, -0.68)
                    for i in range(1, piers):
                        at = i * bay
                        frame.box(offwhite, at - 0.15, at + 0.15, 0.04, 2.93, -0.32, 0.024)
                continue
            balcony = {"Kinara": 0.40, "Phalshruti": 0.76, "Rukhsana": 0.59,
                        "Chapel_Avenue": 0.39, "Parijat_B": 0.51, "Kamal_Pushpa_B": 0.29}[style]
            frame.box(offwhite, 0.07, length - 0.07, y - 0.13, y + 0.06, 0.03, balcony, "FTB")
            for i in range(piers):
                a, b = i * bay + 0.19, (i + 1) * bay - 0.19
                at = (a + b) / 2
                if style == "Parijat_B" and abs(at - middle) < bay * 0.40:
                    continue
                reach = 0.12 if style == "Chapel_Avenue" and (floor + i) % 2 == 0 else balcony - 0.064
                frame.quad(glass, a + 0.10, b - 0.10, y + 0.31, y + 2.31, 0.083)
                frame.box(concrete, a, b, y + 0.18, y + 0.32, 0.05, reach + 0.023)
                frame.box(offwhite, a, b, y + 2.36, y + 2.51, 0.05, reach + 0.055)
                sill = y + 0.86 if style == "Kamal_Pushpa_B" else y + 0.35
                for step in range(7):
                    post = a + (b - a) * step / 6
                    frame.box(steel, post - 0.011, post + 0.011, sill, y + 2.34, reach - 0.022, reach, "FLR")
                for h in (sill + 0.022, y + 1.19, y + 2.27):
                    frame.box(steel, a, b, h, h + 0.026, reach - 0.016, reach + 0.015, "FT")
                if style == "Parijat_B" and (i + floor) % 2:
                    frame.box(offwhite, b - 0.48, b, y + 0.44, y + 0.80, 0.09, 0.27)
            if style == "Parijat_B":
                span = min(0.81, bay * 0.39)
                frame.box(dusk, middle - span, middle + span, y + 0.10, y + 2.77, 0.025, 0.11)
                for row in range(7):
                    h = y + 0.16 + row * 0.36
                    for col in range(4):
                        a = middle - span + col * (span / 2)
                        frame.box(offwhite, a, a + span * 0.27, h, h + 0.20, 0.10, 0.18)
        if style == "Rukhsana":
            frame.prism(concrete, [(middle - 1.34, 2.52), (middle + 1.34, 2.52), (middle, 3.11)], 0.07, 0.20)
            frame.box(sign, middle - 1.08, middle + 1.08, 2.61, 2.85, 0.195, 0.227)
            lettering(frame, middle, 2.74, 0.242, "RUKHSANA MANOR", offwhite.mat)
        elif style in {"Kinara", "Phalshruti", "Chapel_Avenue"}:
            frontage_fence(frame, length, style)

    for building in plan["buildings"]:
        if building["way"] == MARIAN_TERRACE:
            marian_terrace(building)
            continue
        style = building["style"]
        pitch = 3.22 if style == "campus" else 2.91
        floor_zero, floor_count = 0.30, building["floors"]
        height = floor_count * pitch + floor_zero
        surveyed = STREET_FRONTS.get(building["way"])
        paint = shells[building["palette"]]
        close_shell = building["way"] is not None and min(p[0] for p in building["ring"]) < 521
        if close_shell:
            paint = Bucket(f"{PREFIX}_Building_{building['way']}", paint.mat, uv=2.5)
        perimeter = list(edges(building["ring"], closed=True))
        front = None
        if surveyed:
            label, point, color = surveyed
            paint = bucket(f"Building_{label}", color)
            front, _ = min(perimeter, key=lambda edge: math.dist(
                tuple(origin + along * edge[1] * 0.5 for origin, along in zip(edge[0].o, edge[0].t)), point))
        for frame, length in perimeter:
            if frame is front and label == "Kinara":
                frame.quad(paint, 0.0, length, 0.015, 3.05, -0.72)
                frame.quad(paint, 0.0, length, 3.05, height, 0.0)
                paint.face([frame.p(0, 3.05, 0), frame.p(length, 3.05, 0),
                            frame.p(length, 3.05, -0.72), frame.p(0, 3.05, -0.72)], (0, 0, -1))
            else:
                frame.quad(paint, 0.0, length, 0.015, height, 0.0)
            if length < 2.55:
                continue
            if frame is front:
                surveyed_frontage(frame, length, label, floor_count, pitch)
                continue
            count = max(1, round(length / (3.42 if style == "estate" else 2.63)))
            width = length / count
            frame.box(dusk, 0.05, length - 0.05, 0.03, 0.38, 0.01, 0.16, "FLRT")
            frame.box(cream, 0.0, length, height - 0.03, height + 0.30, 0.0, 0.19, "FLRT")
            for floor in range(floor_count):
                y = floor_zero + floor * pitch
                if style in {"banded", "campus"}:
                    frame.box(cream, 0.08, length - 0.08, y + 2.26, y + 2.46, 0.04, 0.34, "FTB")
                for index in range(count):
                    center = width * (index + 0.5)
                    half = min(0.38 * width, 0.96)
                    frame.quad(glass, center - half, center + half, y + 0.75, y + 2.15, 0.123)
                    frame.box(cream, center - half - 0.06, center + half + 0.06, y + 0.60, y + 0.73, 0.025, 0.24, "FTB")
                    if style == "balcony" and (index + floor % 2) % 3 == 0 and floor > 0 and length >= 8.0:
                        frame.box(cream, center - half - 0.20, center + half + 0.20, y + 0.16, y + 0.32, 0.04, 0.66, "FLRTB")
                        frame.box(iron, center - half - 0.12, center + half + 0.12, y + 0.94, y + 1.00, 0.60, 0.65, "FT")
                        for x in (center - half, center, center + half):
                            frame.box(iron, x - 0.022, x + 0.022, y + 0.30, y + 0.95, 0.60, 0.64, "F")
        flat(paint, building["roof"], height)
        if close_shell:
            finish(paint, "architecture", building["way"], solid=True)
    for mesh in (*shells.values(), cream, dusk, glass, iron, offwhite, concrete, steel, green, brown, sign):
        finish(mesh, "architecture")

    for surface in (private_frontage_base, private_frontage_wall, private_frontage_gate):
        finish(surface, "architecture", solid=True)

    soil = bucket("Terrain_fill", (0.27, 0.258, 0.205), 0.96)
    lawn = bucket("Courtyard_lawn", (0.30, 0.36, 0.20), 0.96)
    court = bucket("Courtyard_paving", (0.41, 0.39, 0.32), 0.94)
    drives = Bucket(f"{PREFIX}_Back_lane_asphalt", bpy.data.materials["mat_L1_asphalt_lane"], 2.9)
    flat(soil, plan["terrain"], -0.022)
    flat(drives, plan["backdrop_drives"], 0.024)
    for parcel in plan["grounds"]:
        flat(lawn if parcel["style"] == "lawn" else court, parcel["triangles"], 0.021)
    for mesh in (soil, lawn, court, drives):
        finish(mesh, "ground")

    boundary_material = M("vaidya_context_boundary", (0.57, 0.51, 0.40), 0.90)
    coping_material = M("vaidya_context_coping", (0.34, 0.31, 0.27), 0.91)
    for parcel in plan["walls"]:
        wall = Bucket(f"{PREFIX}_Boundary_{parcel['site']}", boundary_material, uv=2.5)
        coping = Bucket(f"{PREFIX}_Coping_{parcel['site']}", coping_material, uv=2.5)
        lattice = bucket(f"Parcel_{parcel['site']}_Lattice", (0.76, 0.735, 0.655))
        is_parijat = parcel["site"] == 1335347046
        is_kamal_pushpa = parcel["site"] == 1335347047
        if is_kamal_pushpa:
            wall.mat = M("vaidya_context_kamal_boundary", (0.77, 0.744, 0.66), 0.90)
        for line in parcel["runs"]:
            for frame, length in edges(line, closed=False):
                if is_parijat and length > 0.37:
                    frame.box(wall, 0.0, length, 0.02, 0.52, -0.105, 0.105, "FKLRT")
                    frame.box(coping, 0.0, length, 0.92, 1.045, -0.14, 0.14, "FKLRT")
                    frame.box(lattice, 0.0, length, 0.66, 0.69, -0.084, 0.084, "FKT")
                    count = max(2, math.ceil(length / 0.29))
                    for i in range(count):
                        x = length * (i + 0.5) / count
                        frame.box(lattice, x - 0.027, x + 0.027, 0.51, 0.93, -0.08, 0.091, "FKLR")
                    continue
                frame.box(wall, 0.0, length, 0.02, 0.97, -0.105, 0.105, "FKLRT")
                frame.box(coping, 0.0, length, 0.97, 1.045, -0.14, 0.14, "FKLRT")
                spans = max(1, math.ceil(length / 5.0))
                for index in range(spans):
                    center = (index + 0.5) * length / spans
                    half = min(0.17, length * 0.24)
                    frame.box(wall, center - half, center + half, 0.02, 1.18, -0.155, 0.155, "FKLRT")
        blocker = parcel["site"] if parcel["site"] in {1335347046, 1335347047} else None
        finish(wall, "architecture", blocker, solid=blocker is not None)
        finish(coping, "architecture")
        finish(lattice, "architecture")
    for index, (x, z, style, height, radius, yaw) in enumerate(plan["trees"]):
        obj = plant_tree(collection, f"V1_tree_VaidyaContext_{index:02d}", (x, z), style, height, radius, yaw=yaw, ground_y=0.015)
        obj["vaidya_section"] = "vegetation"
        made.append(obj)
    return made


if __name__ == "__main__":
    prepare()
