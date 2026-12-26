"""Compare complete staged exports, retained controls, and cabin material maps."""
import json
from pathlib import Path
import struct
import sys

ROOT=Path(__file__).resolve().parent
CARS=ROOT.parent
sys.path.insert(0,str(CARS/"pedals-ertiga-wagonr"))
from verify_delivery import animations,digest,glb_chunks,raw_accessor,seat_nodes,triangles

MODELS=("ertiga-tour-m","wagonr-taxi","hindustan-ambassador","tata-ace-gold")
PEDALS=("ClutchPedal","BrakePedal","AcceleratorPedal")


def poses(scene):
    return {n["name"]:{key:n.get(key) for key in ("translation","rotation","scale","matrix")}
            for n in scene["nodes"] if n["name"] in PEDALS}


def pedal_positions(scene,raw):
    result={}
    for joint in (n for n in scene["nodes"] if n["name"] in PEDALS):
        for i in joint["children"]:
            node=scene["nodes"][i]
            surfaces=scene["meshes"][node["mesh"]]["primitives"]
            coordinates=set()
            for surface in surfaces:
                buffer=raw_accessor(scene,raw,surface["attributes"]["POSITION"])
                coordinates.update(tuple(round(v,7) for v in row) for row in struct.iter_unpack("<3f",buffer))
            result[node["name"]]=coordinates
    return result


def verified(slug):
    folder=ROOT/slug
    receipt=json.loads((folder/"finish-receipt.json").read_text())
    baseline=Path(receipt["source"])
    repaired=folder/"Pedals.glb"
    if digest(baseline)!=receipt["source_sha256"] or digest(repaired)!=receipt["output_sha256"]:
        raise ValueError(f"{slug} receipt is out of sync.")
    before,old=glb_chunks(baseline.with_suffix(".glb"))
    after,new=glb_chunks(repaired)
    parts,parts_bin=glb_chunks(folder/"PedalParts.glb")
    original=animations(before,old)
    updated=animations(after,new)
    pedal_anim=animations(parts,parts_bin)
    if original!=updated or pedal_anim!={k:v for k,v in original.items() if k[0] in PEDALS}:
        raise ValueError(f"{slug} animation data changed.")
    if poses(before)!=poses(after) or pedal_positions(before,old)!=pedal_positions(after,new):
        raise ValueError(f"{slug} moving pedal geometry or joint placement changed.")
    seat=seat_nodes(before,old)
    if seat!=seat_nodes(after,new):
        raise ValueError(f"{slug} seat mount geometry changed.")
    contacts=json.loads((folder/"contact-probes.json").read_text())
    if slug=="ertiga-tour-m":
        key="seating_overlap_mm"
        contact_values=[row[key] for row in contacts.values()]
    else:
        key="floor_overlap_mm"
        contact_values=[-row["edge_above_stock_floor_mm"] if row["edge_above_stock_floor_mm"] is not None else None
                        for row in contacts.values()]
    if not contacts or any(val is None or val<=0 for val in contact_values):
        raise ValueError(f"{slug} one or more probe surfaces are unseated.")
    if slug=="wagonr-taxi":
        names={n["name"] for n in after["nodes"]}
        children={after["nodes"][child]["name"] for n in after["nodes"]
                  if n["name"]=="DoorFrontRight" for child in n.get("children",())}
        fixed={row["fixed_trim_name"] for row in receipt["dashboard_sections"].values()}
        if not fixed<=names or fixed & children or triangles(before)!=triangles(after):
            raise ValueError("WagonR fixed dash trims lost geometry or remain attached to the door.")
    coats={}
    applied=receipt["material_use"]
    for mat in after.get("materials",()):
        if mat.get("name") not in applied:
            continue
        settings=mat.get("pbrMetallicRoughness",{})
        required=[settings.get("baseColorTexture")]
        if mat["name"]!="Satin black pedal lever enamel":
            required.append(mat.get("normalTexture"))
        if any(slot is None for slot in required):
            raise ValueError(f"Missing exported cabin map for {slug} / {mat['name']}.")
        for slot in required:
            texture=after["textures"][slot["index"]]
            if "bufferView" not in after["images"][texture["source"]]:
                raise ValueError(f"Cabin map for {slug} / {mat['name']} is not self-contained.")
        coats[mat["name"]]=len(required)
    return {"model":slug,"preserved_animation_tracks":len(original),
            "preserved_pedal_component_geometries":len(pedal_positions(before,old)),
            "preserved_seat_mount_meshes":len(seat),"pedal_joint_transforms_unchanged":True,
            "previous_triangles":triangles(before),"revised_triangles":triangles(after),
            "embedded_albedo_and_normal_maps_checked":coats,
            key:[min(contact_values),max(contact_values)],
            "wagonr_restored_dash_faces":sum(v["fixed_faces"] for v in receipt.get("dashboard_sections",{}).values())}


if __name__=="__main__":
    data=[verified(slug) for slug in MODELS]
    (ROOT/"verification.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(data,indent=2))
