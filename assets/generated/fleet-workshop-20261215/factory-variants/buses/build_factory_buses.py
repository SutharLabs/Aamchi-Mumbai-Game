"""Build three period BEST rig variants without replacing the current workshop."""
import argparse
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector


OUTPUT=Path(__file__).resolve().parent
WORKSHOP=OUTPUT.parents[1]
SOURCE=WORKSHOP/"curvature-review"/"bus-wheel-housings"/"10-final-seams"
sys.path.insert(0,str(WORKSHOP/"buses"))
from rebuild_buses import Finishes, Pieces
from workshop_buses import area, studio


def json_receipt(path,data):
    path.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")


def local_anchor(parent,name,location):
    child=bpy.data.objects.new(name,None)
    parent.users_collection[0].objects.link(child)
    child.parent=parent
    child.location=location
    bpy.context.view_layer.update()
    return child


def bounds(obj):
    return [obj.matrix_world@Vector(v) for v in obj.bound_box]


def meshes():
    return [o for o in bpy.context.scene.objects if o.type in {"MESH","EMPTY"}]


def wire_parent(obj,parent):
    original=obj.matrix_world.copy()
    obj.parent=parent
    obj.matrix_world=original


def key_rotation(obj, axis, sequence):
    obj.rotation_mode="XYZ"
    for frame, degrees in sequence:
        obj.rotation_euler[axis]=math.radians(degrees)
        obj.keyframe_insert(data_path="rotation_euler",index=axis,frame=frame,group=obj.name)


def k7_x(x):
    old=(-4.6375,-3.68,-2.96,-2.24,1.53,2.25,2.97,4.69)
    new=(-4.45,-2.86,-2.14,-1.42,1.54,2.26,2.98,4.45)
    for i in range(1,len(old)):
        if x<=old[i]:
            return new[i-1]+(x-old[i-1])*(new[i]-new[i-1])/(old[i]-old[i-1])
    return new[-1]+x-old[-1]


def k7_point(point,name):
    x,y,z=point
    if name.startswith(("BEST  ELECTRIC  AC","BEST ELECTRIC AC")):
        z+=.09
    if name.startswith("Outer corner wheel housing seal"):
        y*=.969
    if name.startswith(("Low-floor chassis deck","Central floor service hatch")):
        z+=.33
    elif z>2.755:
        z=2.755+(z-2.755)*(.175/.518)
    elif name.startswith(("Closed cabin housing","Outer corner wheel housing seal")) and z<.993:
        z=.632+(z-.302)*(.361/.691)
    elif name.startswith(("Grab pole with floor foot","Rubber pole boot")) and z<2.34:
        z+=.33*max(0,(2.34-z)/(2.34-.36))
    elif name.startswith(("Injection moulded seat pan","Seamed woven seat","Curved polypropylene seat back",
                          "Wear strip on upper grab edge","Seat pedestal frame")):
        if all(abs(x-row)>.48 for row in (-2.75,2.30)):
            z+=.33
    return Vector((k7_x(x),y*(2.465/2.55),z))


def wheel_root(obj):
    while obj:
        if obj.name.endswith(" pivot") and "wheel" in obj.name.lower():
            return obj
        obj=obj.parent
    return None


def fit_electric_envelope():
    for obj in list(bpy.context.scene.objects):
        if obj.type!="MESH" or wheel_root(obj):
            continue
        if obj.data.users>1:
            obj.data=obj.data.copy()
        transform=obj.matrix_world
        inv=transform.inverted_safe()
        for v in obj.data.vertices:
            v.co=inv@k7_point(transform@v.co,obj.name)
        obj.data.update()
    for obj in bpy.context.scene.objects:
        if obj.type=="EMPTY" and wheel_root(obj)==obj:
            x,y,z=obj.location
            obj.location=(k7_x(x),y*(2.465/2.55),z)
            obj["original_pivot_unreal_cm"]=[obj.location.x*100,-obj.location.y*100,obj.location.z*100]
    bpy.context.view_layer.update()


