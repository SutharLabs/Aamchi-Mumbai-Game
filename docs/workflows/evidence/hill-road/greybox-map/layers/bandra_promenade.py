"""Art for the northern Bandstand promenade and B.J. Road frontages.

Footprints and littoral edge use the pinned July 2026 wide OSM extract.
November 2024 Street View (ICbdt3sjB4SrVUM5Rj_AdQ at 169°/222° and
ueylf3llBGOLU4bHvNfqbw at 190°/285°) informs the planted wall, marked
setbacks, fan and coconut palms, shop bays and plaster façades.
"""

import math
import random


COAST = (
    (-46.587, 226.035), (-34.149, 232.344), (-31.291, 245.911),
    (-31.120, 246.863), (-28.077, 261.160), (-22.934, 302.949),
    (-6.693, 345.673), (27.263, 392.791),
)
# Continuation vertices from OSM coastline way 1459343479 close the north
# and south scenery joins away from the playable route.
SHORELINE = (
    (-115.860, 214.170), (-87.510, 217.130), (-55.888, 221.324),
    *COAST,
    (95.780, 441.840), (173.740, 482.890), (202.600, 498.700),
)
WALL = (
    (15.4, 222.0), (12.7, 241.0), (11.4, 249.0), (12.0, 265.0),
    (11.05, 278.0), (10.35, 294.0), (9.6, 305.0), (10.2, 312.0),
    (12.2, 319.0), (13.7, 327.0), (15.3, 335.0), (17.1, 343.0),
    (20.2, 350.0), (26.1, 362.0), (27.8, 367.5),
)
TIMBER_GATE_END = (34.65, 271.2)
GALAXY_RETURN_END = (40.02, 273.65)
GALAXY_RETAIL_EDGE = 7  # Southern street face, beyond the apartment entrance recess.
COMPOUND = (
    ("plaster", ((37.5, 219.2), (36.7, 229.4), (36.2, 241.0), (34.8, 251.1),
                 (34.1, 260.8), (34.8, 265.2))),
    ("timber", ((34.8, 265.2), TIMBER_GATE_END)),
    ("plaster", ((31.5, 286.7), (31.9, 291.3), (32.8, 298.4), (34.8, 304.2))),
    ("hedge", ((34.8, 304.2), (35.3, 312.3), (36.8, 319.5), (38.4, 325.5),
               (40.5, 332.2), (42.5, 339.5), (44.7, 344.6), (47.3, 350.0),
               (49.5, 355.3), (50.1, 362.0))),
)
VIRENDRA_FRONTAGE = ((35.89, 240.52), (36.38, 235.93), (35.25, 235.81), (35.64, 232.09),
                      (34.96, 232.02), (35.37, 228.10), (36.08, 228.17), (37.78, 227.03),
                      (38.27, 222.48), (43.75, 223.07), (44.19, 241.40))
BUILDINGS = (
    {
        "id": 356285038,
        "name": "Galaxy Apartments",
        "kind": "shops",
        "floors": 10,
        "street_height": 29.47,
        "ring": (
            (40.017, 273.550), (54.217, 278.695), (54.986, 276.581),
            (57.514, 277.496), (56.085, 281.452), (70.737, 286.766),
            (67.261, 296.354), (37.838, 285.702), (39.937, 279.906),
            (37.980, 279.194),
        ),
    },
    {
        "id": 356285099,
        "name": "Bend-side apartments",
        "kind": "apartments",
        "floors": 5,
        "street_height": 15.20,
        "ring": (
            (57.296, 346.577), (44.946, 326.572), (46.090, 324.713),
            (41.654, 319.914), (52.725, 309.662), (72.738, 329.084),
        ),
    },
)
GROUND = 0.012
WATER_LEVEL = -0.42
NEARSHORE_WIDTH_M = 72.0
# Model grades relative to the game road datum. Width and depth interpolate a
# basalt shelf from the observed intertidal profile, pending elevation survey.
SHELF_PROFILE = ((0.0, GROUND - 0.004), (3.0, -0.105), (7.2, -0.225),
                 (12.4, -0.385), (20.0, -0.63), (33.0, -1.16))


