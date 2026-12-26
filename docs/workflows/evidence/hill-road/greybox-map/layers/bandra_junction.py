"""Reconstruct the Hill Road/B.J. Road junction from the pinned OSM survey.

Street View references: WFU3eQVogwNR_oXE0LI0Vg and the three closer Hill Road views
zUil4oTr8fhKiwCLYG1ZqA, d4nvYuNV9eQCKu5F_JkQGg and ZwLAtiKykMHl9Cd6pjsc4A
(February 2026). O4SEVwC5sDxeOr7X7IHsnQ is the B.J. Road approach (November
2024). Meshes and materials are authored here.
"""

import json
import math
import random
from pathlib import Path

from vaidya_roads import source


LAYERS = Path(__file__).resolve().parent
PLAN = LAYERS / "out" / "bandra-junction.json"
HILL_LAYOUT = LAYERS.parents[5] / "prototype/world/areas/ranwar_v1/hill-road.json"
VIRENDRA = 255363733
BAY_VIEW = 255363710
HILL_RESIDENTIAL_APPROACH = 31214151
VIRENDRA_DRIVEWAY_START = (41.7, 200.5)
ISLAND = ((36.65, 167.8), (39.8, 172.2), (37.85, 180.15), (35.2, 179.45))
SIGN_XZ = (37.88, 172.20)
SIGN_SCALE = 0.74
SIGN_NORMAL = (0.10, -math.sqrt(0.99))
SIGN_TANGENT = (SIGN_NORMAL[1], -SIGN_NORMAL[0])
NOTCH = ((95.0, 180.42), (95.0, 215.5), (13.0, 215.5), (13.0, 180.42))
HOUSE_GALLERY_PROJECTION = 2.15
ROAD_LEVEL = 0.047
WALK_LEVEL = 0.145
ISLAND_TURF_LEVEL = ROAD_LEVEL + 0.090
HILL_PLANTER_LEVEL = ROAD_LEVEL + 0.32
# The November B.J. Road view shows one kerb alongside the cemetery. Limit
# the asphalt shoulder to that approach and taper it into the existing road.
CEMETERY_SHOULDER = ((30.2, 168.8), (32.0, 168.8), (32.0, 192.0),
                     (27.45, 192.0), (25.8, 187.9), (27.4, 172.1))
CEMETERY_WALK = ((29.47, 165.98), (29.18, 168.70), (27.73, 170.0), (26.82, 171.4),
                 (26.57, 174.8), (26.03, 181.18), (25.21, 187.9), (25.39, 191.0))


def hill_road_corner_ramp(walk):
    """Lower the paver end at the Hill Road residential approach crossing."""
    from shapely.geometry import Polygon

    # The street survey reaches this mapped corner at game (83.65, 179.16).
    # Lower the existing pavers along the return of the side road.
    start = (83.476, 179.950)
    end = (83.822, 178.405)
    width = math.dist(start, end)
    along = ((end[0] - start[0]) / width, (end[1] - start[1]) / width)
    toward_pavers = (-along[1], along[0])
    ramp_length = 1.45

    def point(offset, distance):
        return tuple(origin + offset * across + distance * inward
                     for origin, across, inward in zip(start, along, toward_pavers))

    def grade(x, z):
        at = (x - start[0]) * toward_pavers[0] + (z - start[1]) * toward_pavers[1]
        return ROAD_LEVEL + min(1.0, max(0.0, at / ramp_length)) * (WALK_LEVEL - ROAD_LEVEL)

    window = Polygon((point(-0.55, -0.06), point(width + 0.55, -0.06),
                      point(width + 0.55, ramp_length), point(-0.55, ramp_length)))
    ramp = walk.intersection(window)
    if not ramp.is_valid or not 1.8 < ramp.area < 3.3:
        raise ValueError("The Hill Road corner ramp no longer matches its paver end.")
    return ramp, grade


