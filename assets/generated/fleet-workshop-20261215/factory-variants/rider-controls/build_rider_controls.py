"""Audit and revise rider controls using each workshop model's existing mounts."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from random import Random
import struct
import sys

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
FLEET = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "thar-nano"))
sys.path.insert(0, str(FLEET / "cars"))
from mechanisms import attach, clip_pose, new_pivot, split, swing
from workshop_parts import box, path, spindle

MODELS = {
    "activa-6g-dlx": "factory-variants/scooters/activa/Scooter.blend",
    "pulsar-135-ls": "two-wheelers/pulsar-135-ls-2/revised/Vehicle.blend",
    "classic-350-uce": "two-wheelers/royal-enfield-classic-350/revised/Vehicle.blend",
    "bajaj-re-v1": "three-wheelers/bajaj-re-v1/revised.blend",
    "bajaj-re-deluxe-v2": "three-wheelers/bajaj-re-deluxe-v2/revised.blend",
    "bhushan-mumbai-auto": "three-wheelers/bhushan-mumbai-auto/revised.blend",
    "maxima-c": "three-wheelers/green-cargo-maxima-c/revised.blend",
}
BRAKE = "Right foot brake"
PARK = "Mechanical parking brake"
CLUTCH = "Left hand clutch"


def shader(name, colour, roughness, metal=0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*colour, 1.0)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metal
    return material


def rubber_grain(material):
    """Pack a small tangent-space elastomer grain that survives the GLB export."""
    width = 64
    rng = Random(24151232)
    height = [rng.random() for _ in range(width*width)]
    pixels = []
    for y in range(width):
        for x in range(width):
            nx = (height[y*width+(x-1)%width] - height[y*width+(x+1)%width])*.14
            ny = (height[((y-1)%width)*width+x] - height[((y+1)%width)*width+x])*.14
            nz = math.sqrt(1 - nx*nx - ny*ny)
            pixels.extend((.5+nx/2,.5+ny/2,.5+nz/2,1))
    image = bpy.data.images.new("Molded pedal rubber micrograin",width,width,alpha=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(pixels)
    image.pack()
    tree = material.node_tree
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    normal = tree.nodes.new("ShaderNodeNormalMap")
    normal.inputs["Strength"].default_value = .65
    tree.links.new(texture.outputs["Color"],normal.inputs["Color"])
    tree.links.new(normal.outputs["Normal"],tree.nodes.get("Principled BSDF").inputs["Normal"])


def materials(model):
    palette = {
        "activa-6g-dlx": ((.033,.036,.041),(.023,.025,.028)),
        "pulsar-135-ls": ((.028,.032,.036),(.027,.030,.031)),
        "classic-350-uce": ((.040,.042,.043),(.027,.025,.023)),
        "bajaj-re-v1": ((.020,.025,.028),(.023,.025,.023)),
        "bajaj-re-deluxe-v2": ((.019,.022,.022),(.024,.024,.022)),
        "bhushan-mumbai-auto": ((.032,.031,.034),(.021,.023,.022)),
        "maxima-c": ((.029,.034,.036),(.024,.028,.030)),
    }
    case_colour, rubber_colour = palette[model]
    label = model + " | "
    rubber = shader(label+"molded charcoal elastomer",rubber_colour,.88)
    rubber_grain(rubber)
    return {
        "steel": shader(label+"satin plated pins",(.187,.194,.198),.39,.76),
        "paint": shader(label+"local satin black hardware",case_colour,.56,.36),
        "rubber": rubber,
    }


def attach_bone(obj, rig, name):
    world = obj.matrix_world.copy()
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = name
    bpy.context.view_layer.update()
    obj.matrix_world = world


def excursions(pivot, title, angle, axis=(0,1,0)):
    swing(pivot,title,axis,[(1,0),(11,angle),(22,angle),(35,0)])


def cylinder(name, point, radius, length, collection, mat):
    return spindle(name,point,radius,length,mat,collection,axis="Y")


def pad_with_tread(name, point, size, ribs, tilt, collection, mat, pivot, stagger=0):
    sx,sy,sz = size
    c,s = math.cos(tilt),math.sin(tilt)

    def layer(label, dimensions, bevel, surface, dx=0, dy=0, dz=0, yaw=0):
        xyz = (point[0]+c*dx+s*dz,point[1]+dy,point[2]-s*dx+c*dz)
        part = box(f"{name} | {label}",xyz,dimensions,bevel,surface,collection)
        part.matrix_world = (Matrix.Translation(Vector(xyz)) @ Matrix.Rotation(tilt,4,"Y")
                             @ Matrix.Rotation(yaw,4,"Z"))
        attach(part,pivot)
        return part

    # The rolled rubber cover overlaps the thinner pressed-steel shoe on its underside.
    tread = layer("pressed tread",size,min(sz*.44,.005),mat["rubber"])
    layer("pressed backing shoe",(sx*.88,sy*.88,.004),.0015,mat["paint"],dz=-sz/2-.001)
    for side in (-1,1):
        layer("rubber tread shoulder",(sx*.77,.0020,.0020),.0008,mat["rubber"],
              dy=side*sy*.421,dz=sz*.48)
    for i in range(ribs):
        offset = (i-(ribs-1)*.5)*sx/(ribs+1)
        for side in (-1,1):
            layer("raised anti-slip rib",(.0027,sy*.391,.0027),.0011,mat["rubber"],
                  dx=offset,dy=side*sy*.195,dz=sz*.51,yaw=stagger*side)
    return tread


def rickshaw_new_brake(collection, mat, anchor, foot, floor_z, stagger=0):
    pivot = new_pivot(BRAKE+" pivot", anchor, collection)
    x,y,z=anchor
    flange=.004
    box(BRAKE+" | molded floor gasket",(x,y,floor_z),(.066,.059,.003),.0012,mat["rubber"],collection)
    box(BRAKE+" | stamped floor flange",(x,y,floor_z+.002),(.062,.053,flange),.0015,mat["paint"],collection)
    for side in (-1,1):
        ear_y = y+side*.013
        height = z-floor_z+.002
        box(BRAKE+" | pivot clevis ear",(x,ear_y,floor_z+height*.50),(.021,.004,height),
            .0018,mat["paint"],collection)
        cylinder(BRAKE+" | clevis pin end",(x,ear_y+side*.003,z),.006,.003,collection,mat["steel"])
    for offset in (-.022,.022):
        spindle(BRAKE+" | captive flange fastener",(x+offset,y,floor_z+.005),.0038,.003,
                mat["steel"],collection,axis="Z")
    arm=path(BRAKE+" | bent linkage",[anchor,(x-.033,y,z+.011),
        (foot[0]+.022,foot[1],foot[2]-.017),(foot[0],foot[1],foot[2]-.012)],.0078,mat["paint"],collection)
    attach(arm,pivot)
    pad_with_tread(BRAKE,foot,(.055,.074,.010),6,.20,collection,mat,pivot,stagger)
    excursions(pivot,BRAKE,-24)
    return [pivot.name], {"floor_surface_m":floor_z,"gasket_overlap_m":.0015,
                          "pad_rest_m":list(foot),"finish":"molded rubber over painted stamped steel"}


def parking_mount(collection, mat, position, floor_z):
    x,y,z=position
    box(PARK+" | stamped floor flange",(x,y,floor_z+.001),(.066,.037,.005),.0018,mat["paint"],collection)
    height=z-floor_z+.003
    for side in (-1,1):
        box(PARK+" | ratchet bracket flank",(x,y+side*.010,floor_z+height*.5),(.036,.005,height),
            .0015,mat["paint"],collection)
    cylinder(PARK+" | enclosed pin",position,.007,.026,collection,mat["steel"])


def act_park_brake(collection, mat, position):
    x,y,z=position
    pivot=new_pivot(PARK+" pivot",position,collection)
    parking_mount(collection,mat,position,.2675)
    bar=path(PARK+" | steel lever",[(x,y,z),(x+.040,y,z+.024),(x+.122,y,z+.060)],.010,mat["paint"],collection)
    grip=path(PARK+" | rubber grip",[(x+.084,y,z+.045),(x+.145,y,z+.068)],.015,mat["rubber"],collection)
    button=spindle(PARK+" | release button",(x+.156,y,z+.071),.007,.012,mat["steel"],collection)
    for item in (bar,grip,button):
        attach(item,pivot)
    excursions(pivot,PARK,-28)
    return pivot.name


def re_v1(collection, mat):
    # Separate the factory-style pad and arm already in the joined workshop copy.
    pivot = new_pivot(BRAKE+" pivot",(.697,-.206,.382),collection)
    def pad(a,b,n):
        return .55 < a[0] < .58 and .59 < b[0] < .62 and -.26 < a[1] < -.22 and -.18 < b[1] < -.15 and .44 < a[2] < .47
    def arm(a,b,n):
        return .56 < a[0] < .60 and .69 < b[0] < .72 and -.24 < a[1] < -.20 and -.21 < b[1] < -.17 and .35 < a[2] < .39 and b[2] < .49
    for label,rule,mesh in (("donor pad",pad,"Rickshaw_Finish_16"),("original arm",arm,"Rickshaw_Finish_10")):
        obj=bpy.data.objects[mesh]
        if not split(obj,rule,BRAKE+" | "+label,collection,pivot):
            raise RuntimeError(f"RE v1 {label} was not found at the audited dimensions")
    bpy.data.objects.remove(bpy.data.objects[BRAKE+" | donor pad"],do_unlink=True)
    arm_obj=bpy.data.objects[BRAKE+" | original arm"]
    arm_obj.data.materials.clear()
    arm_obj.data.materials.append(mat["paint"])
    # The donor shank ends at the old solid pad's top. Recess its terminal section
    # under the new backing shoe while preserving the floor entry and arm silhouette.
    bpy.context.view_layer.update()
    world=arm_obj.matrix_world.copy()
    inverse=world.inverted()
    for vertex in arm_obj.data.vertices:
        point=world@vertex.co
        point.z -= .014*min(max((.644-point.x)/.055,0),1)
        vertex.co=inverse@point
    arm_obj.data.update()
    pad_with_tread(BRAKE,(.584,-.206,.458),(.055,.074,.010),6,.16,collection,mat,pivot)
    # The original arm rises through the mat to a below-floor pivot.
    for side in (-1,1):
        box(BRAKE+" | floor slot seal lip",(.684,-.206+side*.015,.385),(.051,.006,.004),.0014,
            mat["rubber"],collection)
    excursions(pivot,BRAKE,-19)
    return [pivot.name], {"service_brake":"Original below-floor arm and pivot with Bajaj-pattern molded replacement cover",
                          "floor_surface_m":.3845, "gasket_overlap_m":.0015}


def handlebar_clutch(collection, label, anchor, named):
    pivot=new_pivot(CLUTCH+" pivot",anchor,collection)
    obj=bpy.data.objects[named]
    attach(obj,pivot)
    excursions(pivot,label,-14,(0,0,1))
    return pivot.name


def re_deluxe(collection,mat):
    pivots, info=rickshaw_new_brake(collection,mat,(.592,-.248,.295),(.512,-.251,.364),.2675)
    pivots.append(handlebar_clutch(collection,CLUTCH,(.671,.176,.882),"Left clutch lever"))
    pivots.append(act_park_brake(collection,mat,(.238,-.276,.311)))
    return pivots, info


def bhushan(collection,mat):
    obsolete=bpy.data.objects["Material.041"]
    corners=[obsolete.matrix_world@Vector(corner) for corner in obsolete.bound_box]
    if min(v.x for v in corners)<.63 or max(v.x for v in corners)>.80:
        raise RuntimeError("The two inherited red blocks no longer match the audited footwell envelope")
    bpy.data.objects.remove(obsolete,do_unlink=True)
    pivots, info=rickshaw_new_brake(collection,mat,(.751,-.325,.286),(.687,-.325,.354),.2608,.19)
    pivots.append(handlebar_clutch(collection,CLUTCH,(.613,.192,.819),"Left clutch lever"))
    info["service_brake"]="Removed the two red placeholder blocks and fitted one right service-brake pad"
    return pivots, info


def maxima(collection,mat):
    pivot=new_pivot(BRAKE+" pivot",(1.112,-.311,.596),collection)
    original_arm=bpy.data.objects["Right brake pedal bent steel arm"]
    original_arm.data.materials.clear()
    original_arm.data.materials.append(mat["paint"])
    attach(original_arm,pivot)
    for obj in tuple(bpy.context.scene.objects):
        if obj.name=="Right foot brake rubber pad" or obj.name.startswith("Brake pedal molded grip rib"):
            bpy.data.objects.remove(obj,do_unlink=True)
    pad_with_tread(BRAKE,(.940,-.317,.671),(.055,.074,.010),6,.35,collection,mat,pivot)
    cylinder(BRAKE+" | master cylinder pivot collar",(1.112,-.330,.596),.007,.006,collection,mat["steel"])
    excursions(pivot,BRAKE,-17)
    clutch=handlebar_clutch(collection,CLUTCH,(1.070,.261,1.050),"Left hand clutch lever")
    park=new_pivot(PARK+" pivot",(.450,.397,.613),collection)
    parking_mount(collection,mat,(.450,.397,.613),.582)
    for name in ("Parking brake lever","Parking brake grip"):
        attach(bpy.data.objects[name],park)
    excursions(park,PARK,-22)
    return [pivot.name,clutch,park.name],{"service_brake":"Cargo-specific arm and master-cylinder support retained with the shared Bajaj rubber pad",
                                        "floor_surface_m":.582,"parking_mount_overlap_m":.0015}


def pulsar(collection,mat):
    pivot=new_pivot("Right rear brake pivot",(-.120,-.114,.294),collection)
    mat["paint"] = bpy.data.materials["aluminio_negro.003"]
    cylinder("Right rear brake | black rearset mount",(-.120,-.116,.294),.011,.014,collection,mat["paint"])
    cylinder("Right rear brake | recessed hinge pin",(-.120,-.125,.294),.005,.003,collection,mat["steel"])
    hardware=path("Right rear brake | bent steel toe extension",
        [(-.120,-.114,.294),(-.064,-.129,.283),(-.008,-.145,.279),(.027,-.175,.281)],.0057,
        mat["paint"],collection)
    attach(hardware,pivot)
    pad_with_tread("Right rear brake",(.034,-.184,.288),(.039,.044,.008),4,.09,collection,mat,pivot)
    excursions(pivot,"Right rear brake",16)
    return [pivot.name], {"foot_pegs":"Inherited front and pillion rubber pegs preserved",
                         "gear_change":"Original left toe-only shifter preserved"}


def classic(collection,mat):
    chrome=bpy.data.materials["satin-chrome"]
    for y in (-.148,.148):
        word = "left" if y>0 else "right"
        sign=math.copysign(1,y)
        cylinder(f"{word} rider peg | frame-side boss",(-.142,sign*.108,.295),.018,.031,collection,mat["paint"])
        cylinder(f"{word} rider peg | support shaft",(-.142,y,.295),.011,.088,collection,mat["paint"])
        grip_center=y+math.copysign(.053,y)
        cylinder(f"{word} rider peg | molded grip",(-.142,grip_center,.295),.014,.085,collection,mat["rubber"])
        for step in range(4):
            cylinder(f"{word} rider peg | grip groove",(-.142,grip_center+(step-1.5)*.016,.295),.0147,.003,
                     collection,mat["rubber"])
    brake=new_pivot("Right rear brake pivot",(-.142,-.122,.285),collection)
    cylinder("Right rear brake | bronze-bushed pivot",(-.142,-.119,.285),.011,.017,collection,mat["paint"])
    arm=path("Right rear brake | curved steel arm",[(-.142,-.122,.285),(-.08,-.133,.278),(-.025,-.156,.287),
                    (.018,-.176,.310)],.0074,chrome,collection)
    attach(arm,brake)
    pad_with_tread("Right rear brake",(.025,-.181,.318),(.046,.047,.008),4,.10,collection,mat,brake)
    excursions(brake,"Right rear brake",15)
    shift=new_pivot("Left heel-toe shifter pivot",(-.137,.126,.286),collection)
    cylinder("Left gear change | selector shaft spline boss",(-.137,.112,.286),.012,.028,collection,mat["paint"])
    rocker=path("Left foot | pressed heel-toe shift rocker",
       [(-.269,.178,.316),(-.213,.150,.294),(-.137,.126,.286),(-.079,.147,.306),(.001,.171,.311)],.0075,
       chrome,collection)
    attach(rocker,shift)
    for label,x,y,z in (("toe",.002,.191,.310),("heel",-.263,.194,.316)):
        obj=cylinder(f"Left gear change | {label} rubber", (x,y,z), .012,.049,collection,mat["rubber"])
        attach(obj,shift)
        for index in range(4):
            edge=cylinder(f"Left gear change | {label} rib",(x,y+(index-1.5)*.010,z),.0127,.0025,collection,mat["rubber"])
            attach(edge,shift)
    excursions(shift,"Left heel shift",-11)
    excursions(shift,"Left toe shift",11)
    return [brake.name,shift.name], {"gear_change":"Separate left heel-toe rocker patterned after UCE Classic",
                                  "brake":"Right foot pedal ahead of the boot peg"}


def activa(collection,mat):
    rig=next(o for o in bpy.context.scene.objects if o.type=="ARMATURE" and "Steer" in o.pose.bones)
    hinge=new_pivot("Left rear brake lock pawl pivot",(.338,.221,1.025),collection)
    mat["paint"] = bpy.data.materials["Activa centre stand | satin black steel"]
    pin=spindle("Left rear brake lock | steel pin",(.338,.221,1.025),.0047,.007,mat["steel"],collection,axis="Z")
    socket=box("Left rear brake lock | lever perch collar",(.335,.220,1.021),(.016,.012,.008),.0016,
               mat["paint"],collection)
    latch=path("Left rear brake lock | thumb catch",[(.338,.221,1.027),(.349,.236,1.033),
                (.343,.253,1.032)],.004,mat["paint"],collection)
    tab=box("Left rear brake lock | raised fingertip tab",(.343,.253,1.033),(.012,.013,.006),
            .002,mat["rubber"],collection)
    attach_bone(hinge,rig,"Steer")
    attach_bone(pin,rig,"Steer")
    attach_bone(socket,rig,"Steer")
    for piece in (latch,tab):
        attach(piece,hinge)
    excursions(hinge,"Left rear brake lock",16,(0,0,1))
    return [hinge.name], {"brake_layout":"Stock twin hand levers retained; left parking pawl added, floorboard unobstructed"}


ACTIONS = dict(zip(MODELS,(activa,pulsar,classic,re_v1,re_deluxe,bhushan,maxima),strict=True))

VIEWS = {
    "activa-6g-dlx":[((-.26,1.02,1.40),(.330,.224,1.031),47),
                     ((.115,.447,1.213),(.337,.232,1.029),70)],
    "pulsar-135-ls":[((.28,-.83,.51),(-.004,-.164,.297),59)],
    "classic-350-uce":[((.09,1.10,.54),(-.106,.138,.311),64),
                       ((.13,-1.25,.50),(-.103,-.130,.306),61)],
    "bajaj-re-v1":[((.622,-.107,.776),(.593,-.205,.434),42),
                   ((.622,-.107,.776),(.59,-.205,.434),27)],
    "bajaj-re-deluxe-v2":[((.552,-.151,.686),(.518,-.246,.342),39),
                          ((.552,-.151,.686),(.496,-.246,.345),24)],
    "bhushan-mumbai-auto":[((.587,-.225,.615),(.715,-.320,.328),38),
                           ((.55,-.12,.70),(.58,-.30,.34),30)],
    "maxima-c":[((.795,-.218,.940),(.959,-.311,.652),45),
                ((.79,-.16,1.03),(.86,-.26,.67),27)],
}


def render(out, view, index):
    eye, target, lens=view
    scene=bpy.context.scene
    camera=scene.camera
    if camera is None:
        data=bpy.data.cameras.new("Rider control review camera")
        camera=bpy.data.objects.new(data.name,data)
        scene.collection.objects.link(camera)
        scene.camera=camera
    camera.data.type="PERSP"
    camera.data.lens=lens
    camera.data.clip_start=.011
    camera.location=eye
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat("-Z","Y").to_euler()
    light=bpy.data.lights.new("Rider-control review fill","AREA")
    light.energy=55 if out.name in {"pulsar-135-ls","classic-350-uce"} else 11
    light.size=.39
    obj=bpy.data.objects.new(light.name,light)
    scene.collection.objects.link(obj)
    obj.location=Vector(eye)+Vector((.013,.080,.050))
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
    scene.render.resolution_x=640
    scene.render.resolution_y=416
    scene.render.resolution_percentage=100
    scene.cycles.samples=4
    scene.cycles.use_denoising=True
    if scene.render.engine=="BLENDER_WORKBENCH":
        scene.render.engine="CYCLES"
        light.energy=18 if index==2 else 53
        scene.view_settings.view_transform="AgX"
    clip_pose(scene,[],1)
    scene.render.filepath=str(out/f"controls-{index}.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(obj,do_unlink=True)


def export_index(glb):
    with glb.open("rb") as file:
        magic,version,length,chunk,kind=struct.unpack("<4sIII4s",file.read(20))
        if (magic,version,length,kind)!=(b"glTF",2,glb.stat().st_size,b"JSON"):
            raise RuntimeError(f"Invalid export for {glb}")
        return json.loads(file.read(chunk))


def build(model, models_only):
    target=HERE/model
    target.mkdir(exist_ok=True)
    source=FLEET/MODELS[model]
    bpy.ops.wm.open_mainfile(filepath=str(source))
    col=bpy.data.collections.new("Reference checked rider controls")
    bpy.context.scene.collection.children.link(col)
    bpy.context.scene.render.fps=30
    pivots, info=ACTIONS[model](col,materials(model))
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    all_tracks=[t for o in bpy.context.scene.objects if o.animation_data for t in o.animation_data.nla_tracks]
    for t in all_tracks:
        t.mute=False
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target/"Controls.blend"))
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.context.scene.objects:
        studio=any("studio" in c.name.casefold() or c.name=="Photography" for c in o.users_collection)
        if o.type in ("MESH","EMPTY","ARMATURE","CURVE","FONT") and not studio and not o.name.lower().startswith(
                ("studio floor", "studio backdrop", "reference cabin fill")):
            o.select_set(True)
    glb=target/"Controls.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",use_selection=True,
                             export_apply=True,export_animation_mode="NLA_TRACKS")
    data=export_index(glb)
    nodes=data["nodes"]
    names={entry["name"]:i for i,entry in enumerate(nodes)}
    clips={a["name"]:len(a["channels"]) for a in data["animations"]}
    targets={c["target"]["node"] for a in data["animations"] for c in a["channels"]
             if c["target"]["path"]=="rotation"}
    if any(names[pivot] not in targets or not nodes[names[pivot]].get("children") for pivot in pivots):
        raise RuntimeError(f"One or more control rigs did not export for {model}")
    matname=model+" | molded charcoal elastomer"
    rubber=next(m for m in data["materials"] if m["name"]==matname)
    if "normalTexture" not in rubber:
        raise RuntimeError(f"Rubber grain normal map did not export for {model}")
    if model=="activa-6g-dlx":
        inherited={"Steering","Underseat","Ride","CentreStand","FuelLid","FuelCap",
                   "FuelRelease","SeatRelease","HighBeamSwitch","PassingSwitch"}
        if inherited - clips.keys():
            raise RuntimeError(f"Activa inherited clip regression: {inherited-clips.keys()}")
    receipt={"model":model,"source":MODELS[model],"animated_control_pivots":pivots,
             "glb_clips":clips,"rubber_material":matname,"rubber_normal_map":True,"references":info}
    (target/"verification.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("RIDER-CONTROLS-OK",model,clips,flush=True)
    if not models_only:
        render_model(model)


def render_model(model):
    target=HERE/model
    bpy.ops.wm.open_mainfile(filepath=str(target/"Controls.blend"))
    for index,view in enumerate(VIEWS[model],start=1):
        render(target,view,index)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs="+",choices=MODELS)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--models-only",action="store_true")
    modes.add_argument("--proofs-only",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for title in args.models:
        if args.proofs_only:
            render_model(title)
        else:
            build(title,args.models_only)

