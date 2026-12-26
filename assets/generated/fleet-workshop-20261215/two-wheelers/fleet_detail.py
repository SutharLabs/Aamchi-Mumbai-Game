"""Add reference-led exterior and mechanical details at measured mounts."""
import json
import math

import bmesh
import bpy
from mathutils import Vector

from inspect_fleet import ACTIVA, IDS
from inspect_iterations import AXLES, targets

VALVE_FIT = {ACTIVA: ((.625, -.042), (.573, -.037)), IDS[0]: ((.731, -.023), (.730, -.026)),
             IDS[1]: ((.763, -.043), (.764, -.032)), IDS[2]: ((.682, -.010), (.646, -.010))}


def oval(center, radii, steps=96):
    return [(center[0]+radii[0]*math.cos(i*math.tau/steps),
             center[1]+radii[1]*math.sin(i*math.tau/steps)) for i in range(steps)]


def projection(name, model, checkpoint, profile, material, mount, bind, material_offset=.0025, bone="Body", bowed=False):
    """Conform a layered, fine-cut optical face to the existing curved part."""
    _, target, viewing, scale = targets(model)[checkpoint-1]
    direction = Vector(viewing).normalized()
    rotation = (-direction).to_track_quat("-Z", "Y")
    eye = Vector(target) + Vector(viewing)
    center = tuple(sum(point[axis] for point in profile)/len(profile) for axis in (0,1))
    x_bounds, y_bounds = (tuple(fn(p[axis] for p in profile) for fn in (min,max)) for axis in (0,1))
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    scene = bpy.context.scene

    def cast(x, y):
        offset = Vector(((x/610-.5)*scale, (.5-y/474)*scale*474/610, 0))
        hit, position, _, _, body, _ = scene.ray_cast(depsgraph, eye+rotation@offset, -direction)
        if not hit or body.type != "MESH":
            raise RuntimeError(f"{name} does not conform to source at {(x,y)}")
        return position + direction * material_offset

    vertices, uv = [], []
    layers = 20
    center_position = cast(*center)
    depths = [cast(*point).dot(direction) for point in profile] if bowed else []
    center_depth = center_position.dot(direction)
    for layer in range(1,layers+1):
        radius = layer/layers
        for index, (px, py) in enumerate(profile):
            x = center[0] + (px-center[0])*radius
            y = center[1] + (py-center[1])*radius
            sample = cast(x,y)
            if bowed:
                embossing = max(0, center_depth-depths[index]+.0035)
                desired = depths[index] + embossing * (1 - radius**1.65)**.59
                sample += direction * max(0, desired - sample.dot(direction))
            vertices.append(sample)
            uv.append(((x-x_bounds[0])/(x_bounds[1]-x_bounds[0]), (y_bounds[1]-y)/(y_bounds[1]-y_bounds[0])))
    vertices.append(center_position + direction * (.0035 if bowed else 0))
    uv.append(((center[0]-x_bounds[0])/(x_bounds[1]-x_bounds[0]), (y_bounds[1]-center[1])/(y_bounds[1]-y_bounds[0])))
    count = len(profile)
    faces = [(count*layers, (idx+1)%count, idx) for idx in range(count)]
    for ring in range(layers-1):
        for index in range(count):
            a, b = ring*count+index, ring*count+(index+1)%count
            faces.append((a,b,b+count,a+count))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(material)
    texture = mesh.uv_layers.new(name="Projected lens paint")
    for face in mesh.polygons:
        face.use_smooth = True
        for loop in face.loop_indices:
            texture.data[loop].uv = uv[mesh.loops[loop].vertex_index]
    return bind(obj, mount, bone)


def round_glass(name, seat, radius, depth, material, mount, bind):
    """Fit a smooth round halogen lens using the outer bezel as the mounting datum."""
    center = Vector(seat)
    steps, rings = 128, 32
    vertices = [center+Vector((depth,0,0))]
    uv = [(.5,.5)]
    for ring in range(1,rings+1):
        amount = ring/rings
        x = depth * (1-amount**2)
        for sample in range(steps):
            angle = math.tau*sample/steps
            y, z = math.cos(angle)*amount, math.sin(angle)*amount
            vertices.append(center+Vector((x,y*radius,z*radius)))
            uv.append((.5+.5*y,.5+.5*z))
    faces = [(0, 1+i, 1+(i+1)%steps) for i in range(steps)]
    for ring in range(rings-1):
        for i in range(steps):
            a, b = 1+ring*steps+i, 1+ring*steps+(i+1)%steps
            faces.append((a,a+steps,b+steps,b))
    light_mesh = bpy.data.meshes.new(name)
    light_mesh.from_pydata(vertices, [], faces)
    light_mesh.update()
    obj = bpy.data.objects.new(name,light_mesh)
    bpy.context.scene.collection.objects.link(obj)
    light_mesh.materials.append(material)
    glass_uv = light_mesh.uv_layers.new(name="Glass fluting")
    for face in light_mesh.polygons:
        face.use_smooth = True
        for loop in face.loop_indices:
            glass_uv.data[loop].uv = uv[light_mesh.loops[loop].vertex_index]
    return bind(obj,mount)


