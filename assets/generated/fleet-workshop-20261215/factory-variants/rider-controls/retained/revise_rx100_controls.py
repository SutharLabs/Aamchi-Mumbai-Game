"""Fit the factory-pattern RX100 foot controls to the existing workshop frame."""
from pathlib import Path
import json
import math
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
WORKSHOP = HERE.parents[2]
SOURCE = WORKSHOP / "two-wheelers/yamaha-rx100/revised"
STAGE = HERE / "rx100"
sys.path.insert(0, str(HERE.parent))
from build_rider_controls import export_index, rubber_grain, shader
from mechanisms import clusters, discard, split
from workshop_parts import box, spindle


def identify_controls(body):
    def selector(length, test):
        matches = [faces for low, high, faces in clusters(body) if len(faces) == length and test(low, high)]
        if len(matches) != 1:
            raise RuntimeError(f"Expected one RX100 donor control with {length} faces, found {len(matches)}")
        return matches[0]

    return {
        "shifter": selector(250, lambda a,b: -.232<a[0]<-.230 and .076<b[0]<.079 and .19<b[1]<.21),
        "heel": selector(144, lambda a,b: -.245<a[0]<-.242 and -.199<b[0]<-.196 and .20<b[1]<.22),
        "toe": selector(840, lambda a,b: .047<a[0]<.049 and .207<b[1]<.211),
        "brake": selector(144, lambda a,b: .016<a[0]<.019 and -.235<a[1]<-.231 and .112<b[0]<.115),
        "brake_arm": selector(100, lambda a,b: -.151<a[0]<-.147 and -.212<a[1]<-.208),
        "collector": selector(363, lambda a,b: -.174<a[0]<-.171 and .293<b[0]<.296),
        "muffler": selector(168, lambda a,b: -.937<a[0]<-.933 and -.165<b[0]<-.162),
    }


def clearance(body, first, second):
    points = [body.matrix_world @ v.co for v in body.data.vertices]
    first_polys = [tuple(body.data.polygons[i].vertices) for i in first]
    second_polys = [tuple(body.data.polygons[i].vertices) for i in second]
    a = BVHTree.FromPolygons(points, first_polys)
    b = BVHTree.FromPolygons(points, second_polys)
    overlaps = len(a.overlap(b))
    distances = [b.find_nearest(points[i])[3] for i in {i for p in first_polys for i in p}]
    distances.extend(a.find_nearest(points[i])[3] for i in {i for p in second_polys for i in p})
    return {"triangle_intersections": overlaps,"nearest_sampled_surface_mm": round(min(distances)*1000,3)}


def arm_mesh(collection, mat):
    # A narrow, curved plated toe lever follows the original shaft and toe positions.
    sections = [
        ((-.083,.103,.344),.024), ((-.047,.108,.332),.021), ((.001,.118,.312),.017),
        ((.041,.133,.303),.015), ((.064,.146,.300),.014),
    ]
    points = []
    sides = [(-1,-1),(1,-1),(1,1),(-1,1)]
    for index,(center,width) in enumerate(sections):
        before = Vector(sections[max(index-1,0)][0])
        after = Vector(sections[min(index+1,len(sections)-1)][0])
        axis = after-before
        vertical = Vector((-axis.z,0,axis.x)).normalized()*width*.5
        points.extend(Vector(center) + vertical*v + Vector((0,d*.004,0)) for v,d in sides)
    faces = [(3,2,1,0)]
    for i in range(0,len(points)-4,4):
        faces += [(i+j,i+(j+1)%4,i+4+(j+1)%4,i+4+j) for j in range(4)]
    faces.append(tuple(range(len(points)-4,len(points))))
    mesh = bpy.data.meshes.new("RX100 curved shifter forging")
    mesh.from_pydata(points,[],faces)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("Left gear shift | forged single-toe arm",mesh)
    collection.objects.link(obj)
    bevel = obj.modifiers.new("Rolled forging corners","BEVEL")
    bevel.width, bevel.segments = .0019, 4
    obj.modifiers.new("Weighted face normals","WEIGHTED_NORMAL")


