"""Fit the Maruti controls inside the right-hand-drive cabin and retain the stock rig."""
from __future__ import annotations

import argparse
import json
from math import radians, degrees
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_pedals import (CARS, MODELS, box, cylinder, fixed_hardware, material, pedal_finish,
                          remove_original_pedals)
import car_workshop

ROOT = Path(__file__).resolve().parent / "reference-fitment"
GROUP = "Fitted driver foot controls"

# RHD vehicle coordinates: forward +X, right -Y. These are model fitting points in metres.
# Each control lists the hinge, pad center, footprint width/height, rake, and demo travel.
FITMENT = {
    "ertiga-tour-m": {
        "controls": (
            ("Clutch", (.938,-.265,.868), (.847,-.268,.501), .057,.051,25,11),
            ("Brake", (.949,-.373,.857), (.844,-.373,.486), .063,.052,24,8),
            ("Accelerator", (.945,-.493,.725), (.864,-.484,.449), .038,.090,27,10),
        ),
        "floor": .356, "dash_line": .843, "liner_x": .952,
        "rest": (.903,-.169,.441), "rest_size": (.019,.062,.145), "heel_cam": (.345,-.751,.591),
    },
    "wagonr-taxi": {
        "controls": (
            ("Clutch", (.818,-.229,.906), (.712,-.226,.688), .061,.050,26,16),
            ("Brake", (.808,-.355,.901), (.705,-.355,.679), .061,.050,25,13),
            ("Accelerator", (.825,-.480,.829), (.746,-.481,.646), .040,.089,19,12),
        ),
        "floor": .568, "dash_line": .864, "liner_x": .885,
        "rest": (.835,-.138,.639), "rest_size": (.021,.061,.139), "heel_cam": (.290,-.755,.780),
    },
}
PEAK = {"Clutch": 25, "Brake": 53, "Accelerator": 76}
KEYS = (1, 10, 25, 37, 53, 66, 76, 89, 175)


def mesh_panel(name, points, surfaces, group, finish, depth=.012, radius=.004):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], surfaces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    data.materials.append(finish)
    solid = obj.modifiers.new("Production panel thickness", "SOLIDIFY")
    solid.thickness = depth
    solid.offset = 0
    curved = obj.modifiers.new("Soft folded edges", "BEVEL")
    curved.width, curved.segments = radius, 3
    balance = obj.modifiers.new("Panel normal balance", "WEIGHTED_NORMAL")
    balance.keep_sharp = True
    return obj


def section_panel(name, columns, group, finish, *, depth=.012, radius=.004):
    n = len(columns[0])
    return mesh_panel(name, [node for col in columns for node in col],
        [(i*n+j,(i+1)*n+j,(i+1)*n+j+1,i*n+j+1) for i in range(len(columns)-1) for j in range(n-1)],
        group, finish, depth, radius)


