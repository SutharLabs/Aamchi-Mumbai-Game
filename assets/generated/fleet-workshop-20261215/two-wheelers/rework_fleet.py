"""Reassemble the preserved vehicle sources with separately editable, painted details."""
import json
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_fleet import ACTIVA, IDS, OUT, assemble, frame, scene_for_review


def paint(name, rgb, roughness, metal=0.0):
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*rgb, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = material.diffuse_color
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = roughness
    path = OUT / "paint" / (name + ".png")
    if path.is_file():
        image = material.node_tree.nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(path), check_existing=True)
        image.image.pack()
        material.node_tree.nodes.active = image
        material.node_tree.links.new(image.outputs["Color"], shader.inputs["Base Color"])
    return material


def bind(obj, mount, bone="Steer"):
    matrix = obj.matrix_world.copy()
    obj.parent = mount
    if mount.type == "ARMATURE":
        obj.parent_type = "BONE"
        obj.parent_bone = bone
    obj.matrix_world = matrix
    return obj


def rounded_outline(width, height, radius, samples=8):
    result = []
    for sx, sy, start in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for index in range(samples + 1):
            angle = math.radians(start + 90 * index / samples)
            result.append((sx * (width / 2 - radius) + radius * math.cos(angle),
                           sy * (height / 2 - radius) + radius * math.sin(angle)))
    return result


def formed_outline(points, samples=12):
    """Interpolate the pressed-metal stations into a visibly smooth stamped boundary."""
    line = [Vector(point) for point in points]
    result = []
    for index, start in enumerate(line):
        prev = line[index-1]
        end = line[(index+1)%len(line)]
        beyond = line[(index+2)%len(line)]
        for sample in range(samples):
            t = sample/samples
            tangent_in = .5*(end-prev)
            tangent_out = .5*(beyond-start)
            station = (2*t**3-3*t**2+1)*start + (t**3-2*t**2+t)*tangent_in
            station += (-2*t**3+3*t**2)*end + (t**3-t**2)*tangent_out
            result.append(tuple(station))
    return result


def stamped_panel(name, center, normal, outline, width, height, thickness, material, edge, mount, rim=True, pressed=0):
    """Sweep a four-ring bevel and map the outward print in local panel coordinates."""
    center, normal = Vector(center), Vector(normal).normalized()
    across = Vector((0, -1, 0))
    if abs(across.dot(normal)) > .95:
        across = Vector((-1, 0, 0))
    across = (across - normal * across.dot(normal)).normalized()
    vertical = normal.cross(across)
    rings = ((.95, -thickness), (1.0, -thickness * .68), (1.0, -thickness * .24), (.91 if rim else .97, 0))
    if pressed:
        rings += ((.91, 0), (.87, -pressed*.19), (.83, -pressed*.65), (.79, -pressed), (.67,-pressed))
    vertices, planar = [], []
    for scale, depth in rings:
        for x, y in outline:
            vertices.append(center + across * x * scale + vertical * y * scale + normal * depth)
            planar.append((.5 + x / width, .5 + y / height))
    count = len(outline)
    faces = [tuple(reversed(range(count)))]
    for ring in range(len(rings) - 1):
        for number in range(count):
            left = ring * count + number
            right = ring * count + (number + 1) % count
            faces.append((left, right, right + count, left + count))
    faces.append(tuple(range(len(vertices) - count, len(vertices))))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(edge)
    mesh.materials.append(material)
    mesh.polygons[-1].material_index = 1
    uv = mesh.uv_layers.new(name="Panel print")
    for poly in mesh.polygons:
        poly.use_smooth = poly.loop_total == 4
        for loop in poly.loop_indices:
            uv.data[loop].uv = planar[mesh.loops[loop].vertex_index]
    return bind(obj, mount)


def plate(name, center, normal, width, height, corner, thickness, material, edge, mount):
    outline = rounded_outline(width, height, corner)
    return stamped_panel(name, center, normal, outline, width, height, thickness, material, edge, mount)


def dial(name, center, normal, radius, material, edge, mount, thickness=.006):
    outline = [(radius * math.cos(index * math.tau / 72), radius * math.sin(index * math.tau / 72))
               for index in range(72)]
    return stamped_panel(name, center, normal, outline, radius * 2, radius * 2, thickness, material, edge, mount)


def rod(name, first, last, radius, material, mount):
    start, end = Vector(first), Vector(last)
    span = end - start
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius, depth=span.length, location=(start+end)*.5)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = span.to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = len(poly.vertices) == 4
    bevel = obj.modifiers.new("Radiused machined edges", "BEVEL")
    bevel.width = min(.0007, radius*.25)
    bevel.segments = 3
    bpy.context.view_layer.update()
    return bind(obj, mount)


