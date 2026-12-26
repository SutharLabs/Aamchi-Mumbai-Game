"""Verify assembly clips and prepare neutral-pivot part files for the staged buses."""
import json
from pathlib import Path
import shutil
import struct
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from build_factory_buses import SOURCE, export, json_receipt, meshes
from verify_workshop import count, digest, glb
sys.path.insert(0,str(SOURCE.parent))
from wheel_housing_review import tyre_points


def related_motion(obj):
    return obj.type=="EMPTY" and (
        obj.animation_data is not None and obj.animation_data.action is not None
        or "original_pivot_unreal_cm" in obj)


def motion_parent(obj):
    while obj:
        if related_motion(obj):
            return obj
        obj=obj.parent
    return None


def clip_members(model, path=None):
    path=path or ROOT/model/"FactoryBus.glb"
    asset=glb(path)
    groups={}
    pedals={}
    for clip in asset.get("animations",[]):
        name=clip["name"].lower()
        if "wiper" in name:
            group="Windscreen wipers"
        elif name.startswith("centre"):
            group="Centre passenger doors"
        else:
            group="Front passenger doors"
        for channel in clip["channels"]:
            node=asset["nodes"][channel["target"]["node"]]["name"]
            pedal=node.endswith(" pedal pivot")
            label=node.removesuffix(" pivot")+" press and return" if pedal else group
            bundled=(pedals if pedal else groups).setdefault(label,{"name":label,"samplers":[],"channels":[]})
            bundled["channels"].append(dict(channel,sampler=len(bundled["samplers"])))
            bundled["samplers"].append(clip["samplers"][channel["sampler"]])
    groups.update(pedals)
    if [clip["name"] for clip in asset.get("animations",[])]!=list(groups):
        raw=path.read_bytes()
        old_length=struct.unpack_from("<I",raw,12)[0]
        binary_chunk=raw[20+old_length:]
        asset["animations"]=list(groups.values())
        encoded=json.dumps(asset,separators=(",",":")).encode()
        padding=b" "*(-len(encoded)%4)
        content=encoded+padding
        result=struct.pack("<4sIIII",b"glTF",2,20+len(content)+len(binary_chunk),len(content),0x4E4F534A)
        temp=path.with_suffix(".tmp")
        temp.write_bytes(result+content+binary_chunk)
        temp.replace(path)
        asset=glb(path)
    members=set()
    for clip in asset.get("animations",[]):
        for item in clip["channels"]:
            target=item["target"]
            if target["path"]=="rotation":
                members.add(asset["nodes"][target["node"]]["name"])
    return asset,members


def clear_apertures(doors):
    scene=bpy.context.scene
    observations=[]
    for frame in (1,68,113):
        scene.frame_set(frame)
        graph=bpy.context.evaluated_depsgraph_get()
        for door in doors:
            a,b=door["opening_x_m"]
            rays=[]
            for ratio in (.24,.38,.50,.62,.76):
                for z in (.747,1.30,1.86,2.28):
                    x=a+(b-a)*ratio
                    hit,_,_,_,obj,_=scene.ray_cast(graph,Vector((x,1.48,z)),Vector((0,-1,0)),distance=.52)
                    rays.append({"at":[round(x,4),z],"blocking_object":obj.name if hit else None})
            clear=sum(r["blocking_object"] is None for r in rays)
            observations.append({"door":door["name"],"frame":frame,"clear":clear,"samples":rays})
    return observations


def report_motion_handles(model, motion):
    scene=bpy.context.scene
    poses={}
    for frame in (1,23,60,68,76,84,113):
        scene.frame_set(frame)
        poses[str(frame)]={o.name:[round(a,6) for a in o.rotation_euler]
                           for o in motion if o.animation_data and o.animation_data.action}
    scene.frame_set(1)
    return poses


def measured_structure(model, wheel_anchors):
    points=[o.matrix_world@v.co for o in bpy.context.scene.objects
            if o.type=="MESH" and not motion_parent(o) and "mirror" not in o.name.lower()
            for v in o.data.vertices]
    envelope=[[round(limit(p[i] for p in points),5) for limit in (min,max)] for i in range(3)]
    deck=None
    if model=="electric-ac":
        floor=bpy.data.objects["Low-floor chassis deck"]
        deck=round(max((floor.matrix_world@v.co).z for v in floor.data.vertices),5)
    x_positions=[o.location.x for o in wheel_anchors]
    return {"body_extents_without_mirrors_m":envelope,
            "outer_body_span_without_mirrors_m":[round(b-a,5) for a,b in envelope],
            "wheelbase_m":round(max(x_positions)-min(x_positions),5),"deck_top_m":deck}