def make_rock_shelves(shore):
    """Cut a tessellated rock shelf from the seaward side of the mapped edge."""
    from shapely import constrained_delaunay_triangles
    from shapely.geometry import Point, Polygon, box
    from shapely.prepared import prep

    def elevation(x, z):
        point = Point(x, z)
        distance = shore.distance(point)
        station = shore.project(point)
        lower, upper = next((a, b) for a, b in zip(SHELF_PROFILE, SHELF_PROFILE[1:])
                            if distance <= b[0] + 0.00001)
        mix = min(1.0, (distance - lower[0]) / (upper[0] - lower[0]))
        # Continuous relief across strip joins, with dark hollows in the
        # slab and a level seam against the already authored landward band.
        relief = min(0.16, distance * 0.014) * (
            0.65 * math.sin(station / 4.4 + distance * 0.24)
            + 0.35 * math.sin(station / 2.7 - distance * 0.37)
        )
        return lower[1] + (upper[1] - lower[1]) * mix + relief

    bands = []
    inner = Polygon()
    grid = 7.0
    for width, _ in SHELF_PROFILE[1:]:
        outer = shore.buffer(width, single_sided=True)
        strip = outer.difference(inner)
        xmin, zmin, xmax, zmax = strip.bounds
        cuttable = prep(strip)
        faces = []
        # Intersect a small regular grid before triangulating so an entire
        # 50 m chord cannot become one flat face or span multiple game tiles.
        for row in range(math.floor(zmin / grid), math.ceil(zmax / grid)):
            for col in range(math.floor(xmin / grid), math.ceil(xmax / grid)):
                cell = box(col * grid, row * grid, (col + 1) * grid, (row + 1) * grid)
                if not cuttable.intersects(cell):
                    continue
                for triangle in constrained_delaunay_triangles(strip.intersection(cell)).geoms:
                    if triangle.area > 0.00001:
                        faces.append(tuple((x, z, elevation(x, z))
                                           for x, z in list(triangle.exterior.coords)[:-1]))
        bands.append(faces)
        inner = outer
    return bands, inner


