"""Build the detailed, rigid-skinned Mumbai kaali-peeli and its review scene.

Run with Blender in background mode. Pass --no-render after -- to rebuild just
the editor source and exchange files. The first revision remains independent.
"""

import json
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mumbai_street_vehicles import Vehicle, curve, material, point
from padmini_taxi_body import AXLE, RADIUS, TRACK, body, cabin, rounded_corners, running_gear
from padmini_taxi_surfaces import build_surfaces


OUT = Path(__file__).resolve().parents[2] / "assets/generated/mumbai-premier-padmini-taxi-v002"
WIPERS = {"L": (.654, -.321, .939), "R": (.661, .288, .949)}
WHEEL_CODES = ("FL", "FR", "RL", "RR")


def wheel_center(code):
    return (AXLE if code[0] == "F" else -AXLE,
            TRACK[code[0]] * (-1 if code[1] == "L" else 1), RADIUS)


def roof_rack(v):
    v.group = "Body"
    for sign in (-1, 1):
        for x in (-.565, .195):
            v.box("Gutter-clamp rack foot", (x,sign*.552,1.412), (.081,.039,.029), "trim", .006)
            v.tube("Formed rack stay", curve([(x,sign*.552,1.415),(x,sign*.484,1.463),
                                              (x,sign*.465,1.534)], 2, closed=False), "steel", .010)
    for z in (1.527, 1.577):
        outline = rounded_corners([(.300,-.474,z),(.300,.474,z),(-.656,.474,z),(-.656,-.474,z)], .075)
        v.tube("Rounded roof rack perimeter rail", outline, "chrome", .0095, closed=True, smooth=False)
    for i in range(7):
        x = -.553+i*.125
        v.tube("Luggage rack runner", [(x,-.465,1.529),(x,.465,1.529)], "steel", .007, smooth=False)
        if i % 2 == 0:
            for y in (-.466,.466):
                v.tube("Luggage rack hoop post", [(x,y,1.529),(x,y,1.577)], "steel", .006, smooth=False)


def bumpers(v):
    v.group = "Body"
    for sign in (1,-1):
        bumper = curve([(sign*1.743,-.687,.368),(sign*1.890,-.694,.374),
                        (sign*1.942,-.589,.380),(sign*1.946,-.36,.380),(sign*1.947,.36,.380),
                        (sign*1.942,.589,.380),(sign*1.890,.694,.374),(sign*1.743,.687,.368)], 2, closed=False)
        v.tube("Rolled chrome bumper", bumper, "bumper", .022, smooth=False)
        v.tube("Bumper lower rolled line", [(x,y,z-.022) for x,y,z in bumper], "chrome", .010, smooth=False)
        for y in (-.359,.359):
            v.box("Bumper steel overrider", (sign*1.940,y,.405),(.044,.061,.154),"steel",.018)
            v.box("Vertical rubber overrider pad", (sign*1.958,y,.407),(.032,.045,.132),"trim",.013)


