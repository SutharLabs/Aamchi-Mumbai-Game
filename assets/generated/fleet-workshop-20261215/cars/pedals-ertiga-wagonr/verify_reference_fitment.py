"""Verify the refitted pedal exports and retained vehicle animation and seat data."""
import json
import math
from pathlib import Path

from verify_delivery import animations,digest,glb_chunks,seat_nodes,triangles

HERE=Path(__file__).resolve().parent
ROOT=HERE/"reference-fitment"
PEAKS={"Clutch":"25","Brake":"53","Accelerator":"76"}


def verify(slug):
    folder=ROOT/slug
    source=HERE.parent/"seat-mounts-ertiga-wagonr"/slug/"SeatMounts.glb"
    changed=folder/"Pedals.glb"
    receipt=json.loads((folder/"fitment-receipt.json").read_text())
    if receipt["glb_sha256"]!=digest(changed) or receipt["source_sha256"]!=digest(source.with_suffix(".blend")):
        raise ValueError(f"{slug}: build receipt input or output differs from current assets.")
    baseline,source_raw=glb_chunks(source)
    revised,output_raw=glb_chunks(changed)
    parts,parts_raw=glb_chunks(folder/"PedalParts.glb")
    previous=animations(baseline,source_raw)
    latest=animations(revised,output_raw)
    staged=animations(parts,parts_raw)
    new_keys={(name+"Pedal","rotation") for name in PEAKS}
    if len(previous)!=15 or any(latest[k]!=v for k,v in previous.items()):
        raise ValueError(f"{slug}: existing movement changed.")
    if set(latest)-set(previous)!=new_keys or staged!={k:latest[k] for k in new_keys}:
        raise ValueError(f"{slug}: moving pedal exports do not match the three native controls.")
    for key in new_keys:
        _,rotations=latest[key]
        if len(set(rotations))<3 or rotations[0]!=rotations[-1]:
            raise ValueError(f"{slug}: static or nonreturning animation for {key}.")
    seats=seat_nodes(baseline,source_raw)
    if not seats or seats!=seat_nodes(revised,output_raw):
        raise ValueError(f"{slug}: surrounding seat hardware changed.")
    states=receipt["poses"]
    metrics={}
    for name,frame in PEAKS.items():
        rest,press=states["1"][name],states[frame][name]
        center,origin=rest["pad_m"],rest["axis_m"]
        advance=press["pad_m"][0]-center[0]
        metrics[name]={"rest_pad_center_m":[round(v,4) for v in center],
                       "hinge_height_above_pad_mm":round(1000*(origin[2]-center[2]),2),
                       "demonstrated_forward_motion_mm":round(1000*advance,2),
                       "demonstrated_arc_degrees":press["rotation_deg"]}
        nonactive=[other for other in PEAKS if other!=name]
        if any(states[frame][other]!=states["1"][other] for other in nonactive) or advance<.028:
            raise ValueError(f"{slug}: independent travel deviation for {name}.")
    camera=folder/"camera-verification.json"
    rays=json.loads(camera.read_text()) if camera.exists() else {}
    return {"model":slug,"preserved_stock_tracks":len(previous),"preserved_seat_mount_meshes":len(seats),
            "triangles":triangles(revised),"pedals":metrics,
            "minimum_adjacent_pad_spacing_mm":receipt["minimum_adjacent_pad_spacing_mm"],
            "minimum_pad_clearances_mm":{name:{dimension:round(v,2) for dimension,v in gap.items()}
                                         for name,gap in receipt["minimum_pad_clearances"].items()},
            "doorway_visibility":rays}


if __name__=="__main__":
    summary=[verify(model) for model in ("ertiga-tour-m","wagonr-taxi")]
    (ROOT/"verification.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(summary,indent=2))
