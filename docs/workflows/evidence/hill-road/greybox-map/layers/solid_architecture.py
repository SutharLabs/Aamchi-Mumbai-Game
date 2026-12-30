"""Build and tag closed structural envelopes for the playable district."""

from collections import Counter


def mark_closed_solid(obj, *, collision_only=False):
    """Weld the structural body and reject open, flat, or non-manifold envelopes."""
    import bmesh

    mesh = bmesh.new()
    try:
        mesh.from_mesh(obj.data)
        bmesh.ops.remove_doubles(mesh, verts=list(mesh.verts), dist=0.00005)
        if not mesh.faces or any(not edge.is_manifold for edge in mesh.edges):
            raise ValueError(f"{obj.name} must have a closed structural shell.")
        bmesh.ops.recalc_face_normals(mesh, faces=list(mesh.faces))
        if mesh.calc_volume() < 1e-6:
            raise ValueError(f"{obj.name} must enclose a structural volume.")
        mesh.to_mesh(obj.data)
    finally:
        mesh.free()
    obj.data.update()
    obj["bandra_section"] = "collision" if collision_only else "architecture"
    obj["bandra_collision"] = True
    obj["bandra_closed_solid"] = True
    return obj


def footprint_volume(collection, name, outline, bottom, top, material, *, collision_only=False):
    """Create a closed building or wall prism. Outline coordinates are in game metres."""
    from shapely import constrained_delaunay_triangles
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient

    from L2_facades import Bucket

    shape = orient(Polygon(outline), sign=1.0)
    if not shape.is_valid or shape.area < 1e-5 or top <= bottom:
        raise ValueError(f"{name} needs a valid footprint and positive height.")
    shell = Bucket(name, material)
    for (ax, az), (bx, bz) in zip(shape.exterior.coords, shape.exterior.coords[1:]):
        shell.face(((ax, -az, bottom), (bx, -bz, bottom), (bx, -bz, top), (ax, -az, top)),
                   (bz - az, bx - ax, 0.0))
    for triangle in constrained_delaunay_triangles(shape).geoms:
        ring = tuple(triangle.exterior.coords[:3])
        shell.face([(x, -z, bottom) for x, z in ring], (0, 0, -1))
        shell.face([(x, -z, top) for x, z in ring], (0, 0, 1))
    return mark_closed_solid(shell.build(collection), collision_only=collision_only)


def roof_volume(collection, name, surfaces, thickness, material, *, uv_scale=3.0):
    """Give a built roof its actual surfaces, underside, edge returns, and collision."""
    from L2_facades import Bucket

    if thickness <= 0:
        raise ValueError(f"{name} requires a positive roof thickness.")
    roof = Bucket(name, material, uv_scale)
    counts = Counter()
    boundaries = {}
    for surface in surfaces:
        points = tuple(tuple(point) for point in surface)
        roof.face(points, (0.0, 0.0, 1.0))
        roof.face([(x, y, z - thickness) for x, y, z in points], (0.0, 0.0, -1.0))
        for a, b in zip(points, points[1:] + points[:1], strict=True):
            key = tuple(sorted((a, b)))
            counts[key] += 1
            boundaries[key] = (a, b)
    for edge, count in counts.items():
        if count == 1:
            a, b = boundaries[edge]
            low_a, low_b = (a[0], a[1], a[2] - thickness), (b[0], b[1], b[2] - thickness)
            roof.face((a, b, low_b, low_a), (b[1] - a[1], a[0] - b[0], 0.0))
    return mark_closed_solid(roof.build(collection))