def fascia(v):
    v.group = "Body"
    grille = curve([(1.905,-.425,.780),(1.924,.425,.780),(1.928,.410,.747),
                    (1.922,.359,.578),(1.922,-.359,.578),(1.928,-.410,.747)], 2)
    v.tube("Chrome grille perimeter", grille, "chrome", .0085, closed=True)
    pad=v.mesh("Recessed radiator opening", [(x-.013,y,z) for x,y,z in grille],
               [tuple(range(len(grille)))],"trim")
    pad.modifiers.new("Recess backing", "SOLIDIFY").thickness = .012
    for i in range(8):
        z = .593 + i*.0238
        h = .348 + .0085*i
        v.tube("Horizontal grille blade", [(1.915,-h,z),(1.934,-h*.48,z),(1.936,h*.48,z),
                                            (1.915,h,z)],"chrome", .0034, smooth=False)
    for i in range(7):
        y = (i-3)*.103
        v.tube("Recessed grille upright", [(1.920,y,.597),(1.922,y,.758)],"steel",.0024,smooth=False)
    v.ring("Round grille badge bezel", (1.941,0,.701),[(-.006,.034),(.004,.032)],"chrome",axis="front",segments=28)
    v.ring("Grille badge red enamel", (1.948,0,.701),[(-.005,.027),(.004,.026)],"red",axis="front",segments=24)
    v.label("P", (1.953,0,.701), (1,0,0), .034)
    for side in (-1,1):
        cy = side*.529
        first_lamp_part=len(v.parts)
        v.ring("Headlamp fender bowl", (1.824,cy,.758), [(-.110,.106),(-.043,.105),(.039,.098)],
               "paint_top", axis="front", segments=48)
        v.ring("Circular chrome headlamp bezel", (1.867,cy,.758), [(-.024,.100),(-.005,.100),(.016,.092),(.018,.089)],
               "chrome", axis="front", segments=48)
        v.ring("Headlamp fluted lens", (1.886,cy,.758), [(-.003,.084),(.007,.084),(.014,.065),(.018,.035),(.019,.008)],
               "lamp", axis="front", segments=48)
        for i in range(-6,7):
            dy = i*.0116
            hz = (.076**2-dy**2)**.5
            v.tube("Headlamp lens vertical fluting", [(1.898,cy+dy,.758-hz),(1.907-abs(dy)*.105,cy+dy,.758),
                                                       (1.898,cy+dy,.758+hz)],"lamp",.00115,smooth=False)
        for part in v.parts[first_lamp_part:]:
            part.location.x += .024
        v.ring("Amber parking lamp bezel", (1.893,side*.528,.550), [(-.026,.034),(.008,.034)],"chrome",axis="front",segments=24)
        v.ring("Amber parking lamp lens", (1.905,side*.528,.550), [(-.010,.029),(.006,.029),(.014,.019)],"amber",axis="front",segments=24)
        v.box("Upright tail lamp plinth", (-1.880,side*.585,.686),(.090,.080,.196),"chrome",.032)
        v.box("Tall ruby main tail lens", (-1.930,side*.585,.715),(.027,.057,.113),"red",.010)
        v.box("Amber lower tail segment", (-1.932,side*.585,.639),(.025,.057,.048),"amber",.010)
        for i in range(8):
            z = .631+i*.0165
            v.tube("Tail lamp lens fluting", [(-1.944,side*.585-.022,z),(-1.946,side*.585+.022,z)],
                   "red" if i>2 else "amber", .0017, smooth=False)
        v.ring("Rear round reflector", (-1.894,side*.595,.545),[(-.016,.028),(.007,.028)],"amber",axis="front",segments=24)


def accessories(v):
    v.group = "Body"
    for side in (-1, 1):
        v.box("Hanging rear mud flap", (-1.488,side*.601,.261),(.026,.189,.234),"bumper_rubber",.007,tilt=.05)
    # A late-service practical cab with a fender meter and a right-side mirror.
    v.tube("Fare meter two-bolt fender post", [(.799,-.619,.904),(.796,-.674,1.016)],"steel",.013)
    v.box("Cast mechanical taximeter housing", (.797,-.675,1.058),(.111,.087,.100),"steel",.010)
    v.box("Rear-facing mechanical counter", (.736,-.675,1.057),(.013,.071,.035),"trim",.004)
    v.label("0000", (.728,-.675,1.057),(-1,0,0),.022)
    v.tube("Meter flag pivot", [(.796,-.675,1.092),(.796,-.675,1.163)],"chrome",.006,smooth=False)
    v.box("Raised red fare meter flag", (.796,-.675,1.148),(.013,.065,.032),"red",.003)
    v.label("TAXI", (.788,-.675,1.149),(-1,0,0),.022)
    v.box("Front yellow registration backing", (1.935,0,.324),(.022,.322,.082),"plate",.005)
    v.label("MH 01 TK 0000", (1.948,0,.325),(1,0,0),.044,"trim")

    v.group = "Boot"
    v.box("Rear registration backing", (-1.947,0,.679),(.017,.251,.098),"plate",.004)
    v.label("MH 01\nTK 0000", (-1.958,0,.679),(-1,0,0),.037,"trim")
    v.label("PREMIER", (-1.922,.317,.778),(-1,0,0),.029,"chrome")
    v.group = "Door_FR"
    v.tube("Door mirror neck", [(.574,.667,.906),(.559,.777,.943),(.539,.790,.959)],"chrome",.008)
    v.box("Oval-ended mirror shell", (.531,.800,.964),(.043,.119,.076),"chrome",.025)
    v.box("Mirror silvered inset", (.506,.800,.965),(.010,.100,.057),"chrome",.020)


