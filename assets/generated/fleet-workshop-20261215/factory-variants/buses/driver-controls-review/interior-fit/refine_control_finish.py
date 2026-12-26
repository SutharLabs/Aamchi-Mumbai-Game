"""Refit the BEST pedal hardware and finish it to match each driver cabin."""

import argparse
from array import array
import json
from pathlib import Path
import random
import shutil
import sys

import bpy
from mathutils import Vector

OUTPUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUTPUT.parent))

from review_driver_controls import (
    ROOT, PEDALS, add_collection, animation_values, capture, clearances,
    clip_members, count, digest, export, glb, import_glb, json_receipt, mat_plain,
    meshes, motion_parent, open_scene, ray, wire_parent,
)

FILES = ("FactoryBus.blend", "FactoryBus.glb", "parts/Body.glb", "verification.json")
FINISHES = {
    "classic-single": {
        "Tread": ((.016, .015, .013), .78, 0),
        "Pressing": ((.027, .025, .021), .55, .14),
        "Pin": ((.075, .074, .068), .57, .65),
        "Gasket": ((.013, .015, .014), .83, 0),
    },
    "classic-double": {
        "Tread": ((.0125, .014, .013), .80, 0),
        "Pressing": ((.022, .027, .023), .58, .12),
        "Pin": ((.063, .067, .062), .63, .68),
        "Gasket": ((.012, .014, .012), .83, 0),
    },
    "electric-ac": {
        "Tread": ((.012, .013, .015), .78, 0),
        "Pressing": ((.021, .024, .028), .61, .09),
        "Pin": ((.056, .062, .067), .58, .66),
        "Gasket": ((.013, .015, .018), .86, 0),
        "Kick liner": ((.019, .022, .024), .73, 0),
    },
}


def capture_baseline(model):
    dest = OUTPUT/"rollback"/model
    for relative in FILES:
        target = dest/relative
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT/model/relative, target)
    for view in ("entrance", "footwell"):
        destination = OUTPUT/"photos"/model/f"before-{view}.png"
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(OUTPUT.parent/"photos"/model/f"after-{view}.png", destination)
    return dest


def srgb(value):
    return value*12.92 if value <= .0031308 else 1.055*value**(1/2.4)-.055


def material_finish(model, kind, index):
    color, roughness, metal = FINISHES[model][kind]
    material = mat_plain(f"{model} / Cab {kind}", color, roughness, metal)
    if kind == "Pin":
        return material
    size = 128
    noise = random.Random(index+37)
    pixels = array("f")
    for y in range(size):
        v = (y+.5)/size
        for x in range(size):
            u = (x+.5)/size
            speckle = noise.uniform(-.10, .10)
            contact = max(0,1-((u-.54)/.32)**2-((v-.36)/.33)**2)
            polish = contact*(.11 if model=="electric-ac" else .28) if kind=="Tread" else 0
            profile = 1+speckle+polish
            for channel in color:
                pixels.append(srgb(max(.0001, channel*profile)))
            pixels.append(1)
    image = bpy.data.images.new(f"{model} {kind} grain", width=size, height=size, alpha=False)
    image.colorspace_settings.name = "sRGB"
    image.pixels.foreach_set(pixels)
    image.update()
    image.pack()
    nodes=material.node_tree.nodes
    texture=nodes.new("ShaderNodeTexImage")
    texture.image=image
    texture.label="Fine grain and contact wear"
    material.node_tree.links.new(texture.outputs["Color"],nodes.get("Principled BSDF").inputs["Base Color"])
    return material


def first_surface(start, samples, expected_x):
    scene=bpy.context.scene
    graph=bpy.context.evaluated_depsgraph_get()
    measured=[]
    for y,z in samples:
        hit=ray(scene,graph,(start,y,z),(1,0,0),.50)
        if hit and hit["point_m"][0]>start+.006:
            measured.append({"y":y,"z":z,"x":hit["point_m"][0],"surface":hit["object"]})
        else:
            measured.append({"y":y,"z":z,"x":expected_x,"surface":None})
    return measured


