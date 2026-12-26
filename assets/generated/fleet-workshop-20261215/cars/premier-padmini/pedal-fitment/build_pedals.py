"""Build the floor-pivot controls of the Premier Padmini workshop taxi."""
import json
import math
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
FLEET=BASE.parents[1]
sys.path[:0]=[str(FLEET/"factory-variants/thar-nano"), str(FLEET/"cars"),
               str(FLEET/"curvature-review/thar-nano")]
from factory_models import proof
from mechanisms import attach, clip_pose, clusters, keep, new_pivot, spin, swing
from revise_vehicles import group, mesh_object
from seat_supports import surface
from workshop_parts import box, paint, path, spindle

SOURCE=BASE/"Workshop.blend"
CONTROL_LAYOUT=(
    ("Clutch",(.540,-.250,.273),(.532,-.258,.480),.050,.056,36,21),
    ("Brake",(.540,-.345,.273),(.534,-.345,.487),.050,.056,35,17),
    ("Accelerator",(.454,-.426,.308),(.510,-.426,.443),.032,.109,40,15),
)


def remove_merged_placeholders():
    body=bpy.data.objects["Body_Mesh"]
    obsolete=[]
    tunnel_faces=[]
    cabin=bpy.data.materials["Cabin | charcoal mat"]
    finish=body.data.materials.find(cabin.name)
    for low,high,faces in clusters(body):
        if (.633<low[0]<.640 and .826<high[0]<.839 and
                -.142<low[1]<-.135 and .136<high[1]<.142 and len(faces)==140):
            tunnel_faces=[index for index in faces
                          if (body.matrix_world@body.data.polygons[index].center).x<.714]
        if (.498 < low[0] < high[0] < .624 and -.465 < low[1] < high[1] < -.20
                and .310 < low[2] < high[2] < .456 and len(faces) in (20,188)):
            obsolete.append(faces)
    if sorted(map(len,obsolete)) != [20,20,20,188,188,188]:
        raise RuntimeError("The six merged legacy pedal pieces did not match the workshop source")
    if finish<0 or len(tunnel_faces)<30:
        raise RuntimeError("Cabin-facing transmission cover was not found")
    for index in tunnel_faces:
        body.data.polygons[index].material_index=finish
    keep(body.data,set(range(len(body.data.polygons)))-set().union(*obsolete))
    for obj in bpy.context.scene.objects:
        if obj.name.startswith(("Padmini removable rubber footwell mat","Padmini parallel foot-mat tread")) and obj.location.y<-.2:
            obj.location.x-=.078
    bpy.context.view_layer.update()
    return len(obsolete)


def deck_at(deck,x,y):
    hit=deck.ray_cast(Vector((x,y,.383)),Vector((0,0,-1)),.18)[0]
    if hit is None:
        raise RuntimeError(f"Cabin deck does not extend below ({x:.3f}, {y:.3f})")
    return hit.z


def floor_cover(collection, cabin, deck):
    # The removable panel follows the stamped floor ribs and sits below the
    # lip of the mat, with only its pressed edges visible.
    centre=(.551,-.298)
    corners=((-1,-1,180),(1,-1,270),(1,1,0),(-1,1,90))
    points=[]
    for sx,sy,start in corners:
        for step in range(5):
            u=math.radians(start+step*22.5)
            x=centre[0]+sx*.060+.009*math.cos(u)
            y=centre[1]+sy*.084+.009*math.sin(u)
            points.append((x,y,deck_at(deck,x,y)+.002))
    for n in range(len(points)):
        x=centre[0]*.50+points[n][0]*.50
        y=centre[1]*.50+points[n][1]*.50
        points.append((x,y,deck_at(deck,x,y)+.002))
    count=20
    faces=[(n,(n+1)%count,(n+1)%count+count,n+count) for n in range(count)]
    faces.append(tuple(range(count,2*count)))
    cover=mesh_object("Padmini removable through-floor pedal inspection cover",collection,cabin,points,faces,
                      [((x-.47)/.16,(y+.40)/.21) for x,y,z in points])
    wall=cover.modifiers.new("Pressed sheet metal gauge", "SOLIDIFY")
    wall.thickness=.0016
    wall.offset=-1
    return cover


def pedal_gaiter(name,x,y,z,collection,material):
    rings=((.022,.018,0),(.022,.018,.002),(.015,.012,.005),(.018,.014,.008),
           (.012,.010,.011),(.014,.012,.014),(.0095,.0085,.017))
    points=[(x+r*math.cos(a*math.tau/32),y+s*math.sin(a*math.tau/32),z+h)
            for r,s,h in rings for a in range(32)]
    faces=[(i+j,i+(j+1)%32,i+(j+1)%32+32,i+j+32)
           for i in range(0,(len(rings)-1)*32,32) for j in range(32)]
    gaiter=mesh_object(name,collection,material,points,faces,
                      [((px-x)/.045+.5,(py-y)/.037+.5) for px,py,pz in points])
    for face in gaiter.data.polygons:
        face.use_smooth=True