def wiper_hardware(v):
    for code, (x,y,z) in WIPERS.items():
        v.group = "Body"
        v.ring("Scuttle wiper fixed bearing", (x,y,z),[(-.006,.015),(.011,.014)],"chrome",axis="front",segments=12)
        v.group = "Wiper_"+code
        v.tube("Parked sprung wiper arm",[(x+.012,y,z),(x-.002,y+.114,z+.030),(x-.025,y+.200,z+.054)],
               "steel",.0047,smooth=False)
        v.tube("Windscreen blade frame",[(x-.012,y+.079,z+.042),(x-.026,y+.183,z+.057),
                                       (x-.048,y+.320,z+.078)],"chrome",.0046,smooth=False)
        v.tube("Rubber wiper edge",[(x-.016,y+.078,z+.041),(x-.029,y+.182,z+.054),
                                  (x-.053,y+.320,z+.074)], "trim",.0035,smooth=False)


def fittings(v):
    roof_rack(v)
    bumpers(v)
    fascia(v)
    accessories(v)
    wiper_hardware(v)


def road_wheel(v, code):
    x,y,z = wheel_center(code)
    side = -1 if y<0 else 1
    v.group = "Wheel_"+code
    profile = [(-.069,.175),(-.074,.193),(-.075,.236),(-.071,.265),(-.061,.285),(-.042,.295),
               (-.038,RADIUS),(-.033,RADIUS),(-.030,.293),(-.025,.293),(-.022,RADIUS),
               (-.010,RADIUS),(-.007,.292),(.007,.292),(.010,RADIUS),(.022,RADIUS),
               (.025,.293),(.030,.293),(.033,RADIUS),(.038,RADIUS),(.042,.295),(.061,.285),(.071,.265),(.075,.236),
               (.074,.193),(.069,.175),(.052,.175),(-.052,.175)]
    ring = [p for offset,r in profile for p in ((x+r*cos(i*tau/64),y+offset,z+r*sin(i*tau/64))
                                                 for i in range(64))]
    faces = [(a*64+i,a*64+(i+1)%64,((a+1)%len(profile))*64+(i+1)%64,((a+1)%len(profile))*64+i)
             for a in range(len(profile)) for i in range(64)]
    tyre = v.mesh("Narrow 14-inch taxi tyre", ring, faces, "tire", smooth=True)
    for p in tyre.data.polygons:
        if 4 <= p.index//64 <= len(profile)-8:
            if len(tyre.data.materials)==1:
                tyre.data.materials.append(v.finish["tread"])
            p.material_index=1
    uv=tyre.data.uv_layers.new(name="UVMap")
    for p in tyre.data.polygons:
        a,i=divmod(p.index,64)
        corners=((i/64,a/len(profile)),((i+1)/64,a/len(profile)),
                 ((i+1)/64,(a+1)/len(profile)),(i/64,(a+1)/len(profile)))
        for li, coord in zip(p.loop_indices,reversed(corners)):
            uv.data[li].uv=coord
    rim = [(-.070,.171),(-.060,.179),(.064,.179),(.074,.170),(.071,.151),(.066,.145)]
    v.ring("Pressed wheel rim", (x,y,z), sorted((side*a,r) for a,r in rim), "wheel_steel", segments=48)
    for i in range(9):
        a=i*tau/9
        px,pz=x+.122*cos(a),z+.122*sin(a)
        v.box("Dark wheel vent recess", (px,y+side*.078,pz),(.022,.006,.038),"trim",.009,tilt=-a)
    cap = [(side*a,r) for a,r in ((.076,.085),(.084,.084),(.094,.075),(.104,.055),(.109,.032),(.110,.008))]
    v.ring("Small domed taxi hubcap", (x,y,z),sorted(cap),"chrome",segments=40)
    for offset,rad in ((.078,.176),(.076,.158)):
        v.tube("Stamped rim concentric shoulder", [(x+rad*cos(i*tau/56),y+side*offset,z+rad*sin(i*tau/56))
                                                  for i in range(56)],"steel",.0025,closed=True,smooth=False)


