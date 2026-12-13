"""Build a reference-led 2020 Indian Honda Activa 6G DLX and its motion proof."""

import argparse
import json
from math import cos, degrees, radians, sin, tan, tau
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_mumbai_premier_padmini_taxi_v2 as common
from honda_activa_6g_cockpit_paint import paint_cluster
from honda_activa_6g_geometry import build, build_front_mudguard
from honda_activa_6g_paint import atlas_materials, panel_uv
from mumbai_street_vehicles import Vehicle, point, curve
from padmini_taxi_surfaces import _material


OUT = Path(__file__).resolve().parents[2] / "assets/generated/mumbai-honda-activa-6g"
NAME = "MumbaiHondaActiva6G"
COLLECTION = "Mumbai Honda Activa 6G · rigged model"
EDITABLE = "Activa 6G · individually editable parts"
FRONT, REAR = (.630,0,.2334),(-.630,0,.217)
CASTER = radians(27.5)
TRAIL = .072
NECK_HEIGHT = .875
STEERING_AXIS = (-sin(CASTER),0,cos(CASTER))
SEAT_HINGE = (.006,0,.705)


def axis_x(z):
    return FRONT[0]+TRAIL-z*tan(CASTER)


def texture_materials(v, directory):
    atlas_materials(v, directory)
    paint_cluster(v, directory)
    v.finish["plate"]=_material("White private registration plate",(218,215,199),.53)


def close_fairing_panels(v):
    for panel in v.parts:
        if panel.type!="MESH" or any(mod.type=="SOLIDIFY" for mod in panel.modifiers):
            continue
        mesh=bmesh.new()
        mesh.from_mesh(panel.data)
        has_boundary=any(edge.is_boundary for edge in mesh.edges)
        mesh.free()
        if has_boundary:
            sheet=panel.modifiers.new("Physical panel sheet thickness","SOLIDIFY")
            sheet.thickness=.0025


def annular_profile(v, name, center, profile, finish, segments=64):
    x,y,z=center
    vertices=[(x+radius*cos(i*tau/segments),y+offset,z+radius*sin(i*tau/segments))
              for offset,radius in profile for i in range(segments)]
    faces=[]
    for band in range(len(profile)):
        nxt=(band+1)%len(profile)
        for i in range(segments):
            j=(i+1)%segments
            faces.append((band*segments+i,band*segments+j,nxt*segments+j,nxt*segments+i))
    return v.mesh(name,vertices,faces,finish,smooth=True)