def prepare_promenade(asphalt, walks, playable):
    """Place promenade art in the remaining space alongside the aligned routes."""
    from shapely import constrained_delaunay_triangles
    from shapely.geometry import LineString, Point, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    def triangles(shape):
        return [list(face.exterior.coords)[:-1]
                for part in getattr(shape, "geoms", (shape,)) if part.geom_type == "Polygon"
                for face in constrained_delaunay_triangles(part).geoms if face.area > 0.00001]

    route = asphalt.union(walks)
    shore = LineString(COAST)
    scenery_shore = LineString(SHORELINE)
    shelves, bed = make_rock_shelves(scenery_shore)
    public_clearance = route.buffer(0.25)
    if bed.intersection(public_clearance).area > 0.001:
        raise ValueError("The Bandstand rock shelves overlap public pavement.")
    # The game-space ocean extends farther in the native runtime. Leave a
    # bounded water surface here for other viewers of the shared area model.
    water = scenery_shore.buffer(NEARSHORE_WIDTH_M, single_sided=True)
    water = water.difference(public_clearance)
    old_seaward_base = playable.intersection(water)
    if old_seaward_base.difference(bed.buffer(0.002)).area > 0.015:
        raise ValueError("Uncovered Bandstand ground extends beyond the rock shelf.")
    coastal_ground = playable.difference(water)
    coast_land = Polygon((*COAST, (31.0, COAST[-1][1]), (22.5, COAST[0][1])))
    beach = shore.buffer(3.3, cap_style="flat").intersection(coast_land)
    planting_ground = coast_land.difference(unary_union((route.buffer(0.007), beach.buffer(0.002))))
    coast_wall = LineString(WALL).intersection(playable.buffer(-0.4)).difference(route.buffer(0.47))
    wall_runs = [list(run.coords) for run in getattr(coast_wall, "geoms", (coast_wall,))
                 if run.geom_type == "LineString" and run.length > 2.5]

    buildings = []
    building_shapes = []
    for entry in BUILDINGS:
        footprint = orient(Polygon(entry["ring"]), sign=1.0)
        if not footprint.is_valid or footprint.distance(route) < 0.74:
            raise ValueError(f"{entry['name']} lacks room for its façade beside B.J. Road.")
        ring = list(footprint.exterior.coords)[:-1]
        front_edges = []
        for index, (start, end) in enumerate(zip(ring, ring[1:] + ring[:1])):
            length = math.dist(start, end)
            nx = (end[1] - start[1]) / length
            nz = (start[0] - end[0]) / length
            center = Point((start[0] + end[0]) / 2 + nx, (start[1] + end[1]) / 2 + nz)
            if nx < -0.3 and length >= 3.5 and center.distance(asphalt) < 23.0:
                front_edges.append(index)
        building = {**entry, "ring": ring, "roofs": triangles(footprint), "front_edges": front_edges}
        buildings.append(building)
        building_shapes.append(footprint)

    footprint_reserve = unary_union((*building_shapes, Polygon(VIRENDRA_FRONTAGE)))
    compound = []
    for style, run in COMPOUND:
        clear = LineString(run).intersection(playable.buffer(-0.6))
        clear = clear.difference(route.buffer(0.57)).difference(footprint_reserve.buffer(0.48))
        compound.extend((style, list(path.coords)) for path in getattr(clear, "geoms", (clear,))
                        if path.geom_type == "LineString" and path.length > 1.9)
    # The end of the timber gate meets Galaxy's northern corner. This return
    # sits behind the street and leaves the public shop apron to its south open.
    compound.append(("plaster", (TIMBER_GATE_END, GALAXY_RETURN_END)))
    wall_footprint = unary_union([LineString(run).buffer(0.30)
                                  for run in (*wall_runs, *(run for _, run in compound))])
    if wall_footprint.intersection(route).area > 0.001:
        raise ValueError("The Bandstand walls cross a travel lane or pedestrian path.")
    # The sea-side wall fronts a warm paved apron. The mapped public footway,
    # junction cuts and asphalt retain their own original ground heights.
    apron = LineString(WALL).buffer(3.95, cap_style="flat")
    apron = apron.intersection(Polygon((*WALL, (45, WALL[-1][1]), (34, WALL[0][1]))))
    apron = apron.intersection(coast_land).difference(route.buffer(0.012))
    apron = apron.difference(wall_footprint)
    # Aprons also carry the base of the exact mapped shells where a short
    # extension reaches beyond the driveable land polygon.
    plots = unary_union([site.buffer(4.0, quad_segs=3) for site in building_shapes])
    plots = plots.difference(unary_union((route.buffer(0.008), coast_land)))
    wall_planting = unary_union((route, wall_footprint, footprint_reserve)).buffer(0.11)
    sea_trees = (
        (9.2, 236.6, "palm", 14.0, 3.21), (3.2, 246.4, "palm", 15.3, 3.28),
        (-4.7, 258.1, "palm", 13.5, 2.80), (1.5, 269.8, "spreading", 11.7, 5.35),
        (9.8, 281.0, "palm", 15.1, 3.32), (7.95, 293.0, "palm", 13.8, 3.17),
        (7.65, 301.7, "palm", 15.7, 3.55), (12.25, 317.6, "palm", 13.1, 3.10),
        (15.25, 326.8, "palm", 15.6, 3.50), (16.95, 335.0, "palm", 17.0, 3.72),
        (18.7, 342.6, "palm", 15.7, 3.41), (21.95, 349.3, "palm", 14.9, 3.50),
        (19.8, 356.8, "palm", 13.3, 3.25), (23.6, 365.4, "palm", 14.0, 3.25),
        (-6.1, 302.0, "spreading", 9.3, 4.5), (-7.2, 327.4, "palm", 15.3, 2.9),
    )
    inland_trees = (
        (42.3, 248.5, "mature", 14.7, 6.45), (40.8, 256.7, "spreading", 13.4, 5.7),
        (42.1, 263.5, "mature", 15.3, 6.5), (47.8, 266.1, "palm", 16.7, 3.6),
        (34.28, 289.9, "palm", 12.4, 3.28), (35.0, 296.5, "mature", 11.8, 5.6),
        (44.7, 302.0, "mature", 14.1, 5.7), (37.4, 307.3, "spreading", 13.2, 5.41),
        (38.2, 315.4, "mature", 13.8, 5.85), (37.9, 321.8, "palm", 15.1, 3.45),
        (40.0, 326.6, "spreading", 12.5, 5.8), (41.7, 333.1, "palm", 17.3, 3.61),
        (45.1, 339.4, "mature", 14.5, 6.3), (47.1, 345.9, "mature", 15.1, 6.55),
        (51.6, 352.2, "palm", 17.2, 3.61), (55.5, 358.1, "spreading", 12.8, 5.23),
        (52.1, 368.8, "mature", 12.0, 5.43),
    )
    trees = []
    for sources, terrain in ((sea_trees, planting_ground.union(apron)), (inland_trees, playable.union(plots))):
        for x, z, style, height, radius in sources:
            point = Point(x, z)
            root = point.buffer(0.34)
            if not terrain.covers(root) or wall_planting.intersects(root):
                continue
            if footprint_reserve.distance(point) < (radius * 0.68 if style != "palm" else radius) + 0.22:
                continue
            plant_y = GROUND + 0.024 if apron.covers(root) else (
                GROUND if planting_ground.covers(root) or plots.covers(root) else -0.018)
            trees.append((x, z, style, height, radius, plant_y))

    rng = random.Random(17465)
    understory = []
    for run in wall_runs:
        line = LineString(run)
        count = max(1, round(line.length / 2.65))
        for station in range(count):
            point = line.interpolate((station + 0.5) / count, normalized=True)
            x, z = point.x - rng.uniform(1.0, 2.3), point.y
            radius = min(rng.uniform(1.4, 2.5), (route.distance(Point(x, z)) - 0.20) / 1.44)
            if radius < 0.75 or not planting_ground.covers(Point(x, z).buffer(0.19)):
                continue
            color = rng.choices(("pink", "white", "plain"), weights=(6, 2, 5))[0]
            understory.append((x, z, radius, rng.uniform(1.65, 3.35), color, GROUND))
    for style, run in compound:
        if style == "timber":
            continue
        line = LineString(run)
        count = max(1, round(line.length / (2.95 if style == "hedge" else 4.4)))
        for station in range(count):
            point = line.interpolate((station + 0.5) / count, normalized=True)
            x, z = point.x + rng.uniform(0.85, 1.74), point.y
            root = Point(x, z)
            radius = min(rng.uniform(0.99, 1.92), (route.distance(root) - 0.17) / 1.44)
            if radius < 0.65 or not playable.buffer(-0.2).covers(root) or footprint_reserve.distance(root) < radius:
                continue
            color = "violet" if style == "hedge" and rng.random() > 0.6 else "plain"
            understory.append((x, z, radius, rng.uniform(1.35, 2.58), color, -0.018))
    # Riprap begins at the mapped rocky shore. It does not occupy the promenade.
    rocks = []
    for station in range(4, int(shore.length) - 2, 2):
        point = shore.interpolate(station)
        x, z = point.x + rng.uniform(-1.42, 1.58), point.y + rng.uniform(-0.65, 0.65)
        radius = rng.uniform(0.35, 0.94)
        rock = Point(x, z).buffer(radius)
        if route.intersects(rock) or wall_footprint.intersects(rock):
            continue
        rocks.append((x, z, radius, rng.uniform(0.18, 0.55)))

    return {
        "shore_planting": triangles(planting_ground.difference(apron)),
        "promenade_apron": triangles(apron),
        "shore_rock": triangles(beach.difference(route)),
        "water": triangles(water),
        "shore_shelves": shelves,
        "coastal_ground": triangles(coastal_ground),
        "coast": {"shoreline_xz": SHORELINE, "water_level_m": WATER_LEVEL,
                  "nearshore_width_m": NEARSHORE_WIDTH_M,
                  "shelf_area_m2": round(bed.area, 3), "water_area_m2": round(water.area, 3),
                  "removed_seaward_base_m2": round(old_seaward_base.area, 3),
                  "shelf_clearance_from_pavement_m": round(bed.distance(route), 3)},
        "plots": triangles(plots),
        "walls": wall_runs,
        "compound_walls": compound,
        "trees": trees,
        "understory": understory,
        "rocks": rocks,
        "buildings": buildings,
    }