def finish_materials(v, *, directory=OUT, service_wear=False):
    v.finish.update(build_surfaces(directory, service_wear=service_wear))
    v.finish["frame_yellow"] = v.finish["roof_yellow"]
    v.finish["seam"] = material("Interior | dark welt and thread", (.035,.020,.013,1),.67)
    v.finish["wheel_steel"] = material("Wheel | gray baked steel", (.065,.073,.074,1),.48,.53)
    v.finish["bumper_rubber"] = v.finish["trim"]
    for name in ("paint", "paint_top", "roof_yellow"):
        shader=v.finish[name].node_tree.nodes.get("Principled BSDF")
        shader.inputs["Coat Weight"].default_value=.095
        shader.inputs["Specular IOR Level"].default_value=.26
    glass = v.finish["glass"]
    glass.surface_render_method = "BLENDED"
    glass.node_tree.nodes.get("Principled BSDF").inputs["Alpha"].default_value=.135


def uv_map(obj, v):
    if obj.data.uv_layers:
        return
    mesh = obj.data
    uv = mesh.uv_layers.new(name="UVMap")
    paint = v.finish["paint"]
    upper = v.finish["paint_top"]
    yellow = v.finish["roof_yellow"]
    for p in mesh.polygons:
        axis = max(range(3), key=lambda i:abs(p.normal[i]))
        mat = mesh.materials[p.material_index]
        for li in p.loop_indices:
            pt = obj.matrix_world @ mesh.vertices[mesh.loops[li].vertex_index].co
            x,y,z = pt
            if mat == yellow:
                coord = ((x+.79)/1.22,(y+.615)/1.23)
            elif mat == upper:
                coord = ((x+2)/4,(y+.73)/1.46)
            elif mat == paint and axis in (0,1):
                u = (x+1.98)/3.96 if axis == 1 else (y+.73)/1.46
                coord = (u if y>=0 else 1-u,(z-.22)/.66)
            else:
                first, second = ((y,z),(x,z),(x,y))[axis]
                coord = (first*2.1,second*2.1)
            uv.data[li].uv=coord


def select(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]


def make_rig(collection, *, live_rear_axle=False, wipers=WIPERS, additional_pivots=None):
    definitions = {"Root": ((0,0,0),None), "Body": ((0,0,.39),"Root"),
                   "Hood": ((.717,0,.895),"Body"), "Boot": ((-.998,0,.903),"Body"),
                   "SteeringWheel": ((.267,.351,.830),"Body")}
    if live_rear_axle:
        definitions["RearAxle"]=((-AXLE,0,RADIUS),"Root")
    for code in WHEEL_CODES:
        center=wheel_center(code)
        parent="RearAxle" if code[0]=="R" and live_rear_axle else "Root"
        definitions["Suspension_"+code]=(center,parent)
        parent="Suspension_"+code
        if code[0]=="F":
            definitions["Steer_"+code]=(center,parent)
            parent="Steer_"+code
        definitions["Wheel_"+code]=(center,parent)
        x=.645 if code[0]=="F" else -.181
        definitions["Door_"+code]=((x,.682*(-1 if code[1]=="L" else 1),.637),"Body")
    for code, center in wipers.items():
        definitions["Wiper_"+code]=(center,"Body")
    if additional_pivots:
        definitions.update(additional_pivots)
    bones=bpy.data.armatures.new("Padmini mechanical pivots")
    rig=bpy.data.objects.new("PadminiTaxi_Rig",bones)
    collection.objects.link(rig)
    select([rig])
    bpy.ops.object.mode_set(mode="EDIT")
    for name,(pivot,parent) in definitions.items():
        bone=bones.edit_bones.new(name)
        bone.head=point(pivot)
        bone.tail=bone.head+Vector((0,.095 if name!="Root" else .185,0))
        if parent:
            bone.parent=bones.edit_bones[parent]
        bone.use_connect=False
    bpy.ops.object.mode_set(mode="OBJECT")
    bones.display_type="STICK"
    rig.show_in_front=False
    for p in rig.pose.bones:
        p.rotation_mode="QUATERNION"
        p.lock_scale=(True,True,True)
    rig["asset_axes"]="Blender: +X forward, -Y vehicle right, Z up, meters"
    rig["motion_readme"]="Play timeline for Drive, Access and Wipers. A single bone weight per vertex."
    return rig, definitions


