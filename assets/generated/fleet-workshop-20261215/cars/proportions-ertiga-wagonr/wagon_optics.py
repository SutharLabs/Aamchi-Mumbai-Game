"""Resolve the overlapping Tour H3 front-lamp surfaces using a single lens per side."""

from __future__ import annotations

import math
from pathlib import Path
import sys
from statistics import median

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "tools/modeling"))
from mumbai_street_vehicles import material

OUTLINE = [
    (.376,.697,1.823), (.381,.844,1.819), (.506,.884,1.787),
    (.664,.914,1.687), (.746,.900,1.579), (.758,.847,1.587),
    (.711,.757,1.708), (.587,.684,1.810), (.473,.673,1.825),
]
OPTICAL_NAMES = {"26", "28", "29", "31"}
CENTER = (.565,.795)


def mesh_bvh(meshes):
    points, faces = [], []
    for obj in meshes:
        first = len(points)
        points.extend(obj.matrix_world @ vertex.co for vertex in obj.data.vertices)
        obj.data.calc_loop_triangles()
        faces.extend(tuple(first+i for i in m.vertices) for m in obj.data.loop_triangles)
    if not faces:
        raise ValueError("The original mesh is unavailable for depth comparison.")
    return BVHTree.FromPolygons(points, faces, all_triangles=True)


def depth(tree, y, z):
    hit, _, _, _ = tree.ray_cast(Vector((2.3,y,z)), Vector((-1,0,0)), 1.4)
    return hit.x if hit is not None else None


def key(obj):
    name = obj.data.materials[0].name if obj.data.materials else ""
    return name.rsplit("_", 1)[-1] if name.startswith("Hatchback_Finish_") else ""


def depth_probe(objs):
    cover = mesh_bvh([ob for ob in objs if key(ob) == "31"])
    reflector = mesh_bvh([ob for ob in objs if key(ob) in {"26","28","29"}])
    samples = []
    for y in (.40,.435,.46,.50,.54,.58,.62,.66,.70,.73):
        for z in (.72,.745,.77,.80,.83,.86,.88):
            a, b = depth(cover,y,z), depth(reflector,y,z)
            if a is not None and b is not None:
                samples.append(1000*(a-b))
    return {"source_coincident_rays": sum(value <= 1.2 for value in samples),
            "source_overlap_rays": sum(value < 0.0 for value in samples),
            "source_comparable_rays": len(samples),
            "source_gap_min_median_max_mm": [round(v,2) for v in (min(samples),median(samples),max(samples))]}


def smooth_outline(points):
    result = []
    for i, p1 in enumerate(points):
        p0, p2, p3 = points[i-1], points[(i+1)%len(points)], points[(i+2)%len(points)]
        for j in range(5):
            t = j/5
            result.append(tuple(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)
                                for a,b,c,d in zip(p0,p1,p2,p3)))
    return result


def lamp_region(x, y, z):
    y = abs(y)
    # Distinguish the lamp pockets from centered fascia chrome and lower bumper trim.
    return x > 1.46 and .365 < y < .79 and .652 < z < .936


def disassemble_optics(objs):
    removed = 0
    for obj in list(objs):
        num = key(obj)
        if num not in OPTICAL_NAMES:
            continue
        if num == "31":
            obj.data.calc_loop_triangles()
            removed += len(obj.data.loop_triangles)
            objs.remove(obj)
            bpy.data.objects.remove(obj, do_unlink=True)
            continue
        mesh = bmesh.new()
        mesh.from_mesh(obj.data)
        face_list = []
        for face in mesh.faces:
            centroid = obj.matrix_world @ face.calc_center_median()
            if lamp_region(*centroid):
                face_list.append(face)
        removed += sum(len(f.verts)-2 for f in face_list)
        bmesh.ops.delete(mesh, geom=face_list, context="FACES")
        mesh.to_mesh(obj.data)
        mesh.free()
        obj.data.update()
    return removed