def build_promenade(plan, bucket, add, edge, *, plant=None):
    """Add the promenade and frontages using the junction's material batches."""
    terrain = (
        ("shore_planting", "Coastal_Planting_Bed", (0.135, 0.208, 0.080), GROUND, 0.98),
        ("promenade_apron", "Coastal_Promenade_Warm_Concrete", (0.45, 0.395, 0.309), GROUND + 0.024, 0.91),
        ("shore_rock", "Coastal_Intertidal_Basalt", (0.168, 0.165, 0.148), GROUND - 0.004, 0.97),
        ("water", "Coastal_Arabian_Sea", (0.068, 0.162, 0.17), WATER_LEVEL, 0.47),
        ("plots", "Coastal_Apartment_Aprons", (0.35, 0.315, 0.25), GROUND, 0.94),
    )
    for source, name, color, height, roughness in terrain:
        material = bucket(name, color, roughness)
        for triangle in plan[source]:
            material.face([(x, -z, height) for x, z in triangle], (0, 0, 1))
        add(material, "ground", solid=source in {"plots", "shore_planting", "promenade_apron"})

    # Detached offshore scenery uses the same terrain section, and the
    # shelves provide support behind the existing pedestrian clearance.
    shelf_colors = ((0.15, 0.143, 0.132), (0.120, 0.118, 0.113),
                    (0.091, 0.095, 0.090), (0.073, 0.081, 0.076),
                    (0.057, 0.068, 0.064))
    for index, faces in enumerate(plan.get("shore_shelves", ())):
        stone = bucket(f"Coastal_Basalt_Shelf_{index}", shelf_colors[index], 0.92 - 0.09 * index)
        for triangle in faces:
            stone.face([(x, -z, height) for x, z, height in triangle], (0, 0, 1))
        add(stone, "ground", solid=True)

    build_wall(plan["walls"], bucket, add, edge)
    build_compound_walls(plan["compound_walls"], bucket, add, edge)
    build_galaxy_plaque(bucket, add, edge)
    build_planting(plan, bucket, add)
    build_buildings(plan["buildings"], bucket, add, edge)
    if plant is not None:
        for index, (x, z, style, height, radius, ground) in enumerate(plan["trees"]):
            plant(f"Bandstand_Promenade_Tree_{index:02}", (x, z), style, height, radius, index * 0.91, ground)


def build_wall(walls, bucket, add, edge):
    mortar = bucket("Coastal_Rubble_Mortar", (0.39, 0.36, 0.286), 0.97)
    trim = bucket("Coastal_Red_Brown_Course", (0.335, 0.143, 0.113), 0.89)
    cap = bucket("Coastal_Concrete_Coping", (0.62, 0.57, 0.479), 0.90)
    stone = [bucket(f"Coastal_Rubble_Stone_{index}", color, 0.97)
             for index, color in enumerate(((0.69, 0.64, 0.54), (0.57, 0.53, 0.45),
                                            (0.72, 0.68, 0.60), (0.485, 0.46, 0.39)))]
    randomizer = random.Random(2026)
    for run in walls:
        for a, b in zip(run, run[1:]):
            frame, length = edge(a, b)
            frame.box(mortar, -0.018, length + 0.018, -0.12, 0.55, -0.195, 0.195, "FKLRT")
            frame.box(mortar, -0.018, length + 0.018, -0.08, 0.13, -0.229, 0.229, "FKLRT")
            frame.box(trim, -0.021, length + 0.021, 0.49, 0.555, -0.215, 0.215, "FKLRT")
            frame.box(cap, -0.025, length + 0.025, 0.553, 0.633, -0.232, 0.232, "FKLRT")
            for row in range(2):
                at = 0.012
                while at < length - 0.12:
                    end = min(length - 0.011, at + randomizer.uniform(0.27, 0.52))
                    span = end - at
                    low = 0.127 + row * 0.178 + randomizer.uniform(0.0, 0.02)
                    top = low + randomizer.uniform(0.135, 0.17)
                    outline = ((at, low + 0.04), (at + span * 0.16, low), (end - span * 0.17, low + 0.01),
                               (end, top - 0.047), (end - span * 0.13, top), (at + span * 0.11, top - 0.01))
                    material = randomizer.choice(stone)
                    for side in (-1, 1):
                        depth = side * randomizer.uniform(0.201, 0.218)
                        material.face([frame.p(x, y, depth) for x, y in outline],
                                      (frame.nb[0] * side, frame.nb[1] * side, 0.0))
                    at = end + randomizer.uniform(0.012, 0.020)
    for material in (mortar, trim, cap, *stone):
        add(material, "props", solid=material in (mortar, cap))


