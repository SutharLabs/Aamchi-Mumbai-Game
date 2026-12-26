"""Check the foot-control exchange assemblies against their sources."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"seat-mounts-ertiga-wagonr"))
from verify_seat_delivery import animations,digest,glb_chunks,triangles
sys.path.insert(0,str(HERE.parent/"pedals-ertiga-wagonr"))
from verify_delivery import raw_accessor

PEAK={"Clutch":"25","Brake":"53","Accelerator":"76"}


def originals(scene):
    return {node["name"]:{k:node.get(k) for k in ("translation","rotation","scale","matrix")}
            for node in scene["nodes"] if node["name"].startswith(("Wiper","Wheel","FrontLeftWheel","FrontRightWheel",
                                                        "RearLeftWheel","RearRightWheel","TataAceGoldWheel","TataAceGoldWiper"))}


def preserved_merged_mesh(scene, binary):
    expected=("Gold_DarkGreyPaintedCommercialWheelSteel","Gold_MachinedTyreTread","Gold_TyreSidewall",
              "Gold_GraphiteWindshieldScuttle","Gold_ClearBlueGreyAutomotiveGlazing")
    result={}
    for node in scene["nodes"]:
        if not node["name"].endswith(expected):
            continue
        buffers = scene["meshes"][node["mesh"]]["primitives"]
        result[node["name"]]=[tuple(raw_accessor(scene,binary,slot)
                                   for slot in (part["attributes"]["POSITION"],part["indices"])) for part in buffers]
    return result


def verify(slug):
    folder=HERE/slug
    source=HERE.parent/slug/"Workshop.glb"
    target=folder/"Pedals.glb"
    receipt=json.loads((folder/"verification.json").read_text())
    if receipt["glb_sha256"]!=digest(target) or receipt["source_sha256"]!=digest(source.with_suffix(".blend")):
        raise ValueError(f"{slug} workshop asset hash mismatch.")
    old,old_raw=glb_chunks(source)
    new,new_raw=glb_chunks(target)
    parts,parts_raw=glb_chunks(folder/"PedalParts.glb")
    old_tracks=animations(old,old_raw) if "animations" in old else {}
    new_tracks=animations(new,new_raw)
    parts_tracks=animations(parts,parts_raw)
    known={(name+"Pedal","rotation") for name in PEAK}
    if any(new_tracks.get(key)!=track for key,track in old_tracks.items()):
        raise ValueError(f"{slug} changed an existing animation.")
    if set(new_tracks)-set(old_tracks)!=known or {key:new_tracks[key] for key in known}!=parts_tracks:
        raise ValueError(f"{slug} new motion channels could not be reused.")
    transforms=originals(old)
    if transforms!=originals(new):
        raise ValueError(f"{slug} wheel or wiper transforms changed.")
    static_meshes=preserved_merged_mesh(old,old_raw)
    if static_meshes!=preserved_merged_mesh(new,new_raw):
        raise ValueError(f"{slug} a merged wheel, windshield or cowling mesh changed.")
    controls=receipt["positions_and_motion"]
    return {"model":slug,"source_triangles":triangles(old),"updated_triangles":triangles(new),
            "preserved_original_tracks":len(old_tracks),"checked_original_wheel_and_wiper_nodes":sorted(transforms),
            "preserved_merged_wheel_glazing_and_cowl_meshes":sorted(static_meshes),
            "new_pedal_tracks":sorted(name for name,_ in known),
            "forward_mm":{name:round(1000*(controls[peak][name]["pad_center_m"][0]-
                                          controls["1"][name]["pad_center_m"][0]),2) for name,peak in PEAK.items()},
            "clearance_mm":receipt["clearance_mm"]}


if __name__=="__main__":
    report=[verify(slug) for slug in ("hindustan-ambassador","tata-ace-gold")]
    (HERE/"exchange-verification.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
