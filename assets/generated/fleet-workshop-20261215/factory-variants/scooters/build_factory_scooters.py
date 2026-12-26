"""Export independently animated, reference-led scooter hardware."""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
WORKSHOP=HERE.parents[1]
sys.path[:0]=[str(HERE), str(WORKSHOP/"two-wheelers")]
from inspect_fleet import scene_for_review
from inspect_parts import assembly
from rework_fleet import bind, export_glb, paint, plate, rod


ACTIVA_SOURCE=WORKSHOP/"curvature-review/scooters/activa/Scooter.blend"
VINISH_SOURCE=WORKSHOP/"curvature-review/scooters/vinish/Scooter.blend"


def part(parent,name,pivot,bone="Body"):
    obj=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(obj)
    obj.location=pivot
    bpy.context.view_layer.update()
    return bind(obj,parent,bone) if parent else obj


def mesh_part(name,vertices,faces,material,parent,uv=None):
    data=bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.materials.append(material)
    if uv:
        layer=data.uv_layers.new(name="Retained paint atlas")
        for loop in data.loops:
            layer.data[loop.index].uv=uv[loop.vertex_index]
    for face in data.polygons:
        face.use_smooth=True
    data.update()
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return bind(obj,parent,"Body")


def erase(data, ids, inverse=False):
    editing=bmesh.new()
    editing.from_mesh(data)
    faces=[p for p in editing.faces if (p.index in ids) != inverse]
    if not faces:
        raise RuntimeError("Could not isolate the source service panel")
    bmesh.ops.delete(editing,geom=faces,context="FACES")
    editing.to_mesh(data)
    editing.free()
    data.update()


def detached(body, ids, target, name):
    duplicate=bpy.data.objects.new(name,body.data.copy())
    bpy.context.scene.collection.objects.link(duplicate)
    duplicate.matrix_world=body.matrix_world.copy()
    erase(duplicate.data,ids,inverse=True)
    return bind(duplicate,target)


def report_entries(records, ids):
    selected=[record for record in records if record["id"] in ids]
    if {entry["id"] for entry in selected} != set(ids):
        raise RuntimeError("Activa source changed. Rescan the service panel and brackets.")
    return {face for record in selected for face in record["faces"]}


def animate(obj,name,samples,start,path="rotation_euler",axis=1,lift=None):
    """Store one independently selectable glTF animation track."""
    if path=="rotation_euler" and obj.rotation_mode!="XYZ":
        rotation=obj.matrix_basis.to_quaternion()
        obj.rotation_mode="XYZ"
        obj.rotation_euler=rotation.to_euler("XYZ")
    original=getattr(obj,path).copy()
    obj.animation_data_create()
    for frame,value in samples:
        getattr(obj,path)[axis]=value
        obj.keyframe_insert(data_path=path,index=axis,frame=frame)
    original_location=obj.location.copy()
    if lift:
        for frame,value in lift:
            obj.location=original_location+Vector((0,0,value))
            obj.keyframe_insert(data_path="location",frame=frame)
        obj.location=original_location
    action=obj.animation_data.action
    action.name=name+" | "+obj.name
    track=obj.animation_data.nla_tracks.new()
    track.name=name
    strip=track.strips.new(name,start,action)
    strip.extrapolation="NOTHING"
    obj.animation_data.action=None
    setattr(obj,path,original)


def polygon_split(polygon,a,b):
    def distance(vertex):
        p=vertex[0]
        return (b[0]-a[0])*(p.y-a[1])-(b[1]-a[1])*(p.x-a[0])
    inside,outside=[],[]
    for i,finish in enumerate(polygon):
        start=polygon[i-1]
        first,last=distance(start),distance(finish)
        if (first>=0)!=(last>=0):
            proportion=first/(first-last)
            crossed=(start[0].lerp(finish[0],proportion),start[1].lerp(finish[1],proportion))
            inside.append(crossed)
            outside.append(crossed)
        (inside if last>=0 else outside).append(finish)
    return inside,outside