def build_compound_walls(walls, bucket, add, edge):
    stone = bucket("BJ_Road_Compound_Sooted_Stone", (0.26, 0.235, 0.205), 0.95)
    plaster = bucket("BJ_Road_Compound_Warm_Pebbled_Plaster", (0.62, 0.58, 0.493), 0.98)
    dark = bucket("BJ_Road_Compound_Iron_and_Piers", (0.092, 0.087, 0.075), 0.83, 0.18)
    timber = bucket("BJ_Road_Compound_Timber_Gate", (0.28, 0.137, 0.072), 0.84)
    boards = bucket("BJ_Road_Compound_Gate_Board_Highlights", (0.33, 0.173, 0.09), 0.91)
    for style, run in walls:
        for a, b in zip(run, run[1:]):
            frame, length = edge(a, b)
            if style == "timber":
                frame.box(timber, 0.11, length - 0.11, 0.075, 1.71, -0.048, 0.048, "FKLRTB")
                for station in range(1, math.ceil(length / 0.16)):
                    at = station * 0.16
                    if at + 0.022 < length - 0.11:
                        frame.quad(boards, at, at + 0.022, 0.101, 1.69, 0.05)
                for at in (0.15, length - 0.15):
                    frame.box(dark, at - 0.13, at + 0.13, -0.10, 1.86, -0.23, 0.23, "FKLRT")
                continue
            top = 1.17 if style == "plaster" else 0.86
            frame.box(stone, -0.015, length + 0.015, -0.12, 0.24, -0.16, 0.16, "FKLRT")
            frame.box(plaster, 0.0, length, 0.24, top, -0.12, 0.12, "FKLRT")
            frame.box(stone, 0.0, length, top, top + 0.09, -0.155, 0.155, "FKLRT")
            count = max(1, math.ceil(length / 3.4))
            for index in range(count):
                at = length * index / count
                frame.box(stone, at - 0.125, at + 0.125, -0.04, top + 0.12, -0.19, 0.19, "FKLRT")
            if style == "hedge":
                for level in (top + 0.10, top + 0.44):
                    frame.box(dark, 0, length, level, level + 0.031, -0.025, 0.025, "FKLRT")
                for index in range(1, math.ceil(length / 0.24)):
                    at = index * 0.24
                    if at + 0.021 < length:
                        frame.box(dark, at, at + 0.021, top, top + 0.49, -0.018, 0.018, "FKLRT")
    for material in (stone, plaster, dark, timber, boards):
        add(material, "props", solid=material in (stone, plaster, timber, dark))


def build_galaxy_plaque(bucket, add, edge):
    from bandra_studio import write_sign

    # The nameplate sits on the road-facing side of the gate return in the
    # dated frontage photo. Keep the existing solid wall and public apron.
    face, length = edge(GALAXY_RETURN_END, TIMBER_GATE_END)
    center = length - 0.52
    stone = bucket("Galaxy_Polished_Address_Stone", (0.074, 0.079, 0.085), 0.33)
    bronze = bucket("Galaxy_Address_Lettering", (0.78, 0.61, 0.28), 0.64, 0.45)
    face.box(stone, center - 0.36, center + 0.36, 0.36, 1.15, 0.127, 0.183, "FLRTB")
    for text, y, width, height in (("GALAXY", 0.88, 0.61, 0.145), ("III A. B. J. ROAD", 0.76, 0.53, 0.058),
                                   ("BANDRA", 0.65, 0.29, 0.063), ("BOMBAY-50", 0.54, 0.43, 0.066)):
        write_sign(face, bronze, text, center, y, 0.186, width, height)
    add(stone, "props")
    add(bronze, "props")