def prepare():
    from shapely import constrained_delaunay_triangles
    from shapely.affinity import translate
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.ops import substring, unary_union
    from bandra_extension import place_extension
    from bandra_peninsula import prepare_peninsula, repair_turnaround_cap
    from bandra_promenade import prepare_promenade
    from bandra_studio import STUDIO_CURB_CUT, prepare_studio
    from ranwar_road_curves import ease_road_lines

    nodes, ways = source()

    def mapped(way):
        return LineString([nodes[node] for node in ways[way][0]])

    def tris(shape):
        parts = getattr(shape, "geoms", (shape,))
        return [list(t.exterior.coords)[:-1] for part in parts if part.geom_type == "Polygon"
                for t in constrained_delaunay_triangles(part).geoms if t.area > 0.00001]

    west_pair = ((14.31, 145.92), *mapped(1053511374).coords[-1:], *mapped(1137489457).coords[1:])
    east_pair = ((2.23, 143.64), (2.65, 144.67), (6.45, 149.55), *mapped(1137489455).coords[:1])
    roads = [
        ("Hill Road", west_pair, 6.5),
        ("Hill Road", east_pair, 6.5),
        ("Hill Road", tuple(substring(mapped(1137489456), 0, 42.0).coords), 6.5),
        ("Hill Road", ((33.26, 162.41), (43.71, 168.49), (69.29, 182.43), (82.0, 189.4)), 6.5),
        ("Hill Road", tuple(mapped(1137489455).coords), 6.5),
        ("Hill Road", ((43.71, 168.49), (46.20, 163.39)), 6.5),
        ("B.J. Road", tuple(mapped(39480556).intersection(box(-100, 150, 100, 209.4)).coords), 5.6),
        ("B.J. Road", ((43.71, 168.49), (42.29, 174.16), (40.22, 182.46),
                        (37.14, 194.74), (33.8, 208.7)), 5.6),
    ]
    parcels = [Polygon(mapped(way).coords) for way in (VIRENDRA, BAY_VIEW, 192598445)]
    roads, eased_bends = ease_road_lines(roads, parcels)
    print(f"[RoadCurves] Bandra junction eligible bends eased: {eased_bends}", flush=True)
    paths = [LineString(points) for _, points, _ in roads]
    lanes = unary_union([path.buffer(width / 2, quad_segs=6)
                         for path, (_, _, width) in zip(paths, roads)])
    island = Polygon(ISLAND).buffer(-0.14).buffer(0.14, quad_segs=3).difference(lanes.buffer(0.18))
    if island.geom_type != "Polygon":
        raise ValueError("The mapped travel lanes leave insufficient island width for the landmark.")
    turf = island.buffer(-0.22, join_style="mitre")
    sign_base = Polygon([
        tuple(center + SIGN_SCALE * (a * t + d * n) for center, t, n in zip(SIGN_XZ, SIGN_TANGENT, SIGN_NORMAL))
        for a, d in ((-2.05, -0.14), (2.05, -0.14), (2.05, 0.14), (-2.05, 0.14))
    ])
    if not turf.buffer(-0.015).covers(sign_base):
        raise ValueError("The sign base and its mounting plates must sit entirely within the island turf.")
    # The two Hill Road direction traces are disjoint in the pinned data even
    # across this open, hatched junction. Fill between them before drawing curbs.
    hill_throat = Polygon(((8.28, 140.50), *west_pair, (43.71, 168.49), (33.26, 162.41),
                           *reversed(east_pair[:-1]), (0.55, 139.55)))
    mehboob_throat = Polygon((*paths[2].coords, *reversed(paths[3].coords[1:])))
    bj_throat = Polygon((*paths[6].coords, *paths[7].coords))
    if not all(throat.is_valid for throat in (hill_throat, mehboob_throat, bj_throat)):
        raise ValueError("The open junction throats must be simple polygons.")
    asphalt = unary_union([lanes, hill_throat, mehboob_throat, bj_throat,
                           Point(39.1, 162.5).buffer(7.6, quad_segs=8)])
    extension = place_extension(mapped, roads, NOTCH)
    roads.extend(extension["road_records"])
    painted_road = asphalt.union(extension["road"]).difference(island.buffer(0.01))
    cemetery_shoulder = Polygon(CEMETERY_SHOULDER).difference(extension["path"])
    road_surface = painted_road.union(cemetery_shoulder)
    # This public interior road joins Hill Road at the shared mapped vertex.
    # Rebuild the mouth without carrying Hill Road's raised verge down the lane.
    residential = mapped(HILL_RESIDENTIAL_APPROACH)
    residential_mouth = substring(residential, residential.length - 12.0, residential.length)
    residential_mouth = residential_mouth.buffer(2.5, cap_style="flat", quad_segs=6)
    asphalt = road_surface.union(residential_mouth).difference(extension["median"])
    shell = Polygon(mapped(VIRENDRA).coords)
    bay_view = Polygon(mapped(BAY_VIEW).coords)
    if any(not footprint.is_valid or footprint.intersects(asphalt) for footprint in (shell, bay_view)):
        raise ValueError("A mapped apartment footprint conflicts with the junction roads.")
    # The new asphalt begins partway along each existing carriageway. Keep its
    # sidewalk from wrapping across either open lane at that internal join.
    hill = json.loads(HILL_LAYOUT.read_text(encoding="utf-8"))
    approaches = unary_union([
        LineString(hill[direction]).buffer(hill["width_m"] / 2.0 + 0.04, quad_segs=6)
        for direction in ("westbound", "eastbound")
    ])
    road_clearance = unary_union((road_surface, approaches, residential_mouth))
    # The V1 ground covers the original district. Fill the two new public approaches.
    ground = Polygon(extension["outline"])
    context = box(13.0, 215.5, 95.0, 246.0).difference(ground)
    masonry = Polygon(mapped(192598445).coords)
    assert masonry.is_valid
    # Low red-coped wall from St Andrew's cemetery perimeter, beyond its access gate.
    cemetery = ((5.56, 155.51), (13.89, 159.93), (25.43, 172.39),
                (24.48, 181.5), (22.3, 195.0), (18.59, 213.72))
    if lanes.intersection(LineString(cemetery).buffer(0.28)).area > 0.01:
        raise ValueError("The cemetery wall crosses a mapped travel lane.")
    # The contractor fence beside the island is visible in the February view.
    # Keep its nearest panels inside the adjacent Virendra parcel frontage.
    construction_edging = [((47.3, 183.0), (49.4, 180.3), (54.2, 181.4))]
    virendra_wall = LineString(((47.2, 177.4), (46.5, 180.5), (46.2, 183.25),
                                (45.5, 186.7), (44.3, 189.2), (43.0, 194.5), (41.7, 200.5),
                                (40.2, 206.1), (39.0, 211.7), (37.50, 217.9)))
    # The observed roadward façade runs from (91.24, 160.42) to (88.42, 176.04).
    # The centre follows that measured line with an estimated 8.6 m building depth.
    street_buildings = [
        ("house", (94.1, 169.0), 15.9, 8.6, 100.2),
        ("shed", (55.7, 181.9), 4.0, 3.0, 29.0),
        ("annex", (12.1, 171.2), 7.4, 5.8, 67.0),
    ]

    def local_footprint(building):
        _, (x, z), width, depth, degrees = building
        angle = math.radians(degrees)
        tx, tz = math.cos(angle), math.sin(angle)
        return Polygon((x + a * tx + d * tz, z + a * tz - d * tx)
                       for a, d in ((-width/2, -depth/2), (width/2, -depth/2),
                                    (width/2, depth/2), (-width/2, depth/2)))

    building_footprints = [local_footprint(building) for building in street_buildings]
    building_footprints.extend((shell, bay_view))
    buildings = unary_union(building_footprints)
    walk = road_surface.buffer(1.55, quad_segs=5).union(extension["path"])
    walk = walk.difference(road_clearance).difference(island.buffer(0.10)).difference(buildings)
    walk = walk.difference(Polygon(STUDIO_CURB_CUT))
    walk = unary_union([part for part in getattr(walk, "geoms", (walk,)) if part.area > 1.0])
    asphalt, walk, repaired_cap_m2 = repair_turnaround_cap(asphalt, walk, mapped)
    hill_ramp, ramp_height = hill_road_corner_ramp(walk)
    ramp_faces = [[(x, z, ramp_height(x, z)) for x, z in face] for face in tris(hill_ramp)]
    flat_walk = walk.difference(hill_ramp)
    walk_boundary = walk.boundary

    def runs(lines):
        return [list(part.coords) for part in getattr(lines, "geoms", (lines,))
                if part.geom_type == "LineString" and part.length > 0.0001]

    flat_skirts = runs(walk_boundary.difference(hill_ramp))
    ramp_skirts = [[(x, z, ramp_height(x, z)) for x, z in path]
                   for path in runs(walk_boundary.intersection(hill_ramp))]
    house_apron = Polygon(((91.28, 160.41), (88.46, 176.06), (89.25, 178.1),
                          (86.0, 179.7), (85.35, 177.6), (88.9, 161.0)))
    apron_reserves = unary_union((road_clearance, walk, buildings))
    house_apron = house_apron.difference(apron_reserves)
    virendra_apron = virendra_wall.buffer(2.1, cap_style="flat").difference(apron_reserves)
    house_angle = math.radians(street_buildings[0][4])
    house_body = building_footprints[0]
    house_with_gallery = house_body.union(translate(
        house_body, HOUSE_GALLERY_PROJECTION * math.cos(house_angle), HOUSE_GALLERY_PROJECTION * math.sin(house_angle)))
    frontage_plots = unary_union((house_with_gallery.buffer(2.9, quad_segs=5),
                                 building_footprints[1].buffer(1.2, quad_segs=4), bay_view.buffer(2.1, quad_segs=4)))
    frontage_plots = frontage_plots.difference(unary_union((road_clearance, walk, ground, house_apron, virendra_apron)))
    if road_clearance.distance(house_with_gallery) < 0.65:
        raise ValueError("The hipped-roof house and its side gallery must clear the carriageway.")
    if any(road_clearance.distance(footprint) < 0.65 for footprint in building_footprints):
        raise ValueError("Observed building setbacks must clear both junction approaches.")
    if any(road_clearance.distance(LineString(edge)) < 0.24 for edge in construction_edging):
        raise ValueError("The contractor fence must clear the road pavement.")
    if walk.distance(virendra_wall) < 0.95 or road_clearance.distance(virendra_wall) < 2.5 or shell.distance(virendra_wall) < 0.25:
        raise ValueError("Virendra's stone boundary must clear its façade and the kerb.")

    junction_box = Polygon(((28.5, 155.8), (46.1, 159.1), (52.8, 168.0),
                            (44.2, 174.7), (28.6, 167.3)))
    stripes = []
    faded_hatching = random.Random(518)
    for offset in range(-13, 22):
        stride = offset * 1.13
        for start, end in (((24 + stride, 152), (45 + stride, 176)),
                           ((26 + stride, 174), (45 + stride, 152))):
            diagonal = LineString((start, end))
            for step in range(math.ceil(diagonal.length / 1.6)):
                a = step * 1.6
                b = min(diagonal.length, a + faded_hatching.uniform(1.14, 1.6))
                stripes.append(substring(diagonal, a, b).buffer(0.042, cap_style="flat"))
    yellow_box = unary_union(stripes).intersection(junction_box).intersection(painted_road.difference(extension["median"]))
    trees = [
        (10.9, 162.4, "mature", 11.5, 4.0),
        (21.8, 171.8, "palm", 12.4, 3.0),
        (20.7, 184.3, "spreading", 13.0, 5.3),
        (19.0, 195.5, "airy", 10.9, 4.1),
        (17.7, 204.1, "palm", 13.1, 3.1),
        (49.1, 181.7, "mature", 9.9, 3.5),
        (48.7, 185.2, "airy", 10.1, 3.2),
        (49.4, 196.2, "palm", 12.0, 2.7),
        (37.1, 148.9, "mature", 12.7, 5.2),
        (53.4, 155.4, "spreading", 12.9, 5.1),
        (57.4, 162.4, "mature", 11.7, 5.0),
        (52.0, 181.75, "spreading", 12.0, 5.1),
        (13.4, 164.7, "mature", 10.2, 4.7),
        (18.9, 174.5, "spreading", 12.9, 5.7),
        (12.0, 182.0, "palm", 12.7, 2.7),
        (17.8, 188.7, "mature", 11.6, 4.8),
        (15.4, 200.5, "ornamental", 7.1, 3.4),
        (13.1, 210.0, "spreading", 10.7, 4.3),
    ]
    understory = ((17.8, 166.7), (21.6, 171.1), (21.8, 179.5), (18.2, 185.9),
                  (18.4, 193.7), (16.3, 205.9), (22.2, 174.1), (22.1, 177.0), (20.5, 183.0),
                  (47.65, 184.8), (47.0, 187.7), (46.3, 190.1), (48.7, 193.4), (47.2, 201.2))
    signals = ((25.3, 164.7, -76), (39.1, 152.8, 99), (48.85, 176.2, 130))
    island_lamp = (36.45, 175.0)
    if not turf.covers(Point(island_lamp).buffer(0.18)):
        raise ValueError("The three-arm junction mast foot must sit on the island.")
    blocked_fixtures = [(x, z) for x, z, *_ in [*trees, *signals, *understory]
                        if road_clearance.distance(Point((x, z))) < 0.35]
    if blocked_fixtures:
        raise ValueError(f"Junction fixtures have insufficient road clearance: {blocked_fixtures}")
    cramped_planting = [(x, z) for x, z, *_ in [*trees, *understory]
                        if any(footprint.distance(Point((x, z))) < 0.5 for footprint in building_footprints)]
    if cramped_planting:
        raise ValueError(f"Junction planting crosses building eaves: {cramped_planting}")

    def rings(shape):
        polygons = getattr(shape, "geoms", (shape,))
        return [(list(ring.coords)[:-1], index > 0)
                for poly in polygons for index, ring in enumerate((poly.exterior, *poly.interiors))]

    studio = prepare_studio(asphalt, walk, ground)
    promenade = prepare_promenade(asphalt, walk, ground)
    retained_buildings = [*promenade["buildings"], *studio["buildings"], *studio["junction_context"]["buildings"]]
    peninsula = prepare_peninsula(promenade["coast"]["shoreline_xz"],
                                  ground, asphalt, walk, retained_buildings)
    peninsula["metadata"]["repaired_turnaround_curb_m2"] = round(repaired_cap_m2, 2)
    promenade["coast"]["shoreline_xz"] = peninsula["shoreline"]
    coastal_ground = promenade.pop("coastal_ground")
    studio_apron = unary_union([Polygon(face) for face in studio["apron"]])
    walkable = unary_union((asphalt, walk, studio_apron))
    # Keep the walk survey on the retained side of the replaced shoulder.
    bandstand_walk = extension["metadata"]["routes"]["bandstand_walk"]
    bandstand_walk[:3] = CEMETERY_WALK
    if not walk.buffer(-0.20).covers(LineString(bandstand_walk[:len(CEMETERY_WALK) + 1])):
        raise ValueError("The cemetery footway survey needs to stay inside the single sidewalk.")
    for key, route in extension["metadata"]["routes"].items():
        surface = asphalt if key.endswith("_drive") else walkable
        if LineString(route).difference(surface.buffer(0.05)).length > 0.25:
            raise ValueError(f"The {key} route leaves its paved surface.")

    median_plants = []
    median = extension["median"]
    inner_median = median.buffer(-0.16)
    for sample in range(108):
        x = 131.0 + 0.79 * sample
        cross_section = inner_median.intersection(LineString(((x, 180), (x, 260))))
        segments = getattr(cross_section, "geoms", (cross_section,))
        segment = max(segments, key=lambda part: part.length, default=None)
        if segment is not None and segment.length > 0.12:
            center = segment.interpolate(0.5, normalized=True)
            median_plants.append((center.x, center.y, min(0.60, median.boundary.distance(center) - 0.047)))

    metadata = {"outline_xz": extension["outline"], "roads": [{"name": name, "points": points, "width_m": width}
                                                       for name, points, width in roads],
                "landmark": {"name": "I Love Bandra", "position": SIGN_XZ},
                "extension": extension["metadata"], "coast": promenade["coast"],
                "peninsula": peninsula["metadata"]}
    plan = {"metadata": metadata, "asphalt": tris(asphalt), "walk": tris(flat_walk), "island": list(island.exterior.coords)[:-1],
            "walk_edges": flat_skirts, "walk_ramp": ramp_faces, "walk_ramp_edges": ramp_skirts,
            "ground": coastal_ground, "context": tris(context), "yellow_box": tris(yellow_box),
            "island_turf": tris(turf), "cemetery": cemetery,
            "virendra": list(shell.exterior.coords)[:-1], "virendra_roof": tris(shell),
            "bay_view": list(bay_view.exterior.coords)[:-1], "bay_view_roof": tris(bay_view),
            "frontage_aprons": tris(unary_union((house_apron, virendra_apron))),
            "frontage_plots": tris(frontage_plots),
            "coastal_marking": tris(extension["paint"]), "hill_median": tris(extension["median"]),
            "hill_median_edges": [ring for ring, hole in rings(extension["median"]) if not hole],
            "median_plants": median_plants, "promenade": promenade, "peninsula": peninsula, "studio": studio,
            "trees": trees, "understory": understory, "signals": signals, "island_lamp": island_lamp,
            "construction_edging": construction_edging, "virendra_wall": list(virendra_wall.coords),
            "street_buildings": street_buildings}
    PLAN.parent.mkdir(exist_ok=True)
    PLAN.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"Hill/B.J. junction: {asphalt.area:.1f} m² of pavement and {island.area:.1f} m² of traffic island.")
    print(f"Sign base clearance inside turf: {turf.boundary.distance(sign_base):.3f} m.")



