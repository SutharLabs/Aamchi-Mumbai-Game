"""Fit the St. Roque carriageways to their surveyed building edges."""

from copy import copy

from royal_manor import prepare as prepare_royal_manor

ST_ROQUE_APRONS = "V1_StRoque_Frontage_Aprons"
ST_ROQUE_ROAD = 31151917
ST_ROQUE_CONNECTOR = 31217233
FRONTAGES = {
    ST_ROQUE_ROAD: (356295170,),  # Royal Manor.
    ST_ROQUE_CONNECTOR: (544807234, 544807237, 360448422),
}
# Chainages on the pinned six-metre centreline ribbons, measured in metres.
FRONTAGE_SPANS = {ST_ROQUE_ROAD: (8.0, 22.5), ST_ROQUE_CONNECTOR: (85.0, 132.0)}
# The existing connections meet outside both envelopes. The connector's inside
# facade is too close to the mapped alignment for a vehicle to follow it.
CONNECTOR_PATH = (
    (142.0, 5.00), (134.0, 5.15), (128.0, 5.52), (124.0, 5.65), (120.0, 5.57),
    (114.0, 5.52), (109.0, 5.23), (107.0, 5.09), (106.10, 4.85), (105.45, 4.25),
    (105.13, 3.40), (105.06, 1.70), (105.08, 0.10), (105.18, -2.10),
    (105.26, -4.50), (105.44, -6.30), (105.81, -8.30), (106.20, -11.11),
)
APRON_DEPTH_M = 0.70
CONNECTOR_CLEAR_WIDTH_M = 2.85
ROAD_ROUNDING_M = 0.025


def prepare_st_roque_pavement(streets, scene, lower_road_clips):
    """Return exact masks and flush paving for the two surface frontages."""
    from shapely import constrained_delaunay_triangles, union_all
    from shapely.geometry import LineString, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import substring

    roads = {street["osm_way"]: street for street in streets}
    for way, (_, end) in FRONTAGE_SPANS.items():
        record = roads[way]
        if record["proposed_width_m"] != 6.0 or LineString(record["xz"]).length <= end:
            raise ValueError(f"Review the St. Roque pavement profile for changed way {way}")

    lines = {way: LineString(roads[way]["xz"]) for way in FRONTAGES}
    zones = {way: substring(lines[way], start, end).buffer(3.08)
             for way, (start, end) in FRONTAGE_SPANS.items()}
    scope = union_all(list(zones.values()))
    buildings = {row["way"]: Polygon(row["fp"]).buffer(0) for row in scene["buildings"]}
    parcels = union_all([footprint for footprint in buildings.values() if footprint.intersects(scope)])

    # Work from the legacy triangles used to build the ground revision. Pavement
    # outside the correction zones, including the adjoining junctions, stays intact.
    polygons = [Polygon(triangle) for triangle in scene["roads"]["carriageway"]]
    paved = union_all([polygon for polygon in polygons if polygon.intersects(scope)])
    lower_road = union_all([Polygon(triangle) for triangle in lower_road_clips])
    current_drivable = paved.difference(parcels.union(lower_road))

    royal_path = substring(lines[ST_ROQUE_ROAD], 8.0, 22.5).offset_curve(-0.58)
    connector_path = LineString(CONNECTOR_PATH)
    connector_lane = connector_path.buffer(CONNECTOR_CLEAR_WIDTH_M / 2, cap_style="flat")
    royal_lane = royal_path.buffer(1.65, cap_style="flat")
    protected_lane = union_all([royal_lane, connector_lane])
    clearance_loss = protected_lane.difference(current_drivable.buffer(ROAD_ROUNDING_M)).area
    if clearance_loss > 0.025:
        raise ValueError(f"St. Roque passing paths extend beyond the open pavement by {clearance_loss:.3f} m²")

    royal, royal_sidewalk, royal_markings = prepare_royal_manor(lines[ST_ROQUE_ROAD], royal_lane, current_drivable)
    aprons = []
    for way, ids in FRONTAGES.items():
        if way == ST_ROQUE_ROAD:
            continue
        zone = zones[way]
        for ident in ids:
            footprint = buildings[ident]
            apron = current_drivable.intersection(zone).intersection(footprint.buffer(APRON_DEPTH_M))
            aprons.append(apron.difference(protected_lane))
    apron = union_all(aprons)
    paved_lane = current_drivable.difference(apron.union(royal_sidewalk))
    if apron.area < 10.0 or protected_lane.difference(paved_lane.buffer(ROAD_ROUNDING_M)).area > 0.025:
        raise ValueError("St. Roque frontage aprons breach the checked passing width")

    def triangles(area):
        return [list(orient(triangle, sign=1).exterior.coords)[:-1]
                for triangle in constrained_delaunay_triangles(area).geoms
                if triangle.area > 1e-6]

    # Remove worn double-lane markings where the surface pinches to a single
    # shared lane. The short window leaves the adjacent marked junction alone.
    shared_lane = substring(lines[ST_ROQUE_CONNECTOR], 86.0, lines[ST_ROQUE_CONNECTOR].length)
    return {
        "aprons": triangles(apron),
        "royal_manor": royal,
        "royal_sidewalk": triangles(royal_sidewalk),
        "shared_lane_paint": triangles(shared_lane.buffer(1.80, cap_style="flat").union(royal_markings)),
        "frontage_area_m2": round(apron.area + royal_sidewalk.area, 3),
        "protected_clearance_loss_m2": round(clearance_loss, 5),
    }


def apply_st_roque_clips(road_clearance, sidewalk_clearance, plan):
    """Cut asphalt for the flush aprons and return the matching decal masks."""
    for triangle in plan["aprons"]:
        road_clearance._ring(triangle)
    for triangle in plan["royal_sidewalk"]:
        road_clearance._ring(triangle)
        sidewalk_clearance._ring(triangle)
    paint_clearance = copy(road_clearance)
    paint_clearance.areas = road_clearance.areas.copy()
    paint_clearance.rings = road_clearance.rings.copy()
    for triangle in plan["shared_lane_paint"]:
        paint_clearance._ring(triangle)
    return paint_clearance


def build_st_roque_frontages(collection, plan):
    """Mesh the concrete aprons at road level, using the existing district material."""
    import bpy

    material = bpy.data.materials.get("mat_L1_concrete")
    if material is None:
        raise ValueError("The reviewed scene lacks the district concrete material")
    vertices, faces = [], []
    for triangle in plan["aprons"]:
        first = len(vertices)
        vertices.extend((x, -z, 0.048) for x, z in triangle)
        # Game z is opposite Blender y. Keep the apron facing up.
        faces.append((first, first + 2, first + 1))

    mesh = bpy.data.meshes.new(ST_ROQUE_APRONS)
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        x, y, _ = mesh.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (x / 3.0, y / 3.0)
    mesh.update()
    obj = bpy.data.objects.new(ST_ROQUE_APRONS, mesh)
    collection.objects.link(obj)
    return obj