def rounded_cluster(material, center, ground, radius, height, rng, sides):
    x, z = center
    angles = [i * math.tau / sides + rng.uniform(-0.13, 0.13) for i in range(sides)]
    ring = []
    for angle in angles:
        extent = radius * rng.uniform(0.79, 1.1)
        ring.append((x + extent * math.cos(angle), -z - extent * math.sin(angle)))
    top = (x + rng.uniform(-0.15, 0.15) * radius, -z + rng.uniform(-0.15, 0.15) * radius, ground + height)
    for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        angle = angles[i] + math.pi / sides
        ax, ay = a
        bx, by = b
        low_a, low_b = (ax, ay, ground), (bx, by, ground)
        high_a = (x + (ax - x) * 0.86, -z + (ay + z) * 0.86, ground + height * 0.51)
        high_b = (x + (bx - x) * 0.86, -z + (by + z) * 0.86, ground + height * 0.51)
        outward = (math.cos(angle), -math.sin(angle), 0.0)
        material.face([low_a, low_b, high_b, high_a], outward)
        material.face([high_a, high_b, top], (*outward[:2], 0.85))


def shrub_leaf(material, center, angle, width, length, rise):
    """Bent leaf faces give the flowering stems a broken, naturally lit silhouette."""
    x, y, z = center
    dx, dy = math.cos(angle), math.sin(angle)
    left = (x + dx * length * 0.45 - dy * width, y + dy * length * 0.45 + dx * width, z + rise * 0.25)
    right = (x + dx * length * 0.45 + dy * width, y + dy * length * 0.45 - dx * width, z + rise * 0.32)
    ridge = (x + dx * length * 0.43, y + dy * length * 0.43, z + rise * 0.56 + width * 0.35)
    tip = (x + dx * length, y + dy * length, z + rise)
    for side in ((center, left, tip, ridge), (center, ridge, tip, right)):
        material.face(side, (0, 0, 1))


def build_shrub(spec, rng, bark, leaves, blooms):
    x, z, radius, height, color, ground = spec
    stem_count = 8 if height > 2 else 6
    for stem in range(stem_count):
        angle = stem * math.tau / stem_count + rng.uniform(-0.28, 0.28)
        dx, dy = math.cos(angle), math.sin(angle)
        reach = radius * rng.uniform(0.43, 0.72)
        elevation = height * rng.uniform(0.75, 1.0)
        start = (x + dx * 0.10, -z + dy * 0.10, ground - 0.04)
        elbow = (x + dx * reach * 0.55, -z + dy * reach * 0.55, ground + elevation * 0.52)
        tip = (x + dx * reach, -z + dy * reach, ground + elevation)
        for a, b, thickness in ((start, elbow, 0.038), (elbow, tip, 0.026)):
            bark.face(((a[0] - dy * thickness, a[1] + dx * thickness, a[2]),
                       (b[0] - dy * thickness, b[1] + dx * thickness, b[2]),
                       (b[0] + dy * thickness, b[1] - dx * thickness, b[2]),
                       (a[0] + dy * thickness, a[1] - dx * thickness, a[2])), (dx, dy, 0))
        for spray in range(5):
            along = 0.18 + 0.19 * spray
            pitch = angle + (1 if spray % 2 else -1) * rng.uniform(0.58, 1.23)
            spread = radius * rng.uniform(0.15, 0.32)
            origin = (elbow[0] + (tip[0] - elbow[0]) * along + math.cos(pitch) * spread,
                      elbow[1] + (tip[1] - elbow[1]) * along + math.sin(pitch) * spread,
                      elbow[2] + (tip[2] - elbow[2]) * along)
            for leaf in range(6):
                around = pitch + leaf * math.tau / 6 + rng.uniform(-0.24, 0.24)
                shrub_leaf(rng.choice(leaves), origin, around, radius * rng.uniform(0.046, 0.091),
                           radius * rng.uniform(0.11, 0.24), rng.uniform(-0.16, 0.14) * height)
            if color in blooms and rng.random() < (0.80 if color == "pink" else 0.52):
                flower = (origin[0], origin[1], origin[2] + 0.065)
                for index in range(4):
                    shrub_leaf(rng.choice(blooms[color]), flower, pitch + index * math.pi / 2,
                               rng.uniform(0.05, 0.095), rng.uniform(0.095, 0.19), rng.uniform(0.02, 0.074))


def build_planting(plan, bucket, add):
    rng = random.Random(323)
    rock = [bucket(f"Coastal_Basalt_Riprap_{index}", color, 0.98)
            for index, color in enumerate(((0.181, 0.169, 0.147), (0.235, 0.216, 0.184),
                                           (0.285, 0.27, 0.23)))]
    leaves = [bucket(f"Coastal_Bougainvillea_Leaves_{index}", color, 0.94)
              for index, color in enumerate(((0.084, 0.193, 0.060), (0.137, 0.257, 0.070),
                                             (0.115, 0.225, 0.052)))]
    bark = bucket("Coastal_Ornamental_Shrub_Stems", (0.16, 0.101, 0.054), 0.97)
    bloom_colors = {"pink": ((0.52, 0.06, 0.22), (0.67, 0.13, 0.31)),
                    "white": ((0.72, 0.65, 0.46), (0.86, 0.78, 0.60)),
                    "violet": ((0.27, 0.20, 0.39), (0.35, 0.24, 0.47))}
    blooms = {name: [bucket(f"Coastal_Shrub_{name}_{index}", color, 0.9)
                     for index, color in enumerate(colors)] for name, colors in bloom_colors.items()}
    for x, z, radius, height in plan["rocks"]:
        rounded_cluster(rng.choice(rock), (x, z), GROUND - 0.13, radius, height, rng, 6)
    for spec in plan["understory"]:
        build_shrub(spec, rng, bark, leaves, blooms)
    for material in rock:
        add(material, "props")
    for material in (bark, *leaves, *(shade for group in blooms.values() for shade in group)):
        material.mat.use_backface_culling = False
        add(material, "vegetation")