def compile_parts(v, collection, rig, *, project_uv=uv_map):
    for obj in v.parts:
        if obj.type=="FONT":
            obj.data.extrude=.00045
    converter = [o for o in v.parts if o.type != "MESH" or o.modifiers]
    select(converter)
    bpy.ops.object.convert(target="MESH")
    grouped={}
    topology={"closed_parts":0,"open_glass_edges":0,"other_open_edges":0,"non_manifold_edges":0,
              "opaque_boundary_edge_sources":{}}
    for name, col in v.groups.items():
        parts=list(col.objects)
        batches = {False: [], True: []}
        for obj in parts:
            glazing = v.finish["glass"] in obj.data.materials[:]
            batches[glazing].append(obj)
            obj.data.validate(verbose=False)
            bm=bmesh.new()
            bm.from_mesh(obj.data)
            # Blender converts the curve caps and font faces into distinct coincident mesh rings.
            # Weld only within the single source part, before joining it to any other component.
            bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.000001)
            loose=[vertex for vertex in bm.verts if not vertex.link_edges]
            if loose:
                bmesh.ops.delete(bm,geom=loose,context="VERTS")
            bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
            boundary=sum(edge.is_boundary for edge in bm.edges)
            if boundary:
                key="open_glass_edges" if glazing else "other_open_edges"
                topology[key]+=boundary
                if not glazing:
                    source=obj.name.rsplit(".",1)[0]
                    report=topology["opaque_boundary_edge_sources"]
                    report[source]=report.get(source,0)+boundary
            else:
                topology["closed_parts"]+=1
            topology["non_manifold_edges"]+=sum(len(edge.link_faces)>2 for edge in bm.edges)
            bm.to_mesh(obj.data)
            bm.free()
            project_uv(obj,v)
        # Opaque and glazing groups keep separate draw ordering in viewers.
        for glass,batch in batches.items():
            if not batch:
                continue
            select(batch)
            obj=batch[0]
            if len(batch)>1:
                bpy.ops.object.join()
            obj.name=name+("_Glazing" if glass else "_Mesh")
            obj.data.name=obj.name
            col.objects.unlink(obj)
            collection.objects.link(obj)
            obj.parent=rig
            weight=obj.vertex_groups.new(name=name)
            weight.add(range(len(obj.data.vertices)),1.0,"REPLACE")
            armature=obj.modifiers.new("Mechanical skin weights", "ARMATURE")
            armature.object=rig
            grouped[obj.name]=obj
        bpy.data.collections.remove(col)
    return grouped,topology


def move(bone,frame,*,axis=None,angle=0,location=None):
    if axis is not None:
        rotation=Quaternion(axis,radians(angle))
        if rotation.dot(bone.rotation_quaternion)<0:
            rotation.negate()
        bone.rotation_quaternion=rotation
        bone.keyframe_insert("rotation_quaternion",frame=frame,group=bone.name)
    if location is not None:
        bone.location=location
        bone.keyframe_insert("location",frame=frame,group=bone.name)


def drive(rig):
    bones=rig.pose.bones
    for frame,x,y,yaw,steering in ((1,0,0,0,0),(13,.20,0,0,0),(25,.82,.025,4,14),
              (37,1.65,.15,12,22),(49,2.56,.41,17,12),(61,3.52,.68,15,-10),
              (73,4.33,.87,11,-18),(85,4.88,.96,8,0),(97,5.01,.98,8,0),(109,5.01,.98,8,0)):
        move(bones["Root"],frame,axis=(0,0,1),angle=yaw,location=(x,y,0))
        move(bones["Body"],frame,axis=(1,.41,0),angle=steering*.081,
             location=(0,0,-.009*sin(pi*(frame-1)/108)))
        move(bones["SteeringWheel"],frame,axis=(.958,0,-.286),angle=steering*4)
        for code in WHEEL_CODES:
            if code[0]=="F":
                factor=1.10 if (steering>0)==(code[1]=="L") else .91
                move(bones["Steer_"+code],frame,axis=(0,0,1),angle=steering*factor)
            move(bones["Suspension_"+code],frame,location=(0,0,.009*sin(frame*.3+WHEEL_CODES.index(code))*sin(pi*(frame-1)/108)))
    # Closely sampled quaternion arc retains full wheel revolutions across 360 degrees.
    for frame in range(1,110,2):
        first,second=next(((a,b) for a,b in zip((1,13,25,37,49,61,73,85,97),(13,25,37,49,61,73,85,97,109))
                           if a<=frame<=b))
        distances={1:0,13:.20,25:.82,37:1.66,49:2.61,61:3.61,73:4.44,85:5.00,97:5.13,109:5.13}
        d=distances[first]+(distances[second]-distances[first])*(frame-first)/(second-first)
        for code in WHEEL_CODES:
            move(bones["Wheel_"+code],frame,axis=(0,1,0),angle=d/RADIUS*180/pi)
    return 109