def trim_footwell(slug, group, liner, dash, rubber):
    ertiga = slug == "ertiga-tour-m"
    if ertiga:
        ys = (-.646,-.550,-.486,-.381,-.270,-.170,-.112)
        columns = [
            [(.629 + .028*abs(y+.365),y,.896),(.676,y,.847+.022*abs(y+.365)),
             (.727,y,.770+.053*abs(y+.365)),(.811,y,.790+.044*abs(y+.365)),
             (.880,y,.853),(.929,y,.884)]
            for y in ys
        ]
        section_panel("Ertiga | radiused steering knee-panel lower return", columns, group, dash, depth=.011)
        columns = [
            [(.930 + (y+.36)**2*.12,y,.343),(.964,y,.392),(.984,y,.590),(.989,y,.824)]
            for y in (-.639,-.524,-.399,-.268,-.134)
        ]
        section_panel("Ertiga | fitted cabin side of bulkhead silencer", columns, group, liner, depth=.008)
    else:
        ys=(-.643,-.559,-.484,-.354,-.227,-.138,-.090)
        columns=[
            [(.574+.022*abs(y+.34),y,.942),(.617,y,.901+.011*abs(y+.34)),
             (.686,y,.869+.018*abs(y+.34)),(.751,y,.862+.031*abs(y+.34)),
             (.786,y,.888),(.815,y,.926)]
            for y in ys
        ]
        section_panel("WagonR | shaped lower steering and fuse closeout", columns, group, dash, depth=.013)
        columns=[]
        for y in ys:
            edge = max(0,abs(y+.352)-.16)
            inset = edge*.28
            columns.append([(.891-inset,y,.547),(.901-inset,y,.589),(.885-inset,y,.713),
                            (.856-inset*.48,y,.826),(.832-inset*.37,y,.907),(.810-inset*.17,y,.948)])
        section_panel("WagonR | carpeted wheelhouse and bulkhead return",columns,group,liner,depth=.016)
    floor = FITMENT[slug]["floor"]
    place = Vector(FITMENT[slug]["rest"])
    depth,width,height=FITMENT[slug]["rest_size"]
    pitch=Quaternion((0,1,0),radians(34 if ertiga else 32))
    anchor = box("Driver | fitted left footrest structure",
                 place+pitch@Vector((.018,0,-.011)),(.050,width+.013,height-.011),
                 liner,group,.006)
    foot = box("Driver | tapered left footrest cap",place,(depth,width,height),rubber,group,.004)
    for obj in (anchor,foot):
        obj.rotation_mode,obj.rotation_quaternion = "QUATERNION",pitch
    box("Driver | footrest mounting heel",
        (place.x-.027,place.y,floor+.012),(.060,width*.92,.029),liner,group,.005)
    for rib in range(9):
        location=place+pitch@Vector((-depth/2-.001,0,(rib-4)*height*.085))
        tread=box(f"Driver | footrest tread {rib+1}",location,(.003,width*.80,.004),
                  rubber,group,.0009)
        tread.rotation_mode,tread.rotation_quaternion="QUATERNION",pitch


