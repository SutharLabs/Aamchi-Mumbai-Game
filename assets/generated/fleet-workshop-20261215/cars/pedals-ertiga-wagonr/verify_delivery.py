"""Check exported data against the prior seat-and-motion stage."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"seat-mounts-ertiga-wagonr"))
from verify_seat_delivery import animations, digest, glb_chunks, triangles


def raw_accessor(scene,binary,index):
    row=scene["accessors"][index]
    view=scene["bufferViews"][row["bufferView"]]
    start=8+view.get("byteOffset",0)+row.get("byteOffset",0)
    length={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[row["type"]]
    width={5121:1,5123:2,5125:4,5126:4}[row["componentType"]]*length
    stride=view.get("byteStride",width)
    return b"".join(binary[start + n*stride:start + n*stride + width] for n in range(row["count"]))


def seat_nodes(scene,binary):
    check={}
    for node in scene["nodes"]:
        if not (node["name"].startswith(("Front ","Middle ","Third ","Rear ")) and " | " in node["name"]):
            continue
        if "mesh" not in node:
            continue
        mesh=scene["meshes"][node["mesh"]]
        data=hashlib.sha256()
        data.update(json.dumps({key:node.get(key) for key in ("translation","rotation","scale","matrix")},sort_keys=True).encode())
        for surface in mesh["primitives"]:
            data.update(raw_accessor(scene,binary,surface["attributes"]["POSITION"]))
            data.update(raw_accessor(scene,binary,surface["indices"]))
        check[node["name"]]=data.hexdigest()
    return check


def verify(slug):
    folder=HERE/slug
    previous=HERE.parent/"seat-mounts-ertiga-wagonr"/slug/"SeatMounts.glb"
    changed=folder/"Pedals.glb"
    receipt=json.loads((folder/"pedal-receipt.json").read_text())
    if receipt["glb_sha256"] != digest(changed):
        raise ValueError(f"{slug}: stale model receipt.")
    if receipt["source_sha256"] != digest(previous.with_suffix(".blend")):
        raise ValueError(f"{slug}: source native file changed.")
    source, source_raw = glb_chunks(previous)
    result, result_raw = glb_chunks(changed)
    parts, parts_raw = glb_chunks(folder/"PedalParts.glb")
    old_motion = animations(source,source_raw)
    new_motion = animations(result,result_raw)
    part_motion = animations(parts,parts_raw)
    extras = set(new_motion)-set(old_motion)
    if len(old_motion)!=15 or extras!={("ClutchPedal","rotation"),("BrakePedal","rotation")}:
        raise ValueError(f"{slug}: unexpected motion channels {extras}.")
    if any(new_motion[name]!=track for name,track in old_motion.items()):
        raise ValueError(f"{slug}: a previously exported motion track changed.")
    if {key:new_motion[key] for key in extras} != part_motion:
        raise ValueError(f"{slug}: standalone pedal tracks differ.")
    seats_before, seats_after = seat_nodes(source,source_raw),seat_nodes(result,result_raw)
    if not seats_before or seats_before != seats_after:
        raise ValueError(f"{slug}: existing seat rails and floor anchor geometry changed.")
    poses = receipt["motion_frame_samples"]
    return {
        "model":slug, "triangles_before":triangles(source), "triangles_after":triangles(result),
        "unchanged_seat_attachment_meshes":len(seats_after),
        "unchanged_motion_tracks":len(old_motion),
        "new_tracks":sorted(name for name,_ in extras),
        "minimum_clearances_mm":receipt["pad_clearance_mm"],
        "forward_travel_mm":{
            name:round(1000*(poses[frame][name]["pad_m"][0]-poses["1"][name]["pad_m"][0]),2)
            for name,frame in (("Clutch","26"),("Brake","60"))}}


if __name__ == "__main__":
    result=[verify(model) for model in ("ertiga-tour-m","wagonr-taxi")]
    (HERE/"verification.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