def open_side_panel(obj, left, right, floor, top, minimum_y=.90):
    world=obj.matrix_world.copy()
    pts=bounds(obj)
    if not (max(v.y for v in pts)>minimum_y and min(v.x for v in pts)<right
            and max(v.x for v in pts)>left and max(v.z for v in pts)>floor and min(v.z for v in pts)<top):
        return 0
    scene_mesh = bpy.context.evaluated_depsgraph_get()
    full = bpy.data.meshes.new_from_object(obj.evaluated_get(scene_mesh))
    obj.modifiers.clear()
    obj.data=full
    inv=world.inverted_safe()
    mesh=bmesh.new()
    mesh.from_mesh(full)
    for position,normal in (((left,0,0),(1,0,0)),((right,0,0),(1,0,0)),
                            ((0,0,floor),(0,0,1)),((0,0,top),(0,0,1)),((0,minimum_y,0),(0,1,0))):
        bmesh.ops.bisect_plane(mesh,geom=[*mesh.verts,*mesh.edges,*mesh.faces],dist=.00003,
                              plane_co=inv@Vector(position),plane_no=(world.to_3x3().transposed()@Vector(normal)).normalized())
    faces=[]
    for f in mesh.faces:
        center=world@f.calc_center_median()
        if left < center.x < right and center.y>minimum_y and floor<center.z<top:
            faces.append(f)
    bmesh.ops.delete(mesh,geom=faces,context="FACES")
    mesh.to_mesh(full)
    mesh.free()
    full.update()
    return len(faces)


SIDE_NAMES=("Continuous flush AC glazing","Bonded glass","Silver belt stripe","Aerodynamic crimson cant rail",
            "Contoured rocker, doors and fenders","Interior recessed pillar","Flush glass silicone seam")


def door_leaf(p,glass,root,inside,direction,floor,top,closed_angle):
    jamb_x=root.location.x
    y=root.location.y
    x_mid=jamb_x+direction*inside*.5
    height=top-floor-.064
    mid_z=(floor+top)*.5
    objs=[]
    for x in (jamb_x+.020*direction,jamb_x+(inside-.017)*direction):
        objs.append(p.box("Glazed leaf vertical extrusion",(x,y,mid_z),(.033,.042,height),"black grip",.006))
    for z in (floor+.041,top-.050,1.115):
        objs.append(p.box("Glazed leaf transverse rail",(x_mid,y,z),(inside-.022,.041,.055),"black grip",.007))
    pane=p.box("Safety glass in moving leaf",(x_mid,y+.002,mid_z),(inside-.061,.012,height-.067),"sky liner",.004)
    pane.data.materials[0]=glass
    objs.append(pane)
    objs.append(p.box("Vertical compressible pinch strip",
                      (jamb_x+direction*(inside-.005),y+.005,mid_z),(.040,.031,height-.045),"black grip",.005))
    for obj in objs:
        wire_parent(obj,root)
    key_rotation(root,2,closed_angle)


def k7_doors(body,parts):
    for obj in list(bpy.context.scene.objects):
        if obj.name.startswith(("Front boarding door","Center exit door")):
            bpy.data.objects.remove(obj,do_unlink=True)
    all_spans=[]
    glass=bpy.data.materials["Flush Bonded AC Glass"]
    side=1.229
    floor,top=.462,2.465
    for number,(label,a,b) in enumerate((("Front",2.94,4.06),("Centre",-.18,.96))):
        left,right=k7_x(a),k7_x(b)
        removed={obj.name:cut for obj in list(bpy.context.scene.objects) if obj.type=="MESH"
                 and obj.name.startswith(SIDE_NAMES)
                 and (cut:=open_side_panel(obj,left,right,.423,top))}
        deck=bpy.data.objects["Low-floor chassis deck"]
        removed[deck.name]=open_side_panel(deck,left,right,.598,.676,minimum_y=1.005)
        span=(left+right)*.5
        for x in (left-.022,right+.022):
            parts.box(label+" doorway aluminium jamb",(x,side,.5*(floor+top)),(.045,.060,top-floor),"pressed steel",.010)
        parts.box(label+" overhead actuator casing",(span,side-.036,top+.022),
                  (right-left+.055,.145,.078),"black grip",.014)
        parts.box(label+" intermediate threshold",(span,side-.105,.456),(right-left,.224,.038),"steel stair",.006)
        parts.box(label+" step inner riser",(span,side-.205,.551),(right-left,.031,.196),"black grip",.006)
        parts.box(label+" yellow nosing",(span,side+.005,.479),(right-left-.042,.023,.014),"safety yellow",.006)
        for offset,direction in ((left,1),(right,-1)):
            pivot=local_anchor(body,label+(" forward door drive" if direction<0 else " rear door drive"),
                               (offset+direction*.025,side+.007,0))
            pivot["mechanism"]="inward paired swing"
            pivot["axis"]="vertical"
            sign=-direction
            start=1 if number==0 else 28
            rotation=((1,0),(start,0),(start+20,sign*88),(91,sign*88),(113,0))
            door_leaf(parts,glass,pivot,(right-left)*.5-.038,direction,floor,top,rotation)
        all_spans.append({"name":label,"opening_x_m":[left,right],"height_m":top-floor,"trimmed_faces":removed})
    return all_spans


