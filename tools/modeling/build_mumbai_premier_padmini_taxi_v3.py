"""Build the reviewed Mumbai Premier Padmini taxi geometry, rig and proofs."""

from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_mumbai_premier_padmini_taxi_v2 as base
import padmini_taxi_fittings_v3 as details
import padmini_taxi_mechanics_v3 as mechanics
from padmini_taxi_body import RADIUS, body, cabin
from padmini_taxi_motion_v3 import drive


OUT = Path(__file__).resolve().parents[2] / "assets/generated/mumbai-premier-padmini-taxi-v003"
ACCESS_START = 190
WIPER_START = 325


def access(rig):
    stops={"Door_FL": ((0,0,1),-56,8,47), "Door_FR": ((0,0,1),62,29,79),
           "Door_RL": ((0,0,1),-48,19,65), "Door_RR": ((0,0,1),52,36,87),
           "Hood": ((0,1,0),mechanics.HOOD_OPEN,68,119), "Boot": ((0,1,0),53,76,113)}
    bones=rig.pose.bones
    for frame in range(1,122):
        angles={}
        for name,(axis,angle,start,end) in stops.items():
            opening=min(1.,max(0.,(frame-start)/15.))
            closing=min(1.,max(0.,(end-frame)/13.))
            eased=details.ease(min(opening,closing))
            angles[name]=eased*angle
            base.move(bones[name],frame,axis=axis,angle=angles[name])
        prop_fraction=min(1.,max(0.,(frame-83)/10.),max(0.,(106-frame)/9.))
        supports=mechanics.closure_support_poses(angles["Hood"],angles["Boot"],prop_fraction=prop_fraction)
        for name,(offset,angle) in supports.items():
            base.move(bones[name],frame,axis=(0,1,0),angle=angle,location=offset)
    return 121


def exchange(rig, meshes, *, directory=OUT, files=None):
    files = files or {"glb":"PadminiTaxi.glb", "fbx":"PadminiTaxi-unreal.fbx"}
    base.select([rig,*meshes.values()])
    bpy.ops.export_scene.gltf(filepath=str(directory/files["glb"]),export_format="GLB",use_selection=True,
                              export_yup=True,export_animations=True,export_animation_mode="NLA_TRACKS",
                              export_anim_slide_to_zero=True,export_extras=True)
    bpy.ops.export_scene.fbx(filepath=str(directory/files["fbx"]),use_selection=True,
                             axis_forward="X",axis_up="Z",apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_NONE",add_leaf_bones=False,
                             object_types={"ARMATURE","MESH"},bake_anim_use_nla_strips=True,
                             bake_anim_use_all_actions=False,bake_anim_simplify_factor=0)


def render_proofs(scene, camera):
    directory=OUT/"preview"
    directory.mkdir(exist_ok=True)
    scene.render.resolution_x=1000
    scene.render.resolution_y=680
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    views=(
        ("01-hero", (6.8,5.8,3.10),(.02,0,.72),75,None,1),
        ("02-front", (7,0,1.075),(0,0,.79),75,2.65,1),
        ("03-profile", (0,8,.8),(0,0,.8),75,4.60,1),
        ("04-rear", (-6.1,-5.8,2.77),(0,0,.74),75,None,1),
        ("05-door-access", (6.3,-5.3,3.3),(0,0,.74),65,None,ACCESS_START+52),
        ("06-cabin", (.075,-1.01,1.125),(.365,-.245,.805),39,None,ACCESS_START+47),
        ("07-bonnet-service", (4.25,-4.5,3.05),(1.04,0,.83),68,None,ACCESS_START+92),
        ("08-boot-service", (-4.0,-4.1,3.45),(-1.23,0,.72),66,None,ACCESS_START+92),
        ("09-wiper-sweep", (4.2,1.4,2.65),(.51,0,1.19),88,None,WIPER_START+19),
        ("10-underbody", (-1.8,2.25,-5.7),(0,0,.29),66,None,1),
    )
    for index,(name,location,target,lens,ortho,frame) in enumerate(views):
        if index==len(views)-1:
            bpy.data.objects["Preview ground (excluded)"].hide_render=True
            data=bpy.data.lights.new("Underside proof softbox","AREA")
            data.energy=1450
            data.shape="DISK"
            data.size=5.0
            light=bpy.data.objects.new(data.name,data)
            scene.collection.objects.link(light)
            light.location=(2,-2,-4)
            light.rotation_euler=(-Vector(light.location)).to_track_quat("-Z","Y").to_euler()
        scene.frame_set(frame)
        base.camera_at(camera,location,target,ortho=ortho)
        camera.data.lens=lens
        scene.render.filepath=str(directory/(name+".png"))
        bpy.ops.render.render(write_still=True)


def main(*, directory=OUT, front_windscreen=None, separate_front_sash=False, proofs=render_proofs, files=None):
    directory.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.length_unit="METERS"
    scene.render.threads_mode="FIXED"
    scene.render.threads=6
    v=base.Vehicle((.008,.008,.009))
    v.radius=RADIUS
    base.finish_materials(v,directory=directory,service_wear=True)
    details.surface_finishes(v)
    body(v,revised=True,front_windscreen=front_windscreen,separate_front_sash=separate_front_sash)
    cabin(v)
    mechanics.running_gear(v)
    mechanics.closure_hardware(v)
    details.roof_rack(v)
    base.bumpers(v)
    details.fascia(v)
    base.accessories(v)
    details.wiper_hardware(v)
    for code in base.WHEEL_CODES:
        base.road_wheel(v,code)
    delivery=bpy.data.collections.new("PadminiTaxi · rigged model")
    scene.collection.children.link(delivery)
    rig,definitions=base.make_rig(delivery,live_rear_axle=True,wipers=details.WIPERS,
                                  additional_pivots={**mechanics.SUPPORTS,**details.blade_pivots()})
    meshes,topology=base.compile_parts(v,delivery,rig)
    clips=(("Drive",lambda rig: drive(rig,base.move),1),
           ("Access",access,ACCESS_START),
           ("Wipers",lambda rig: details.wiper_motion(rig,base.move),WIPER_START))
    tracks=base.actions(rig,scene,clips=clips)
    base.write_metadata(meshes,definitions,tracks,topology,directory=directory,
                        drive_contact="rigid_flat_road",files=files)
    exchange(rig,meshes,directory=directory,files=files)
    base.collision(v)
    camera=base.studio(scene)
    base.camera_at(camera,(6.8,5.8,3.10),(.02,0,.72))
    base.select([rig])
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.region_3d.view_perspective="CAMERA"
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(directory/(files["blend"] if files else "PadminiTaxi.blend")))
    if "--no-render" not in sys.argv:
        proofs(scene,camera)


if __name__ == "__main__":
    main()