def audit_electric_wheel_housings(anchors):
    graph=bpy.context.evaluated_depsgraph_get()
    reports=[]
    for anchor in anchors:
        name=anchor.name.removesuffix(" pivot")
        cover=bpy.data.objects["Closed cabin housing - "+name]
        tree=BVHTree.FromObject(cover,graph)
        side=1 if anchor.location.y>0 else -1
        positions=[Vector((v.x,v.y,v.z+.035)) for v in tyre_points(anchor,steering="front" in name.lower())
                   if .0<side*v.y<1.204 and v.z+.035>=.65]
        local=cover.matrix_world.inverted_safe()
        misses=[]
        for point in positions:
            query=tree.ray_cast(local@Vector((point.x,0,point.z)),Vector((0,side,0)),abs(point.y))
            if query[0] is None:
                misses.append([round(v,5) for v in point])
        reports.append({"wheel":name,"tested_positions":len(positions),"uncovered":len(misses),
                        "first_uncovered":misses[:3]})
    return reports


def export_parts(model, motion, transforms):
    out=ROOT/model/"parts"
    out.mkdir(exist_ok=True)
    scene=bpy.context.scene
    scene.frame_set(1)
    export(out/"Body.glb",[obj for obj in meshes() if not motion_parent(obj)])
    old=SOURCE/model/"parts"
    receipts={}
    for anchor in motion:
        name=anchor.name.removesuffix(" pivot")
        path=out/(name+".glb")
        base=old/path.name
        if base.is_file():
            shutil.copy2(base,path)
            kept=True
        else:
            kept=False
            location=anchor.location.copy()
            rotation=anchor.rotation_euler.copy()
            try:
                anchor.location=(0,0,0)
                anchor.rotation_euler=(0,0,0)
                bpy.context.view_layer.update()
                export(path,[anchor,*anchor.children_recursive])
            finally:
                anchor.location=location
                anchor.rotation_euler=rotation
                bpy.context.view_layer.update()
        parsed=glb(path)
        receipts[name]={"triangles":count(parsed)["triangles"],"sha256":digest(path),
                        "kept_existing_mesh_bytes":kept, "assembly_pose":transforms[anchor.name]}
    return receipts


def review(model):
    artifact,members=clip_members(model)
    out=ROOT/model
    config=json.loads((out/"revision.json").read_text(encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=str(out/"FactoryBus.blend"),load_ui=False)
    bpy.context.scene.frame_set(1)
    motion=[o for o in bpy.context.scene.objects if related_motion(o)]
    animated={o.name for o in motion if o.animation_data and o.animation_data.action}
    assert animated and animated <= members, (model,animated,members)
    transforms={o.name:{"pivot_blender_m":[round(v,6) for v in o.location],
                        "parked_rotation_rad":[round(v,6) for v in o.rotation_euler]}
                for o in motion}
    sample = clear_apertures(config["doors"]) if model=="electric-ac" else []
    # The upper doorway must be a real aperture when open, and obstructed by the leaves when shut.
    if sample:
        assert all(i["clear"]>=17 for i in sample if i["frame"]==68), sample
        assert all(i["clear"]==0 for i in sample if i["frame"] in (1,113)), sample
    poses=report_motion_handles(model,motion)
    wheels=[o for o in motion if "wheel" in o.name.lower()]
    housings=audit_electric_wheel_housings(wheels) if model=="electric-ac" else []
    assert all(h["uncovered"]==0 and h["tested_positions"]>0 for h in housings),housings
    part_receipts=export_parts(model,motion,transforms)
    report={"variant":model,"scene_clip_names":[i["name"] for i in artifact.get("animations",[])],
            "animated_nodes":sorted(animated),"triangles":count(artifact)["triangles"],
            "glb_sha256":digest(out/"FactoryBus.glb"),"door_clearance":sample,
            "operation_poses":poses,"parts":part_receipts,"body_sha256":digest(out/"parts"/"Body.glb"),
            "measured_structure":measured_structure(model,wheels),"resized_wheel_housing_check":housings}
    json_receipt(out/"verification.json",report)
    print(model,report["triangles"],len(animated),[(x["door"],x["frame"],x["clear"]) for x in sample],flush=True)


if __name__=="__main__":
    for variant in sys.argv[sys.argv.index("--")+1].split(","):
        review(variant)