def build_buildings(buildings, bucket, add, edge):
    plaster = bucket("Coastal_Apartments_Light_Plaster", (0.68, 0.664, 0.617), 0.91)
    trim = bucket("Coastal_Apartments_Cream_Trim", (0.775, 0.750, 0.682), 0.87)
    slab = bucket("Coastal_Apartments_Concrete_Slabs", (0.448, 0.433, 0.391), 0.94)
    dark = bucket("Coastal_Apartments_Recesses_and_Shutters", (0.16, 0.173, 0.159), 0.85)
    windows = [bucket(f"Coastal_Apartments_Window_{index}", color, roughness, 0.10)
               for index, (color, roughness) in enumerate((((0.15, 0.21, 0.222), 0.35),
                                                          ((0.245, 0.30, 0.297), 0.41)))]
    rail = bucket("Coastal_Apartments_Window_Trim_and_Rail", (0.36, 0.375, 0.344), 0.65, 0.12)
    fascia = bucket("Galaxy_Ground_Floor_Enamel_Fascia", (0.79, 0.82, 0.77), 0.7)
    green = bucket("Galaxy_Retail_Green_Ink", (0.047, 0.23, 0.12), 0.72)
    red = bucket("Galaxy_Retail_Red_Ink", (0.64, 0.105, 0.075), 0.73)
    canvas = bucket("Galaxy_Folded_Window_Awning", (0.49, 0.407, 0.278), 0.87)
    for building in buildings:
        ring = building["ring"]
        retail = building["kind"] == "shops"
        first_floor = 3.55 if retail else 2.96
        height = building["street_height"]
        floor_height = (height - first_floor) / (building["floors"] - 1)
        for side, (a, b) in enumerate(zip(ring, (*ring[1:], ring[0]))):
            facade, length = edge(a, b)
            facade.quad(plaster, 0.0, length, -0.11, height + 0.78, 0.0)
            facade.box(slab, 0.0, length, -0.10, 0.39, -0.022, 0.10, "FLRT")
            facade.box(trim, 0.0, length, height - 0.11, height + 0.11, -0.024, 0.22, "FLRT")
            facade.box(slab, 0.0, length, height + 0.67, height + 0.81, -0.1, 0.13, "FKLRT")
            street_side = side in building["front_edges"]
            if length < 3.1:
                continue
            bays = max(1, round(length / (2.90 if street_side else 3.25)))
            spacing = length / bays
            if retail and street_side:
                if side == GALAXY_RETAIL_EDGE:
                    build_shops(facade, length, slab, trim, dark, rail, windows[0], fascia, green, red, canvas)
                else:
                    # The frontage next to the timber gate is an entrance bay,
                    # with its own frame and a separate utility shutter.
                    facade.box(slab, 0.08, length - 0.08, -0.025, 0.17, 0.015, 0.48, "FLRT")
                    facade.box(trim, 0.32, 2.24, 2.38, 2.57, 0.015, 0.25, "FLRTB")
                    facade.quad(dark, 0.37, 2.19, 0.17, 2.38, 0.032)
                    facade.quad(windows[0], 0.44, 2.12, 0.25, 2.24, 0.043)
                    facade.box(rail, 1.241, 1.299, 0.18, 2.38, 0.049, 0.084, "FLR")
                    facade.quad(dark, length - 2.2, length - 0.48, 0.16, 2.27, 0.036)
                    for slat in range(16):
                        low = 0.25 + slat * 0.122
                        facade.quad(rail, length - 2.14, length - 0.54, low, low + 0.027, 0.04)
                if length > 4.5:
                    # Two narrow drainage stacks break up Galaxy's broad white wall.
                    for x in (0.14 * length, 0.87 * length):
                        facade.box(slab, x - 0.029, x + 0.029, first_floor, height - 0.12,
                                   0.013, 0.074, "FLR")
            for floor in range(1, building["floors"]):
                level = first_floor + (floor - 1) * floor_height
                if (street_side and not retail) or floor % 4 == 0:
                    facade.box(trim, 0.025, length - 0.025, level + 0.03, level + 0.16,
                               -0.018, 0.14, "FLT")
                for bay in range(bays):
                    center = (bay + 0.5) * spacing
                    half = min(0.99 if not retail or bay % 3 else 0.69, spacing * 0.32)
                    start, end = center - half, center + half
                    balcony = street_side and (bay == bays - 1 if retail else bay % 3 != 0)
                    sill = level + (0.38 if balcony else 0.84)
                    head = level + 2.26
                    facade.quad(dark, start - 0.055, end + 0.055, sill - 0.055, head + 0.055, 0.021)
                    facade.quad(windows[(side + bay + floor // 3) % 2], start, end, sill, head, 0.027)
                    if street_side:
                        facade.box(rail, center - 0.023, center + 0.023, sill, head, 0.032, 0.071, "FLR")
                        facade.box(trim, start - 0.09, end + 0.09, sill - 0.09, sill - 0.028,
                                   0.01, 0.21, "FLRT")
                        if retail and not balcony:
                            facade.box(slab, start - 0.12, end + 0.12, head + 0.04, head + 0.13,
                                       0.017, 0.35, "FLRTB")
                            if floor <= 3:
                                for height_at in (sill + 0.24, sill + 0.46, sill + 0.70):
                                    facade.box(rail, start - 0.01, end + 0.01, height_at, height_at + 0.022,
                                               0.059, 0.089, "FLRT")
                    if balcony:
                        facade.box(slab, start - 0.15, end + 0.15, level + 0.09, level + 0.25,
                                   -0.017, 0.66, "FLRTB")
                        facade.box(trim, start - 0.13, end + 0.13, level + 0.24, level + 0.54,
                                   0.53, 0.67, "FLRT")
                        facade.box(rail, start - 0.13, end + 0.13, level + 1.11, level + 1.16,
                                   0.60, 0.66, "FLRT")
                        for at in (start, center, end):
                            facade.box(rail, at - 0.018, at + 0.018, level + 0.53, level + 1.14,
                                       0.61, 0.65, "FLR")
                        for at in (start - 0.093, end + 0.093):
                            facade.box(trim, at - 0.037, at + 0.037, level + 0.24, level + 0.54,
                                       -0.012, 0.53, "FKLRTB")
                            facade.box(rail, at - 0.029, at + 0.029, level + 1.11, level + 1.16,
                                       -0.012, 0.60, "FKLRTB")
                            for depth in (0.10, 0.29, 0.48):
                                facade.box(rail, at - 0.018, at + 0.018, level + 0.53, level + 1.14,
                                           depth - 0.018, depth + 0.018, "FKLRTB")
                    if street_side and not balcony and (bay + floor) % (2 if retail else 5) == 0:
                        facade.box(trim, start + 0.16, start + 0.71, level + 0.29, level + 0.64,
                                   0.035, 0.27, "FLRTB")
                        facade.quad(rail, start + 0.23, start + 0.64, level + 0.37, level + 0.56, 0.272)
        for triangle in building["roofs"]:
            plaster.face([(x, -z, height) for x, z in triangle], (0, 0, 1))
    for material in (plaster, trim, slab, dark, *windows, rail, fascia, green, red, canvas):
        add(material, "architecture", solid=material is plaster)


def build_shops(facade, length, slab, trim, dark, rail, glass, fascia, green, red, canvas):
    from bandra_studio import write_sign

    # The photographed collection point occupies two bays under one pale fascia.
    left, right = 0.19, length - 0.19
    center = (left + right) / 2
    facade.box(slab, 0.04, length - 0.04, -0.025, 0.17, 0.015, 0.52, "FLRT")
    facade.box(trim, left - 0.06, right + 0.06, 2.43, 2.98, 0.013, 0.22, "FLRTB")
    facade.quad(fascia, left, right, 2.48, 2.93, 0.222)
    facade.box(slab, left - 0.04, right + 0.04, 2.40, 2.47, 0.075, 0.33, "FLRTB")
    facade.box(trim, center - 0.015, center + 0.015, 2.49, 2.92, 0.217, 0.229, "FLR")
    write_sign(facade, green, "DMart", left + 1.96, 2.585, 0.229, 1.42, 0.24)
    write_sign(facade, red, "ready", left + 0.88, 2.59, 0.229, 0.66, 0.15)
    facade.quad(dark, left, right, 0.17, 2.40, 0.032)
    for start, end in ((left + 0.04, center - 0.064), (center + 0.064, right - 0.04)):
        facade.quad(glass, start, end, 0.23, 2.33, 0.041)
        facade.box(rail, start, end, 2.22, 2.33, 0.049, 0.082, "FLRT")
        for post in (start, (start + end) / 2, end):
            facade.box(rail, post - 0.026, post + 0.026, 0.17, 2.34, 0.047, 0.085, "FLR")
    for slat in range(9):
        low = 1.94 + slat * 0.04
        facade.box(rail, center + 0.087, right - 0.044, low, low + 0.018, 0.084, 0.099, "FT")
    facade.box(trim, center - 0.066, center + 0.066, 0.17, 2.42, 0.048, 0.117, "FLRT")
    # The rolled shade sits above the shop and outside the first-floor grille.
    facade.box(trim, left, left + 1.85, 3.52, 3.64, 0.066, 0.34, "FLRTB")
    facade.box(canvas, left + 0.04, left + 1.81, 3.38, 3.54, 0.25, 0.32, "FLRTB")
