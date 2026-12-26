"""Fit the K7 rear lamps and bumper reflectors to the actual rear panels."""

import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


REFERENCE = "https://www.autocarpro.in/news-national/goldstone-delivers-bus-27010"


def surface_ray(obj):
    graph = bpy.context.evaluated_depsgraph_get()
    panel = obj.evaluated_get(graph)
    inverse = panel.matrix_world.inverted_safe()
    forward = inverse.to_3x3() @ Vector((1, 0, 0))

    def sample(y, z):
        hit, point, _, _ = panel.ray_cast(inverse @ Vector((-6, y, z)), forward)
        if not hit:
            raise ValueError(f"Missing rear mounting surface at Y={y:.3f}, Z={z:.3f} on {obj.name}")
        return (panel.matrix_world @ point).x

    return sample


def rounded_rectangle(half_width, half_height, radius):
    points = []
    for index, (y, z) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for step in range(7):
            angle = (index + step / 6) * math.pi / 2
            points.append((y * (half_width - radius) + radius * math.cos(angle),
                           z * (half_height - radius) + radius * math.sin(angle)))
    return points


def mount_mesh(parts, name, finish, vertices, faces, y, z, smooth=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        _, at_y, at_z = mesh.vertices[loop.vertex_index].co
        uv.uv[loop.index].vector = ((at_y - y) * 4 + .5, (at_z - z) * 2 + .5)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    parts.add(obj, name, finish)
    for face in mesh.polygons:
        face.use_smooth = smooth
    return obj


def surface_part(parts, name, finish, outline, profile, y, z, sample, smooth=False):
    """Build a closed component whose depth follows the painted surface around its entire outline."""
    vertices = []
    for scale, projection in profile:
        for offset_y, offset_z in outline:
            at_y, at_z = y + scale * offset_y, z + scale * offset_z
            vertices.append((sample(at_y, at_z) - projection, at_y, at_z))
    size = len(outline)
    faces = [[ring * size + i, ring * size + (i + 1) % size,
              (ring + 1) * size + (i + 1) % size, (ring + 1) * size + i]
             for ring in range(len(profile) - 1) for i in range(size)]
    for index, ring in enumerate((0, len(profile) - 1)):
        centre = len(vertices)
        vertices.append((sample(y, z) - profile[ring][1], y, z))
        faces.extend([centre, ring * size + i, ring * size + (i + 1) % size]
                     if index else [centre, ring * size + (i + 1) % size, ring * size + i]
                     for i in range(size))
    return mount_mesh(parts, name, finish, vertices, faces, y, z, smooth)


def refit_adjacent_trim(parts, sample):
    """Bond the belt trim across the curved cowl between the two lamp assemblies."""
    name = "Rear silver EV accent"
    bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    vertices = []
    spans = 64
    for index in range(spans + 1):
        y = -.904 + 1.808 * index / spans
        for z, offset in ((.920, -.005), (.920, .003), (1.000, .003), (1.000, -.005)):
            vertices.append((sample(y, z) - offset, y, z))
    faces = [(4 * row + i, 4 * row + (i + 1) % 4,
              4 * (row + 1) + (i + 1) % 4, 4 * (row + 1) + i)
             for row in range(spans) for i in range(4)]
    faces += [(0, 1, 2, 3), tuple(4 * spans + i for i in (3, 2, 1, 0))]
    trim = mount_mesh(parts, name, "silver-brushed", vertices, faces, 0.0, .960, True)
    return verify_support(trim, sample, 0.0, .960, .904, .040)


def verify_support(obj, sample, y, z, half_width, half_height):
    graph = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(obj, graph)
    inverse = obj.matrix_world.inverted_safe()
    direction = inverse.to_3x3() @ Vector((1, 0, 0))
    gaps = []
    projections = []
    for row in range(-5, 6):
        for column in range(-3, 4):
            at_y = y + column * half_width / 4
            at_z = z + row * half_height / 6
            panel_x = sample(at_y, at_z)
            outside = inverse @ Vector((panel_x - .035, at_y, at_z))
            from_panelface = inverse @ Vector((panel_x, at_y, at_z))
            outer, _, _, _ = tree.ray_cast(outside, direction, .045)
            seat, _, _, gap = tree.ray_cast(from_panelface, direction, .030)
            if outer is None or seat is None:
                raise ValueError(f"{obj.name} has no continuous support at {at_y:.3f}, {at_z:.3f}")
            projections.append((panel_x - (obj.matrix_world @ outer).x) * 1000)
            gaps.append(gap * 1000)
    if min(projections) < 0 or min(gaps) <= 0:
        raise ValueError(f"{obj.name} failed its painted-shell overlap check")
    return {"stations": len(gaps), "unsupported": 0, "minimum_panel_overlap_mm": round(min(gaps), 2),
            "housing_projection_mm": [round(min(projections), 2), round(max(projections), 2)]}


def fit_k7_tail_lamps(parts):
    shell = surface_ray(bpy.data.objects["Clean curved EV rear crimson shell"])
    bumper = surface_ray(bpy.data.objects["Rear sleek EV bumper"])
    report = {"rear_reference_photo": REFERENCE, "sides": {},
              "adjacent_trim": refit_adjacent_trim(parts, shell)}
    circle = [(math.cos(math.tau * i / 48), math.sin(math.tau * i / 48)) for i in range(48)]
    for side, label in ((-1, "right"), (1, "left")):
        y = side * 1.01
        carrier = surface_part(parts, f"K7 rear {label} bonded lamp carrier", "coal",
                               rounded_rectangle(.085, .240, .026),
                               ((1., -.019), (1., .0018), (.97, .0055), (.88, .008), (.15, .008)),
                               y, .959, shell)
        units = []
        for name, z, radius, finish in (
            ("stop", 1.119, .061, "red-lens"), ("turn", .966, .051, "amber-lens"),
            ("reverse", .82, .046, "warm-white"),
        ):
            seal = [(a * (radius + .006), b * (radius + .006)) for a, b in circle]
            lens = [(a * radius, b * radius) for a, b in circle]
            surface_part(parts, f"K7 rear {label} {name} optic gasket", "coal", seal,
                         ((1, .004), (1, .009), (.94, .012), (.86, .012)), y, z, shell)
            surface_part(parts, f"K7 rear {label} {name} optic", finish, lens,
                         ((1, .008), (1, .012), (.96, .0145), (.74, .017), (.40, .018),
                          (.10, .0185)), y, z, shell, smooth=True)
            units.append({"name": name, "outer_diameter_mm": round(2000 * radius),
                          "face_projection_mm": 18.5})
        marker = surface_part(parts, f"K7 rear {label} flush bumper reflector", "passive-reflector",
                              rounded_rectangle(.053, .017, .007),
                              ((1., -.008), (1., .001), (.91, .005), (.3, .005)),
                              side * .92, .373, bumper)
        report["sides"][label] = {
            "carrier": verify_support(carrier, shell, y, .959, .085, .240),
            "reflector": verify_support(marker, bumper, side * .92, .373, .053, .017), "optics": units,
        }
    return report
