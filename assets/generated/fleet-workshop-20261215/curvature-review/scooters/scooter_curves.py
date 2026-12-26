"""Review and refine the scooter workshop copies without changing their mount points."""
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
WORKSHOP = HERE.parents[1]
sys.path.insert(0, str(WORKSHOP / "two-wheelers"))
from rework_fleet import export_glb
from inspect_fleet import scene_for_review

VARIANTS = {
    "activa": (WORKSHOP / "two-wheelers/mumbai-honda-activa-6g/revised/Vehicle.blend", True),
    "vinish": (WORKSHOP / "other-two-wheelers/vinish-scooter/Workshop.blend", False),
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def bell(value, center, radius):
    t = max(0.0, 1.0-abs(value-center)/radius)
    return t*t*(3.0-2.0*t)


def step(value):
    t=min(1.0,max(0.0,value))
    return t*t*(3-2*t)


def vertex_materials(obj):
    masks = [set() for _ in obj.data.vertices]
    for polygon in obj.data.polygons:
        material = obj.material_slots[polygon.material_index].material
        if material:
            for index in polygon.vertices:
                masks[index].add(material.name)
    return masks


def deform(obj, field):
    to_world, to_local = obj.matrix_world.copy(), obj.matrix_world.inverted()
    masks = vertex_materials(obj)
    touched, maximum = 0, 0.0
    for vertex, slots in zip(obj.data.vertices, masks):
        point = to_world @ vertex.co
        delta = Vector(field(point, slots))
        if delta.length < .00001:
            continue
        vertex.co = to_local @ (point+delta)
        touched += 1
        maximum = max(maximum,delta.length)
    obj.data.update()
    bpy.context.view_layer.update()
    return {"mesh": obj.name, "moved_vertices": touched, "maximum_displacement_mm": round(maximum*1000,3)}


def pick_minmax(points):
    items = list(points)
    return [[min(v[axis] for v in items) for axis in range(3)], [max(v[axis] for v in items) for axis in range(3)]]


def points(obj, material=None):
    material_flags = vertex_materials(obj) if material else None
    return (obj.matrix_world @ vertex.co for vertex in obj.data.vertices
            if material_flags is None or material in material_flags[vertex.index])


def keep_asset(obj):
    return obj.type in {"MESH", "EMPTY", "ARMATURE"} and obj.name not in {"Studio floor", "Icosphere"}


def fixed_signature(asset):
    records = {}
    for obj in asset:
        if obj.type == "ARMATURE":
            records[obj.name] = {bone.name:[*bone.head_local, *bone.tail_local] for bone in obj.data.bones}
        if obj.type == "MESH" and obj.name in {"FrontWheel_Mesh", "RearWheel_Mesh", "Wheel_Front", "Wheel_Rear", "Swingarm", "Side_Stand"}:
            records[obj.name] = hashlib.sha256(json.dumps([list(v) for v in points(obj)]).encode()).hexdigest()
    return records


def measure(asset, tag):
    mesh = [obj for obj in asset if obj.type == "MESH"]
    bounds = pick_minmax(point for obj in mesh for point in points(obj))
    result = {"whole_model_with_mirrors_bbox_mm":[round((b-a)*1000,3) for a,b in zip(*bounds)]}
    if tag == "activa":
        wheels = [bpy.data.objects[key] for key in ("FrontWheel_Mesh", "RearWheel_Mesh")]
        tyres = [pick_minmax(points(obj,"Activa | Rubber")) for obj in wheels]
        axles = [(item[0][0]+item[1][0])/2 for item in tyres]
        result.update(wheelbase_mm=round((axles[0]-axles[1])*1000,3),
                      tyre_diameters_mm=[round((typ[1][2]-typ[0][2])*1000,3) for typ in tyres],
                      static_body_minimum_height_mm=round(pick_minmax(points(bpy.data.objects["Body_Mesh"]))[0][2]*1000,3))
        saddle = pick_minmax(points(bpy.data.objects["Seat_Mesh"],"Activa | Vinyl"))
        result["vinyl_saddle_front_to_back_mm"] = round((saddle[1][0]-saddle[0][0])*1000,3)
        steering = bpy.data.objects["Steer_Mesh"]
        bare_min,bare_max = pick_minmax(point for obj in mesh for point in points(obj)
                                      if obj != steering or not (abs(point.y)>.157 and point.z>1.062))
        result["comparable_envelope_without_mirrors_mm"] = [round((b-a)*1000,3) for a,b in zip(bare_min,bare_max)]
    return result


def seat_fit():
    seat = bpy.data.objects["Seat_Mesh"]
    lo, hi = pick_minmax(points(seat,"Activa | Vinyl"))
    tail = hi[0]-.692
    def x_sweep(point, materials):
        x, y, z = point
        if z < .713 or x > -.026 or all("Steel" in item for item in materials):
            return 0,0,0
        u = min(1.0, max(0.0, (-x-.026)/(-lo[0]-.026)))
        upholstery = .0021*bell(x,-.45,.17)*bell(abs(y),.129,.043)*bell(z,.801,.035)
        return (tail-lo[0])*u*u, 0, upholstery
    return [deform(seat, x_sweep)]


def activa_front():
    body, steer = (bpy.data.objects[key] for key in ("Body_Mesh", "Steer_Mesh"))
    def shoulder(point, materials):
        x,y,z = point
        if x < .33 or z < .77 or not any("Grey panels" in item or "Brightwork" in item or "Rubber trim" in item for item in materials):
            return 0,0,0
        lift = bell(z,.855,.077)*bell(abs(y),.133,.062)*bell(x,.467,.16)
        return .0037*lift, math.copysign(.0014*lift,y), 0
    def cowl(point, materials):
        x,y,z = point
        if not any("Grey cowl" in item for item in materials):
            return 0,0,0
        flow = bell(x,.383,.058)*bell(z,1.106,.045)*bell(abs(y),.101,.100)
        return .0012*flow, 0, .0026*flow
    return [deform(body,shoulder),deform(steer,cowl)]


def activa_rear_and_fender():
    body, steer = (bpy.data.objects[key] for key in ("Body_Mesh", "Steer_Mesh"))
    def rear(point, materials):
        x,y,z = point
        if x > -.46 or not any("Grey panels" in n for n in materials):
            return 0,0,0
        weight = bell(x,-.745,.143)*bell(z,.609,.094)*bell(abs(y),.190,.066)
        return 0,-math.copysign(.0054*weight,y),.0015*weight
    def fender(point, materials):
        x,y,z = point
        if z > .58 or x < .56 or not any("Grey panels" in n for n in materials):
            return 0,0,0
        weight = bell(x,.767,.083)*bell(z,.416,.054)*bell(abs(y),.049,.043)
        return .0016*weight, 0, .0027*weight
    return [deform(body,rear),deform(steer,fender)]


def activa_envelope_fit():
    body, steer, tyre = (bpy.data.objects[name] for name in ("Body_Mesh","Steer_Mesh","FrontWheel_Mesh"))
    aft_target = max(point.x for point in points(tyre)) - 1.833

    def tail_common(point):
        x, _, z = point
        return .031*step((-.625-x)/.30) * step((.76-z)/.068)

    def hanger(point):
        x, y, z = point
        return (step((-.744-x)/.131)*step((.561-z)/.069)*step((z-.296)/.046)
                *step((.144-abs(y))/.045))

    gain = min((p.x-tail_common(p)-aft_target)/hanger(p) for p in points(body) if hanger(p) > .01)
    if not .025 < gain < .11:
        raise RuntimeError(f"Rear hanger fit left the measured range: {gain}")

    def rear_fit(point, materials):
        return -tail_common(point)-gain*hanger(point), 0, 0

    def width_weight(point):
        x,y,z = point
        return step((abs(y)-.210)/.135)*step((1.063-z)/.012)*step((z-.941)/.031)*step((.48-x)/.07)

    def height_weight(point, materials):
        _, y, z = point
        if not any("Grey cowl" in label for label in materials):
            return 0
        return step((z-1.087)/.055)*step((.126-abs(y))/.09)

    to_world=steer.matrix_world.copy()
    original=[(to_world @ item.co,material) for item,material in zip(steer.data.vertices,vertex_materials(steer))]
    extra_width = min((.3485-abs(p.y))/width_weight(p) for p,_ in original if width_weight(p)>.01)
    extra_height = min((1.156-p.z)/height_weight(p,m) for p,m in original if height_weight(p,m)>.01)
    if not .001 < extra_width < .01 or not .002 < extra_height < .03:
        raise RuntimeError(f"Unexpected limits in Activa cowl adjustment: {extra_width}, {extra_height}")

    def bar_and_roof(point, materials):
        return 0,math.copysign(extra_width*width_weight(point),point.y),extra_height*height_weight(point,materials)

    return [deform(body,rear_fit), deform(steer,bar_and_roof)]


def vinish_apron():
    body = bpy.data.objects["Body"]
    def apron(point, materials):
        x,y,z = point
        if x < .265 or not (materials & {"Paint_Mint", "Paint_Cream", "Seam"}):
            return 0,0,0
        flow = bell(x,.444,.15)*bell(z,.614,.17)*bell(abs(y),.128,.10)
        return .0034*flow, math.copysign(.0024*flow,y), 0
    return [deform(body,apron)]


def vinish_fender_and_tail():
    body, fork = (bpy.data.objects[key] for key in ("Body", "Fork"))
    def rear(point, materials):
        x,y,z = point
        if x > -.35 or not (materials & {"Paint_Mint", "Paint_Cream", "Seam"}):
            return 0,0,0
        flow = bell(x,-.724,.228)*bell(z,.65,.145)*bell(abs(y),.196,.067)
        return 0,-math.copysign(.0056*flow,y),.0026*flow
    def fork_crown(point, materials):
        x,y,z = point
        if z > .68 or x < .54 or "Paint_Mint" not in materials:
            return 0,0,0
        flow = bell(x,.766,.15)*bell(z,.466,.13)*bell(abs(y),.046,.049)
        return .0019*flow,0,.0038*flow
    return [deform(body,rear),deform(fork,fork_crown)]


def render(scene, folder, label, eye, at, scale):
    target = Vector(at)
    scene.render.resolution_x, scene.render.resolution_y = (1040,720)
    scene.camera.location = Vector(eye)
    scene.camera.rotation_euler = (target-scene.camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera.data.ortho_scale = scale
    scene.render.filepath = str(folder / (label+".png"))
    bpy.ops.render.render(write_still=True)


FRAMES = {
    "side": ((0,-5,.67),(0,0,.67),2.2),
    "front": ((3,0,.87),(.4,0,.84),.87),
    "rear": ((-2.0,-2.4,.87),(-.58,0,.57),1.39),
    "fender": ((2,-2.6,.71),(.63,0,.38),.83),
    "seat": ((-.9,-2.9,1.45),(-.31,0,.73),1.21),
}


def stage(tag):
    original, animated = VARIANTS[tag]
    folder = HERE/tag
    folder.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(original))
    asset = [obj for obj in bpy.context.scene.objects if keep_asset(obj)]
    source_sha = sha(original)
    signature = fixed_signature(asset)
    baseline = measure(asset,tag)
    rounds = (("01-source",None,("side","front","rear","fender","seat")),
              ("02-saddle",seat_fit,("side","seat")), ("03-front-returns",activa_front,("front","side")),
              ("04-rear-and-fender",activa_rear_and_fender,("rear","fender","side","front","seat")),
              ("09-envelope-fit",activa_envelope_fit,("rear","fender","side","front","seat"))) if animated else (
              ("05-source",None,("side","front","rear","fender")), ("06-apron",vinish_apron,("front","side")),
              ("07-shield-and-tail",vinish_fender_and_tail,("side","front","rear","fender")))
    output = []
    for excluded in ("Studio floor", "Icosphere"):
        backdrop = bpy.data.objects.get(excluded)
        if backdrop:
            bpy.data.objects.remove(backdrop, do_unlink=True)
    scene = scene_for_review()
    for label, edit, shots in rounds:
        stage_path = folder/label
        stage_path.mkdir(exist_ok=True)
        touched = edit() if edit else []
        if fixed_signature(asset) != signature:
            raise RuntimeError(f"A preserved wheel, bone or mechanical part moved at {label}")
        dims = measure(asset,tag)
        if label == "09-envelope-fit" and dims["comparable_envelope_without_mirrors_mm"] != [1833.0,697.0,1156.0]:
            raise RuntimeError(f"Honda envelope differed from target: {dims}")
        if edit and not all(record["moved_vertices"] > 0 for record in touched):
            raise RuntimeError(f"Expected a visible surface change at {label}")
        for shot in shots:
            render(scene, stage_path, shot, *FRAMES[shot])
        output.append({"run":label,"edited_meshes":touched,"measurements":dims,"frames":[f"{label}/{shot}.png" for shot in shots]})
        (folder/"review.json").write_text(json.dumps(output, indent=2)+"\n")
    bpy.context.preferences.filepaths.save_version = 0
    export_glb(folder/"Scooter.glb",asset,animated)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Scooter.blend"))
    if sha(original) != source_sha:
        raise RuntimeError(f"Original workshop source was modified for {tag}")
    (folder/"validation.json").write_text(json.dumps({"baseline":baseline,"result":dims,"preserved_components":list(signature),
       "source_sha256":source_sha,"revised_glb_sha256":sha(folder/"Scooter.glb"),"completed_runs":len(output)},indent=2)+"\n")


if __name__ == "__main__":
    for model in (sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else VARIANTS):
        stage(model)