def bent_arm(brand, name, pivot, pad, group, finish):
    delta=pad-pivot
    # Offset changes at the crank and through the footplate, with separate clutch, brake,
    # and molded sensor-arm routes. The dark coating leaves only the lower link visible.
    if name == "Clutch":
        profile=((0,0,.011),(-.004,.004,-.023),(-.020,.012,delta.z*.34),
                 (-.039,.014,delta.z*.55),(delta.x*.60,.005,delta.z*.78),
                 (delta.x+.007,delta.y,delta.z))
        sizes=(.011,.0055)
    elif name == "Brake":
        profile=((0,0,.012),(-.010,-.005,-.025),(-.040,-.011,delta.z*.30),
                 (-.059,-.007,delta.z*.52),(delta.x*.66,-.002,delta.z*.79),
                 (delta.x+.007,delta.y,delta.z))
        sizes=(.014,.0058)
    else:
        profile=((0,0,.010),(.007,-.001,-.021),(.012,-.007,delta.z*.31),
                 (-.011,-.006,delta.z*.58),(delta.x*.65,delta.y,delta.z*.80),
                 (delta.x+.005,delta.y,delta.z))
        sizes=(.009,.0068) if brand == "Ertiga" else (.0105,.0072)
    points=[]
    for idx, raw in enumerate(profile):
        tangent=(Vector(profile[min(idx+1,len(profile)-1)])-Vector(profile[max(0,idx-1)])).normalized()
        depth=Vector((-tangent.z,0,tangent.x))*sizes[1]
        width=Vector((0,sizes[0]*(1 - idx*.043),0))
        points.extend(tuple(pivot+Vector(raw)+a*depth+b*width) for a,b in ((1,1),(-1,1),(-1,-1),(1,-1)))
    n=len(profile)
    faces=[(3,2,1,0)]
    for segment in range(n-1):
        for edge in range(4):
            faces.append((segment*4+edge,segment*4+(edge+1)%4,
                          (segment+1)*4+(edge+1)%4,(segment+1)*4+edge))
    faces.append(tuple(range(4*(n-1),4*n)))
    mesh=bpy.data.meshes.new(name+" lower reach arm")
    mesh.from_pydata(points,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(brand+" | "+name+" formed lever",mesh)
    group.objects.link(obj)
    mesh.materials.append(finish)
    edge=obj.modifiers.new("Formed edges","BEVEL")
    edge.width,edge.segments=.0032,4
    obj.modifiers.new("Balanced edge normals","WEIGHTED_NORMAL")
    return obj


def pedal_face(brand, name, pivot, pad, width, height, rake, group, finish, press):
    steel,zinc,rubber,grip=finish
    control=bpy.data.objects.new(name+"Pedal",None)
    group.objects.link(control)
    control.location,control.rotation_mode=pivot,"QUATERNION"
    control.empty_display_size=.021
    control["vehicle_local_axis"]="Y"
    control["pedal_travel_degrees"]=press
    direction=Quaternion((0,1,0),radians(rake))
    backing=box(name+" | slotted steel pad back",pad+direction@Vector((.007,0,0)),
                (.005,width*.90,height*.92),steel,group,.0022)
    if name == "Accelerator":
        size=((-.50,-.47),(.50,-.47),(.435,.04),(.32,.456),(-.42,.488),(-.50,.332))
    elif brand == "Ertiga" and name == "Clutch":
        size=((-0.49,-.43),(.44,-.48),(.50,.35),(.40,.49),(-.47,.49))
    else:
        size=((-0.48,-.43),(.49,-.46),(.47,.45),(-.46,.48))
    contour=[tuple(pad+direction@Vector((0, y*width, z*height))) for y,z in size]
    face=mesh_panel(name+" | tapered molded rubber contact face",contour,[tuple(range(len(contour)))],
                    group,rubber,.012,.004)
    pieces=[face,backing,bent_arm(brand,name,pivot,pad,group,steel)]
    backing.rotation_mode,backing.rotation_quaternion="QUATERNION",direction
    rows=8 if name=="Accelerator" else 6 if brand=="Ertiga" else 5
    for r in range(rows):
        z=(r/(rows-1)-.5)*height*.74
        stripe=width*(.76-.10*(r/(rows-1))) if name=="Accelerator" else width*.78
        place=pad+direction@Vector((-.0066,0,z))
        tread=box(f"{name} | rubber grip {r+1}",place,(.0025,stripe,.0036 if name=="Accelerator" else .0045),
                  grip,group,.00105)
        tread.rotation_mode,tread.rotation_quaternion="QUATERNION",direction
        pieces.append(tread)
    sleeve=cylinder(name+" | moving shaft liner",pivot-Vector((0,.010,0)),pivot+Vector((0,.010,0)),
                    .010,zinc,group,18)
    pieces.append(sleeve)
    bpy.context.view_layer.update()
    for piece in pieces:
        rest=piece.matrix_world.copy()
        piece.parent=control
        piece.matrix_world=rest
    for frame in KEYS:
        angle=-press if frame==PEAK[name] else 0
        control.rotation_quaternion=Quaternion((0,1,0),radians(angle))
        control.keyframe_insert(data_path="rotation_quaternion",frame=frame)
    return control,face


def pivot_mount(brand, name, pivot, group, finish):
    steel,zinc,rubber,_=finish
    x,y,z=pivot
    if name=="Accelerator":
        case=box(brand+" | accelerator position sensor housing",(x+.020,y+.007,z+.007),
                 (.044,.050,.065),steel,group,.006)
        cylinder("Accelerator | captive shaft", (x,y-.019,z),(x,y+.033,z),.006,zinc,group,18)
        harness=box(brand+" | accelerator connector", (x+.025,y+.008,z+.046),
                    (.028,.031,.024),rubber,group,.003)
        for offset in (-.021,.021):
            cylinder("Accelerator | housing stud", (x+.038,y+offset,z+.012),
                     (x+.053,y+offset,z+.012),.004,zinc,group,6)
        return
    fixed_hardware(name,pivot,(x+.036,z+.014),finish,group)


def probe_fitment(scene, slug, parts):
    data=FITMENT[slug]
    floor=data["floor"]
    minima={name:{"floor_mm":1000.0,"bulkhead_mm":1000.0} for name in parts}
    clear_side=1000.0
    states={}
    for frame in (*range(1,90),175):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        sample={}
        ranges=[]
        for name,(joint,pad) in parts.items():
            at=[pad.matrix_world @ v.co for v in pad.data.vertices]
            ranges.append((min(v.y for v in at),max(v.y for v in at)))
            def front(z):
                if slug=="ertiga-tour-m":
                    return min(.953,.93+max(0,z-.343)*.49)
                return .902-.27*max(0,z-.589)-.008
            minima[name]["floor_mm"]=min(minima[name]["floor_mm"],(min(p.z for p in at)-floor-.006)*1000)
            minima[name]["bulkhead_mm"]=min(minima[name]["bulkhead_mm"],min(front(p.z)-p.x for p in at)*1000)
            center=sum(at,Vector())/len(at)
            sample[name]={"axis_m":list(joint.matrix_world.translation),"pad_m":list(center),
                          "rotation_deg":round(degrees(joint.rotation_quaternion.angle),3)}
        clear_side=min(clear_side,*((ranges[i][0]-ranges[i+1][1])*1000 for i in range(len(ranges)-1)))
        if frame in (1,25,53,76,175):
            states[frame]=sample
    for name,peak in PEAK.items():
        if states[peak][name]["pad_m"][0]-states[1][name]["pad_m"][0]<.028:
            raise ValueError(f"{slug} {name} does not travel far enough toward the toe board.")
        if any(states[peak][other]!=states[1][other] for other in parts if name!=other):
            raise ValueError(f"{slug} {name} moved an adjacent pedal.")
        if states[peak][name]["axis_m"]!=states[1][name]["axis_m"] or states[1][name]!=states[175][name]:
            raise ValueError(f"{slug} {name} does not retain its pivot or return to rest.")
    if clear_side<22 or min(x for g in minima.values() for x in g.values())<7:
        raise ValueError(f"{slug} pedal interference: side spacing {clear_side}, other clearances {minima}.")
    scene.frame_set(1)
    return minima,round(clear_side,2),states


def export(folder, scene, group):
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Pedals.blend"),compress=True)
    for obj in scene.objects:
        obj.select_set(obj.type in {"MESH","EMPTY"})
    options={"export_format":"GLB","use_selection":True,"export_apply":True,"export_animations":True,
             "export_animation_mode":"SCENE"}
    bpy.ops.export_scene.gltf(filepath=str(folder/"Pedals.glb"),**options)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in group.objects:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(folder/"PedalParts.glb"),**options)