def access(rig):
    bones=rig.pose.bones
    openings={"Door_FL": ((0,0,1),-56,8,45), "Door_FR": ((0,0,1),62,29,77),
              "Door_RL": ((0,0,1),-48,19,65), "Door_RR": ((0,0,1),52,36,87),
              "Hood": ((0,1,0),-56,68,111), "Boot": ((0,1,0),53,76,111)}
    for name,(axis,angle,start,finish) in openings.items():
        for frame,value in ((1,0),(start,0),(start+15,angle),(finish-12,angle),(finish,0),(121,0)):
            move(bones[name], frame,axis=axis,angle=value)
    return 121


def wiper_motion(rig):
    for code in WIPERS:
        for frame, angle in ((1,0),(8,0),(19,-64),(31,0),(43,-64),(55,0),(61,0)):
            move(rig.pose.bones["Wiper_"+code],frame,axis=(.874,0,.486),angle=angle*(1 if code=="L" else .89))
    return 61


def actions(rig, scene, *, clips=None):
    anim=rig.animation_data_create()
    tracks=[]
    clips=clips or (("Drive",drive,1),("Access",access,126),("Wipers",wiper_motion,255))
    for name,action,start in clips:
        for bone in rig.pose.bones:
            bone.location=(0,0,0)
            bone.rotation_quaternion=(1,0,0,0)
        end=action(rig)
        clip=anim.action
        clip.name=name
        slot=anim.action_slot
        clip.use_fake_user=True
        anim.action=None
        track=anim.nla_tracks.new()
        track.name=name
        strip=track.strips.new(name,start,clip)
        strip.action_slot=slot
        strip.extrapolation="NOTHING"
        strip.blend_type="REPLACE"
        scene.timeline_markers.new(name,frame=start)
        tracks.append((track,start,end))
    scene.frame_start=1
    scene.frame_end=tracks[-1][1]+tracks[-1][2]-1
    scene.render.fps=30
    scene.frame_set(1)
    return tracks


def collision(v):
    v.group="Collision guide (excluded from visual exports)"
    for name,center,dims in (("UCX_PadminiTaxi_Cabin",(-.16,0,1.08),(1.38,1.09,.69)),
                             ("UCX_PadminiTaxi_Hull",(.01,0,.54),(3.78,1.39,.62))):
        hit=v.box(name,center,dims,"trim",0)
        hit.display_type="WIRE"
        hit.hide_render=True
        hit.hide_set(True)


def studio(scene):
    world=bpy.data.worlds.new("Warm neutral cyclorama")
    world.use_nodes=True
    world.node_tree.nodes["Background"].inputs[0].default_value=(.55,.58,.64,1)
    world.node_tree.nodes["Background"].inputs[1].default_value=.32
    scene.world=world
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.006))
    ground=bpy.context.object
    ground.name="Preview ground (excluded)"
    ground.data.materials.append(material("Studio | warm limestone grey",(.235,.218,.196,1),.88))
    setups = [((1.6,-3.4,4.8),1280,3.2,(1,.92,.82)),((-2.7,2.8,3.7),760,4.3,(.85,.92,1)),
              ((-3.5,-2.9,2.3),310,3.5,(1,.93,.86)),((4.8,1.1,2.6),440,2.6,(.92,.95,1))]
    for index,(location,power,size,color) in enumerate(setups):
        light=bpy.data.lights.new("Studio softbox %d"%(index+1),"AREA")
        light.energy=power
        light.shape="DISK"
        light.size=size
        light.color=color
        obj=bpy.data.objects.new(light.name,light)
        scene.collection.objects.link(obj)
        obj.location=location
        obj.rotation_euler=(-Vector(location)).to_track_quat("-Z","Y").to_euler()
    camera=bpy.data.cameras.new("75 mm photo camera")
    camera.lens=75
    obj=bpy.data.objects.new(camera.name,camera)
    scene.collection.objects.link(obj)
    scene.camera=obj
    scene.render.engine="CYCLES"
    scene.cycles.samples=16
    scene.cycles.use_denoising=True
    scene.view_settings.view_transform="Khronos PBR Neutral"
    scene.view_settings.exposure=-.35
    return obj


def camera_at(camera, location, target, *, ortho=None):
    camera.location=location
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.type="ORTHO" if ortho else "PERSP"
    if ortho:
        camera.data.ortho_scale=ortho