def disc(p,name,at,radius,depth,finish):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=radius,depth=depth,location=at,
                                        rotation=(0,math.pi*.5,0))
    obj=p.add(bpy.context.object,name,finish)
    bevel=obj.modifiers.new("Rounded reflector rim","BEVEL")
    bevel.segments=4
    bevel.width=min(.008,depth*.31)
    return obj


def lamp_bowl(p,name,at,radius,finish):
    disc(p,name+" recessed housing",(at[0]-.016,at[1],at[2]),radius*1.15,.042,"black grip")
    disc(p,name+" reflector",at,radius,.024,"pressed steel")
    disc(p,name+" domed optic",(at[0]+.012,at[1],at[2]),radius*.91,.015,finish)


def electric_lighting(parts):
    for obj in list(bpy.context.scene.objects):
        if obj.name.startswith(("LED projector lamp","LED DRL brow","Lower fog LED","Front silver V smile")):
            bpy.data.objects.remove(obj,do_unlink=True)
    for side in (-1,1):
        lamp_bowl(parts,"K7 dipped beam",(4.419,side*.87,.762),.096,"sky liner")
        lamp_bowl(parts,"K7 main beam",(4.448,side*.655,.758),.078,"sky liner")
        lamp_bowl(parts,"K7 low-set fog lamp",(4.421,side*.875,.423),.054,"sky liner")
        parts.box("K7 outer amber indicator",(4.363,side*1.008,.846),(.032,.112,.046),"safety yellow",.010)


def electric_wipers(body,p):
    for obj in list(bpy.context.scene.objects):
        if obj.name.startswith(("Parked wiper arm","Wiper rubber blade","Windscreen spindle")):
            bpy.data.objects.remove(obj,do_unlink=True)
    for side,label in ((1,"Curbside"),(-1,"Driver side")):
        origin=(k7_x(4.57),side*.55,1.12)
        root=local_anchor(body,label+" opposed wiper spindle",origin)
        root.rotation_euler.y=-.22
        bpy.context.view_layer.update()
        disc(p,label+" wiper spindle bearing",origin,.026,.022,"black grip")
        arm=p.tube(label+" sprung wiper arm",[origin,(origin[0]-.02,side*.31,1.17),(origin[0]-.05,side*.12,1.24)],.009,"black grip")
        blade=p.tube(label+" rubber blade",( (origin[0]-.055,side*.08,1.205),(origin[0]-.041,side*.27,1.245)),.010,"black grip")
        for obj in (arm,blade):
            wire_parent(obj,root)
        key_rotation(root,0,[(1,0),(68,0),(84,-side*53),(104,0),(122,0)])


def classic_service(model,p):
    double=model=="classic-double"
    for pivot in sorted((o for o in bpy.context.scene.objects if o.type=="EMPTY" and "wiper" in o.name.lower()),key=lambda ob: ob.name):
        side=1 if pivot.location.y>0 else -1
        key_rotation(pivot,0,[(1,0),(61,0),(76,-side*31),(91,0),(114,0)])
    if double:
        # Rear in-service open platform and fixed upright in the survivor photographs.
        pole=p.tube("Platform entrance grab tube",[(-4.41,1.18,.81),(-4.41,1.18,1.88),
                                                  (-4.34,1.15,2.09),(-4.13,1.15,2.14)],.018,"pressed steel")
        for at in ((-4.41,1.180,.84),(-4.14,1.150,2.14)):
            p.box("Passenger grab tube reinforced bracket",at,(.094,.066,.075),"green enamel",.011)
        return {"boarding":"open rear platform", "operations":["opposed windscreen wipers"]}
    for name,degrees in (("BestBusDoorFront pivot",90),("BestBusDoorRear pivot",-90)):
        pivot=bpy.data.objects[name]
        key_rotation(pivot,2,[(1,0),(24,degrees),(58,degrees),(86,0),(114,0)])
    # The FRP cowl has a separate lower return panel and contrasting fastener pads.
    for sign in (-1,1):
        p.tube("MUTP moulded lower apron edge",[(4.502,sign*.24,.554),(4.510,sign*.64,.544),
                                               (4.482,sign*1.095,.57),(4.410,sign*1.184,.629)],
               .008,"red")
    return {"boarding":"paired front entry leaves","operations":["front entry open and close","opposed windscreen wipers"]}