def add_kick_liner(material):
    pod=bpy.data.objects["Operator instrument pod"]
    rows=(.6492,.682,.731,.810,.900,.985,1.056,1.097)
    sides=(-1.156,-1.093,-1.026,-.970,-.902,-.821,-.736,-.654,-.571,
           -.490,-.412,-.353,-.285,-.219,-.149,-.095)
    profile=first_surface(4.078,[(y,z) for z in rows for y in sides],4.212)
    verts=[]
    for node in profile:
        y,z=node["y"],node["z"]
        wrap=max(0,abs(y+.674)-.212)*.52
        # Keep the centre behind the pedal sweep and tuck the curved returns under the dash.
        x=min(4.217,node["x"]-.008)-wrap
        verts.append((max(4.086,x),y,z))
    columns=len(sides)
    faces=[(r*columns+c,(r+1)*columns+c,(r+1)*columns+c+1,r*columns+c+1)
           for r in range(len(rows)-1) for c in range(columns-1)]
    mesh=bpy.data.meshes.new("K7 molded kick liner")
    mesh.from_pydata(verts,[],faces)
    obj=bpy.data.objects.new("K7 formed inner footwell liner",mesh)
    pod.users_collection[0].objects.link(obj)
    uv=mesh.uv_layers.new(name="Liner grain")
    for poly in mesh.polygons:
        poly.use_smooth=True
        for index in poly.loop_indices:
            vertex=mesh.vertices[mesh.loops[index].vertex_index].co
            uv.data[index].uv=((vertex.y+.987)*3.0, (vertex.z-.65)*3.0)
    mesh.materials.append(material)
    wall=obj.modifiers.new("Formed liner thickness","SOLIDIFY")
    wall.thickness=.0045
    wall.offset=0
    soften=obj.modifiers.new("Molded return edges","BEVEL")
    soften.width=.0018
    soften.segments=3
    wire_parent(obj,pod)
    return {"part":obj.name,"shell_probes":profile,"min_x_m":min(p[0] for p in verts)}


def set_mesh_finish(obj, material, factors=None, edge=None):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    if factors:
        for vertex in obj.data.vertices:
            for axis,value in enumerate(factors):
                vertex.co[axis]*=value
    if edge is not None:
        for modifier in obj.modifiers:
            if modifier.type=="BEVEL":
                modifier.width=edge
    obj.data.update()