def remove_pane(obj, selected):
    """Remove only the inherited optical pane so the adapter cannot intersect it."""
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    delta = obj.matrix_world.to_3x3().inverted().transposed()
    faces = [face for face in mesh.faces if selected(face, obj.matrix_world @ face.calc_center_median(), delta @ face.normal)]
    if not faces:
        raise RuntimeError(f"Could not locate the original lamp glass in {obj.name}")
    bmesh.ops.delete(mesh, geom=faces, context="FACES")
    mesh.to_mesh(obj.data)
    mesh.free()
    bpy.context.view_layer.update()


def valve_stem(name, wheel, center, compound_radius, fit, metal, rubber, rod, bind, bone):
    theta = math.radians(38 if name == "Front" else 142)
    axis = Vector((math.cos(theta), 0, math.sin(theta)))
    rim_fraction, y = fit
    rim_radius = compound_radius * rim_fraction
    seat = Vector(center) + axis * rim_radius
    seat.y += y
    for label, depth, diameter, material in (("grommet", (.005,-.004), .0062, rubber),
            ("threaded stem", (-.003,-.021), .0031, metal), ("dust cap", (-.019,-.027), .0047, rubber)):
        obj = rod(f"{name} wheel valve | {label}", seat+axis*depth[0], seat+axis*depth[1], diameter, material, wheel)
        if wheel.type == "ARMATURE" and bone != "Steer":
            bind(obj, wheel, bone)


def optics(model, body, steer, paint, bind):
    head = paint("halogen-fluted", (.45,.46,.45), .24, .21)
    ruby = paint("ruby-lens", (.46,.034,.038), .27, .10)
    amber = paint("indicator-amber", (.52,.19,.035), .29, .09)
    if model == IDS[0]:
        source = [(227,222),(268,232),(315,229),(364,216),(380,209),(377,250),(363,285),(340,314),(327,322),
                  (303,314),(275,299),(253,267)]
        # Split the original faceted lower housing from the tinted instrument visor above it.
        profile = []
        for i, first in enumerate(source):
            end = source[(i+1)%len(source)]
            for j in range(8):
                t = j/8
                profile.append((first[0]*(1-t)+end[0]*t, first[1]*(1-t)+end[1]*t))
        projection("Halogen headlamp | swept lens and fluted reflector", model, 2, profile, head, steer, bind, bowed=True)
        projection("Left indicator | amber lens ribs", model, 2, oval((87,225), (18,10), 32), amber, steer, bind)
        projection("Right indicator | amber lens ribs", model, 2, oval((446,205), (14,8), 32), amber, steer, bind)
        projection("Tail unit | recessed ruby lens", model, 8, oval((235,229), (26,7), 40), ruby, body, bind)
    elif model == IDS[1]:
        original = next(obj for obj in steer.children if obj.type == "MESH" and obj.name == "Fork_Mesh")
        slot = next(slot.slot_index for slot in original.material_slots if slot.material.name == "Material.004")
        remove_pane(original, lambda face, position, normal: face.material_index == slot)
        round_glass("Casquette headlamp | smoothly formed fluted lens", (.511,-.0017,.912), .078, .029, head, steer, bind)
        projection("Round brake lamp | ruby diffuser", model, 8, oval((195,395), (21,21), 54), ruby, body, bind)
        projection("Left rear direction lamp | amber fluting", model, 8, oval((127,379), (13,14), 40), amber, body, bind)
        projection("Right rear direction lamp | amber fluting", model, 8, oval((281,390), (14,12), 40), amber, body, bind)
    elif model == IDS[2]:
        original = next(obj for obj in body.children if obj.type == "MESH" and obj.name == "Body_Mesh")
        remove_pane(original, lambda face, position, normal:
                    .573 < position.x < .627 and math.hypot(position.y, position.z-.928) < .078 and normal.x > .31)
        round_glass("Round headlamp | smoothly formed vertical glass flutes", (.585,0,.928), .0775, .029, head, body, bind)
    elif model == IDS[3]:
        projection("Mudguard reflector | red prismatic face", model, 8, oval((275,296), (8,11), 32), ruby, body, bind)


def apply_detail(model, folder, paint, plate, rod, bind):
    armature = next((obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"), None)
    body = armature or bpy.data.objects["Body mount"]
    steer = armature or bpy.data.objects.get("Fork mount") or body
    metal = paint("satin-chrome", (.28,.29,.30), .37, .72)
    rubber = paint("rubber", (.045,.046,.046), .67)
    optics(model, body, steer, paint, bind)
    if armature:
        front, rear, fradius, rradius = AXLES[ACTIVA]
        wheels = (("Front", (front,0,fradius), fradius), ("Rear", (rear,0,rradius), rradius))
        for order, (name, pivot, radius) in enumerate(wheels):
            valve_stem(name, armature, pivot, radius, VALVE_FIT[model][order], metal, rubber, rod, bind, name+"Wheel")
    elif model in VALVE_FIT:
        parts = json.loads((folder / "original" / "vehicle.json").read_text())["parts"]
        for order, name in enumerate(("Front", "Rear")):
            data = parts[name+"Wheel"]
            x, z, gltf_right = data["pivot_gltf_m"]
            valve_stem(name, bpy.data.objects[name+"Wheel mount"], (x,-gltf_right,z), data["radius_m"], VALVE_FIT[model][order],
                       metal, rubber, rod, bind, name+"Wheel")