def build_controls():
    collection=group("Padmini | floor-shaft foot controls")
    cabin=bpy.data.materials["Cabin | charcoal mat"]
    deck=surface(bpy.data.objects["Body_Mesh"])
    steel=paint("Padmini foot controls black stove enamel",(.037,.032,.029),.64,
                "steel",HERE/"PaintMaps",metal=.16)
    rubber=paint("Padmini foot control molded rubber",(.023,.020,.018),.88,
                 "rubber",HERE/"PaintMaps",metal=0)
    for piece in list(bpy.context.scene.objects):
        if piece.name.startswith(("Period rubber pedal tread","Padmini pedal stand-in")):
            bpy.data.objects.remove(piece,do_unlink=True)
    first=Vector(CONTROL_LAYOUT[0][1])
    second=Vector(CONTROL_LAYOUT[1][1])
    spindle("Padmini fixed transverse under-floor pedal shaft",(first+second)/2,
            .011,.171,steel,collection,axis="Y")
    floor_cover(collection,cabin,deck)
    controls=[]
    for name,axis,face,width,height,tilt,travel in CONTROL_LAYOUT:
        prefix="Padmini "+name
        accelerator=name=="Accelerator"
        axis,face=Vector(axis),Vector(face)
        hinge=new_pivot(prefix+" floor pivot",axis,collection)
        angle=spin((0,1,0),tilt)
        pad=box(prefix+" tread",face,(.011,width,height),.004,rubber,collection)
        pad.rotation_mode="QUATERNION"
        pad.rotation_quaternion=angle
        bpy.context.view_layer.update()
        attach(pad,hinge)
        if accelerator:
            base=deck_at(deck,axis.x,axis.y)
            box(prefix+" pressed mounting foot",(axis.x,axis.y,base+.001),
                (.037,.046,.004),.002,steel,collection)
            for sign in (-1,1):
                box(prefix+" stamped floor hinge ear",(axis.x+.002,axis.y+.017*sign,(base+axis.z)/2),
                    (.027,.0046,axis.z-base+.004),.0022,steel,collection)
            spindle(prefix+" fixed treadle hinge pin",axis,.0042,.038,steel,collection,axis="Y")
            lower_edge=face+angle@Vector((.008,0,-height*.40))
            cradle=path(prefix+" heel hinge leaf",[axis,axis.lerp(lower_edge,.48),lower_edge],.006,steel,collection)
            attach(cradle,hinge)
            count=7
        else:
            path(prefix+" forged pedal arm",
                 [axis,axis+Vector((-.017,0,.033)),axis.lerp(face,.6)+Vector((.012,0,.0)),
                  face+angle@Vector((.010,0,.001))],.007,steel,collection)
            lever=bpy.context.object
            attach(lever,hinge)
            # Rubber gaiter surrounds the moving arm at the floor cover.
            seal_x=axis.x-.008
            pedal_gaiter(prefix+" rubber floor aperture seal",seal_x,axis.y,
                         deck_at(deck,seal_x,axis.y)+.003,collection,rubber)
            count=5
        for row in range(count):
            offset=((row+.5)/count-.5)*height*.85
            rib=box(prefix+" molded transverse grip",face+angle@Vector((-.0059,0,offset)),
                    (.0018,width*.84,height/count*.44),.00075,rubber,collection)
            rib.rotation_mode="QUATERNION"
            rib.rotation_quaternion=angle
            bpy.context.view_layer.update()
            attach(rib,hinge)
        clip=name+" pedal press and return"
        track=swing(hinge,clip,(0,1,0),[(1,0),(14,travel*.45),(26,travel),(37,travel),(49,travel*.22),(61,0)])
        track.strips[0].action.name=clip
        controls.append((name,clip,pad,hinge,travel))
    return controls


