"""Read each assembled cabin, then verify the new feet overlap both measured surfaces."""
from pathlib import Path
import json
import sys

import bpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fit_seat_mounts import PART_GROUP, mesh_tree, ray

for model in ("ertiga-tour-m","wagonr-taxi"):
    folder=HERE/model
    bpy.ops.wm.open_mainfile(filepath=str(folder/"SeatMounts.blend"),load_ui=False)
    measurements=json.loads((folder/"mount-verification.json").read_text())["mount_sites"]
    group=bpy.data.collections[PART_GROUP]
    tree=mesh_tree(group.objects,lambda _mat,_center,_face:True)
    actual=[]
    for site in measurements:
        x,y,z0,z1=[site[k] for k in ("x_m","y_m","floor_z_m","underside_z_m")]
        lower=ray(tree,x,y,z0-.018,1,.040)
        upper=ray(tree,x,y,z1+.018,-1,.040)
        if lower is None or upper is None or lower>=z0 or upper<=z1:
            raise ValueError(f"Cannot verify a covered floor and seat interface: {model} {site}")
        actual.append({"row":site["row"],"seat":site["seat"],"x_m":x,"y_m":y,
                       "added_mesh_below_floor_mm":round((z0-lower)*1000,2),
                       "added_mesh_into_seat_mm":round((upper-z1)*1000,2)})
    (folder/"measured-seat-contact.json").write_text(json.dumps(actual,indent=2)+"\n",encoding="utf-8")
    print(model,len(actual),"paired contact checks passed",flush=True)
