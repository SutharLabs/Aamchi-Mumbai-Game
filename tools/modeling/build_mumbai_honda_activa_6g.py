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
from honda_activa_6g_cockpit_paint import instrument_profile, paint_cluster
from honda_activa_6g_geometry import HANDLEBAR_GRIP_ROOT, HANDLEBAR_GRIP_TIP
from honda_activa_6g_controls import CONTROL_EXITS
from honda_activa_6g_fork import build_front_fork
from honda_activa_6g_geometry import build, build_front_mudguard
from honda_activa_6g_steering_head import build_fixed_steering_head, build_steering_stem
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
# Upright front tyre contact-center radius convention for Honda's 1.96 m specification.
STEERING_LOCK_DEGREES = 44.939558
SEAT_HINGE = (.006,0,.705)


def axis_x(z):
    return FRONT[0]+TRAIL-z*tan(CASTER)


def texture_materials(v, directory):
    atlas_materials(v, directory)
    paint_cluster(v, directory)
    v.finish["plate"]=_material("White private registration plate",(218,215,199),.53)
    v.finish["gold_badge"] = _material("Warm enamel Activa generation emblem", (173, 99, 53), .34, metallic=.59)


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
        if front:
            sections = 72
            radii = (.057, rim*.515, rim*.605, rim*.633, rim*.681,
                     rim*.729, rim*.757, rim-.007, rim)
            sector = 12
            first_slot, last_slot = 4, 8
            slot_bands = range(2, 6)
            rounded_rows = {2:.67, 3:.90, 4:1.0, 5:.90, 6:.67}
            raised_bands = 7
        else:
            sections = 60
            radii = (.057, rim*.51, rim*.59, rim*.685, rim*.76, rim-.007, rim)
            sector = 10
            first_slot, last_slot = 2, 6
            slot_bands = (2, 3)
            rounded_rows = {2:.78, 4:.78}
            raised_bands = 5
        slot_center = (first_slot + last_slot) / 2
        for band, radius in enumerate(radii):
            y = side * (.030 + (.004 if band < raised_bands else 0))
            round_end = rounded_rows.get(band, 1.0)
            angles = []
            for i in range(sections):
                local = i % sector
                curved = i
                if first_slot <= local <= last_slot:
                    curved = (i // sector) * sector + slot_center + (local - slot_center) * round_end
                angles.append(curved * tau / sections)
            face.append([(x+radius*cos(angle),y,z+radius*sin(angle)) for angle in angles])
        quads=[]
        for ring in range(len(face)-1):
            for i in range(sections):
                if ring in slot_bands and first_slot <= i % sector < last_slot:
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
        if front:
            # Rotating drum shell. The actuating plate and axle hardware are mounted on the fork.
            shoulder = ((.030,.058),(.033,.064),(.036,.067),(.041,.067),(.044,.061),
                        (.0445,.054),(.043,.042),(.036,.040))
            if side > 0:
                # The right side is a continuous silver pressing around the spindle bore.
                shoulder = (*shoulder[:-1], (.040,.026),(.038,.0115),(.030,.0115),(.029,.044))
                shoulder = tuple(reversed(shoulder))
            annular_profile(v, "Front wheel | pressed drum shoulder", center,
                            [(side * offset, radius) for offset, radius in shoulder],
                            "steel", segments=48)
        else:
            v.ring("Brake drum hub",(x,side*.042,z),[(-.013,.057),(.013,.057)],"steel",segments=48)
            for i in range(3):
                a=i*tau/3+.22
                v.ring("Hub retaining hex head",(x+.034*cos(a),side*.056,z+.034*sin(a)),[(-.003,.006),(.003,.006)],
                       "steel",segments=6)
    if front:
        valve_x = x + (rim - .016) * cos(-.92)
        valve_z = z + (rim - .016) * sin(-.92)
        v.ring("Front wheel | tubeless valve collar", (valve_x,.037,valve_z),
               [(-.002,.0044),(.001,.0044),(.002,.0034)], "trim", segments=12)
        v.tube("Front wheel | tubeless valve stem and cap",
               [(valve_x,.038,valve_z), (valve_x-.003,.045,valve_z+.003)],
               "trim", .0023, smooth=False)
    for i in range(30):
        a=i*tau/30
        # Shallow diagonal sipes are part of the rotating tire.
        for side in (-1,1):
            points=[(x+r*cos(a+skew),side*y,z+r*sin(a+skew))
                    for r,y,skew in ((z-.0015,.007,0),(z-.0014,.017,.022),(z-.0045,.028,.052))]
            v.tube("Directional molded tread sipe",points,"trim",.0007,smooth=False)


def running_gear(v):
    v.group="Body"
    build_fixed_steering_head(v, axis_x, CASTER)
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
    v.tube("Period driver's side exhaust header",[(-.299,.094,.310),(-.403,.142,.237),(-.663,.174,.234)],"black_satin",.0155)
    v.box("Exhaust | right black stamped muffler",(-.614,.171,.256),(.311,.073,.095),"black_satin",.023,tilt=-.07)
    guard=curve([(-.767,.208,.292),(-.695,.213,.299),(-.477,.212,.279),(-.457,.208,.248),
                 (-.507,.216,.216),(-.685,.216,.210),(-.746,.213,.231)], 2)
    shield=v.panel("Exhaust | molded heat guard",guard,"plastic",smooth=False)
    shell=shield.modifiers.new("Heat guard molded thickness","SOLIDIFY")
    shell.thickness=.010
    for x,z in ((-.715,.247),(-.530,.245)):
        v.ring("Exhaust | heat guard button-head bolt",(x,.222,z),[(-.003,.0046),(.003,.0046)],"steel",segments=8)
    v.tube("Exhaust | inset tailpipe outlet",[(-.744,.179,.251),(-.780,.177,.270)],"black_satin",.013,smooth=False)
    v.box("Intake | rectangular airbox molded cover",(-.487,.137,.337),(.206,.095,.084),"plastic",.021,tilt=-.12)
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
    # Fit the cast F-10 bridge below the stationary rider shield at lock.
    # The clamp slides along the same parallel stanchion axes to this height.
    crown_height = .722
    fork_offset = .038
    build_steering_stem(v, axis_x, CASTER, crown_height, fork_offset)
    build_front_fork(v, FRONT, axis_x, CASTER, crown_height + .009, fork_offset)
    front_x, _, front_z = FRONT
    v.ring("Front axle | right wheel distance collar", (front_x,.048,front_z),
           [(-.016,.0098),(.010,.0098),(.012,.0108)], "steel", segments=20)

    # The left backing plate and its combo-brake hardware steer with the fork, not the wheel.
    plate_y = -.0515
    v.ring("Front brake | stationary die-cast backing plate", (front_x,plate_y,front_z),
           [(-.006,.054),(-.004,.061),(.003,.061),(.0045,.056)], "steel", segments=36)
    for angle in (.6, 2.85, 4.7):
        inboard = (front_x + .023*cos(angle),-.061,front_z + .023*sin(angle))
        outboard = (front_x + .052*cos(angle),-.060,front_z + .052*sin(angle))
        v.tube("Front brake | raised reinforcement rib", [inboard,outboard], "steel", .0033, smooth=False)
    cam = (front_x+.027,-.065,front_z-.008)
    arm_tip = (front_x+.050,-.073,front_z-.056)
    v.ring("Front brake | cam boss and dust seal", cam,
           [(-.004,.009),(.004,.009)], "trim", segments=20)
    v.ring("Front brake | cam pinch-bolt head", (cam[0],-.072,cam[2]),
           [(-.003,.0051),(.003,.0051)], "steel", segments=6)
    v.tube("Front brake | stamped actuator arm", [cam,arm_tip], "steel", .006, smooth=False)
    v.ring("Front brake | twin-cable arm joint", arm_tip, [(-.005,.006),(.005,.006)], "steel", segments=12)
    def neck_path(radial_offset, lateral_offset):
        # Pack the three steer-mounted jackets around the original safe pass
        # between the fixed collar and the moving stem.
        route = ((.953, .037, .018), (.924, .035, .002), (.904, .0355, 0),
                 (.825, .0355, 0), (.801, .0385, .005), (.765, .052, .015))
        return [(axis_x(height) + (forward + radial_offset) * cos(CASTER),
                 lateral + lateral_offset, height + (forward + radial_offset) * sin(CASTER))
                for height, forward, lateral in route]

    right_brake = [CONTROL_EXITS["front_brake_rh"], (.264, .105, 1.018), (.256, .059, .993),
                   *neck_path(.000, .000),
                   (.423, .049, .671), (.437, .033, .624), (.438, -.014, .592), (.430, -.044, .540),
                   (.450, -.074, .496), (.473, -.087, .464), (.498, -.097, .419),
                   (.532, -.105, .343), (.561, -.105, .278), (.565, -.101, .218),
                   (.607, -.090, .190)]
    left_brake = [CONTROL_EXITS["front_brake_lh"], (.273, -.090, 1.007), (.269, -.045, .976),
                  *neck_path(-.0039, -.00235), (.417, .037, .669), (.429, .017, .622),
                  (.431, -.026, .589), (.424, -.058, .535), (.446, -.083, .489),
                  (.469, -.100, .452), (.493, -.107, .417), (.525, -.112, .340),
                  (.548, -.107, .254), (.567, -.104, .202), (.605, -.091, .179)]
    v.tube("Steering cable | right front brake 45450-K86-D33",
           curve(right_brake, 1, closed=False), "trim", .00245)
    v.tube("Steering cable | left CBS front brake 45440-K86-D33",
           curve(left_brake, 1, closed=False), "trim", .0021)

    throttle_routes = (
        ("pull", "17910-K0L-D01", CONTROL_EXITS["throttle_pull"], -.004),
        ("return", "17920-K0L-D01", CONTROL_EXITS["throttle_return"], .004),
    )
    for label, part, ferrule, delta in throttle_routes:
        route = [ferrule, (.288, .091 + delta, 1.003), (.294, .063 + delta, .991),
                 (.280, .041 + delta, .957), (.255, .021 + delta, .931)]
        v.tube(f"Steering cable | throttle {label} service loop {part}",
               curve(route, 1, closed=False), "trim", .0026)

    v.tube("Steering cable | rear brake steering-side loop 43450-K0L-D01",
           curve([CONTROL_EXITS["rear_brake_lh"], (.268, -.119, 1.023), (.261, -.089, 1.019),
                  (.268, -.060, .981), (.258, -.039, .956), (.240, -.032, .930)],
                 1, closed=False), "trim", .0031)
    for side, ferrule in ((1, CONTROL_EXITS["switch_rh"]), (-1, CONTROL_EXITS["switch_lh"])):
        v.tube("Steering cable | switch and stop-switch loom",
               curve([ferrule, (.248, side * .095, 1.025),
                      (.274, side * .055, 1.005), (.265, -.020, .989)], 1, closed=False),
               "black_satin", .0018)
    v.tube("Steering cable | harness trunk with loom branch",
           curve([(.265, -.020, .989), (.254, -.034, .985), (.248, -.041, .970),
                  (.242, -.023, .940), (.250, -.016, .928)], 1, closed=False), "black_satin", .0038)
    for y in (.016, -.027):
        v.box("Steering cable | case loom clip", (.268, y, .962), (.013, .009, .008),
              "plastic", .0012)
    v.tube("Steering cable | folded brake guide 45160-K0L-D00",
           [(.404, .027, .688), (.421, .041, .666), (.433, .054, .664),
            (.436, .055, .671), (.431, .046, .677)], "steel", .0025, smooth=False)
    for height in (.190, .179):
        v.ring("Front brake | cable adjuster barrel", (.616,-.089,height),
               [(-.009,.0048),(.001,.0048),(.008,.0034)], "steel", axis="front", segments=12)
        v.tube("Front brake | exposed stainless inner cable",
               [(.621,-.089,height),(.653,-.075,height),arm_tip], "chrome", .00115, smooth=False)
        v.ring("Front brake | cable adjusting locknut", (.654,-.076,height),
               [(-.002,.004),(.002,.004)], "steel", axis="front", segments=6)
    speedometer = [(.300, -.046, .998), (.300, -.039, .971), (.292, -.024, .943),
                   *neck_path(-.0039, .00235), (.417, .030, .677), (.426, .007, .621),
                   (.420, -.037, .579), (.434, -.079, .515), (.464, -.102, .451),
                   (.499, -.114, .386), (.516, -.114, .337), (.552, -.108, .288),
                   (.607, -.099, .260)]
    v.tube("Steering cable | mechanical speedometer drive 44830-KVT-940",
           curve(speedometer, 1, closed=False), "trim", .00195)
    v.ring("Front speedometer drive | axle-side zinc collar", (front_x-.023,-.099,front_z+.0266),
           [(-.005,.0055),(.005,.0055)], "steel", axis="front", segments=12)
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
    lock=STEERING_LOCK_DEGREES
    return rotations(rig,"Steer",STEERING_AXIS,((1,0),(19,lock),(28,lock),(54,-lock),(64,-lock),(83,0),(90,0)))


def clip_seat(rig):
    return rotations(rig,"Seat",(0,1,0),((1,0),(25,57),(54,57),(80,0),(91,0)))


def component_group(obj):
    bone = obj.users_collection[0].name
    if bone in {"FrontWheel", "RearWheel", "Seat"}:
        return bone
    name = obj.name.casefold()
    if name.startswith("headlamp") or (name.startswith("handlebar") and any(
            term in name for term in ("indicator", "signal optics", "optics mounting"))):
        return "Headlamp and indicators"
    if name.startswith("inner shield") or any(
            term in name for term in ("rider-facing molded leg shield", "molded inner leg shield side return")):
        return "Rider-facing shield"
    if name.startswith("apron") or "front registration" in name or "front plate" in name:
        return "Front apron and wheelhouse"
    if name.startswith("mudguard"):
        return "Front fenders and stay"
    if name.startswith(("f9-", "f4-30-")) or any(
            word in name for word in ("handlebar", "mirror", "cockpit", "instruments")):
        return "Handle covers and controls"
    if name.startswith(("steering stem", "steering head")):
        return "Steering head and stem"
    if name.startswith(("fork", "amber fork", "front axle")):
        return "Telescopic forks and axle"
    if name.startswith("steering cable"):
        return "Steering cable runs and guides"
    if bone == "Steer":
        return "Front brake and meter drive"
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

    clearances = {"Handle covers and controls": (0, 0, .37), "Headlamp and indicators": (.31, 0, .35),
                  "Front apron and wheelhouse": (.33, -.04, .08), "Rider-facing shield": (-.16, 0, .16),
                  "Steering head and stem": (.13, 0, -.043), "Telescopic forks and axle": (.26, 0, -.05),
                  "Steering cable runs and guides": (0, -.18, .04), "Front brake and meter drive": (.33, -.18, 0),
                  "Front fenders and stay": (.30, 0, .07),
                  "FrontWheel": (.47, 0, -.06),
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
             "steering_axis_blender":STEERING_AXIS,"steering_lock_deg":STEERING_LOCK_DEGREES,
             "triangles":sum(len(o.data.loop_triangles) for o in meshes.values()),
             "topology":topology,"pivots_blender_m":{n:list(point(p)) for n,(p,_) in pivots.items()},
             "editable_mesh_parts":{name:len(group.objects) for name,group in sorted(assemblies.items())},
             "paint_atlas":{"size_px":2048,"zones":16,"layer_channels":{"red":"shade","green":"polish","blue":"road dust"}},
             "parents":{n:parent for n,(_,parent) in pivots.items()},
             "clips":[{"name":track.name,"scene_start":start,"frames":end,"fps":30} for track,start,end in tracks]}
    (output/"metadata.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    ride_profile = instrument_profile()
    root = Vector(HANDLEBAR_GRIP_ROOT)
    tip = Vector(HANDLEBAR_GRIP_TIP)
    center = root.lerp(tip, .5)
    inward = (root - tip).normalized()
    ride_profile["right_grip_center_gltf_m"] = [center.x, center.z, center.y]
    ride_profile["right_grip_inward_gltf"] = [inward.x, inward.z, inward.y]
    (output/"activa_6g_instruments.json").write_text(json.dumps(ride_profile, indent=2)+"\n", encoding="utf-8")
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