def refine(model):
    model_dir=ROOT/model
    baseline=capture_baseline(model)
    open_scene(model,baseline/"FactoryBus.blend")
    finishes={kind:material_finish(model,kind,index) for index,kind in enumerate(FINISHES[model])}
    touched=[]
    for role,*_ in PEDALS[model]:
        for obj in bpy.context.scene.objects:
            if obj.type!="MESH" or not obj.name.startswith(role+" "):
                continue
            name=obj.name.removeprefix(role+" ")
            if "pedal pad" in name:
                set_mesh_finish(obj,finishes["Tread"],edge=.006)
            elif name.startswith("traction rib"):
                set_mesh_finish(obj,finishes["Tread"],(.77,1,.72),.0016)
            elif name.endswith("linkage"):
                set_mesh_finish(obj,finishes["Pressing"],(.74,.73,1),.0034)
            elif name=="backplate":
                set_mesh_finish(obj,finishes["Pressing"],(.76,.95,.96),.0033)
            elif "pin" in name:
                set_mesh_finish(obj,finishes["Pin"],edge=.0012)
            elif name=="floor hinge base":
                # The thinner flange still penetrates the deck by the original 0.5 mm.
                matrix=obj.matrix_world.copy()
                matrix.translation.z-=.0045
                obj.matrix_world=matrix
                set_mesh_finish(obj,finishes["Gasket"],(.94,.93,.526316),.0032)
            elif name.startswith("floor bracket"):
                set_mesh_finish(obj,finishes["Gasket"],(.88,.85,.89),.0035)
            elif name=="support casting":
                set_mesh_finish(obj,finishes["Pressing"],(.85,.79,1),.0043)
            else:
                raise ValueError(obj.name)
            touched.append(obj.name)
    liner=add_kick_liner(finishes["Kick liner"]) if model=="electric-ac" else None
    bpy.context.view_layer.update()
    proof=check_scene(model)
    staging=OUTPUT/"staging"/model
    (staging/"parts").mkdir(parents=True,exist_ok=True)
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(staging/"FactoryBus.blend"),compress=True)
    full=staging/"FactoryBus.glb"
    export(full,meshes(),True)
    asset,_=clip_members(model,full)
    assert animation_values(full)==animation_values(baseline/"FactoryBus.glb")
    static=[]
    for obj in meshes():
        pivot=motion_parent(obj)
        if not pivot or pivot.name.endswith(" pedal pivot"):
            static.append(obj)
    body=staging/"parts/Body.glb"
    export(body,static)
    dry=glb(body)
    pads={role+" pedal pad" for role,*_ in PEDALS[model]}
    for candidate in (asset,dry):
        by_name={node.get("name"):node for node in candidate["nodes"]}
        assert pads<=by_name.keys()
        for label in pads:
            node=by_name[label]
            mesh=candidate["meshes"][node["mesh"]]
            mat=candidate["materials"][mesh["primitives"][0]["material"]]
            assert mat["name"]==f"{model} / Cab Tread"
            assert "baseColorTexture" in mat["pbrMetallicRoughness"]
    verify_import(model,full)
    receipt=json.loads((baseline/"verification.json").read_text(encoding="utf-8"))
    receipt.update(
        triangles=count(asset)["triangles"],glb_sha256=digest(full),body_sha256=digest(body),
        driver_controls_finish=f"../driver-controls-review/interior-fit/{model}-finish.json",
    )
    json_receipt(staging/"verification.json",receipt)
    for relative in FILES:
        (staging/relative).replace(model_dir/relative)
    json_receipt(OUTPUT/f"{model}-finish.json",{
        "variant":model,"finished_parts":touched,"liner":liner,"animations_identical":True,
        "triangle_count":receipt["triangles"],"glb_sha256":receipt["glb_sha256"],
        "finish_specs_linear":FINISHES[model],"source_geometry_check":proof,
    })
    print(model,"finished",len(touched),"parts, exact animation samples retained",flush=True)


def check_scene(model, *, imported=False):
    fitted=[]
    authored=[]
    for role,_,pivot,_,_,travel in PEDALS[model]:
        joint=bpy.data.objects[role+" pedal pivot"]
        tread=bpy.data.objects[role+" pedal pad"]
        assert tread.parent==joint and (joint.matrix_world.translation-Vector(pivot)).length<.0001
        if imported:
            joint.animation_data_clear()
        elif joint.animation_data:
            data=joint.animation_data
            authored.append((data,data.action,data.action_slot))
            data.action=None
        fitted.append((joint,tread,travel))
    try:
        proof=clearances(model,fitted)
    finally:
        for data,action,slot in authored:
            data.action=action
            data.action_slot=slot
        bpy.context.scene.frame_set(1)
    assert all(not pose["touches_existing_cabin_surfaces"] and pose["lowest_pad_edge_above_deck_mm"]>5
               for pedal in proof["pedals"] for pose in pedal["poses"]),proof
    return proof


def verify_import(model, path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import_glb(path,add_collection("Reimport"))
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    json_receipt(OUTPUT/f"{model}-reimport.json",check_scene(model,imported=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("finish","photos","review"))
    parser.add_argument("models",type=lambda value:value.split(","))
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for model in args.models:
        if args.action in {"finish","review"}:
            refine(model)
        if args.action in {"photos","review"}:
            capture(model,"after",path=ROOT/model/"FactoryBus.blend",photo_root=OUTPUT/"photos")