def open_deck(body,ids,opening,rig):
    result=[]
    vertices,uv,polys=[],[],[]
    atlas=body.data.uv_layers.active.data
    for index in ids:
        face=body.data.polygons[index]
        fragment=[(body.matrix_world @ body.data.vertices[body.data.loops[i].vertex_index].co,atlas[i].uv.copy()) for i in face.loop_indices]
        for i,end in enumerate(opening):
            fragment,outside=polygon_split(fragment,opening[i-1],end)
            if len(outside)>=3:
                result.append(outside)
            if len(fragment)<3:
                break
    joined={}
    for fragment in result:
        for i in range(1,len(fragment)-1):
            tri=(fragment[0],fragment[i],fragment[i+1])
            if (tri[1][0]-tri[0][0]).cross(tri[2][0]-tri[0][0]).length<1e-9:
                continue
            face=[]
            for p,u in tri:
                key=tuple(round(value,6) for value in (*p,*u))
                if key not in joined:
                    joined[key]=len(vertices)
                    vertices.append(p)
                    uv.append(u)
                face.append(joined[key])
            if len(set(face))==3:
                polys.append(tuple(face))
    return mesh_part("Tail deck | shaped opening around fuel filler",vertices,polys,body.material_slots[0].material,rig,uv)


def ring_shell(name, profile, rows, material, parent):
    vertices,faces=[],[]
    for x,y in profile:
        for scale,depth in rows:
            xc=-.833+(x+.833)*scale
            vertices.append((xc,y*scale,.721+.465*(xc+.833)+depth))
    for i in range(len(profile)):
        for j in range(len(rows)-1):
            a=i*len(rows)+j
            b=((i+1)%len(profile))*len(rows)+j
            faces.append((a,b,b+1,a+1))
    faces.append(tuple(reversed([i*len(rows)+len(rows)-1 for i in range(len(profile))])))
    return mesh_part(name,vertices,faces,material,parent)


def fuel(body,rig,records):
    plastic=paint("Activa fuel well | textured black moulding",(.029,.032,.036),.61)
    brushed=paint("Activa fuel hardware | brushed metric steel",(.31,.32,.33),.33,.71)
    red=paint("Activa petrol cap | dark red moulded polymer",(.27,.024,.025),.37)
    hinge=part(rig,"FuelLid",(-.763,0,.744))
    panel=report_entries(records,{27432})
    deck=report_entries(records,{25548,26352})
    rail=report_entries(records,{68882,68886,68902,70610})
    lid=detached(body,panel,hinge,"Activa | original fitted painted external fuel lid")
    def triangles(obj,ids):
        faces=[tuple(obj.data.polygons[i].vertices) for i in ids]
        vertices=sorted({number for face in faces for number in face})
        mapped={number:i for i,number in enumerate(vertices)}
        return ([obj.matrix_world@obj.data.vertices[number].co for number in vertices],
                [tuple(mapped[vertex] for vertex in face) for face in faces])
    obstacle=BVHTree.FromPolygons(*triangles(body,rail))
    points,polys=triangles(lid,range(len(lid.data.polygons)))
    pivot=hinge.matrix_world.translation.copy()
    safe=[]
    for angle in range(56):
        sweep=Matrix.Rotation(math.radians(angle),3,"Y")
        moved=[pivot+sweep@(vertex-pivot) for vertex in points]
        if obstacle.overlap(BVHTree.FromPolygons(moved,polys)):
            break
        safe.append(angle)
    open_angle=max(safe)-2
    if open_angle<33:
        raise RuntimeError(f"Authored fuel lid will contact grab rail at {open_angle+2} degrees")
    print("ACTIVA-LID",open_angle,"degrees, witnessed clear at all",len(safe),"sampled positions")
    hole=[(-.894,-.038),(-.881,-.058),(-.844,-.071),(-.807,-.071),(-.785,-.062),(-.772,-.045),
          (-.772,.045),(-.785,.062),(-.807,.071),(-.844,.071),(-.881,.058),(-.894,.038)]
    open_deck(body,deck,hole,rig)
    erase(body.data,panel|deck)
    ring_shell("Fuel filler | recessed moulded drain and guide well",hole,
               ((1.027,-.004),(1.0,-.010),(.91,-.013),(.79,-.031),(.68,-.043)),plastic,rig)
    fixed=part(rig,"Fuel hardware fixed mounts",(-.833,0,.689))
    rod("Fuel filler | circular steel neck",(-.833,0,.674),(-.833,0,.701),.029,brushed,fixed)
    rod("Fuel filler | sealing gasket",(-.833,0,.699),(-.833,0,.7025),.027,plastic,fixed)
    rod("Fuel filler | hinge pin",(-.764,-.045,.742),(-.764,.045,.742),.004,brushed,fixed)
    for side in (-1,1):
        y=side*.024
        rod("Fuel filler | hinge knuckle",(-.764,y-.006,.742),(-.764,y+.006,.742),.006,plastic,hinge)
        rod("Fuel filler | housing fastener",(-.824,side*.048,.704),(-.824,side*.048,.708),.0028,brushed,fixed)
    cap_anchor=part(rig,"Fuel cap stationary mount",(-.833,0,.702))
    cap=bpy.data.objects.new("FuelCap",None)
    bpy.context.scene.collection.objects.link(cap)
    cap.parent=cap_anchor
    bpy.context.view_layer.update()
    rod("Fuel filler | cap gasket and cushion",(-.833,0,.700),(-.833,0,.705),.026,plastic,cap)
    rod("Fuel filler | twist cap",(-.833,0,.705),(-.833,0,.711),.025,red,cap)
    plate("Fuel filler | crosswise cap thumb bar",(-.833,0,.716),(0,0,1),.036,.010,.004,.006,red,red,cap)
    animate(hinge,"FuelLid",[(1,0),(8,0),(30,math.radians(open_angle)),(55,math.radians(open_angle)),(78,0)],390)
    animate(cap,"FuelCap",[(1,0),(9,0),(41,-math.pi*.86),(66,-math.pi*.86),(98,0)],480,axis=2,
            lift=[(1,0),(35,0),(47,.027),(62,.027),(73,0),(98,0)])
    return hinge,cap,open_angle