def geometry_receipt(scene,controls):
    body=surface(bpy.data.objects["Body_Mesh"])
    surfaces=[body]
    surfaces.extend(surface(obj) for obj in scene.objects
                    if obj.name.startswith("Padmini removable rubber footwell mat"))
    results={}
    # The support should sit against the same deck used by the travel probes.
    mount=bpy.data.objects["Padmini Accelerator pressed mounting foot"]
    seat=mount.matrix_world.translation
    sink=deck_at(body,seat.x,seat.y)-(seat.z-.002)
    if not .0004 <= sink <= .0016:
        raise ValueError(f"Accelerator mounting foot is not seated against deck: {sink}")
    for name,clip,pad,pivot,travel in controls:
        clip_pose(scene,(),1)
        at_rest=pad.matrix_world.translation.copy()
        axis=pivot.matrix_world.translation.copy()
        facing=pad.matrix_world.to_quaternion() @ Vector((-1,0,0))
        if facing.z<.5:
            raise ValueError(f"{name} pad face does not lean toward the toe board")
        inverse=pad.matrix_world.inverted()
        for grip in (part for part in pivot.children if "molded transverse grip" in part.name):
            if abs((inverse @ grip.matrix_world.translation).x+.0059)>.0003:
                raise ValueError(f"{grip.name} does not seat on the rubber pad")
        min_floor=float("inf")
        minimum_toe=float("inf")
        for frame in range(1,62,3):
            clip_pose(scene,(clip,),frame)
            for vertex in pad.data.vertices:
                world=pad.matrix_world@vertex.co
                floor=[hit[0].z for mesh in surfaces
                       if (hit:=mesh.ray_cast(world+Vector((0,0,.035)),Vector((0,0,-1)),.45))[0] is not None]
                min_floor=min(min_floor,world.z-max(floor,default=.342))
                toe=body.ray_cast(world,Vector((1,0,0)),.50)[0]
                if toe is not None:
                    minimum_toe=min(minimum_toe,toe.x-world.x)
            if (pivot.matrix_world.translation-axis).length>.00001:
                raise ValueError(f"{name} fixed floor shaft moved")
            for peer,_,other,_,_ in controls:
                if peer!=name and (other.matrix_world.translation-Vector(next(row[2] for row in CONTROL_LAYOUT if row[0]==peer))).length>.00001:
                    raise ValueError(f"{name} also moved {peer}")
        clip_pose(scene,(clip,),26)
        pressed=pad.matrix_world.translation.copy()
        if (pressed-at_rest).x<.014 or min_floor<.003 or minimum_toe<.007:
            raise ValueError(f"{name} failed footwell travel check {(pressed-at_rest).x}, {min_floor}, {minimum_toe}")
        results[name]={"mount":"welded floor bracket" if name=="Accelerator" else "common fixed under-floor shaft",
                       "fixed_pivot_blender_m":[round(x,3) for x in axis],"rest_blender_m":[round(x,3) for x in at_rest],
                       "travel_deg":travel,"pad_forward_travel_mm":round(1000*(pressed-at_rest).x,1),
                       "minimum_floor_clearance_mm":round(1000*min_floor,1),
                       "minimum_forward_clearance_mm":round(1000*minimum_toe,1) if minimum_toe<float("inf") else None,
                       "sampled_poses":21}
    return results,round(sink*1000,2)


def exported_animations(file):
    with file.open("rb") as f:
        header=struct.unpack("<4sIII4s",f.read(20))
        assert header[:3]==(b"glTF",2,file.stat().st_size)
        payload=json.loads(f.read(header[3]))
    return {anim["name"]:len(anim["channels"]) for anim in payload["animations"]}


def run(render):
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    scene=bpy.context.scene
    if render and not (HERE/"before.png").exists():
        proof(HERE,(.154,-.555,.712),(.529,-.342,.443),"before",(),1,32,True)
    removed=remove_merged_placeholders()
    controls=build_controls()
    results,mount_overlap=geometry_receipt(scene,controls)
    # Establish each handmade part in its neutral pose without muting stock
    # actions, which the stock workshop exports in Blender's ACTIONS mode.
    clip_pose(scene,set(exported_animations(BASE/"Workshop.glb")) | {v[1] for v in controls},1)
    studio=bpy.data.collections.get("Studio only")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in scene.objects:
        if obj.type in {"MESH","EMPTY","ARMATURE"} and studio not in obj.users_collection and obj.name!="Studio floor":
            obj.select_set(True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/"Pedals.blend"))
    bpy.ops.export_scene.gltf(filepath=str(HERE/"Pedals.glb"),export_format="GLB",use_selection=True,
                             export_apply=True,export_animations=True)
    old=exported_animations(BASE/"Workshop.glb")
    new=exported_animations(HERE/"Pedals.glb")
    assert all(new.get(name)==channels for name,channels in old.items()),(old,new)
    assert all(new.get(clip,0)>=1 for _,clip,_,_,_ in controls),new
    (HERE/"pedal-fitment.json").write_text(json.dumps({"controls":results,"accelerator_mount_deck_overlap_mm":mount_overlap,
                                                   "removed_merged_placeholders":removed,"preserved_tracks":old,
                                                   "exported_tracks":new},indent=2)+"\n",encoding="utf-8")
    if render:
        render_pedals()


def render_pedals():
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"Pedals.blend"))
    scene=bpy.context.scene
    clip_pose(scene,(),1)
    # The imported taxi has armature and object actions outside the new pedal
    # NLA tracks. Keep the frame-one cabin fixed during the matched comparison.
    pedal_pivots={f"Padmini {record[0]} floor pivot" for record in CONTROL_LAYOUT}
    for obj in scene.objects:
        if obj.animation_data is None or obj.name in pedal_pivots:
            continue
        state=obj.matrix_basis.copy()
        bones=[(bone,bone.matrix_basis.copy()) for bone in obj.pose.bones] if obj.type=="ARMATURE" else []
        obj.animation_data_clear()
        obj.matrix_basis=state
        for bone,matrix in bones:
            bone.matrix_basis=matrix
    proof(HERE,(.154,-.555,.712),(.529,-.342,.443),"in-cabin",(),1,32,True)
    proof(HERE,(.154,-.555,.712),(.529,-.342,.443),"brake-pressed",
          ("Brake pedal press and return",),26,32,True)


if __name__=="__main__":
    if "--proof-only" in sys.argv:
        render_pedals()
    else:
        run("--render" in sys.argv)


