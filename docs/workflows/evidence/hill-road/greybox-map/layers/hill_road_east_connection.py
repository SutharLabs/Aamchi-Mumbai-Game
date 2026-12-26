"""Connect the two Hill Road carriageways to the paved eastern continuation."""

import numpy as np


# The original carriageways end in rounded caps. The locally baked road begins
# beyond those caps, leaving shallow triangular gaps in both travel strips.
EASTERN_JOIN_Z = (-563.12, -561.15)
JOIN_HALF_WIDTH_M = 2.25
JOIN_EAST_HEIGHT_M = 0.042
JOIN_WEST_HEIGHT_M = 0.017


def hill_road_east_connection(scene):
    """Bound the new asphalt to the two mapped lane centres at this join."""
    from shapely import LineString, Polygon, box, union_all

    limits = box(-17.0, EASTERN_JOIN_Z[0], 2.0, EASTERN_JOIN_Z[1])
    lanes = [LineString(road["xz"]) for road in scene["road_lines"]
             if road["name"] == "Hill Road" and float(road["w"]) >= 2 * JOIN_HALF_WIDTH_M]
    strips = [line.buffer(JOIN_HALF_WIDTH_M, cap_style="flat").intersection(limits)
              for line in lanes if line.intersects(limits)]
    if len(strips) != 2 or strips[0].distance(strips[1]) < 1.0:
        raise ValueError("The Hill Road east join needs two separated mapped carriageways.")

    footprints = [Polygon(building["fp"]).buffer(0.12) for building in scene["buildings"]
                  if len(building.get("fp", ())) >= 3]
    protected = union_all([wall for wall in footprints if wall.intersects(limits)])
    return union_all(strips).difference(protected)


def build_hill_road_east_connection(scene, collection):
    """Add a shallow grade transition without widening pavement or moving curbs."""
    import bpy
    from shapely import constrained_delaunay_triangles
    from L2_facades import Bucket

    bucket = Bucket("HillRoadEastPavementJoin", bpy.data.materials["mat_L1_asphalt_lane"], uv=4.0)
    surface = hill_road_east_connection(scene)
    for triangle in constrained_delaunay_triangles(surface).geoms:
        points = [(x, -z, float(np.interp(z, EASTERN_JOIN_Z, (JOIN_EAST_HEIGHT_M, JOIN_WEST_HEIGHT_M))))
                  for x, z in list(triangle.exterior.coords)[:-1]]
        bucket.face(points, (0, 0, 1))

    pavement = bucket.build(collection)
    pavement["bandra_section"] = "ground"
    pavement["bandra_collision"] = True
    return pavement
