"""Fit pedal materials and footwell closures to the existing four vehicle cabins."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parent
CARS=ROOT.parent
sys.path.insert(0,str(CARS))
sys.path.insert(0,str(CARS/"pedals-ertiga-wagonr"))
from build_reference_fitment import export,mesh_panel
from build_pedals import box
import car_workshop
from workshop_parts import paint

MODELS=("ertiga-tour-m","wagonr-taxi","hindustan-ambassador","tata-ace-gold")
COLORS={
    "ertiga-tour-m":((.026,.024,.023), (.038,.045,.053), (.060,.062,.062)),
    "wagonr-taxi":((.016,.019,.018), (.021,.025,.028), (.055,.058,.058)),
    "hindustan-ambassador":((.019,.018,.018), (.029,.028,.029), (.067,.063,.056)),
    "tata-ace-gold":((.025,.024,.023), (.035,.042,.048), (.075,.077,.078)),
}


def previous_folder(slug):
    if slug in MODELS[:2]:
        return CARS/"pedals-ertiga-wagonr"/"reference-fitment"/slug
    return CARS/"pedals-ambassador-ace"/slug


def normal_tile(mat,kind,folder):
    resolution=128
    y,x=np.mgrid[0:resolution,0:resolution].astype(np.float32)
    rng=np.random.default_rng({"rubber":38,"cloth":81,"vinyl":122,"steel":45}[kind])
    noise=rng.normal(size=x.shape).astype(np.float32)
    fine=.28*noise+.12*(np.roll(noise,1,axis=0)+np.roll(noise,1,axis=1))
    if kind=="cloth":
        field=.41*np.sin(2*np.pi*x/8)*np.cos(2*np.pi*y/16)+.4*fine
    elif kind=="steel":
        field=.27*np.cos(2*np.pi*y/8)+.16*fine
    else:
        field=fine
    dx=np.roll(field,1,axis=1)-np.roll(field,-1,axis=1)
    dy=np.roll(field,1,axis=0)-np.roll(field,-1,axis=0)
    gain={"rubber":.16,"cloth":.17,"vinyl":.10,"steel":.065}[kind]
    dx,dy=dx*gain,dy*gain
    scale=np.sqrt(dx**2+dy**2+1)
    rgba=np.ones((resolution,resolution,4),dtype=np.float32)
    rgba[:,:,:3]=np.stack((dx/scale,dy/scale,1/scale),axis=-1)*.5+.5
    image=bpy.data.images.new(mat.name+" Normal",width=resolution,height=resolution,alpha=True)
    image.colorspace_settings.name="Non-Color"
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.filepath_raw=str(folder/(mat.name+"-Normal.png"))
    image.file_format="PNG"
    image.save()
    image.pack()
    nodes=mat.node_tree.nodes
    tex=nodes.new("ShaderNodeTexImage")
    tex.image=image
    normal=nodes.new("ShaderNodeNormalMap")
    normal.inputs["Strength"].default_value=.64
    mat.node_tree.links.new(tex.outputs["Color"],normal.inputs["Color"])
    mat.node_tree.links.new(normal.outputs["Normal"],nodes.get("Principled BSDF").inputs["Normal"])


def materials(slug,folder):
    carpet,trim,metal=COLORS[slug]
    result={}
    for key, label, color, rough, pattern, metallic, span in (
        ("pad","Black molded pedal rubber",(.0095,.0105,.0115),.86,"rubber",0,.050),
        ("tread","Traction rib and pedal edge",(.012,.013,.0135),.79,"rubber",0,.046),
        ("liner","Cabin toe carpet and seals",carpet,.94,"cloth",0,.14),
        ("trim","Interior graphite molded edging",trim,.76,"vinyl",0,.13),
        ("arm","Satin black pedal lever enamel",(.018,.019,.021),.58,"enamel",.12,.11),
        ("pins","Dull phosphate fasteners",metal,.63,"steel",.47,.056),
    ):
        mat=paint(label,color,rough,pattern,folder,metal=metallic)
        if pattern!="enamel":
            normal_tile(mat,pattern,folder)
        result[key]=(mat,span)
    return result


def apply_finish(obj, material):
    mat,span=material
    data=obj.data
    data.materials.clear()
    data.materials.append(mat)
    uv=data.uv_layers.active or data.uv_layers.new(name="Cabin surface UV")
    world=obj.matrix_world
    basis=world.to_3x3().inverted().transposed()
    for face in data.polygons:
        normal=basis @ face.normal
        axis=max(range(3),key=lambda k:abs(normal[k]))
        u,v=[k for k in range(3) if k!=axis]
        for loop in face.loop_indices:
            at=world @ data.vertices[data.loops[loop].vertex_index].co
            uv.data[loop].uv=(at[u]/span,at[v]/span)


def local_finish(obj,look):
    name=obj.name.lower()
    if any(word in name for word in ("tapered molded rubber","left footrest cap")):
        return look["pad"]
    if "rubber grip" in name or "footrest tread" in name or "heel mat rib" in name:
        return look["tread"]
    if any(token in name for token in ("toe carpet","carpeted wheelhouse","bulkhead","floor slot",
            "slot bumper","footrest mounting heel","left footrest structure","heel mat")):
        return look["liner"]
    if any(token in name for token in ("closeout","lower return","lower dash cover","sensor housing",
            "accelerator connector","upper rubber stop")):
        return look["trim"]
    if any(token in name for token in ("washer","bolt","pin","nut","stud","sleeve","liner","spring winding","dipper")):
        return look["pins"]
    return look["arm"]


def split_faces(obj,indices,new_name,scene,group):
    target=set(indices)
    original_count=len(obj.data.polygons)
    src=obj.data
    copy=src.copy()
    bmesh_a=bmesh.new()
    bmesh_b=bmesh.new()
    bmesh_a.from_mesh(src)
    bmesh_b.from_mesh(copy)
    bmesh.ops.delete(bmesh_a,geom=[f for f in bmesh_a.faces if f.index in target],context="FACES")
    bmesh.ops.delete(bmesh_b,geom=[f for f in bmesh_b.faces if f.index not in target],context="FACES")
    bmesh_a.to_mesh(src)
    bmesh_b.to_mesh(copy)
    bmesh_a.free()
    bmesh_b.free()
    assert len(src.polygons)+len(copy.polygons)==original_count
    cap=bpy.data.objects.new(new_name,copy)
    group.objects.link(cap)
    cap.matrix_world=obj.matrix_world.copy()
    return cap


def stock_tree(scene, materials):
    coordinates=[]
    faces=[]
    for obj in scene.objects:
        if obj.type!="MESH" or obj.parent or not obj.name.startswith("Body section - "):
            continue
        if not obj.data.materials or not any(key in obj.data.materials[0].name for key in materials):
            continue
        obj.data.calc_loop_triangles()
        offset=len(coordinates)
        coordinates.extend(obj.matrix_world @ vertex.co for vertex in obj.data.vertices)
        faces.extend(tuple(offset+i for i in triangle.vertices) for triangle in obj.data.loop_triangles)
    if not faces:
        raise ValueError(f"No cabin surfaces matched {materials}.")
    return BVHTree.FromPolygons(coordinates,faces,all_triangles=True)


def floor_at(tree,x,y,nominal):
    contact,_,_,_=tree.ray_cast(Vector((x,y,nominal+.084)),Vector((0,0,-1)),.18)
    if contact is None:
        raise ValueError(f"Cabin floor is missing at {(x,y)}.")
    return contact.z


def extend_ertiga_carriers(scene,group,look):
    backing=stock_tree(scene,("CabinCharcoalPoly","InteriorRubberAndCarpet","WarmBeigeLower"))
    result={}
    for name in ("Clutch","Brake","Accelerator"):
        part=scene.objects.get(name+" | body attachment flange") if name!="Accelerator" else scene.objects.get(
            "Ertiga | accelerator position sensor housing")
        center=part.matrix_world.translation
        edge=max((part.matrix_world@v.co).x for v in part.data.vertices)
        reach,_,_,_=backing.ray_cast(center-Vector((.020,0,0)),Vector((1,0,0)),.12)
        if reach is None:
            raise ValueError(f"No Ertiga backing mount for {name}.")
        if edge<reach.x+.004:
            first,last=edge-.004,reach.x+.005
            box(name+" | rear bulkhead mounting bridge",((first+last)/2,center.y,center.z),
                (last-first,.041,.046),look["arm"][0],group,.002)
            result[name]=round((last-first)*1000,2)
    return result


def fix_wagon_trim(scene,group):
    restored={}
    selectors={
        "10":(.520,.804,-.674,-.607,.893,1.088),
        "06":(.573,.800,-.661,-.598,.760,.949),
    }
    for suffix,(xmin,xmax,ymin,ymax,zmin,zmax) in selectors.items():
        obj=scene.objects.get("DoorFrontRight | Body section - Hatchback_Finish_"+suffix)
        if not obj:
            raise ValueError("WagonR source does not contain the expected animated driver's door panel.")
        coordinates=[obj.matrix_world @ v.co for v in obj.data.vertices]
        right_faces=[f.index for f in obj.data.polygons if all(
            xmin <= coordinates[v].x <= xmax and ymin <= coordinates[v].y <= ymax
            and zmin <= coordinates[v].z <= zmax for v in f.vertices)]
        if not 5 <= len(right_faces) < 160:
            raise ValueError(f"WagonR unexpected retained dash section {suffix}: {len(right_faces)}")
        cap=split_faces(obj,right_faces,"WagonR | fixed right dashboard side trim "+suffix,scene,group)
        restored[suffix]={"fixed_faces":len(right_faces),"fixed_trim_name":cap.name,
                           "source_trim_name":obj.name}
    return restored


def prepare_static(slug,scene,group,look):
    result={}
    if slug=="ertiga-tour-m":
        added=scene.objects.get("Ertiga | fitted cabin side of bulkhead silencer")
        if not added:
            raise ValueError("Ertiga duplicate backing panel missing in the expected source revision.")
        bpy.data.objects.remove(added,do_unlink=True)
        result["carrier_contact_bridges_mm"]=extend_ertiga_carriers(scene,group,look)
        result["duplicate_liner_removed"]=True
    elif slug=="wagonr-taxi":
        liner=scene.objects["WagonR | carpeted wheelhouse and bulkhead return"]
        liner.modifiers["Production panel thickness"].thickness=.010
        result["dashboard_sections"]=fix_wagon_trim(scene,group)
    elif slug=="hindustan-ambassador":
        label="Ambassador | close-fitting textured driver heel mat"
        stock=stock_tree(scene,("blinn1.004",))
        outline=[(.395,-.545),(.600,-.545),(.618,-.523),(.618,-.272),
                 (.590,-.229),(.396,-.229),(.371,-.254),(.371,-.519)]
        boundary=[(x,y,floor_at(stock,x,y,.257)+.0018) for x,y in outline]
        mesh_panel(label,boundary,[tuple(range(8))],group,look["liner"][0],depth=.0054,radius=.0025)
        for i in range(9):
            x=.391+i*.024
            z=floor_at(stock,x,-.384,.257)+.0054
            box(f"Ambassador | heel mat rib {i+1}",(x,-.384,z),(.0033,.277,.0015),
                look["tread"][0],group,.00054)
        result["heel_mat_shell_thickness_mm"]=5.4
    elif slug=="tata-ace-gold":
        liner=scene.objects["Ace Gold | fitted front cabin bulkhead and wheelhouse liner"]
        floor=stock_tree(scene,("Gold_InteriorRubberAndCarpet",))
        for vertex in liner.data.vertices:
            if vertex.co.z<.467:
                vertex.co.x=1.742
                vertex.co.y=max(-.640,vertex.co.y)
                vertex.co.z=floor_at(floor,vertex.co.x,vertex.co.y,.461)-.002
                continue
            factor=max(0,1-abs(vertex.co.z-.465)/.112)
            vertex.co.x+=.046*factor
        liner.modifiers["Production panel thickness"].thickness=.009
        result["heel_return_floor_contact_mm"]=2
    return result


def stage(slug):
    src=previous_folder(slug)
    folder=ROOT/slug
    folder.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(src/"Pedals.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    group=scene.collection.children.get("Fitted driver foot controls") or scene.collection.children.get("Driver foot controls")
    if group is None:
        raise RuntimeError(f"No workshop controls collection in {slug}.")
    mats=materials(slug,folder/"CabinMaps")
    result=prepare_static(slug,scene,group,mats)
    bpy.context.view_layer.update()
    treated={}
    for obj in group.objects:
        if obj.type!="MESH" or obj.name.startswith("WagonR | fixed right dashboard side trim"):
            continue
        mat=local_finish(obj,mats)
        apply_finish(obj,mat)
        treated[mat[0].name]=treated.get(mat[0].name,0)+1
    export(folder,scene,group)
    result.update({"source":str(src/"Pedals.blend"),"source_sha256":car_workshop.digest(src/"Pedals.blend"),
                   "output_sha256":car_workshop.digest(folder/"Pedals.glb"),"material_use":treated})
    (folder/"finish-receipt.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(f"FINISHED {slug} {result}",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=MODELS)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in MODELS:
        if args.model in (None,model):
            stage(model)
