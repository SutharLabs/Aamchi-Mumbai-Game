"""Verify motion in Blender, make pivot-local optional rims, and capture the operating poses."""
from __future__ import annotations

import argparse
import json
from math import cos,radians,sin,tau
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
import car_workshop as studio_tools

MODELS={"ertiga-tour-m":(.1905,.178), "wagonr-taxi":(.1651,.155)}

def material(name, rgb, roughness, metal):
    value=bpy.data.materials.new(name)
    value.use_nodes=True
    p=value.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value=(*rgb,1)
    p.inputs["Roughness"].default_value=roughness
    p.inputs["Metallic"].default_value=metal
    return value

def mesh_object(name,points,faces,finish):
    data=bpy.data.meshes.new(name)
    data.from_pydata(points,[],faces)
    data.update()
    data.materials.append(finish)
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    return obj

def lathe(name,profile,finish,steps=72):
    points=[(r*cos(k*tau/steps),y,r*sin(k*tau/steps)) for r,y in profile for k in range(steps)]
    faces=[]
    for row in range(len(profile)-1):
        start=row*steps
        faces.extend((start+i,start+(i+1)%steps,start+steps+(i+1)%steps,start+steps+i)
                     for i in range(steps))
    obj=mesh_object(name,points,faces,finish)
    for poly in obj.data.polygons:
        poly.use_smooth=True
    return obj

def rim_variant(folder,radius,width,label,spokes):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    silver=material("Satin silver rim",(.48,.50,.52),.31,.63)
    dark=material("Graphite recessed bolt plate",(.076,.078,.083),.48,.44)
    half=width*.438
    components=[
        lathe("Rim barrel and tyre bead ledges",[
            (radius-.026,-half),(radius-.014,-half-.004),(radius-.004,-half-.005),
            (radius+.003,-half+.004),(radius+.003,-half+.009),(radius-.010,-half+.015),
            (radius-.014,half-.011),(radius-.003,half-.008),(radius+.003,half),
            (radius+.001,half+.005),(radius-.018,half+.005),(radius-.026,half+.008),
            (radius-.026,-half)],silver),
        lathe("Centre cap and wheel nut bed",[(.001,-half+.028),(.052,-half+.028),(.057,-half+.034),
            (.058,-half+.056),(.045,-half+.061),(.001,-half+.061)],dark),
    ]
    for count in range(spokes):
        angle=count*tau/spokes
        profile=[(.046,-.018,-half+.037),(.073,-.022,-half+.035),
                 (radius-.020,-.019,-half+.031),(radius-.017,.015,-half+.036),
                 (.079,.021,-half+.043),(.046,.021,-half+.043)]
        vertices=[]
        for rise in (0,.013):
            vertices.extend((r*cos(angle)-t*sin(angle),y+rise,r*sin(angle)+t*cos(angle))
                            for r,t,y in profile)
        faces=[tuple(range(6)),tuple(range(11,5,-1))]
        faces.extend((i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6))
        obj=mesh_object(f"Machined spoke {count+1}",vertices,faces,silver)
        bevel=obj.modifiers.new("Rolled spoke edge","BEVEL")
        bevel.width=.003
        bevel.segments=3
        components.append(obj)
    for obj in bpy.context.scene.objects:
        obj.select_set(True)
    output=folder/f"{label}.glb"
    bpy.ops.export_scene.gltf(filepath=str(output),export_format="GLB",export_apply=True,use_selection=True)
    return {"glb":output.name,"bead_diameter_mm":round(radius*2000,1),
            "rim_nominal_inches":round(radius*2/.0254),
            "geometry_spokes":spokes,"axle_blender":[0,1,0],"face_direction_blender":[0,-1,0],
            "kind":"Optional workshop model. The assembly keeps its prior default wheels."}