def run(slug):
    source=CARS/"seat-mounts-ertiga-wagonr"/slug/"SeatMounts.blend"
    folder=ROOT/slug
    folder.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    old=remove_original_pedals(scene,slug)
    group=bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    steel=material("Pedal arm black e-coat",(.031,.035,.040),.58,.52)
    zinc=material("Passivated pedal shaft",(.185,.201,.210),.62,.40)
    grip=material("Rubber traction ribs",(.027,.030,.032),0.0,.78)
    pad=pedal_finish()
    liner=material("Pressed dark felt footwell liner",(.022,.024,.027),0.0,.92)
    dash=material("Cabin dark pebble-grain knee trim",(.054,.061,.070),0.0,.75)
    trim_footwell(slug,group,liner,dash,grip)
    brand="Ertiga" if slug=="ertiga-tour-m" else "WagonR"
    parts={}
    for name,hinge,face,width,height,rake,press in FITMENT[slug]["controls"]:
        pivot,pad_center=Vector(hinge),Vector(face)
        details=(steel,zinc,pad,grip)
        parts[name]=pedal_face(brand,name,pivot,pad_center,width,height,rake,group,details,press)
        pivot_mount(brand,name,pivot,group,details)
    gaps,lateral,poses=probe_fitment(scene,slug,parts)
    export(folder,scene,group)
    result={"source":str(source),"source_sha256":car_workshop.digest(source),
            "glb_sha256":car_workshop.digest(folder/"Pedals.glb"),
            "removed_legacy_triangles":old,"minimum_pad_clearances":gaps,
            "minimum_adjacent_pad_spacing_mm":lateral,"poses":poses}
    (folder/"fitment-receipt.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(f"FITTED {slug} {lateral=} {gaps=}",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",choices=MODELS)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    for model in MODELS:
        if args.model in (None,model):
            run(model)