def surface_atlases():
    """Pack original tileable paint and rough-cut stone maps for the existing geometry."""
    import bpy
    import numpy as np
    from common import value_noise

    def packed(name, pixels, *, normal=False):
        height, width, _ = pixels.shape
        image = bpy.data.images.new(name, width, height, alpha=False)
        if normal:
            image.colorspace_settings.name = "Non-Color"
        rgba = np.ones((height, width, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(pixels[::-1], 0.0, 1.0)
        image.pixels.foreach_set(rgba.ravel())
        image.pack()
        return name

    rng = np.random.default_rng(20261206)
    size = 256
    patch = value_noise(np, size, rng, 14)
    grain = value_noise(np, size, rng, 68, octaves=2)
    fine = (rng.random((size, size)) - 0.5) * 0.042
    worn = np.clip((patch - 0.585) * 4.5 + (grain - 0.5) * 0.34, 0.0, 0.82)
    concrete = np.array((0.38, 0.35, 0.29))
    kerb = []
    for label, paint in (("Ochre", (0.56, 0.405, 0.135)), ("Charcoal", (0.108, 0.105, 0.092))):
        albedo = np.array(paint) * (1.0 - worn[..., None]) + concrete * worn[..., None]
        albedo += ((grain - 0.5) * 0.085 + fine)[..., None]
        kerb.append(packed("Bandra_Kerb_" + label, albedo))

    size = 512
    coords = (np.arange(size, dtype=np.float32) + 0.5) / size
    irregular = (value_noise(np, size, rng, 44, octaves=2) - 0.5) * 0.082
    across = coords[None, :] * 5.0
    down = coords[:, None] * 6.0 + irregular
    row = np.floor(down).astype(np.int32) % 6
    staggered = across + (row % 2) * 0.5 + irregular
    column = np.floor(staggered).astype(np.int32) % 5
    joint = np.minimum(np.abs((staggered + 0.5) % 1.0 - 0.5),
                       np.abs((down + 0.5) % 1.0 - 0.5))
    stone = np.clip((joint - 0.009) / 0.022, 0.0, 1.0)
    stone = stone * stone * (3.0 - 2.0 * stone)
    slab_tints = np.array(((0.54, 0.475, 0.37), (0.47, 0.445, 0.394),
                           (0.57, 0.523, 0.446), (0.43, 0.355, 0.29),
                           (0.48, 0.292, 0.255), (0.55, 0.353, 0.29)))
    slab_indices = rng.integers(0, 4, size=(6, 5))
    # The architect's Bandstand documentation shows red-brown stone accents
    # among warm grey paving. This mixed pattern is authored for the game.
    slab_indices[1] = (4, 5, 4, 5, 4)
    slab_indices[4] = (5, 4, 5, 4, 5)
    variation = value_noise(np, size, rng, 32, octaves=3) - 0.5
    color = slab_tints[slab_indices[row, column]] + variation[..., None] * 0.13
    grout = np.array((0.24, 0.227, 0.198))
    pavement = grout * (1.0 - stone[..., None]) + color * stone[..., None]
    height = stone * 0.32 + variation * 0.28
    dx = np.roll(height, 1, axis=1) - np.roll(height, -1, axis=1)
    dy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    vector = np.stack((dx, dy, np.ones_like(dx)), axis=2)
    normal = vector / np.linalg.norm(vector, axis=2, keepdims=True) * 0.5 + 0.5
    return kerb, packed("Bandra_Rough_Stone_Paving", pavement), packed(
        "Bandra_Rough_Stone_Paving_Normal", normal, normal=True)


def build(collection):
    import bpy
    from L2_facades import Bucket, Frame, M
    from ranwar_v1_trees import plant_tree
    from bandra_peninsula import build_peninsula
    from bandra_promenade import build_promenade
    from bandra_studio import build_hill_planting, build_studio

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    made = []
    kerb_images, pavers, pavers_normal = surface_atlases()
    concrete = {"tex": "concrete.jpg", "normal": "concrete_normal.png", "normal_strength": 0.45}
    surfaces = {
        "Coastal_Promenade_Warm_Concrete": (
            (1.0, 1.0, 1.0), 2.1,
            {"tex": pavers, "normal": pavers_normal, "normal_strength": 0.63}),
        "Coastal_Rubble_Mortar": ((0.53, 0.49, 0.40), 0.9, concrete),
        "Coastal_Concrete_Coping": ((0.78, 0.72, 0.62), 0.9, concrete),
        "Hill_Road_Planted_Median": (
            (0.64, 0.68, 0.46), 1.4, {"tex": "gen_L1_dirt.png"}),
    }
    for name, image in zip(("Yellow_Curb", "Dark_Curb"), kerb_images):
        surfaces[name] = ((1.0, 1.0, 1.0), 0.72, {**concrete, "tex": image, "normal_strength": 0.57})

    def bucket(name, color, roughness=0.82, metal=0.0):
        tint, tile_size, textures = surfaces.get(name, (color, 3.0, {}))
        return Bucket("V1_Bandra_" + name, M("bandra_" + name, tint, roughness, metal=metal, **textures), tile_size)

    def add(b, section, solid=False, *, scenic=False):
        if b.f:
            obj = b.build(collection)
            obj["bandra_section"] = section
            obj["bandra_collision"] = solid
            if scenic:
                obj["bandra_scenery"] = True
            made.append(obj)

    def surface(b, name, height):
        for triangle in plan[name]:
            b.face([(x, -z, height) for x, z in triangle], (0, 0, 1))

    def edge(a, b):
        length = math.dist(a, b)
        t = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
        return Frame(a, t, (t[1], -t[0])), length

    asphalt = Bucket("V1_Bandra_Asphalt", bpy.data.materials["mat_L1_asphalt_lane"], 2.9)
    sidewalk = Bucket("V1_Bandra_Paving", bpy.data.materials["mat_L1_pavers"], 1.4)
    apron = bucket("Weathered_Concrete_Apron", (0.43, 0.38, 0.31), 0.94)
    ground = bucket("Ground", (0.23, 0.208, 0.16))
    plot_ground = bucket("Frontage_Plot_Ground", (0.23, 0.208, 0.16))
    context = bucket("Backdrop_Ground", (0.23, 0.208, 0.16))
    marking = bucket("Faded_Yellow", (0.45, 0.353, 0.165))
    white_marking = bucket("B_J_Road_Faded_White", (0.59, 0.572, 0.52), 0.90)
    grass = bucket("Island_Turf", (0.16, 0.265, 0.074))
    median_planting = bucket("Hill_Road_Planted_Median", (0.19, 0.28, 0.095))
    curb = (bucket("Yellow_Curb", (0.50, 0.365, 0.115), 0.9),
            bucket("Dark_Curb", (0.085, 0.080, 0.064), 0.9))
    for item, name, level in ((ground, "ground", -0.018), (context, "context", -0.018), (asphalt, "asphalt", ROAD_LEVEL),
                              (sidewalk, "walk", WALK_LEVEL), (apron, "frontage_aprons", 0.026),
                              (plot_ground, "frontage_plots", -0.028),
                              (marking, "yellow_box", ROAD_LEVEL + 0.018),
                              (white_marking, "coastal_marking", ROAD_LEVEL + 0.018),
                              (grass, "island_turf", ISLAND_TURF_LEVEL),
                              (median_planting, "hill_median", HILL_PLANTER_LEVEL)):
        surface(item, name, level)
    for run in plan["walk_edges"]:
        for a, b in zip(run, run[1:]):
            frame, length = edge(a, b)
            frame.box(sidewalk, 0.0, length, ROAD_LEVEL - 0.025, WALK_LEVEL, -0.018, 0.018, "FK")
    for face in plan["walk_ramp"]:
        sidewalk.face([(x, -z, height) for x, z, height in face], (0, 0, 1))
    for run in plan["walk_ramp_edges"]:
        for a, b in zip(run, run[1:]):
            frame, length = edge(a[:2], b[:2])
            bottom = ROAD_LEVEL - 0.025
            for offset in (-0.018, 0.018):
                normal = frame.nb if offset > 0 else tuple(-v for v in frame.nb)
                sidewalk.face((frame.p(0, bottom, offset), frame.p(length, bottom, offset),
                               frame.p(length, b[2], offset), frame.p(0, a[2], offset)), normal)
    band = 0
    curb_heights = [(plan["island"], ROAD_LEVEL + 0.108)]
    curb_heights.extend((ring, HILL_PLANTER_LEVEL + 0.045) for ring in plan["hill_median_edges"])
    for ring, top in curb_heights:
        if len(ring) < 3:
            continue
        if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
            ring.reverse()
        for a, b in zip(ring, ring[1:] + ring[:1]):
            if math.dist(a, b) < 0.0001:
                continue
            frame, length = edge(a, b)
            count = max(1, round(length / 0.53))
            for index in range(count):
                start, end = length * index / count, length * (index + 1) / count
                frame.box(curb[band % 2], start, end, ROAD_LEVEL - 0.02, top, -0.225, 0.012, "FKLRT")
                band += 1
    for item in (ground, asphalt, sidewalk, apron, grass, median_planting, *curb):
        add(item, "ground", solid=True)
    add(marking, "ground")
    add(white_marking, "ground")
    add(context, "ground")
    add(plot_ground, "ground")

    wall = bucket("Cemetery_Pale_Dressed_Stone", (0.69, 0.65, 0.51), 0.96)
    coping = bucket("Cemetery_Red_Coping", (0.46, 0.185, 0.137), 0.85)
    stone = [bucket(f"Cemetery_Stone_Tone_{index}", color, 0.97) for index, color in enumerate(
        ((0.63, 0.59, 0.48), (0.72, 0.67, 0.55), (0.73, 0.70, 0.58)))]
    stone_variation = random.Random(1301)
    for a, b in zip(plan["cemetery"], plan["cemetery"][1:]):
        frame, length = edge(a, b)
        frame.box(wall, 0, length, 0, 1.31, -0.18, 0.18, "FKLRT")
        frame.box(coping, 0, length, 1.30, 1.43, -0.23, 0.23, "FKLRT")
        frame.box(wall, 0, length, 0.66, 0.735, -0.192, 0.192, "FKT")
        count = max(1, round(length / 4.1))
        for index in range(count):
            x = index * length / count
            frame.box(coping, x - 0.127, x + 0.127, 0.015, 1.34, -0.237, 0.237, "FKLRT")
        for row in (0.09, 0.28, 0.47, 0.77, 0.96, 1.12):
            x = stone_variation.uniform(0.07, 0.20)
            while x + 0.16 < length:
                width = min(length - x - 0.03, stone_variation.uniform(0.21, 0.54))
                relief = stone_variation.uniform(0.11, 0.16)
                tint = stone_variation.choice(stone)
                for depth, normal in ((0.182, frame.nb), (-0.182, tuple(-v for v in frame.nb))):
                    tint.face([frame.p(s, h, depth) for s, h in
                               ((x, row + .028), (x + width * .20, row), (x + width * .91, row + .015),
                                (x + width, row + relief * .53), (x + width * .79, row + relief),
                                (x + width * .13, row + relief - .012))], normal)
                x += width + stone_variation.uniform(.012, .029)
    for item in (wall, coping, *stone):
        add(item, "props", solid=item is wall)

    construction = bucket("Construction_Green_Screens", (0.075, 0.177, 0.113))
    net = bucket("Construction_Green_Canopy_Mesh", (0.14, 0.22, 0.132))
    screen_frame = bucket("Construction_Iron_Stakes", (0.12, 0.15, 0.086))
    safety_yellow = bucket("Construction_Safety_Bands", (0.59, 0.35, 0.069))
    notices = bucket("Construction_Faded_Paper", (0.57, 0.55, 0.375))
    for points in plan["construction_edging"]:
        for a, b in zip(points, points[1:]):
            frame, length = edge(a, b)
            frame.box(construction, 0, length, 0.0, 1.73, -0.045, 0.045, "FKLRT")
            posts = max(1, math.ceil(length / 2.4))
            for index in range(posts):
                start, stop = length * index / posts, length * (index + 1) / posts
                middle = (start + stop) * 0.5
                frame.box(screen_frame, start - .045, start + .045, 0, 2.64, -.075, .075, "FKLRT")
                for depth, normal in ((0.049, frame.nb), (-0.049, tuple(-v for v in frame.nb))):
                    net.face([frame.p(s, h, depth) for s, h in
                              ((start, 1.70), (stop, 1.70), (stop, 2.61), (middle, 2.47), (start, 2.61))], normal)
                    if stop - start > 0.85:
                        notices.face([frame.p(s, h, depth + math.copysign(.002, depth)) for s, h in
                                      ((middle - .19, .86), (middle + .19, .86),
                                       (middle + .19, 1.25), (middle - .19, 1.25))], normal)
            for index in range(math.floor((length - 0.25) / .39) + 1):
                start = .39 * index
                for depth, normal in ((.047, frame.nb), (-.047, tuple(-v for v in frame.nb))):
                    safety_yellow.face([frame.p(s, h, depth) for s, h in
                                        ((start, 1.52), (start + .14, 1.52),
                                         (start + .23, 1.70), (start + .09, 1.70))], normal)
    for item in (construction, net, screen_frame, safety_yellow, notices):
        add(item, "props", solid=item is construction)

    house = bucket("Virendra_Ivory_Plaster", (0.76, 0.727, 0.651))
    recess = bucket("Virendra_Shaded_Recess", (0.38, 0.36, 0.30))
    red = bucket("Virendra_Red_Eaves", (0.45, 0.130, 0.103))
    window = bucket("Virendra_Window_Glass", (0.20, 0.25, 0.27), 0.39, 0.1)
    sash = bucket("Virendra_Window_Sash", (0.67, 0.66, 0.58), 0.78)
    rail = bucket("Virendra_Window_Grilles", (0.43, 0.43, 0.39), 0.61, 0.18)
    vent = bucket("Virendra_AC_Service_Grille", (0.23, 0.25, 0.24), 0.86)
    ring = plan["virendra"]
    if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
        ring.reverse()
    for a, b in zip(ring, ring[1:] + ring[:1]):
        frame, length = edge(a, b)
        frame.quad(house, 0, length, 0, 12.2, 0)
        for floor in range(4):
            level = 0.15 + floor * 3.04
            frame.box(house, 0, length, level + 0.03, level + 0.62, -0.01, 0.36, "FLRTB")
            frame.box(red, 0, length, level + 0.11, level + 0.205, -0.015, 0.40, "FLRTB")
            count = max(1, round(length / 2.95))
            for index in range(count):
                center = (index + 0.5) * length / count
                half_width = min(0.92, 0.40 * length / count)
                start, end = center - half_width, center + half_width
                frame.box(recess, start - 0.065, end + 0.065, level + 0.92, level + 2.29, 0.01, 0.105, "FLRT")
                frame.quad(window, start, end, level + 0.99, level + 2.21, 0.109)
                frame.box(sash, start - .045, start + .025, level + .97, level + 2.24, .10, .15, "FLRT")
                frame.box(sash, end - .025, end + .045, level + .97, level + 2.24, .10, .15, "FLRT")
                frame.box(sash, center - .025, center + .025, level + .97, level + 2.24, .10, .15, "FLRT")
                frame.box(sash, start, end, level + 2.198, level + 2.25, .10, .152, "FLRT")
                frame.box(sash, start - .06, end + .06, level + .935, level + 1.006, .10, .22, "FLRT")
                for i in range(5):
                    x = start + (end - start) * (i + 1) / 6
                    frame.box(rail, x - 0.014, x + 0.014, level + 0.99, level + 2.21, 0.111, 0.134)
                frame.box(rail, start, end, level + 1.59, level + 1.622, 0.111, 0.136)
                if length > 5 and floor in (1, 3) and index % 2 == 0:
                    frame.box(sash, center - .35, center + .31, level + .64, level + .94, .23, .48, "FLRTB")
                    frame.quad(vent, center - .25, center + .20, level + .70, level + .88, .482)
        frame.box(red, 0, length, 12.11, 12.35, -0.02, 0.52, "FLRTB")
    surface(house, "virendra_roof", 12.23)
    for item in (house, recess, red, window, sash, rail, vent):
        add(item, "architecture", solid=item is house)
    build_bay_view(plan["bay_view"], bucket, add, surface, edge, Frame)

    basalt = bucket("Virendra_Basalt_Compound_Base", (0.21, 0.21, 0.19))
    basalt_stone = bucket("Virendra_Basalt_Face_Stone", (0.28, 0.262, 0.224))
    compound_coping = bucket("Virendra_Terracotta_Compound_Coping", (0.45, 0.153, 0.11))
    vertices = plan["virendra_wall"]
    for a, b in zip(vertices, vertices[1:]):
        frame, length = edge(a, b)
        spans = [(0.0, length)]
        if tuple(a) == VIRENDRA_DRIVEWAY_START:
            spans = [(0.0, length * 0.25), (length * 0.84, length)]
        for start, stop in spans:
            frame.box(basalt, start, stop, -.01, 0.78, -.155, .155, "FKLRT")
            frame.box(compound_coping, start, stop, 0.76, 0.87, -.188, .188, "FKLRT")
            frame.box(basalt, start - 0.15, start + 0.15, -.01, 1.02, -.193, .193, "FKLRT")
            frame.box(compound_coping, start - 0.18, start + 0.18, 1.0, 1.09, -.218, .218, "FKLRT")
            for course in range(3):
                row = .13 + .19 * course
                x = start + .08 + (course % 2) * .23
                while x + .36 < stop:
                    for depth, normal in ((.158, frame.nb), (-.158, tuple(-v for v in frame.nb))):
                        basalt_stone.face([frame.p(s, h, depth) for s, h in
                                           ((x, row + .035), (x + .31, row),
                                            (x + .36, row + .11), (x + .09, row + .15))], normal)
                    x += .41
    for item in (basalt, basalt_stone, compound_coping):
        add(item, "props", solid=item is basalt)

    build_street_buildings(plan["street_buildings"], bucket, add, Frame)
    build_sign(bucket, add, Frame)
    build_understory(plan["understory"], bucket, add, Frame)
    for index, (x, z, style, height, radius) in enumerate(plan["trees"]):
        obj = plant_tree(collection, f"Bandra_Junction_Tree_{index}", (x, z), style, height, radius,
                         yaw=index * 0.71, ground_y=-0.03)
        obj["bandra_section"] = "vegetation"
        made.append(obj)

    def plant(name, xz, style, height, radius, yaw=0.0, ground_y=-0.03):
        obj = plant_tree(collection, name, tuple(xz), style, height, radius, yaw=yaw, ground_y=ground_y)
        obj["bandra_section"] = "vegetation"
        made.append(obj)
        return obj

    build_promenade(plan["promenade"], bucket, add, edge, plant=plant)
    build_peninsula(plan["peninsula"], bucket, add, edge, plant, asphalt.mat, sidewalk.mat)
    build_studio(plan["studio"], bucket, add, edge)
    for index, (x, z, style, height, radius) in enumerate(plan["studio"]["trees"]):
        plant(f"Bandra_Studio_Tree_{index}", (x, z), style, height, radius, yaw=0.62 * index)
    build_hill_planting(plan["studio"]["shrubs"], plan["median_plants"], HILL_PLANTER_LEVEL, bucket, add)
    return made, plan["metadata"], plan["asphalt"]


def build_bay_view(ring, bucket, add, surface, edge, Frame):
    plaster = bucket("Bay_View_Pale_Render", (0.72, 0.70, 0.64), 0.92)
    slab = bucket("Bay_View_Concrete_Slabs", (0.58, 0.557, 0.491), 0.91)
    reveal = bucket("Bay_View_Balcony_Reveal", (0.32, 0.33, 0.29), 0.82)
    glazing = bucket("Bay_View_Glazing", (0.18, 0.235, 0.25), 0.37, 0.1)
    metal = bucket("Bay_View_Balcony_Metal", (0.49, 0.48, 0.42), 0.66)
    roof_level = 30.6
    if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
        ring = list(reversed(ring))
    for a, b in zip(ring, ring[1:] + ring[:1]):
        frame, length = edge(a, b)
        frame.quad(plaster, 0, length, 0, roof_level, 0)
        frame.box(slab, 0, length, 0, 0.56, -0.03, 0.12, "FKLRT")
        count = max(2, round(length / 3.2))
        spacing = length / count
        for floor in range(10):
            level = 0.60 + floor * 2.99
            for index in range(count):
                center = (index + 0.5) * spacing
                start, end = center - spacing * 0.34, center + spacing * 0.34
                frame.quad(reveal, start - .10, end + .10, level + .47, level + 2.61, .018)
                frame.quad(glazing, start + .11, end - .11, level + .58, level + 2.47, .023)
                frame.box(metal, center - .026, center + .026, level + .58, level + 2.47, .023, .078, "FLR")
                if index % 3 != 1 and floor > 0:
                    frame.box(slab, start - .15, end + .15, level + .29, level + .46, -.02, .72, "FLRTB")
                    frame.box(plaster, start - .15, end + .15, level + .33, level + .68, .60, .75, "FLRTB")
                    frame.box(metal, start - .12, end + .12, level + 1.23, level + 1.29, .69, .74, "FLRT")
                    for section in range(4):
                        x = start + (end - start) * section / 3
                        frame.box(metal, x - .017, x + .017, level + .67, level + 1.23, .69, .73, "FLR")
        frame.box(slab, 0, length, roof_level - .14, roof_level + .14, -.025, .31, "FLRTB")
        frame.box(plaster, 0, length, roof_level + .14, roof_level + 1.11, -.06, .12, "FKLRT")
    surface(plaster, "bay_view_roof", roof_level)
    center = tuple(sum(point[axis] for point in ring) / len(ring) for axis in (0, 1))
    roof = Frame(center, (1.0, 0.0), (0.0, -1.0))
    roof.box(plaster, -2.8, 2.4, roof_level, roof_level + 2.8, -2.4, 1.9, "FKLRT")
    roof.box(slab, -2.96, 2.56, roof_level + 2.73, roof_level + 2.93, -2.54, 2.04, "FKLRT")
    for item in (plaster, slab, reveal, glazing, metal):
        add(item, "architecture", solid=item is plaster)


def build_street_buildings(sites, bucket, add, Frame):
    plaster = bucket("Street_House_Lime_Plaster", (0.77, 0.754, 0.701), 0.93)
    wet_base = bucket("Street_House_Stone_Base", (0.33, 0.312, 0.278))
    old_tile = bucket("Street_House_Terracotta_Hip", (0.27, 0.143, 0.093), 0.94)
    tile_ridge = bucket("Street_House_Terracotta_Ridges", (0.35, 0.175, 0.11), 0.92)
    recess = bucket("Street_House_Timber_Shutters", (0.205, 0.136, 0.091))
    iron = bucket("Street_House_Window_Iron", (0.118, 0.121, 0.109), 0.62)
    gallery_glass = bucket("Street_House_Gallery_Glass", (0.22, 0.28, 0.29), 0.38, 0.1)
    wire = bucket("Street_House_Chain_Link", (0.28, 0.30, 0.26), 0.68, 0.3)
    eaves = bucket("Street_House_Pale_Trim", (0.76, 0.737, 0.669))
    blue_sheet = bucket("Contractor_Blue_Corrugated_Shed", (0.086, 0.238, 0.355))
    dark_sheet = bucket("Contractor_Dark_Corrugated_Ridges", (0.07, 0.147, 0.182))
    annex_door = bucket("Annex_Terracotta_Door", (0.38, 0.108, 0.061))

    for kind, xy, width, depth, degrees in sites:
        angle = math.radians(degrees)
        t = (math.cos(angle), math.sin(angle))
        frame = Frame(xy, t, (t[1], -t[0]))
        width, depth = width / 2, depth / 2
        if kind == "shed":
            frame.box(blue_sheet, -width, width, -.012, 3.15, -depth, depth, "FKLRT")
            frame.box(dark_sheet, -width-.18, width+.18, 3.15, 3.27, -depth-.18, depth+.28, "FKLRT")
            for index in range(math.floor(width * 11)):
                a = -width + .06 + index * .1818
                frame.box(dark_sheet, a, a + .016, .20, 3.17, depth-.003, depth+.031, "FLRT")
            frame.box(wet_base, -width, width, -.01, .19, -depth-.03, depth+.055, "FKLRT")
            frame.quad(iron, -.96, .96, .15, 2.34, depth+.037)
            continue

        height = 6.20 if kind == "house" else 3.86
        frame.box(plaster, -width, width, 0, height, -depth, depth, "FKLR")
        frame.box(wet_base, -width-.02, width+.02, -.015, .56, -depth-.03, depth+.040, "FKLRT")
        frame.box(eaves, -width-.10, width+.10, height-.16, height, -depth-.11, depth+.13, "FKLRT")
        if kind == "house":
            front = depth + .012
            for side in (-1, 1):
                normal = tuple(side * axis for axis in frame.nb)
                for level in (1.20, 3.91):
                    for center in (-width*.72, -width*.25, width*.25, width*.72):
                        for material, size, bottom, top, offset in (
                            (eaves, .575, level-.07, level+1.69, front),
                            (recess, .48, level, level+1.62, front+.005),
                            (iron, .027, level+.03, level+1.58, front+.012),
                        ):
                            material.face([frame.p(a, y, side*offset)
                                           for a, y in ((center-size,bottom), (center+size,bottom),
                                                        (center+size,top), (center-size,top))], normal)
                frame.box(eaves, -width, width, 2.98, 3.06, side*depth-.06, side*depth+.06, "FKLRT")
            # The south return carries an enclosed timber and glass gallery seen from the next panorama.
            gallery_start, gallery_end = width - .02, width + HOUSE_GALLERY_PROJECTION
            gallery_left, gallery_right = -depth + 1.35, depth - .22
            frame.box(plaster, gallery_start, gallery_end, 0, 3.62, gallery_left, gallery_right, "FKLRT")
            frame.box(recess, gallery_start, gallery_end, 5.60, 5.86, gallery_left - .05, gallery_right + .05, "FKLRT")
            gallery_span = gallery_right - gallery_left
            end_normal = (t[0], -t[1], 0.0)
            for index in range(6):
                start = gallery_left + gallery_span * index / 6
                end = gallery_left + gallery_span * (index + 1) / 6
                gallery_glass.face([frame.p(gallery_end + .012, height, d) for d, height in
                                    ((start + .045, 3.68), (end - .045, 3.68), (end - .045, 5.58), (start + .045, 5.58))],
                                   end_normal)
                frame.box(recess, gallery_end - .038, gallery_end + .039, 3.62, 5.63, start - .042, start + .042, "FLRT")
            side_normal = tuple(-value for value in frame.nb)
            for index in range(3):
                start = gallery_start + (gallery_end - gallery_start) * index / 3
                end = gallery_start + (gallery_end - gallery_start) * (index + 1) / 3
                gallery_glass.face([frame.p(a, level, gallery_left - .013) for a, level in
                                    ((start + .04, 3.68), (end - .04, 3.68), (end - .04, 5.58), (start + .04, 5.58))],
                                   side_normal)
                frame.box(recess, start - .033, start + .033, 3.62, 5.63, gallery_left - .06, gallery_left + .02, "FKLR")
            frame.box(recess, gallery_end - .04, gallery_end + .04, 3.62, 5.64, gallery_right - .042, gallery_right + .042, "FLRT")
            frame.box(recess, gallery_end - .025, gallery_end + .028, 4.54, 4.60, gallery_left, gallery_right, "FLRT")
            frame.box(old_tile, gallery_start, gallery_end + .19, 5.85, 6.04, gallery_left - .20, gallery_right + .15, "FKLRT")
            # A short chain-link run defines the apron edge and leaves the corner approach open.
            fence_depth = -depth - .98
            fence_start, fence_end = .28, width - .82
            for index in range(4):
                a = fence_start + (fence_end - fence_start) * index / 3
                frame.box(iron, a - .035, a + .035, .014, 1.12, fence_depth - .037, fence_depth + .037, "FKLRT")
            frame.box(iron, fence_start, fence_end, 1.02, 1.068, fence_depth - .021, fence_depth + .021, "FKT")
            for index in range(math.floor((fence_end - fence_start) / .13)):
                a = fence_start + index * .13
                for hand in (-1, 1):
                    half = .069 * hand
                    wire.face([frame.p(s, y, fence_depth) for s, y in
                               ((a, .11), (a + .015, .11), (a + half + .015, 1.02), (a + half, 1.02))], side_normal)
            ridge = width * .40
            rise = 2.60
            overhang = .34
            p0 = frame.p(-width-overhang, height-.035, -depth-overhang)
            p1 = frame.p(width+overhang, height-.035, -depth-overhang)
            p2 = frame.p(width+overhang, height-.035, depth+overhang)
            p3 = frame.p(-width-overhang, height-.035, depth+overhang)
            r0, r1 = frame.p(-ridge, height+rise, 0), frame.p(ridge, height+rise, 0)
            for face in ((p0,p1,r1,r0), (p1,p2,r1), (p2,p3,r0,r1), (p3,p0,r0)):
                old_tile.face(face, (0.0, 0.0, 1.0))
            frame.box(tile_ridge, -ridge, ridge, height+rise-.01, height+rise+.064, -.048, .048, "FKLRT")
            for sign in (-1, 1):
                for line in range(1, 11):
                    frac = line / 11
                    a = ridge + frac * (width + overhang - ridge)
                    y = height + rise * (1-frac) - .026 * frac
                    d = sign * (depth + overhang) * frac
                    tile_ridge.face([frame.p(s, h, d + delta) for s, h, delta in
                                     ((-a,y,.031), (a,y,.031), (a,y+.014,-.031), (-a,y+.014,-.031))],
                                    (0.0, 0.0, 1.0))
        else:
            facade = depth + .05
            frame.box(eaves, -width, width, height, height+.085, -depth, depth, "FKLRT")
            for index in range(5):
                a = width * (1 - .164 * index)
                y = height + .205 * index
                frame.box(eaves, -a, a, y, y+.235, depth-.081, depth+.13, "FKLRT")
            frame.prism(annex_door, [(-.74,.20), (.74,.20), (.74,2.12),
                                    (.47,2.48), (0,2.62), (-.47,2.48), (-.74,2.12)],
                        facade, facade+.036)
            for x in (-width*.62, width*.62):
                frame.box(iron, x-.165, x+.165, 1.52, 2.52, facade, facade+.03, "FLRT")

    for item in (plaster, wet_base, old_tile, tile_ridge, recess, iron, gallery_glass, wire,
                 eaves, blue_sheet, dark_sheet, annex_door):
        add(item, "architecture", solid=item in (plaster, wet_base, blue_sheet))


def build_understory(centers, bucket, add, Frame):
    stalk = bucket("Cemetery_Plantain_Stems", (0.16, 0.235, 0.078))
    leaves = [bucket(f"Cemetery_Plantain_Leaf_Tone_{index}", tint, 0.81) for index, tint in enumerate(
        ((0.103, 0.248, 0.047), (0.19, 0.328, 0.055), (0.127, 0.27, 0.057)))]
    randomizer = random.Random(1506)
    for point in centers:
        height = randomizer.uniform(2.31, 3.48)
        center = Frame(point, (1.0, 0.0), (0.0, 1.0))
        center.box(stalk, -.047, .047, -.05, height, -.047, .047, "FKLRT")
        for index in range(8):
            angle = index * math.tau / 8 + randomizer.uniform(-.14, .14)
            tangent = (math.cos(angle), math.sin(angle))
            leaf = Frame(point, tangent, (tangent[1], -tangent[0]))
            length = randomizer.uniform(.91, 1.72)
            width = randomizer.uniform(.122, .232)
            y = height - randomizer.uniform(.02, .59)
            material = leaves[index % len(leaves)]
            for side in (-1, 1):
                # The creased blade rises at the stalk and droops at its outer tip.
                material.face([leaf.p(a, z, side*d) for a,z,d in
                               ((.09,y,0), (.48*length,y+.46,width), (.77*length,y+.31,width*.74),
                                (length,y+.08,0), (.53*length,y+.55,0))], (0.0, 0.0, 1.0))
    for item in (stalk, *leaves):
        add(item, "vegetation")


def build_sign(bucket, add, Frame):
    # Large slab-serif letters have modeled counters, flange faces and depth.
    # Each letter is an original profile in a normalized 1 m design grid.
    gold = bucket("Landmark_Warm_Gold", (0.71, 0.50, 0.26), 0.51, 0.29)
    blue = bucket("Heart_Blue_Face", (0.045, 0.19, 0.57), 0.48, 0.12)
    reverse = bucket("Heart_Blue_Reverse", (0.07, 0.145, 0.28), 0.53, 0.12)
    rear = bucket("Heart_Gold_Return", (0.79, 0.61, 0.34), 0.49, 0.2)
    frame = Frame(SIGN_XZ, SIGN_TANGENT, SIGN_NORMAL)
    letters = {
        "B": ((0, 0), (.53, 0), (.71, .12), (.73, .40), (.60, .51), (.69, .64), (.67, .89), (.53, 1), (0, 1),
              (0, .85), (.11, .85), (.11, .15), (0, .15)),
        "N": ((0, 0), (.31, 0), (.31, .14), (.25, .14), (.25, .61), (.53, 0), (.71, 0),
              (.71, .85), (.77, .85), (.77, 1), (.46, 1), (.46, .85), (.53, .85), (.53, .38),
              (.24, 1), (0, 1), (0, .85), (.07, .85), (.07, .14), (0, .14)),
        "D": ((0, 0), (.50, 0), (.67, .11), (.74, .27), (.74, .72), (.67, .89), (.50, 1), (0, 1),
              (0, .85), (.11, .85), (.11, .15), (0, .15)),
        "R": ((0, 0), (.35, 0), (.35, .14), (.29, .14), (.29, .45), (.38, .45), (.51, 0),
              (.77, 0), (.77, .14), (.70, .14), (.57, .48), (.70, .58), (.72, .86), (.59, 1),
              (0, 1), (0, .85), (.10, .85), (.10, .14), (0, .14)),
        "A": ((0, 0), (.32, 0), (.32, .14), (.25, .14), (.295, .31), (.50, .31), (.55, .14),
              (.49, .14), (.49, 0), (.82, 0), (.82, .14), (.75, .14), (.54, 1), (.29, 1),
              (.065, .14), (0, .14)),
    }
    holes = {
        "B": (((.29, .15), (.47, .15), (.54, .22), (.54, .35), (.47, .42), (.29, .42)),
              ((.29, .58), (.46, .58), (.52, .65), (.52, .78), (.46, .85), (.29, .85))),
        "D": (((.29, .16), (.43, .16), (.53, .24), (.55, .34), (.55, .66), (.53, .76), (.43, .84), (.29, .84)),),
        "R": (((.29, .60), (.48, .60), (.53, .68), (.53, .78), (.48, .84), (.29, .84)),),
        "A": (((.332, .45), (.465, .45), (.40, .76)),),
    }

    def profile(outline, counters, offset, size, base, depth):
        from mathutils import Vector
        from mathutils.geometry import tessellate_polygon
        # Align each hole in the opposite winding to its outline for tessellation.
        def vectors(ring):
            return [Vector((offset + a * size, base + y * size, 0.0)) for a, y in ring]
        rings = [vectors(outline), *(vectors(tuple(reversed(hole))) for hole in counters)]
        vertices = [vertex for ring in rings for vertex in ring]
        for indexes in tessellate_polygon(rings):
            tri = [vertices[index] for index in indexes]
            for d, normal in ((depth, frame.nb), (-depth, tuple(-v for v in frame.nb))):
                gold.face([frame.p(p.x, p.y, d) for p in tri], normal)
        for ring in rings:
            for a, b in zip(ring, ring[1:] + ring[:1]):
                run, rise = b.x - a.x, b.y - a.y
                length = math.hypot(run, rise)
                normal = (frame.tb[0] * rise / length, frame.tb[1] * rise / length, -run / length)
                gold.face([frame.p(a.x, a.y, -depth), frame.p(b.x, b.y, -depth),
                           frame.p(b.x, b.y, depth), frame.p(a.x, a.y, depth)], normal)

    base = ISLAND_TURF_LEVEL
    for index, letter in enumerate("BANDRA"):
        profile(letters[letter], holes.get(letter, ()), -2.03 + index * .68, .79, base + .09, .092)
    frame.box(gold, -2.02, 1.97, base, base + .105, -.13, .13, "FKLRT")
    frame.box(gold, -1.98, -1.44, base + .88, base + 1.04, -.095, .095, "FKLRTB")
    frame.box(gold, -1.82, -1.61, base + 1.03, base + 1.89, -.095, .095, "FKLRTB")
    frame.box(gold, -1.98, -1.44, base + 1.89, base + 2.05, -.095, .095, "FKLRTB")
    for x in (-1.70, 1.65):
        frame.box(gold, x - .16, x + .16, base - .018, base + .068, -.139, .139, "FKLRT")

    def heart_point(index, size, shift=0.0):
        t = index * math.tau / 88
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        return (shift + .08 + x * .048 * size, base + 1.85 + y * .047 * size)

    for i in range(88):
        outer0, outer1 = heart_point(i, 1.21), heart_point(i + 1, 1.21)
        inner0, inner1 = heart_point(i, .85), heart_point(i + 1, .85)
        # Gold remains visible through the hollow center and around each face.
        for item, d, normal in ((blue, .115, frame.nb), (reverse, -.115, tuple(-v for v in frame.nb))):
            item.face([frame.p(*point, d) for point in (outer0, outer1, inner1, inner0)], normal)
        for p0, p1, hand in ((outer0, outer1, 1), (inner0, inner1, -1)):
            run, rise = p1[0] - p0[0], p1[1] - p0[1]
            outward = hand / math.hypot(run, rise)
            side = (-frame.tb[0] * rise * outward, -frame.tb[1] * rise * outward, run * outward)
            rear.face([frame.p(*p0, -.12), frame.p(*p1, -.12), frame.p(*p1, .12), frame.p(*p0, .12)], side)
        # The offset return from the close-up stays visible inside the painted rim.
        for d, normal in ((.095, frame.nb), (-.095, tuple(-v for v in frame.nb))):
            inset = [heart_point(index, size, shift=.042) for index, size in
                     ((i, .91), (i + 1, .91), (i + 1, .74), (i, .74))]
            rear.face([frame.p(*point, d) for point in inset], normal)
    for x in (-.54, .71):
        frame.box(rear, x - .022, x + .022, base + .80, base + 1.48, -.045, .045, "FKLRT")
    for item in (gold, blue, reverse, rear):
        item.v = [(SIGN_XZ[0] + (x - SIGN_XZ[0]) * SIGN_SCALE,
                   -SIGN_XZ[1] + (z + SIGN_XZ[1]) * SIGN_SCALE,
                   base + (height - base) * SIGN_SCALE) for x, z, height in item.v]
        add(item, "props", solid=item is gold)


if __name__ == "__main__":
    prepare()