def activa():
    mount = next(obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")
    plastic = paint("black-moulding", (.045, .049, .052), .62)
    chrome = paint("satin-chrome", (.27, .30, .32), .34, .75)
    left = (-.258, 0, .966)
    right = (-.707, 0, .707)
    plate("Left switch | high and low beam markings", (.259, .196, 1.047), left, .024, .031, .0035, .003,
          paint("activa-lights", (.14, .15, .16), .53), plastic, mount)
    plate("Right switch | combined red engine stop and starter rocker", (.255, -.195, 1.0445), right, .023, .032, .0045, .004,
          paint("activa-start", (.37, .03, .035), .49), plastic, mount)


def pulsar():
    mount = bpy.data.objects["Fork mount"]
    rubber = paint("rubber", (.037, .039, .041), .74)
    chrome = paint("satin-chrome", (.32, .34, .36), .32, .78)
    moulding = paint("black-moulding", (.076, .080, .085), .58)
    black = paint("aged-black-enamel", (.029, .032, .038), .33, .20)
    alloy = paint("Cast aluminium | neutral machined finish", (.32, .33, .34), .39, .69)
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            for slot in obj.material_slots:
                if slot.material:
                    if slot.material.name.startswith("plastico_verde"):
                        slot.material = black
                    elif slot.material.name.split(".")[0] == "aluminio":
                        slot.material = alloy
    dial("Analogue tachometer | numbered left dial", (.366, .0516, 1.0127), (-.767, 0, .642), .031,
         paint("pulsar-dial", (.15, .15, .16), .37), moulding, mount)
    plate("Digital speedometer | segmented LCD face", (.373, -.039, 1.0145), (-.767, 0, .642), .069, .037, .005, .005,
          paint("pulsar-lcd", (.35, .42, .37), .41), rubber, mount)
    for side in (-1, 1):
        y = .089 if side > 0 else -.087
        start = (.367, y, 1.008)
        end = (.365, y, 1.011)
        rod("Cluster gasket screw", start, end, .0027, chrome, mount)


def classic():
    mount = bpy.data.objects["Fork mount"]
    chrome = paint("satin-chrome", (.34, .35, .36), .29, .83)
    rubber = paint("rubber", (.039, .041, .044), .78)
    black = paint("black-moulding", (.054, .057, .062), .59)
    dial("Casquette | seated rubber speedometer isolator", (.447, 0, 1.002), (-.34, 0, .94), .0447,
         black, rubber, mount, thickness=.018)
    dial("Casquette | round mechanical speedometer and chrome bezel", (.445, 0, 1.0075), (-.34, 0, .94), .045,
         paint("classic-dial", (.14, .14, .15), .34), chrome, mount)
    for obj in mount.children_recursive:
        if obj.type == "MESH":
            for slot in obj.material_slots:
                if slot.material and slot.material.name == "SPEEDOMETER":
                    slot.material = black
    dial("Casquette | separate ignition lock surround", (.385, .003, .991), (-.24, 0, .97), .023,
         black, chrome, mount)
    rod("Ignition lock barrel", (.384, .003, .990), (.383, .003, .994), .007, chrome, mount)
    plate("Ignition keyway", (.3828, .003, .9948), (-.24, 0, .97), .0025, .008, .001, .0008, black, black, mount)
    for side in (-1, 1):
        rod("Instrument housing gasket fastener", (.439, side*.056, .997), (.438, side*.056, 1.001), .0032, chrome, mount)
    pillion = bpy.data.objects["Body mount"]
    plate("Separate sprung-style passenger saddle | cushion", (-.627, 0, .743), (0, 0, 1), .201, .215, .044, .052,
          rubber, rubber, pillion)
    for side in (-1, 1):
        rod("Passenger saddle bracket", (-.627, .058*side, .706), (-.627, .058*side, .666), .007, chrome, pillion)


def yamaha():
    mount = bpy.data.objects["Body mount"]
    chrome = paint("satin-chrome", (.32, .33, .35), .31, .84)
    moulding = paint("black-moulding", (.062, .064, .069), .57)
    mirror = paint("Neutral reflective motorcycle mirror", (.37, .39, .40), .08, .94)
    body = next(obj for obj in mount.children_recursive if obj.type == "MESH")
    body.data.materials.append(mirror)
    normal_matrix = body.matrix_world.to_3x3().inverted().transposed()
    mirror_faces = []
    for face in body.data.polygons:
        x, y, z = body.matrix_world @ face.center
        if .14 < x < .25 and .27 < abs(y) < .43 and 1.095 < z < 1.275:
            direction = Vector((-.935, -.35 if y > 0 else .35, -.08)).normalized()
            if (normal_matrix @ face.normal).normalized().dot(direction) > .94:
                mirror_faces.append(face)
    if not mirror_faces:
        raise RuntimeError("RX100 mirror surface selection did not find the original glass")
    for face in mirror_faces:
        face.material_index = len(body.data.materials) - 1
    n = (-.375, 0, .927)
    plate("Speedometer | original-style square 140 km/h face", (.4355, 0, 1.050), n, .094, .099, .012, .005,
          paint("rx100-dial", (.14, .14, .13), .34), moulding, mount)
    plate("Left instrument wing | turn neutral and high-beam pilot lenses", (.440, .105, 1.0705), (-.46, 0, .887),
          .054, .060, .004, .004, paint("rx100-left", (.17, .16, .13), .35), moulding, mount)
    plate("Right instrument wing | main switch legend", (.431, -.104, 1.066), (-.46, 0, .887),
          .053, .057, .0045, .004, paint("rx100-right", (.14, .14, .15), .49), moulding, mount)
    rod("Ignition lock | machined key barrel", (.415, -.104, 1.059), (.413, -.104, 1.065), .0071, chrome, mount)
    rod("Ignition lock | central key slot", (.413, -.104, 1.065), (.4125, -.104, 1.0662), .0037, moulding, mount)


def bicycle():
    mount = bpy.data.objects["Body mount"]
    black = paint("aged-black-enamel", (.034, .036, .039), .36, .22)
    chrome = paint("satin-chrome", (.31, .33, .33), .32, .73)
    # Stamped side cover follows the measured chain from axle to main ring. The ring and chain remain inside it.
    profile = [(-.617, .311), (-.604, .278), (-.571, .263), (-.434, .272), (-.220, .246),
               (-.131, .217), (-.071, .220), (-.022, .246), (.008, .294), (.012, .348),
               (-.014, .397), (-.059, .428), (-.112, .439), (-.180, .424), (-.244, .393),
               (-.464, .359), (-.575, .364), (-.606, .344)]
    center = (-.305, -.078, .330)
    outline = formed_outline([(center[0]-x, z-center[2]) for x, z in reversed(profile)])
    stamped_panel("Press-steel chain case | sunk center pressing and folded flange", center, (0, -1, 0), outline,
                  .65, .24, .024, black, black, mount, rim=False, pressed=.0045)
    body = next(obj for obj in mount.children_recursive if obj.type == "MESH" and obj.name == "Body_Mesh")
    slots = {slot.material.name:slot.slot_index for slot in body.material_slots}
    mesh = bmesh.new()
    mesh.from_mesh(body.data)
    exposed_gear = []
    for face in mesh.faces:
        x, y, z = body.matrix_world @ face.calc_center_median()
        lower_chain = face.material_index == slots["gear"] and ((x < -.18 and z < .264) or (x < -.397 and z < .334))
        old_derailleur = face.material_index == slots["detail"] and -.576 < x < -.464 and .22 < z < .335 and y < -.038
        if lower_chain or old_derailleur:
            exposed_gear.append(face)
    if not exposed_gear:
        raise RuntimeError("No original derailleur faces found below the chain case")
    bmesh.ops.delete(mesh, geom=exposed_gear, context="FACES")
    mesh.to_mesh(body.data)
    mesh.free()
    for x, z in ((-.568, .314), (-.138, .325), (-.045, .328)):
        rod("Chain-case retaining washer", (x, -.072, z), (x, -.0755, z), .0052, black, mount)
        rod("Chain-case service screw", (x, -.075, z), (x, -.0788, z), .0037, chrome, mount)


EDITS = {ACTIVA: activa, "pulsar-135-ls-2": pulsar, "royal-enfield-classic-350": classic,
         "yamaha-rx100": yamaha, "indian-bicycle": bicycle}


def descendants(obj):
    return [obj, *obj.children_recursive]


def export_glb(file, selected, animation):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in selected:
        obj.select_set(True)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(file), export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=animation, export_animation_mode="NLA_TRACKS")