def measure_pose(folder, model):
    bpy.ops.wm.open_mainfile(filepath=str(folder/"Mechanisms.blend"),load_ui=False)
    scene=bpy.context.scene
    src=json.loads((folder/"mechanisms.json").read_text())
    names=[name for name in src["mechanical_parts"]]
    expected={"DoorFrontLeft":44,"DoorFrontRight":44,"DoorRearLeft":44,"DoorRearRight":44,
              "GearLever":111,"Handbrake":162,"SteeringWheel":97,
              "WheelFrontLeft":137,"WheelFrontRight":137,"WheelRearLeft":137,"WheelRearRight":137,
              "WiperFrontLeft":101,"WiperFrontRight":101}
    scene.frame_set(1)
    parked={name:scene.objects[name].rotation_quaternion.copy() for name in expected}
    pivots={name:scene.objects[name].matrix_world.translation.copy() for name in expected}
    def top_of_blade(obj):
        return max((mesh.matrix_world @ vertex.co).z for mesh in obj.children for vertex in mesh.data.vertices)
    blade_heights={name:top_of_blade(scene.objects[name]) for name in expected if name.startswith("Wiper")}
    rows={}
    for name,frame in expected.items():
        obj=scene.objects[name]
        if not any(piece.type=="MESH" for piece in obj.children):
            raise ValueError(f"{model} {name} has no attached mesh")
        scene.frame_set(frame)
        displacement=(pivots[name]-obj.matrix_world.translation).length
        angle=abs(obj.rotation_quaternion.rotation_difference(parked[name]).angle)
        angle=min(angle,tau-angle)
        if angle < radians(5) or displacement > .001:
            raise ValueError(f"{model} {name} motion failed at frame {frame}, pivot translated {displacement}")
        rows[name]={"frame":frame,"rotation_degrees":round(angle*180/3.141592653589793,2),
                    "anchor_translation_mm":round(displacement*1000,5),
                    "segments":len(obj.children)}
        if name.startswith("Wiper"):
            blade_rise=(top_of_blade(obj)-blade_heights[name])*1000
            if blade_rise<125:
                raise ValueError(f"{model} {name} moved away from the windshield, blade rise {blade_rise} mm")
            rows[name]["blade_top_rise_mm"]=round(blade_rise,1)
    (folder/"motion-verification.json").write_text(json.dumps(rows,indent=2)+"\n",encoding="utf-8")
    return scene

def render_proof(folder,model,shot=None):
    scene=measure_pose(folder,model)
    scene.frame_set(1)
    parts=[obj for obj in scene.objects if obj.type=="MESH"]
    low,high=studio_tools.measure(parts)
    camera,_=studio_tools.studio(scene,low,high)
    mass=high.x-low.x
    scene.render.threads_mode="FIXED"
    scene.render.threads=2
    scene.cycles.samples=7
    scene.render.resolution_x=730
    scene.render.resolution_y=475
    camera.data.clip_start=.016
    positions=(
        ("doors-parked",1,(mass*.86,-mass*1.38,2.15),(.12,0,.77),52),
        ("doors-open",44,(mass*.86,-mass*1.38,2.15),(.12,0,.77),52),
        ("wipers-at-end",101,(mass*.80,-mass*.045,1.76),(.72,0,1.3),43),
    )
    for title,frame,location,target,lens in positions:
        if shot and title!=shot:
            continue
        scene.frame_set(frame)
        camera.location=location
        camera.data.lens=lens
        studio_tools.aim(camera,target)
        scene.render.filepath=str(folder/(title+".png"))
        bpy.ops.render.render(write_still=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=MODELS)
    parser.add_argument("--render",action="store_true")
    parser.add_argument("--shot",choices=("doors-parked","doors-open","wipers-at-end"))
    config=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model,(r,w) in MODELS.items():
        if config.model not in (None,model):
            continue
        target=ROOT/model
        if config.render:
            render_proof(target,model,config.shot)
        else:
            measure_pose(target,model)
            out=target/"rim-options"
            out.mkdir(exist_ok=True)
            metadata=[rim_variant(out,r,w,"FiveSpokeRim",5),rim_variant(out,r,w,"EightSpokeRim",8)]
            (out/"rims.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")