def export(path, objects, animate=False):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,
                              export_apply=True,export_extras=True,export_animations=animate,
                              export_animation_mode="SCENE")


def render(model,result,camera_names=None):
    scene,camera,bounce=studio()
    scene.render.threads=2
    scene.cycles.samples=5
    scene.render.resolution_x,scene.render.resolution_y=780,510
    has_opening=model!="classic-double"
    open_frame=67 if model=="electric-ac" else 44
    views={"front":((11.4,8.8,4.4),(0,0,1.49),49,1),
           "operation":((2.5,7.7,2.4),(1.1,0,1.46),42,open_frame if has_opening else 76),
           "step":((-7.0,4.7,1.84),(-3.0,.66,1.15),49,1),
           "wipers":((8.4,1.9,2.54),(4.0,0,1.76),50,84 if model=="electric-ac" else 76)}
    if model=="classic-single":
        views["operation"]=((5.8,6.9,2.56),(2.8,.65,1.3),45,44)
    elif model=="classic-double":
        views["operation"]=((-7.6,5.1,2.05),(-3.2,.38,1.30),45,1)
        views["stairs"]=((-4.15,-.22,1.53),(-1.43,-.71,2.46),21,1)
        views["upper-deck"]=((-2.93,0,3.78),(3.0,0,3.75),21,1)
    else:
        views["operation"]=((2.52,9.2,2.52),(1.2,.84,1.43),49,67)
    for label,(eye,focus,lens,frame) in views.items():
        if camera_names and label not in camera_names:
            continue
        scene.frame_set(frame)
        for light in bounce:
            light.hide_render=label not in {"stairs","upper-deck"}
            light.location.z=4.35 if label=="upper-deck" else 2.23
        for light_name in ("Face light","Softbox curb"):
            bpy.data.objects[light_name].hide_render=label=="wipers"
        fill=None
        if label=="wipers":
            fill=area("Off-axis windscreen fill",(6.2,-7.1,4.9),(3.7,0,1.73),
                      1000,5,(.92,.96,1),camera.users_collection[0])
        camera.location=eye
        camera.rotation_euler=(Vector(focus)-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.data.lens=lens
        scene.render.filepath=str(result/(label+".png"))
        bpy.ops.render.render(write_still=True)
        if fill is not None:
            bpy.data.objects.remove(fill,do_unlink=True)


def build(model, camera_names):
    out=OUTPUT/model
    out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE/model/"WheelHousings.blend"),load_ui=False)
    body=bpy.data.objects["Body pivot"]
    p=Pieces(body.users_collection[0],body,Finishes(model,out/"paint"))
    data={"model":model,"source":str(SOURCE/model/"WheelHousings.blend"),
          "appearance_slots":{"paint":f"{model} / red","wheel_geometry":"Four independent wheel pivot assemblies",
                              "wrap":"Removable body overlays using the existing body UV maps"}}
    if model=="electric-ac":
        fit_electric_envelope()
        data["doors"]=k7_doors(body,p)
        electric_lighting(p)
        electric_wipers(body,p)
        data["operations"]=["independent front and centre door open and close","opposed wiper sweep"]
        data["wheelbase_m"]=4.40
    else:
        data.update(classic_service(model,p))
    bpy.context.scene.frame_end=122
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    all_objs=meshes()
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"FactoryBus.blend"),compress=True)
    export(out/"FactoryBus.glb",all_objs,True)
    json_receipt(out/"revision.json",data)
    render(model,out,camera_names)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("models",type=lambda names:names.split(","))
    parser.add_argument("--views",type=lambda names:names.split(","))
    parser.add_argument("--capture-existing",action="store_true")
    options=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for model_name in options.models:
        if options.capture_existing:
            target=OUTPUT/model_name
            bpy.ops.wm.open_mainfile(filepath=str(target/"FactoryBus.blend"),load_ui=False)
            render(model_name,target,options.views)
        else:
            build(model_name,options.views)