def write_parts(out, mounts):
    folder = out / "revised" / "parts"
    folder.mkdir(parents=True, exist_ok=True)
    metadata = json.loads((out / "original" / "vehicle.json").read_text())
    for mount in mounts:
        name = mount.name.removesuffix(" mount")
        old_location = mount.location.copy()
        mount.location = (0, 0, 0)
        export_glb(folder / metadata["parts"][name]["file"], descendants(mount), False)
        mount.location = old_location
    if "assembly" in metadata:
        metadata["assembly"]["file"] = "../Vehicle.glb"
    (folder / "vehicle.json").write_text(json.dumps(metadata, indent=2)+"\n", encoding="utf-8")


def mount_tree(out, mounts):
    metadata = json.loads((out / "original" / "vehicle.json").read_text())["parts"]
    named = {obj.name.removesuffix(" mount"):obj for obj in mounts}
    bpy.context.view_layer.update()
    for name, obj in named.items():
        parent = metadata[name]["parent"]
        if parent:
            bind(obj, named[parent])
    bpy.context.view_layer.update()


def exploded(scene, images, mounts):
    offsets = {"Body mount": (0, 0, .53), "Fork mount": (.35, 0, .15),
               "FrontWheel mount": (.54, -.14, 0), "RearWheel mount": (-.55, .14, 0)}
    start = [(mount.parent, mount.matrix_world.copy()) for mount in mounts]
    for mount, (_, matrix) in zip(mounts, start):
        mount.parent = None
        mount.matrix_world = matrix
        mount.location += Vector(offsets[mount.name])
    bpy.context.view_layer.update()
    scene.camera.location = (1.3, -4.2, 1.8)
    scene.camera.rotation_euler = (Vector((0, 0, .64)) - scene.camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera.data.ortho_scale = 3.6
    scene.render.filepath = str(images / "after-exploded.png")
    bpy.ops.render.render(write_still=True)
    for mount, (parent, matrix) in zip(mounts, start):
        mount.parent = parent
        mount.matrix_world = matrix
    bpy.context.view_layer.update()


def studio_detail(scene, output, model_id):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.world.use_nodes = True
    env = scene.world.node_tree.nodes.get("Background")
    env.inputs["Color"].default_value = (.30, .37, .49, 1)
    env.inputs["Strength"].default_value = .31
    for position, energy, size in (((-.15, -2.3, 3.0), 270, 2.5), ((1.7, 1.9, 2.55), 180, 1.7)):
        bpy.ops.object.light_add(type="AREA", location=position)
        light = bpy.context.object
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.rotation_euler = (Vector((.4, 0, .85)) - light.location).to_track_quat("-Z", "Y").to_euler()
    frame(scene, output, .23 if model_id == ACTIVA else .52, "cockpit")


def totals(items):
    result = {}
    for obj in items:
        if obj.type == "MESH":
            obj.data.calc_loop_triangles()
            result[obj.name] = len(obj.data.loop_triangles)
    return result


def build(model_id):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    output = assemble(model_id)
    original = set(bpy.context.scene.objects)
    original_triangles = sum(totals(original).values())
    EDITS[model_id]()
    from fleet_detail import apply_detail
    apply_detail(model_id, output, paint, plate, rod, bind)
    all_objects = set(bpy.context.scene.objects)
    mounts = [obj for obj in original if obj.type == "EMPTY" and obj.name.endswith(" mount")]
    revision = output / "revised"
    revision.mkdir(exist_ok=True)
    if mounts:
        write_parts(output, mounts)
        mount_tree(output, mounts)
    export_glb(revision / "Vehicle.glb", all_objects, model_id == ACTIVA)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(revision / "Vehicle.blend"))
    summary = {"original_triangles": original_triangles, "revised_triangles_before_modifiers": sum(totals(all_objects).values()),
               "new_objects": totals(all_objects - original), "mounts_blender_m": {obj.name:list(obj.matrix_world.translation) for obj in mounts}}
    (revision / "geometry.json").write_text(json.dumps(summary, indent=2)+"\n", encoding="utf-8")
    images = output / "images"
    scene = scene_for_review()
    for shot in ("front", "rear", "side", "cockpit"):
        frame(scene, images / ("after-" + shot + ".png"), .23 if model_id == ACTIVA else .52, shot)
    if mounts:
        exploded(scene, images, mounts)
    rider_image = images / "after-painted-detail.png"
    if not rider_image.is_file() or os.getenv("AMG_TWO_WHEELER_KEEP_CURRENT_RIDER_FRAME") != "1":
        studio_detail(scene, rider_image, model_id)


if __name__ == "__main__":
    for key in (sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else (ACTIVA,*IDS)):
        build(key)