def centre_stand(body,rig,records):
    stand_faces=report_entries(records,{73660,73664,73668,73670,73672,73676,73682,73688,73692,
                                         73696,73700,73702,73704,73708,73714,73720,73724,73728})
    erase(body.data,stand_faces)
    black=paint("Activa centre stand | satin black steel",(.035,.039,.043),.44,.44)
    metal=paint("Centre stand | silver pivot and return spring",(.33,.34,.36),.33,.79)
    pivot=(-.297,0,.249)
    node=part(rig,"CentreStand",pivot)
    pin=part(rig,"Centre stand fixed spindle",pivot)
    rod("Centre stand | fixed spindle",(-.297,-.124,.249),(-.297,.124,.249),.0085,metal,pin)
    for y in (-.115,.115):
        bent=[(-.297,y,.249),(-.344,y,.219),(-.416,y,.190),(-.523,y,.178)]
        for first,last in zip(bent,bent[1:]):
            rod("Centre stand | bent welded leg",first,last,.0092,black,node)
        plate("Centre stand | pressed ground foot",(-.524,y,.179),(0,0,1),.044,.029,.005,.007,black,black,node)
    rod("Centre stand | welded stabilizer crossbar",(-.469,-.115,.186),(-.469,.115,.186),.008,black,node)
    rod("Centre stand | heel spur",(-.458,-.112,.192),(-.483,-.199,.212),.0072,black,node)
    rod("Centre stand | curved pedal tread",(-.483,-.199,.212),(-.490,-.228,.232),.010,black,node)
    animate(node,"CentreStand",[(1,0),(8,0),(35,math.radians(-65)),(65,math.radians(-65)),(95,0)],585)
    return node, spring(rig,Vector(pivot),metal)