def wheel(v, label, center, front):
    v.group=label
    x,_,z=center
    rim=.1524 if front else .127
    width=.045
    profile=[(-width,rim*1.03),(-width,rim+.018),(-.043,rim+.049),(-.036,z-.014),
             (-.025,z-.003),(-.016,z),(-.008,z-.0023),(0,z),(.008,z-.0023),(.016,z),
             (.025,z-.003),(.036,z-.014),(.043,rim+.049),(width,rim+.018),(width,rim*1.03),
             (.032,rim-.004),(-.032,rim-.004)]
    annular_profile(v,"Rounded scooter tire with a sealed bead and open center",center,profile,"tire")
    annular_profile(v,"Pressed steel rim barrel",center,
                    [(-.036,rim),(-.026,rim*.985),(.026,rim*.985),(.036,rim),
                     (.036,rim-.007),(-.036,rim-.007)],"steel",segments=60)
    # Pressed wheel centres use an actual open slot in each aperture, then a rolled edge.
    for side in (-1,1):
        face=[]
        sections=60
        for band, radius in enumerate((.057, rim*.51, rim*.59, rim*.685, rim*.76, rim-.007, rim)):
            y=side*(.030+(.004 if band<5 else 0))
            round_end = .78 if band in (2, 4) else 1.
            angles = [((i//10)*10 + 4 + (i%10-4)*round_end if i%10 in (2, 3, 4, 5, 6)
                       else i) * tau/sections for i in range(sections)]
            face.append([(x+radius*cos(angle),y,z+radius*sin(angle)) for angle in angles])
        quads=[]
        for ring in range(len(face)-1):
            for i in range(sections):
                if ring in (2, 3) and i%10 in (2, 3, 4, 5):
                    continue
                j=(i+1)%sections
                quads.append((ring*sections+i,ring*sections+j,(ring+1)*sections+j,(ring+1)*sections+i))
        # Dark aperture backing is inside the barrel, behind the raised disc.
        v.ring("Dark wheel pocket behind the pierced face",(x,side*.020,z),[(-.002,rim-.016),(.002,rim-.016)],
               "trim",segments=48)
        obj=v.mesh("Stamped and pierced wheel disc",[p for row in face for p in row],quads,"steel",smooth=True)
        mod=obj.modifiers.new("Steel wheel sheet thickness","SOLIDIFY")
        mod.thickness=.003
        y=side*.038
        annular_profile(v,"Rolled rim flange",(x,y,z),
                        [(-.003,rim-.003),(.003,rim-.003),(.004,rim-.008),(-.003,rim-.008)],
                        "steel",segments=60)
        v.ring("Brake drum hub",(x,side*.042,z),[(-.013,.057),(.013,.057)],"steel",segments=48)
        for i in range(3):
            a=i*tau/3+.22
            v.ring("Hub retaining hex head",(x+.034*cos(a),side*.056,z+.034*sin(a)),[(-.003,.006),(.003,.006)],
                   "steel",segments=6)
    for i in range(30):
        a=i*tau/30
        # Shallow diagonal sipes are part of the rotating tire.
        for side in (-1,1):
            points=[(x+r*cos(a+skew),side*y,z+r*sin(a+skew))
                    for r,y,skew in ((z-.0015,.007,0),(z-.0014,.017,.022),(z-.0045,.028,.052))]
            v.tube("Directional molded tread sipe",points,"trim",.0007,smooth=False)


def running_gear(v):
    v.group="Body"
    v.tube("Fixed steering head tube",[(axis_x(.715),0,.715),(axis_x(.918),0,.918)],"steel",.026)
    v.box("Rear air-cooled engine casting",(-.444,0,.296),(.275,.257,.119),"steel",.031)
    for i in range(6):
        v.box("Cylinder cooling fin",(-.281-i*.017,0,.317),(.007,.141,.064),"steel",.002)
    outline=curve([(-.795,-.146,.233),(-.772,-.146,.295),(-.698,-.146,.326),(-.525,-.146,.336),
                   (-.388,-.146,.352),(-.338,-.146,.320),(-.350,-.146,.246),(-.425,-.146,.211),
                   (-.675,-.146,.200),(-.760,-.146,.211)], 2)
    center=(-.548,-.179,.275)
    rings=[outline, [(center[0]+.966*(x-center[0]),-.180,center[2]+.943*(z-center[2])) for x,_,z in outline],
           [(center[0]+.89*(x-center[0]),-.188,center[2]+.84*(z-center[2])) for x,_,z in outline]]
    count=len(outline)
    faces=[tuple(reversed(range(count)))]
    for row in range(2):
        faces.extend((row*count+i,row*count+(i+1)%count,(row+1)*count+(i+1)%count,(row+1)*count+i)
                     for i in range(count))
    faces.append(tuple(range(count*2,count*3)))
    v.mesh("Transmission | left cast CVT stepped cover", [point for row in rings for point in row], faces,
           "cast_aluminium", smooth=True)
    v.tube("Transmission | CVT joint at crankcase",outline,"trim",.0022,closed=True)
    for x,z in ((-.754,.245),(-.692,.308),(-.522,.320),(-.376,.307),(-.386,.244),(-.567,.222),(-.677,.216)):
        v.ring("Transmission | recessed perimeter fastener",(x,-.188,z),[(-.003,.0044),(.003,.0044)],"steel",segments=6)
    v.tube("Period driver's side exhaust header",[(-.299,.094,.310),(-.375,.154,.233),(-.676,.180,.229)],"steel",.019)
    v.box("Exhaust | right black stamped muffler",(-.591,.177,.248),(.369,.078,.099),"black_satin",.026,tilt=.12)
    guard=curve([(-.771,.203,.283),(-.735,.209,.295),(-.423,.207,.265),(-.399,.201,.231),
                 (-.459,.213,.192),(-.688,.213,.207),(-.749,.209,.224)], 2)
    shield=v.panel("Exhaust | molded heat guard",guard,"plastic",smooth=False)
    shell=shield.modifiers.new("Heat guard molded thickness","SOLIDIFY")
    shell.thickness=.010
    for x,z in ((-.716,.246),(-.613,.238),(-.460,.224)):
        v.ring("Exhaust | heat guard button-head bolt",(x,.220,z),[(-.003,.0046),(.003,.0046)],"steel",segments=8)
    v.tube("Exhaust | inset tailpipe outlet",[(-.741,.178,.250),(-.792,.177,.261)],"black_satin",.014,smooth=False)
    v.box("Intake | rectangular airbox molded cover",(-.475,.137,.332),(.196,.095,.094),"plastic",.016,tilt=-.10)
    for index in range(5):
        v.box("Intake | ribbed service cap",(-.387-index*.010,.185,.319),(.003,.008,.053),"trim",.001)
    start,end=Vector((-.695,-.104,.271)),Vector((-.536,-.113,.559))
    tangent=(end-start).normalized()
    across=tangent.cross(Vector((0,1,0)))
    v.tube("Rear shock damper body",[tuple(start),tuple(start+(end-start)*.50)],"steel",.019)
    v.tube("Rear shock piston rod",[tuple(start+(end-start)*.35),tuple(end)],"chrome",.008)
    helix=[]
    for i in range(104):
        t=i/103
        p=start+(end-start)*(.13+.73*t)
        turn=t*tau*6
        point_on_spring=p+.020*(across*cos(turn)+Vector((0,1,0))*sin(turn))
        helix.append(tuple(point_on_spring))
    v.tube("Rear hydraulic shock coil",helix,"black_satin",.0045,smooth=False)
    for y in (-.122,.122):
        v.tube("Stowed center stand frame",[(-.297,y,.249),(-.348,y,.192),(-.422,y,.183)],"steel",.011,smooth=False)
    v.tube("Stowed center stand foot bar",[(-.422,-.121,.183),(-.422,.121,.183)],"steel",.011,smooth=False)

    v.group="Steer"
    v.tube("Steering shaft into handlebar",[(axis_x(.839),0,.839),(axis_x(.976),0,.976),
                                            (.238,0,1.002),(.304,0,1.015)],"black_satin",.016)
    v.box("Slim steering yoke above fork stanchions",(axis_x(.759),0,.759),(.061,.167,.032),"black_satin",.014,tilt=-.30)
    for side in (-1,1):
        y=side*.069
        v.tube("Fork chrome sliding stanchion",[(axis_x(.758),y,.758),(axis_x(.385),y,.385)],"chrome",.013)
        v.tube("Fork painted lower slider casting",[(axis_x(.469),y,.469),(axis_x(.268),y,.268)],"steel",.023)
        v.tube("Fork cast offset leading axle foot",[(axis_x(.299),y,.299),(.601,y,.248),(.630,y,.2334)],"steel",.022)
        v.ring("Front axle spindle bolt",(.630,side*.082,.2334),[(-.006,.012),(.006,.012)],"steel",segments=8)
        v.ring("Amber fork leg reflector",(axis_x(.423),side*.096,.423),[(-.003,.016),(.003,.016)],"orange",segments=18)
    v.tube("Front mechanical brake cable",[(.247,.105,1.008),(.370,.098,.772),(.453,.095,.549),(.589,.082,.282)],
           "trim",.0038)
    build_front_mudguard(v, FRONT)


def make_rig(collection):
    pivots={"Root":((0,0,0),None),"Body":((0,0,.31),"Root"),
            "Steer":((axis_x(NECK_HEIGHT),0,NECK_HEIGHT),"Body"),
            "FrontWheel":(FRONT,"Steer"),"RearWheel":(REAR,"Body"),
            "Seat":(SEAT_HINGE,"Body")}
    data=bpy.data.armatures.new("Activa mechanical axes")
    rig=bpy.data.objects.new("MumbaiHondaActiva6G_Rig",data)
    collection.objects.link(rig)
    common.select([rig])
    bpy.ops.object.mode_set(mode="EDIT")
    for name,(xyz,parent) in pivots.items():
        bone=data.edit_bones.new(name)
        bone.head=point(xyz)
        bone.tail=bone.head+Vector((0,.075,0))
        if parent:
            bone.parent=data.edit_bones[parent]
        bone.use_connect=False
    bpy.ops.object.mode_set(mode="OBJECT")
    data.display_type="STICK"
    for bone in rig.pose.bones:
        bone.rotation_mode="QUATERNION"
        bone.lock_scale=(True,True,True)
    return rig,pivots


def smoothstep(value):
    return value*value*(3-2*value)


def clip_ride(rig):
    bones=rig.pose.bones
    for frame in range(1,112):
        t=(frame-1)/110
        d=3.8*t**3*(10-15*t+6*t*t)
        common.move(bones["Root"],frame,location=(d,0,0))
        for key,rad in (("FrontWheel",FRONT[2]),("RearWheel",REAR[2])):
            common.move(bones[key],frame,axis=(0,1,0),angle=degrees(d/rad))
    return 111


def rotations(rig, bone, axis, keys):
    for first,last in zip(keys,keys[1:]):
        for frame in range(first[0],last[0]):
            t=smoothstep((frame-first[0])/(last[0]-first[0]))
            common.move(rig.pose.bones[bone],frame,axis=axis,angle=first[1]+(last[1]-first[1])*t)
    common.move(rig.pose.bones[bone],keys[-1][0],axis=axis,angle=keys[-1][1])
    return keys[-1][0]


def clip_steer(rig):
    return rotations(rig,"Steer",STEERING_AXIS,((1,0),(19,30),(28,30),(54,-30),(64,-30),(83,0),(90,0)))


def clip_seat(rig):
    return rotations(rig,"Seat",(0,1,0),((1,0),(25,57),(54,57),(80,0),(91,0)))


def component_group(obj):
    if obj.users_collection[0].name in {"FrontWheel", "RearWheel", "Seat"}:
        return obj.users_collection[0].name
    name = obj.name.casefold()
    if name.startswith("apron") or "front registration" in name or "front plate" in name:
        return "Front apron and knee shield"
    if any(word in name for word in ("handlebar", "mirror", "cockpit", "instrument", "speedometer")):
        return "Steering head and cockpit"
    if any(word in name for word in ("fork", "mudguard", "spindle bolt", "mechanical brake cable")):
        return "Fork and front mudguard"
    if name.startswith("floorboard"):
        return "Floorboard and sill"
    if any(word in name for word in ("tail", "fuel", "underseat", "pillion", "side cover", "rear lamp")):
        return "Rear body, lamp and storage"
    return "Chassis and running gear"


def editable_parts(scene):
    source = bpy.data.collections.new(EDITABLE)
    scene.collection.children.link(source)
    groups = {}

    def project_and_keep(obj, vehicle):
        panel_uv(obj, vehicle)
        name = component_group(obj)
        if name not in groups:
            groups[name] = bpy.data.collections.new(name + " · parts")
            source.children.link(groups[name])
        part = obj.copy()
        part.data = obj.data.copy()
        part.name = obj.name + " · editable"
        part["assembly"] = name
        part["rig_group"] = obj.users_collection[0].name
        groups[name].objects.link(part)

    return source, groups, project_and_keep


def proofs(scene, camera, output, source, delivery):
    out=output/"preview"
    out.mkdir(exist_ok=True)
    scene.render.resolution_x=960
    scene.render.resolution_y=700
    scene.cycles.samples=12
    for name,location,target,scale,frame in (
        ("01-hero",(3.7,3.0,1.95),(.01,0,.61),2.59,1),
        ("02-front",(6,0,.67),(0,0,.64),2.0,1),
        ("03-profile",(0,6,.66),(0,0,.63),2.18,1),
        ("04-rear",(-3.2,-2.4,1.63),(-.16,0,.63),2.54,1),
        ("05-steering",(2.97,2.25,1.41),(.26,0,.64),2.19,144),
        ("06-underseat",(-1.82,-2.72,2.19),(-.36,0,.67),1.87,250),
        ("07-headlamp-and-cowl",(3.6,-.35,1.35),(.35,0,1.048),.73,1),
        ("08-front-apron",(3.3,-1.12,1.04),(.44,0,.685),.77,1),
        ("09-mudguard-wheel-fork",(2.05,-1.55,.80),(.63,0,.32),.76,1),
        ("10-instrument-panel",(-1.0,-.27,2.26),(.29,0,1.034),.76,1),
        ("11-transmission",(-.77,2.0,.61),(-.55,0,.29),.91,1),
        ("12-exhaust-and-floorboard",(-.60,-2.30,.69),(-.30,0,.37),1.24,1),
        ("13-rear-lamp-and-fuel-lid",(-2.37,1.28,1.51),(-.73,0,.645),.86,1),
    ):
        scene.frame_set(frame)
        common.camera_at(camera,location,target,ortho=scale)
        scene.render.filepath=str(out/(name+".png"))
        bpy.ops.render.render(write_still=True)

    clearances = {"Steering head and cockpit": (0, 0, .38), "Front apron and knee shield": (.33, -.04, .08),
                  "Fork and front mudguard": (.16, 0, -.055), "FrontWheel": (.47, 0, -.06),
                  "Floorboard and sill": (0, -.21, -.05), "Rear body, lamp and storage": (-.18, .06, .10),
                  "Seat": (-.07, 0, .39), "RearWheel": (-.27, 0, -.09)}
    layer = bpy.context.view_layer.layer_collection.children
    ground = bpy.data.objects["Preview ground (excluded)"]
    saved = {}
    layer[delivery.name].exclude = True
    layer[source.name].exclude = False
    scene.frame_set(1)
    ground.location.z -= .12
    for obj in source.all_objects:
        saved[obj] = obj.location.copy()
        obj.location += Vector(clearances.get(obj["assembly"], (0, 0, 0)))
    common.camera_at(camera,(3.1,2.5,1.94),(-.03,0,.64),ortho=3.23)
    scene.render.filepath=str(out/"14-exploded-assembly.png")
    bpy.ops.render.render(write_still=True)
    for obj, original in saved.items():
        obj.location = original
    ground.location.z += .12
    layer[source.name].exclude = True
    layer[delivery.name].exclude = False


def main(output=OUT, *, render=True):
    output.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.length_unit="METERS"
    v=Vehicle((.13,.15,.16))
    texture_materials(v,output/"textures")
    build(v)
    close_fairing_panels(v)
    running_gear(v)
    wheel(v,"FrontWheel",FRONT,True)
    wheel(v,"RearWheel",REAR,False)
    delivery=bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(delivery)
    rig,pivots=make_rig(delivery)
    authoring, assemblies, project = editable_parts(scene)
    meshes,topology=common.compile_parts(v, delivery, rig, project_uv=project)
    bpy.context.view_layer.layer_collection.children[authoring.name].exclude = True
    tracks=common.actions(rig,scene,clips=(("Ride",clip_ride,1),("Steering",clip_steer,121),("Underseat",clip_seat,227)))
    common.select([rig,*meshes.values()])
    bpy.ops.export_scene.gltf(filepath=str(output/(NAME+".glb")),export_format="GLB",use_selection=True,
                              export_animations=True,export_animation_mode="NLA_TRACKS",export_anim_slide_to_zero=True)
    bpy.ops.export_scene.fbx(filepath=str(output/(NAME+".fbx")),use_selection=True,axis_forward="X",axis_up="Z",
                             apply_scale_options="FBX_SCALE_NONE",add_leaf_bones=False,
                             object_types={"ARMATURE","MESH"},bake_anim_use_nla_strips=True,
                             bake_anim_use_all_actions=False,bake_anim_simplify_factor=0)
    for obj in meshes.values():
        obj.data.calc_loop_triangles()
    receipt={"asset":OUT.name,"variant":"2020 Indian SCV110 II ID Activa 6G DLX, Matte Axis Grey Metallic",
             "units":"m","axes":{"forward":"+X","right":"-Y","up":"+Z"},
             "reference_dimensions_m":[1.833,.697,1.156],"wheelbase_m":1.260,
             "rolling_radius_m":{"FrontWheel":FRONT[2],"RearWheel":REAR[2]},"caster_deg":27.5,"trail_m":TRAIL,
             "steering_axis_blender":STEERING_AXIS,"triangles":sum(len(o.data.loop_triangles) for o in meshes.values()),
             "topology":topology,"pivots_blender_m":{n:list(point(p)) for n,(p,_) in pivots.items()},
             "editable_mesh_parts":{name:len(group.objects) for name,group in sorted(assemblies.items())},
             "paint_atlas":{"size_px":2048,"zones":16,"layer_channels":{"red":"shade","green":"polish","blue":"road dust"}},
             "parents":{n:parent for n,(_,parent) in pivots.items()},
             "clips":[{"name":track.name,"scene_start":start,"frames":end,"fps":30} for track,start,end in tracks]}
    (output/"metadata.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    camera=common.studio(scene)
    common.camera_at(camera,(3.7,3.0,1.95),(.01,0,.61),ortho=2.59)
    common.select([rig])
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(output/(NAME+".blend")))
    if render:
        proofs(scene, camera, output, authoring, delivery)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    main(args.output.resolve(), render=not args.no_render)
