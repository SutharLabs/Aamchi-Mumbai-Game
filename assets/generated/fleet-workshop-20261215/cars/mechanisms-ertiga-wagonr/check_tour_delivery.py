"""Check exported animation targets, pivot-local binaries, and unchanged variant buffers."""
import hashlib
import json
from pathlib import Path
import struct

from build_finish_variants import EXT, glb_chunks

ROOT=Path(__file__).resolve().parent
NUMBER_OF_MOTION_NODES=15

def check_quaternions(scene, binary):
    clips={}
    for animation in scene["animations"]:
        for channel in animation["channels"]:
            target=channel["target"]
            if target["path"]!="rotation":
                continue
            node=scene["nodes"][target["node"]]
            sampler=animation["samplers"][channel["sampler"]]
            output=scene["accessors"][sampler["output"]]
            view=scene["bufferViews"][output["bufferView"]]
            offset=8+view.get("byteOffset",0)+output.get("byteOffset",0)
            step=view.get("byteStride",16)
            rot=[struct.unpack_from("<ffff",binary,offset+step*i) for i in range(output["count"])]
            first=rot[0]
            if max(1-abs(sum(a*b for a,b in zip(first,q))) for q in rot)<1e-4:
                raise ValueError(f"Rotation data on {node['name']} is constant.")
            clips[node["name"]]=output["count"]
    if len(clips)!=NUMBER_OF_MOTION_NODES:
        raise ValueError(f"Expected {NUMBER_OF_MOTION_NODES} moving GLB nodes, found {len(clips)}.")
    return clips

def hash_path(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def verify_model(slug):
    folder=ROOT/slug
    receipt=json.loads((folder/"mechanisms.json").read_text())
    motion=json.loads((folder/"motion-verification.json").read_text())
    for state,line in (("glb",folder/"Mechanisms.glb"),("blend",folder/"Mechanisms.blend")):
        if hash_path(line)!=receipt[state+"_sha256"]:
            raise ValueError("Assembly output checksum differs from recorded build.")
    if len(motion)!=13 or min(motion[w]["blade_top_rise_mm"] for w in motion if w.startswith("Wiper"))<125:
        raise ValueError("A gear, wheel, door or wiper pose did not pass.")
    scene,bin=glb_chunks(folder/"Mechanisms.glb")
    variants_changed,variant_bin=glb_chunks(folder/"PaintAndWrapOptions.glb")
    if scene.get("animations")!=variants_changed.get("animations") or bin!=variant_bin:
        raise ValueError("The alternate paint GLB has different geometry or animations.")
    options=variants_changed["extensions"][EXT]["variants"]
    parts=json.loads((folder/"parts"/"parts.json").read_text())
    if len(parts)!=14:
        raise ValueError("One of the 13 separated moving assemblies or the static body is missing.")
    for part in parts.values():
        part_path=folder/"parts"/part["file"]
        if hash_path(part_path)!=part["sha256"]:
            raise ValueError(f"Checksum differs for {part_path}")
        internal,_=glb_chunks(part_path)
        if not internal.get("meshes"):
            raise ValueError(f"No drawable geometry in {part_path}")
    rims=json.loads((folder/"rim-options"/"rims.json").read_text())
    for item in rims:
        data,_=glb_chunks(folder/"rim-options"/item["glb"])
        if not data.get("meshes"):
            raise ValueError("Rim preset has no mesh.")
    return {"model":slug,"parked_triangles":receipt["parked_triangles"],"pose_checks":len(motion),
            "glb_rotation_tracks":check_quaternions(scene,bin),"paint_options":options,"parts":len(parts),
            "rim_options":len(rims),"minimum_blade_top_rise_mm":min(x["blade_top_rise_mm"] for x in motion.values()
                                                                   if "blade_top_rise_mm" in x),
            "validated_animation_in":"Blender"}

if __name__=="__main__":
    results=[verify_model(m) for m in ("ertiga-tour-m","wagonr-taxi")]
    (ROOT/"verification.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(results,indent=2))