def panel(name, outline, center, projection, tip, shader, group, forward, rings=(.18,.38,.59,.76,.89,1.0)):
    positions = [projection(*center,0,tip)]
    faces = []
    count = len(outline)
    for r in rings:
        for point in outline:
            y = center[0] + r*(point[0]-center[0])
            z = center[1] + r*(point[1]-center[1])
            expected_x = tip + r*(point[2]-tip)
            positions.append(projection(y,z,r,expected_x))
    for j in range(count):
        following = (j+1)%count
        faces.append((0,1+j,1+following))
        for ring in range(len(rings)-1):
            i = 1 + ring*count
            faces.append((i+j, i+count+j, i+count+following, i+following))
    vertices = [Vector(p) for p in positions]
    a,b,c = [vertices[j] for j in faces[0]]
    if (b-a).cross(c-a).x * forward < 0:
        faces = [tuple(reversed(f)) for f in faces]
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name,data)
    group.objects.link(obj)
    data.materials.append(shader)
    for polygon in data.polygons:
        polygon.use_smooth = True
    return obj


def ellipse(y,z,ry,rz,tip,angle_offset=0,count=48):
    return [(y+ry*math.cos(i*math.tau/count+angle_offset),
             z+rz*math.sin(i*math.tau/count+angle_offset), tip) for i in range(count)]


def apply(objs, curve):
    info = depth_probe(objs)
    removed = disassemble_optics(objs)
    body = mesh_bvh([ob for ob in objs if key(ob) == "00"])
    group = bpy.data.collections.new("Tour H3 revised front lamp assemblies")
    bpy.context.scene.collection.children.link(group)
    gasket = material("Headlamp softly recessed graphite gasket",(.028,.035,.040,1),.48,.10)
    background = material("Headlamp interior silver-grey tray",(.14,.169,.197,1),.35,.45)
    bowl = material("Main halogen reflector finished aluminium",(.43,.48,.53,1),.28,.54)
    bulb = material("Main halogen bulb neutral optical core",(.45,.53,.56,1),.29,.30)
    clear = material("Single moulded headlamp glazing",(.48,.60,.68,.14),.18,.02)
    shape = smooth_outline(OUTLINE)
    for side in (-1,1):
        prefix = "Left" if side > 0 else "Right"
        outer = []
        for y,z,x in shape:
            p = curve(Vector((x,y*side,z)))
            outer.append((p.y,p.z,p.x))
        center = curve(Vector((1.767,CENTER[0]*side,CENTER[1])))
        yz = (center.y,center.z)

        def actual(y, z, fallback):
            hit=depth(body,y,z)
            return fallback if hit is None else hit

        def surface(offset,crown):
            return lambda y,z,r,x: (actual(y,z,x)+offset+crown*(1-r*r), y, z)

        def scaled(amount):
            return [(yz[0]+amount*(y-yz[0]), yz[1]+amount*(z-yz[1]), x) for y,z,x in outer]

        lens = panel(prefix+" smooth outer lens",scaled(.984),yz,surface(.018,.009),center.x,clear,group,1,
                     rings=(.12,.23,.36,.50,.63,.75,.84,.90,.96,1.0))
        lens_bvh = mesh_bvh([lens])
        paint = lens.data.copy()
        paint.name = prefix+" shaped lamp tray"
        paint.materials.clear()
        paint.materials.append(background)
        tray = bpy.data.objects.new(prefix+" lamp interior tray", paint)
        tray.location.x = -.012
        group.objects.link(tray)

        def lens_inside(clearance):
            def coordinate(y,z,r,x):
                lens_x = depth(lens_bvh,y,z)
                return ((x+.018 if lens_x is None else lens_x)-clearance, y,z)
            return coordinate

        lamps = [
            panel(prefix+" headlamp seal",outer,yz,surface(.0035,0),center.x,gasket,group,1),
            tray,
            panel(prefix+" main shaped reflector",ellipse(yz[0],yz[1]+.011,.100,.052,center.x),
                  (yz[0],yz[1]+.011),lens_inside(.008),center.x,bowl,group,1),
            panel(prefix+" halogen capsule",ellipse(yz[0]-.006*side,yz[1]+.008,.022,.020,center.x,count=24),
                  (yz[0]-.006*side,yz[1]+.008),lens_inside(.004),center.x,bulb,group,1),
            lens,
        ]
        objs.extend(lamps)
    info.update({"removed_optical_triangles": removed,
                 "cover_to_reflector_nominal_gap_at_rim_mm": 8.0,
                 "planes_per_side": 5, "original_amber_indicators_retained": True})
    return info