def spring(rig,pivot,material):
    a,b=Vector((-.264,-.105,.252)),Vector((-.372,-.111,.205))

    def wire(end):
        axis=(end-a).normalized()
        across=axis.cross(Vector((0,1,0))).normalized()
        other=axis.cross(across)
        degree=112
        helix=[a.lerp(end,i/degree)+.0061*(math.cos(i/degree*math.tau*7)*across+math.sin(i/degree*math.tau*7)*other)
               for i in range(degree+1)]
        result=[]
        for number,position in enumerate(helix):
            tangent=(helix[min(degree,number+1)]-helix[max(0,number-1)]).normalized()
            normal=tangent.cross(axis).normalized()
            cross=tangent.cross(normal).normalized()
            result.extend(position+.00145*(normal*math.cos(i*math.tau/12)+cross*math.sin(i*math.tau/12)) for i in range(12))
        return result

    coords=wire(b)
    faces=[(12*j+i,12*j+(i+1)%12,12*(j+1)+(i+1)%12,12*(j+1)+i) for j in range(112) for i in range(12)]
    obj=mesh_part("CentreReturnSpring",coords,faces,material,rig)
    obj.shape_key_add(name="Stowed")
    deployed=obj.shape_key_add(name="Deployed tension")
    updated=wire(pivot+Matrix.Rotation(math.radians(-65),3,"Y")@(b-pivot))
    for vertex,value in zip(deployed.data,updated):
        vertex.co=value
    for current,weight in ((1,0),(8,0),(35,1),(65,1),(95,0)):
        deployed.value=weight
        deployed.keyframe_insert(data_path="value",frame=current)
    anim=obj.data.shape_keys.animation_data
    action=anim.action
    action.name="Centre stand spring extension"
    track=anim.nla_tracks.new()
    track.name="CentreStand"
    track.strips.new("CentreStand",585,action).extrapolation="NOTHING"
    anim.action=None
    deployed.value=0
    return obj, deployed


def release_controls(rig,output):
    texture=output/"paint"/"fuel-seat.png"
    material=paint("Activa release rocker | FUEL and SEAT",(.07,.073,.077),.49)
    graph=material.node_tree
    node=graph.nodes.new("ShaderNodeTexImage")
    node.image=bpy.data.images.load(str(texture))
    node.image.pack()
    graph.links.new(node.outputs["Color"],graph.nodes.get("Principled BSDF").inputs["Base Color"])
    surround=paint("Activa switch housing | molded polymer",(.039,.040,.042),.57)
    hinge=part(rig,"FuelSeatRocker",(.1828,-.037,.793))
    plate("Activa | labelled double-action fuel and seat rocker",(.1820,-.036,.795),(-1,0,.15),.016,.035,.004,.004,
          material,surround,hinge)
    animate(hinge,"FuelRelease",[(1,0),(9,-.17),(17,0)],690)
    animate(hinge,"SeatRelease",[(1,0),(9,.17),(17,0)],710)
    return hinge


def lamp_switch(rig):
    rocker=part(rig,"HeadlampRocker",(.259,.196,1.046),"Steer")
    key=bpy.data.objects["Left switch | high and low beam markings"]
    matrix=key.matrix_world.copy()
    key.parent=rocker
    key.parent_type="OBJECT"
    key.matrix_world=matrix
    animate(rocker,"HighBeamSwitch",[(1,0),(9,.16),(38,.16),(47,0)],735,axis=1)
    animate(rocker,"PassingSwitch",[(1,0),(7,-.13),(12,-.13),(18,0)],790,axis=1)
    return rocker


def save_model(file, folder, selected, animated):
    if not folder.is_dir():
        folder.mkdir()
    for name in ("Icosphere","Studio floor"):
        backdrop=bpy.data.objects.get(name)
        if backdrop:
            bpy.data.objects.remove(backdrop,do_unlink=True)
    bpy.context.scene.frame_set(1)
    export_glb(folder/"Scooter.glb",selected,animated)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Scooter.blend"))


def review_frame(scene,path,eye,look,scale):
    cam=scene.camera
    cam.location=eye
    cam.rotation_euler=(Vector(look)-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale=scale
    scene.render.resolution_x,scene.render.resolution_y=880,660
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)