def stamp_brake(body, pad_faces, collection, mat):
    # Surface-fit the tiny raised mask to the native pad rather than replacing the curved arm.
    verts = [body.matrix_world @ v.co for v in body.data.vertices]
    pad = BVHTree.FromPolygons(verts,[tuple(body.data.polygons[i].vertices) for i in pad_faces])
    count = 0
    for i in range(7):
        for j in range(5):
            x,y = .064+i*.006-.018, -.198+j*.008-.016
            hit,normal,_,_ = pad.ray_cast(Vector((x,y,.35)),Vector((0,0,-1)),.09)
            if hit is None or normal.z < .72 or hit.z < .283:
                continue
            tip = box("Rear brake | stamped steel traction diamond",hit+normal*.00025,
                      (.0041,.0032,.0014),.0004,mat,collection)
            orient = normal.to_track_quat("Z","Y").to_matrix().to_4x4()
            tip.matrix_world = Matrix.Translation(tip.location) @ orient @ Matrix.Rotation(math.pi/4,4,"Z")
            count += 1
    if count < 12:
        raise RuntimeError("The RX100 foot pad shape moved outside its measured traction area")
    return count


def proof(scene, name, eye, aim, size):
    camera = bpy.data.objects.new("RX100 pedal review camera",bpy.data.cameras.new("RX100 pedal review camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.location = eye
    camera.rotation_euler = (Vector(aim)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
    camera.data.type, camera.data.ortho_scale = "ORTHO", size
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.show_object_outline = False
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 720,480,100
    scene.render.filepath = str(STAGE / name)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camera,do_unlink=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE / "Vehicle.blend"))
    scene = bpy.context.scene
    body = bpy.data.objects["Body_Mesh"]
    bpy.context.view_layer.update()
    parts = identify_controls(body)
    mount_checks = {a+"/"+b:clearance(body,parts[a],parts[b]) for a,b in
                    (("brake","collector"),("brake_arm","collector"),("brake_arm","muffler"))}
    assert not any(v["triangle_intersections"] for v in mount_checks.values())
    collection = bpy.data.collections.new("RX100 factory-pattern foot controls")
    scene.collection.children.link(collection)
    steel = shader("RX100 | satin zinc and pressed steel",(.30,.32,.33),.39,.82)
    black = shader("RX100 | molded gear change rubber",(.017,.019,.019),.87)
    rubber_grain(black)
    marks = stamp_brake(body,parts["brake"],collection,steel)
    # Take the native ribbed toe tip out of the joined body before removing the heel pad.
    donor = split(body,lambda a,b,n:n==840 and .047<a[0]<.049 and .207<b[1]<.211,
                  "Left gear shift | native ribbed toe rubber",collection)
    donor.data.materials.clear()
    donor.data.materials.append(black)
    removed = discard(body,lambda a,b,n:(n==250 and -.232<a[0]<-.230 and .076<b[0]<.079) or
                      (n==144 and -.245<a[0]<-.242 and -.199<b[0]<-.196))
    assert removed == 394
    arm_mesh(collection,steel)
    spindle("Left gear shift | selector collar",(-.083,.101,.344),.014,.013,steel,collection,axis="Y")
    spindle("Left gear shift | toe barrel core",(.064,.155,.300),.0064,.043,steel,collection,axis="Y")
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    STAGE.mkdir(exist_ok=True)
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(STAGE / "Controls.blend"))
    bpy.ops.object.select_all(action="DESELECT")
    for obj in scene.objects:
        if obj.type in ("MESH","EMPTY","ARMATURE") and all("studio" not in c.name.casefold() for c in obj.users_collection):
            obj.select_set(True)
    glb = STAGE / "Controls.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",use_selection=True,export_apply=True)
    compiled = export_index(glb)
    assert sum(node["name"].startswith("Rear brake | stamped steel traction diamond")
               for node in compiled["nodes"]) == marks
    assert any(m["name"]==black.name and m.get("normalTexture") for m in compiled["materials"])
    (STAGE / "verification.json").write_text(json.dumps({
        "source":"two-wheelers/yamaha-rx100/revised/Vehicle.blend",
        "factory_gear_contact":"Single ribbed toe contact on rider's left",
        "brake_traction_diamonds":marks,
        "unmodified_right_arm_clearance":mount_checks,
        "rubber_normal_map_embedded":True
    },indent=2)+"\n",encoding="utf-8")
    proof(scene,"right.png",(.10,-.75,.49),(-.045,-.14,.28),.44)
    proof(scene,"left.png",(.12,.76,.46),(-.06,.13,.29),.48)


if __name__ == "__main__":
    main()
