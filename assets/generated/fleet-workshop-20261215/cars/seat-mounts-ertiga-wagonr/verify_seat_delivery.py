"""Verify the new structural parts and the preservation of every stock rotation track."""
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"mechanisms-ertiga-wagonr"))
from build_finish_variants import glb_chunks


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def accessor(scene, binary, index):
    entry=scene["accessors"][index]
    view=scene["bufferViews"][entry["bufferView"]]
    if entry["componentType"]!=5126:
        raise ValueError("Expected float rotation data in the pivot tracks.")
    n={"SCALAR":1,"VEC4":4}[entry["type"]]
    block=struct.Struct("<"+"f"*n)
    offset=8+view.get("byteOffset",0)+entry.get("byteOffset",0)
    stride=view.get("byteStride",block.size)
    return [block.unpack_from(binary, offset+i*stride) for i in range(entry["count"])]


def animations(scene,binary):
    results={}
    for clip in scene["animations"]:
        for channel in clip["channels"]:
            target=channel["target"]
            name=scene["nodes"][target["node"]]["name"]
            sampler=clip["samplers"][channel["sampler"]]
            results[(name,target["path"])]=(accessor(scene,binary,sampler["input"]),
                                             accessor(scene,binary,sampler["output"]))
    return results


def triangles(scene):
    return sum(scene["accessors"][p["indices"]]["count"]//3 for n in scene["nodes"]
               if "mesh" in n for p in scene["meshes"][n["mesh"]]["primitives"])


def verify(model):
    d=HERE/model
    processed=d/"SeatMounts.glb"
    before=HERE.parent/"mechanisms-ertiga-wagonr"/model/"Mechanisms.glb"
    source,source_bytes=glb_chunks(before)
    out,out_bytes=glb_chunks(processed)
    assembly,_=glb_chunks(d/"SeatMountsParts.glb")
    expected=json.loads((d/"mount-verification.json").read_text())
    if digest(processed)!=expected["revised_glb_sha256"]:
        raise ValueError(f"Mismatched assembly GLB for {model}")
    if digest(Path(expected["source"]))!=expected["source_sha256"]:
        raise ValueError(f"Changed baseline for {model}")
    old_positions=animations(source,source_bytes)
    new_positions=animations(out,out_bytes)
    if len(old_positions)!=15 or old_positions!=new_positions:
        raise ValueError(f"The existing door, wiper, wheel or cabin movement differs for {model}.")
    count=triangles(out)
    if count!=expected["output_triangles"] or count!=triangles(source)+triangles(assembly):
        raise ValueError(f"Output triangle accounting differs for {model}: {count}")
    rows=sorted({site["row"] for site in expected["mount_sites"]})
    if any(site["floor_overlap_mm"]<=0 or site["seat_overlap_mm"]<=0 for site in expected["mount_sites"]):
        raise ValueError(f"Unseated mount in {model}")
    return {"model":model,"checked_contact_sites":expected["added_mounts"],"checked_rows":rows,
            "baseline_triangles":triangles(source),"output_triangles":count,
            "mount_triangles":triangles(assembly),"unchanged_animation_tracks":len(old_positions)}
    
if __name__=="__main__":
    result=[verify(model) for model in ("ertiga-tour-m","wagonr-taxi")]
    (HERE/"verification.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))
