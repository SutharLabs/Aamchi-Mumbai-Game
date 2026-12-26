"""Require actual nonconstant motion in the scooter GLB animation samples."""
import json
import math
import struct
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
WORKSHOP=HERE.parents[1]
sys.path.insert(0,str(WORKSHOP/"two-wheelers"))
from verify_fleet import clip_channels, contents, read_glb


def sampler_values(file,gltf,accessor):
    lookup=gltf["accessors"][accessor]
    view=gltf["bufferViews"][lookup["bufferView"]]
    width={"VEC3":3,"VEC4":4,"SCALAR":1}[lookup["type"]]
    if lookup["componentType"]!=5126:
        raise ValueError("Expected 32-bit float animation samples")
    with file.open("rb") as stream:
        stream.seek(12)
        json_size=struct.unpack("<I",stream.read(4))[0]
        start=28+json_size+view.get("byteOffset",0)+lookup.get("byteOffset",0)
        stride=view.get("byteStride",width*4)
        stream.seek(start)
        samples=stream.read(stride*(lookup["count"]-1)+width*4)
    return [struct.unpack_from("<"+"f"*width,samples,i*stride) for i in range(lookup["count"])]


def travel(values,is_angle):
    anchor=values[0]
    if is_angle:
        return max(2*math.degrees(math.acos(min(1,abs(sum(a*b for a,b in zip(anchor,v)))))) for v in values)
    return max(math.dist(anchor,v)*1000 for v in values)


def verify(tag,source,requirements):
    file=HERE/tag/"Scooter.glb"
    original=read_glb(source)
    result=read_glb(file)
    source_map,target_map=clip_channels(original),clip_channels(result)
    for clip,channels in source_map.items():
        if target_map.get(clip)!=channels:
            raise ValueError(f"Lost source animation {clip} on {tag}")
    motions={}
    for key,node_name,prop,min_motion in requirements:
        animation=next(anim for anim in result["animations"] if anim["name"]==key)
        node=next(index for index,part in enumerate(result["nodes"]) if part.get("name")==node_name)
        channel=next(channel for channel in animation["channels"] if channel["target"]=={"node":node,"path":prop})
        output=animation["samplers"][channel["sampler"]]["output"]
        results=travel(sampler_values(file,result,output),prop=="rotation")
        if results<min_motion:
            raise ValueError(f"{tag} {key} {prop} static: {results}")
        field={"rotation":"degrees", "translation":"millimetres", "weights":"weight_thousandths"}[prop]
        motions[f"{key}/{prop}"]={"node":node_name,field:round(results,4)}
    stats={"model":tag,"original_clips_preserved":sorted(source_map),"verified_motion":motions,
           "output":contents(file,result)}
    (HERE/tag/"motion-verification.json").write_text(json.dumps(stats,indent=2)+"\n")
    print(tag,stats)


if __name__=="__main__":
    src=WORKSHOP/"curvature-review/scooters"
    verify("activa",src/"activa/Scooter.glb",[
        ("FuelLid","FuelLid","rotation",30),("FuelCap","FuelCap","rotation",140),
        ("FuelCap","FuelCap","translation",20),("FuelRelease","FuelSeatRocker","rotation",7),
        ("SeatRelease","FuelSeatRocker","rotation",7),("CentreStand","CentreStand","rotation",60),
        ("CentreStand","CentreReturnSpring","weights",995),
        ("HighBeamSwitch","HeadlampRocker","rotation",8),("PassingSwitch","HeadlampRocker","rotation",6),
    ])
    verify("vinish",src/"vinish/Scooter.glb",[("SideStand","Side_Stand","rotation",36)])