def render_proof(scene,camera):
    views=( ("01-hero",(6.8,5.8,3.10),(.02,0,.72),None),
            ("02-front",(7,0,1.075),(0,0,.79),3.0),
            ("03-profile",(0,8,.79),(0,0,.79),4.60),
            ("04-rear",(-6.1,-5.8,2.77),(0,0,.74),None),
            ("05-access",(5.7,-5.0,3.08),(0,0,.74),None),
            ("06-cabin",(.075,-1.01,1.125),(.365,-.245,.805),None),
            ("07-service",(6.8,-5.8,3.4),(0,0,.8),None))
    directory=OUT/"preview"
    directory.mkdir(exist_ok=True)
    scene.render.image_settings.file_format="PNG"
    scene.render.resolution_x=1200
    scene.render.resolution_y=820
    scene.render.resolution_percentage=85
    for name,position,target,ortho in views:
        frame = {"05-access": 179, "06-cabin": 173, "07-service": 218}.get(name,1)
        scene.frame_set(frame)
        camera_at(camera,position,target,ortho=ortho)
        camera.data.lens=39 if name.startswith("06") else 75
        scene.render.filepath=str(directory/(name+".png"))
        bpy.ops.render.render(write_still=True)


def write_metadata(meshes, definitions, tracks, topology, *, directory=OUT, drive_contact=None, files=None):
    pts=[o.matrix_world@vertex.co for o in meshes.values() for vertex in o.data.vertices]
    overall=[[round(func(pt[i] for pt in pts),5) for i in range(3)] for func in (min,max)]
    for mesh in meshes.values():
        mesh.data.calc_loop_triangles()
    data={"asset":directory.name,"units":"m","native_axes":{"forward":"+X","right":"-Y","up":"+Z"},
          "overall_bounds_blender_m":{"min":overall[0],"max":overall[1]},
          "reference_body_m":{"length":3.93,"width":1.46,"height":1.468,"wheelbase":2.34},
          "wheel_radius_m":RADIUS,"mesh_groups":len(meshes),"triangles":sum(len(o.data.loop_triangles) for o in meshes.values()),
          "topology":topology,"pivots_blender_m":{name:list(point(p)) for name,(p,_) in definitions.items()},
          "parents":{name:parent for name,(_,parent) in definitions.items()},
          "clips":[{"name":track.name,"scene_start":start,"frames":end,"fps":30} for track,start,end in tracks]}
    if drive_contact is not None:
        data["drive_contact"]=drive_contact
    if files is not None:
        data["files"]=files
    (directory/"metadata.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.length_unit="METERS"
    scene.render.threads_mode="FIXED"
    scene.render.threads=8
    v=Vehicle((.008,.008,.009))
    v.radius=RADIUS
    finish_materials(v)
    body(v)
    cabin(v)
    running_gear(v)
    fittings(v)
    for code in WHEEL_CODES:
        road_wheel(v,code)
    delivery=bpy.data.collections.new("PadminiTaxi · rigged model")
    scene.collection.children.link(delivery)
    rig, definitions=make_rig(delivery)
    meshes,topology=compile_parts(v,delivery,rig)
    tracks=actions(rig,scene)
    write_metadata(meshes,definitions,tracks,topology)
    select([rig,*meshes.values()])
    bpy.ops.export_scene.gltf(filepath=str(OUT/"PadminiTaxi.glb"),export_format="GLB",use_selection=True,
                              export_yup=True,export_animations=True,export_animation_mode="NLA_TRACKS",
                              export_anim_slide_to_zero=True,export_extras=True)
    bpy.ops.export_scene.fbx(filepath=str(OUT/"PadminiTaxi-unreal.fbx"),use_selection=True,
                             axis_forward="X",axis_up="Z",apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_NONE", add_leaf_bones=False,
                             object_types={"ARMATURE","MESH"},bake_anim_use_nla_strips=True,
                             bake_anim_use_all_actions=False,bake_anim_simplify_factor=0)

    collision(v)
    camera=studio(scene)
    camera_at(camera,(6.8,5.8,3.10),(.02,0,.72))
    select([rig])
    for layout in bpy.data.screens:
        for area in layout.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.region_3d.view_perspective="CAMERA"
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"PadminiTaxi.blend"))
    if "--no-render" not in sys.argv:
        render_proof(scene,camera)


if __name__=="__main__":
    main()