def frozen(nodes):
    for obj in nodes:
        if obj.animation_data:
            for track in obj.animation_data.nla_tracks:
                track.mute=True
    bpy.context.scene.frame_set(1)


def activa():
    output=HERE/"activa"
    output.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(ACTIVA_SOURCE))
    rig=next(obj for obj in bpy.context.scene.objects if obj.type=="ARMATURE")
    body=bpy.data.objects["Body_Mesh"]
    scanned=assembly(body)
    # Select the original stand intervals before the deck cut can reindex the combined mesh.
    stand, (coil, tension)=centre_stand(body,rig,scanned)
    rescanned=assembly(body)
    filler,cap,open_angle=fuel(body,rig,rescanned)
    rocker=release_controls(rig,output)
    dimmer=lamp_switch(rig)
    selection=[obj for obj in bpy.context.scene.objects if obj.type in {"MESH","EMPTY","ARMATURE"} and obj.name not in {"Studio floor","Icosphere"}]
    save_model(ACTIVA_SOURCE,output,selection,True)
    frozen((rig,stand,filler,cap,rocker,dimmer))
    scene=scene_for_review()
    review_frame(scene,output/"fuel-lid-closed.png",(-2.08,-1.54,1.83),(-.83,0,.744),.47)
    filler.rotation_euler.y=math.radians(open_angle)
    bpy.context.view_layer.update()
    review_frame(scene,output/"fuel-lid-open.png",(-2.08,-1.54,1.83),(-.83,0,.744),.47)
    review_frame(scene,output/"centre-stand-stowed.png",(-1.03,-2.21,.28),(-.33,0,.27),.72)
    stand.rotation_euler.y=math.radians(-65)
    tension.value=1
    bpy.context.view_layer.update()
    review_frame(scene,output/"centre-stand-deployed.png",(-1.03,-2.21,.28),(-.33,0,.27),.72)
    filler.rotation_euler.y=0
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    seat=rig.pose.bones["Seat"]
    world_rest=rig.matrix_world@seat.bone.matrix_local
    seat.rotation_mode="QUATERNION"
    seat.rotation_quaternion=Quaternion(world_rest.to_quaternion().inverted()@Vector((0,1,0)),math.radians(57))
    bpy.context.view_layer.update()
    review_frame(scene,output/"underseat.png",(-1.5,-2.3,2.6),(-.36,0,.71),1.34)


def vinish():
    output=HERE/"vinish"
    output.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(VINISH_SOURCE))
    stand=bpy.data.objects["Side_Stand"]
    anchor=stand.location.copy()
    world=stand.matrix_world.copy()
    origin=world.translation
    axis=world.to_quaternion()@Vector((1,0,0))
    positions=[world @ vertex.co for vertex in stand.data.vertices]
    angle=max(value for value in range(66) if min((origin+Matrix.Rotation(math.radians(-value),3,axis)@(point-origin)).z
                                                  for point in positions)>.001)
    deployed=math.radians(-angle)
    animate(stand,"SideStand",[(1,0),(7,0),(31,deployed),(59,deployed),(81,0)],1,axis=0)
    print("VINISH-STAND",angle,"degree mechanically bounded deployment")
    if (stand.location-anchor).length>.00001:
        raise ValueError("Vinish stand origin was changed")
    selection=[obj for obj in bpy.context.scene.objects if obj.type in {"MESH","EMPTY","ARMATURE"} and obj.name not in {"Studio floor","Icosphere"}]
    save_model(VINISH_SOURCE,output,selection,True)
    frozen((stand,))
    scene=scene_for_review()
    review_frame(scene,output/"side-stand-stowed.png",(-1.07,2.1,.66),(-.18,.03,.24),.9)
    stand.rotation_euler.x=deployed
    bpy.context.view_layer.update()
    review_frame(scene,output/"side-stand-deployed.png",(-1.07,2.1,.66),(-.18,.03,.24),.9)


if __name__=="__main__":
    tasks={"activa":activa,"vinish":vinish}
    for name in (sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else tasks):
        tasks[name]()
