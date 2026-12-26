"""Build and capture the BEST bus workshop copies in Blender 5.3."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
from collections import defaultdict
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[4]
OUTPUT=Path(__file__).resolve().parent
ASSETS=ROOT/"assets/generated"
MODELS={
    "classic-single": ("best-bus-classic-v001","BestBus.glb"),
    "classic-double": ("best-double-decker-v001","BestDoubleDecker.glb"),
    "electric-ac": ("best-bus-electric-ac-v001","BestElectricACBus.glb"),
}
VIEWS={
    "classic-single":{
        "exterior":((11,8,4.5),(0,0,1.45)),
        "rear":((-12,8,4.2),(0,0,1.37)),
        "cabin":((-3.53,0,1.76),(3.2,-0.05,1.85)),
        "driver":((2.06,-.51,2.02),(4.15,-.58,1.58)),
        "grazing-front-steel":((6.35,-1.97,1.14),(4.524,-.44,.56)),
        "grazing-rear-steel":((-6.15,2.11,1.38),(-4.503,.60,.70)),
    },
    "classic-double":{
        "exterior":((12.4,9.6,5.5),(0,0,2.22)),
        "rear":((-12.6,9.1,5.7),(0,0,2.2)),
        "cabin":((-2.93,0,3.78),(3.0,0,3.75)),
        "stairs":((-4.15,-.22,1.53),(-1.43,-.71,2.46)),
        "grazing-platform":((-5.79,2.64,1.32),(-3.97,1,.74)),
    },
    "electric-ac":{
        "exterior":((11,8,4.5),(0,0,1.48)),
        "rear":((-12,8,4.2),(0,0,1.40)),
        "cabin":((-3.12,0,1.63),(3.9,-0.12,1.68)),
        "driver":((3.13,-.70,2.06),(3.91,-.63,1.39)),
        "grazing-glazing":((6.38,3.19,2.46),(3.78,1.14,1.90)),
    },
}

def sha(file):
    with file.open("rb") as handle:
        return hashlib.file_digest(handle,"sha256").hexdigest()

def add_collection(name):
    c=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c

def relocate(obj,collection):
    collection.objects.link(obj)
    for old in list(obj.users_collection):
        if old!=collection:
            old.objects.unlink(obj)

def import_glb(path,collection):
    old=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=True)
    added=[o for o in bpy.data.objects if o not in old]
    for obj in added:
        relocate(obj,collection)
    return added

def mat_plain(name, color, roughness=.48, metallic=0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=roughness
    p.inputs["Metallic"].default_value=metallic
    return m

def area(name,at,point,power,size,color,collection):
    lamp=bpy.data.lights.new(name,"AREA"); lamp.energy=power; lamp.shape="DISK"; lamp.size=size; lamp.color=color
    o=bpy.data.objects.new(name,lamp); collection.objects.link(o); o.location=at
    o.rotation_euler=(Vector(point)-o.location).to_track_quat("-Z","Y").to_euler()
    return o

def studio():
    collection=add_collection("Review lighting and cameras")
    scene=bpy.context.scene
    scene.render.engine="CYCLES"; scene.cycles.device="CPU"; scene.cycles.samples=9
    scene.cycles.use_denoising=True; scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.1; scene.cycles.max_bounces=5
    scene.render.threads_mode="FIXED"; scene.render.threads=3
    scene.render.resolution_x=880; scene.render.resolution_y=560; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    scene.world=bpy.data.worlds.new("Workshop world"); scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.35,.40,.48,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value=.4
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.008))
    obj=bpy.context.object; obj.name="Studio floor"; relocate(obj,collection)
    obj.data.materials.append(mat_plain("Studio floor material",(.16,.18,.21),.75))
    area("Softbox curb", (4.5,5.4,8.9),(0,0,1.0),3300,7,(1,.91,.81),collection)
    area("Softbox opposite",(-3,-5.8,7.2),(0,0,1.2),2400,6,(.78,.88,1),collection)
    area("Face light",(9,-1,5),(2,0,1.5),1650,4,(1,.95,.9),collection)
    area("Tail light",(-7,1,6),(-2,0,1.6),1350,3,(1,.92,.84),collection)
    lights=[]
    for i,x in enumerate((-2.6,-.6,1.4,3.2)):
        lights.append(area("Cabin bounce "+str(i),(x,0,2.23),(x+1,0,.9),60,1.4,(.99,.94,.87),collection))
    data=bpy.data.cameras.new("Comparison camera")
    camera=bpy.data.objects.new("Comparison camera",data); collection.objects.link(camera)
    scene.camera=camera
    return scene,camera,lights

def render(model,root,which,camera_names=None):
    scene,cam,lights=studio()
    for kind,(eye,aim) in VIEWS[model].items():
        if camera_names and kind not in camera_names:
            continue
        inside=kind in {"cabin","driver","stairs"}
        close=kind.startswith("grazing-")
        for light in lights:
            light.hide_render=not inside
            light.location.z=4.35 if model=="classic-double" and kind=="cabin" else 2.23
        cam.location=eye
        cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=21 if inside else 69 if close else 53
        cam.data.clip_start=.045 if inside else .1
        scene.render.resolution_x=740 if close else 880
        scene.render.resolution_y=470 if close else 560
        scene.cycles.samples=6 if close else 9
        if close:
            x,y,z=aim
            origin=(x+(0.46 if eye[0]>x else -.46),y-2.2,z+.31)
            grazing=area("Grazing light",origin,aim,240,.7,(1,.87,.78),cam.users_collection[0])
            grazing.data.shape="RECTANGLE"
            grazing.data.size=.18
            grazing.data.size_y=1.65
        scene.render.filepath=str(root/f"{which}-{kind}.png")
        bpy.ops.render.render(write_still=True)
        if close:
            bpy.data.objects.remove(grazing,do_unlink=True)
    return scene

def stats(objs):
    return {"mesh_objects":sum(x.type=="MESH" for x in objs),
            "triangles":sum(len(p.vertices)-2 for x in objs if x.type=="MESH" for p in x.data.polygons)}

def inventory(objs,path):
    d=defaultdict(lambda:{"polygons":0,"min":[1e8]*3,"max":[-1e8]*3})
    for obj in objs:
        if obj.type!="MESH":continue
        for poly in obj.data.polygons:
            mat=obj.material_slots[poly.material_index].material
            item=d[mat.name if mat else "<none>"]; item["polygons"]+=1
            for i in poly.vertices:
                v=obj.matrix_world@obj.data.vertices[i].co
                for k in range(3):
                    item["min"][k]=round(min(item["min"][k],v[k]),4)
                    item["max"][k]=round(max(item["max"][k],v[k]),4)
    path.write_text(json.dumps(d,indent=2)+"\n",encoding="utf-8")

def copy_references(model):
    folder,source=MODELS[model]
    work=OUTPUT/model
    original=work/"Original"
    original.mkdir(parents=True,exist_ok=True)
    for path in sorted((ASSETS/folder).iterdir()):
        if path.suffix in {".glb",".json"}:
            dst=original/path.name
            if not dst.exists():shutil.copy2(path,dst)
            if sha(path)!=sha(dst):
                raise ValueError(f"Original bytes differ: {path.name}")
    if model=="electric-ac":
        rig=ASSETS/"licensed-ranwar-vehicles/best-electric-ac-bus"
        target=original/"DrivingParts"; target.mkdir(exist_ok=True)
        for path in sorted(rig.iterdir()):
            if path.suffix in {".glb",".json"}:
                dst=target/path.name
                if not dst.exists():shutil.copy2(path,dst)
                if sha(path)!=sha(dst):raise ValueError(f"Driving original differs: {path.name}")
    return work, original/source

def before(model,views):
    folder,original=copy_references(model)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene_collection=add_collection("Original")
    objs=import_glb(original,scene_collection)
    report=stats(objs)
    report["source"]=original.name; report["source_sha256"]=sha(original)
    (folder/"before.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    inventory(objs,folder/"material-regions-from-original.json")
    render(model,folder,"before",views)

def after(model,views):
    folder=OUTPUT/model
    revised=folder/f"{Path(MODELS[model][1]).stem}-revised.glb"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import_glb(revised,add_collection("Reassembled export"))
    render(model,folder,"after",views)

def pre_panel_review(model,views):
    folder=OUTPUT/model
    stem=Path(MODELS[model][1]).stem
    revised=folder/"pre-panel-review"/f"{stem}-revised.glb"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import_glb(revised,add_collection("Panel review input"))
    render(model,folder,"pre-panel",views)

if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    entry=args[0] if args else "before"
    models=args[1].split(",") if len(args)>1 else list(MODELS)
    views=args[2].split(",") if len(args)>2 else None
    for model in models:
        if entry=="before":
            before(model,views)
        elif entry=="after":
            after(model,views)
        elif entry=="pre-panel":
            pre_panel_review(model,views)
        else:
            raise ValueError(entry)
