"""Validate the final exchange files and summarize the measured body envelopes."""
from pathlib import Path
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
EXPECTED = {
    "15-thar-controls": {"length":3985, "width":1855, "height":1844, "wheelbase":2450,
                            "tracks":[1520,1520], "tire_width":[255,255]},
    "12-nano-envelope": {"length":3099, "width":1750, "height":1652, "wheelbase":2230,
                          "tracks":[1325,1315], "tire_width":[135,155]},
}


def read_asset(path):
    with path.open("rb") as stream:
        magic, version, total, length, tag = struct.unpack("<4sIII4s", stream.read(20))
        assert (magic, version, total, tag) == (b"glTF",2,path.stat().st_size,b"JSON")
        scene = json.loads(stream.read(length))
        assert all("bufferView" in image for image in scene.get("images",[]))
        binary_len, binary_tag = struct.unpack("<I4s",stream.read(8))
        assert (binary_tag,stream.tell()+binary_len)==(b"BIN\0",total)
        return scene


def validate(path, expected):
    export=path/"Vehicle.glb"
    scene=read_asset(export)
    meshes=scene["meshes"]
    triangles=sum(scene["accessors"][p.get("indices",p["attributes"]["POSITION"])]["count"]//3
                  for m in meshes for p in m["primitives"] if p.get("mode",4)==4)
    data=json.loads((path/"part-dimensions.json").read_text())
    assert triangles==sum(v["triangles"] for v in data.values()), (triangles,data)
    body=[v["bounds_mm"] for k,v in data.items() if k.startswith("Body section")]
    measured=[round(max(b[1][i] for b in body)-min(b[0][i] for b in body),3) for i in range(3)]
    measured[2]=round(max(b[1][2] for b in body),3)
    for target, value in zip(("length","width","height"),measured,strict=True):
        assert abs(value-expected[target])<2.0,(target,value,expected[target])
    wheel=json.loads((path/"wheel-pivots.json").read_text())
    axles=[[(name,values) for name,values in wheel.items() if name.startswith(label)]
           for label in ("Front","Rear")]
    for axle,parts in enumerate(axles):
        lhs,rhs=(values for name,values in parts)
        track=1000*abs(lhs["origin_m"][1]-rhs["origin_m"][1])
        assert abs(track-expected["tracks"][axle])<.10
        assert all(abs(v["tread_width_mm"]-expected["tire_width"][axle])<.10 and
                   abs(v["contact_plane_mm"])<.05 for name,v in parts)
    wheelbase=1000*abs(axles[0][0][1]["origin_m"][0]-axles[1][0][1]["origin_m"][0])
    assert abs(wheelbase-expected["wheelbase"])<.10
    seated=[n.get("name","") for n in scene["nodes"] if "upholstered adjustable headrest" in n.get("name","")]
    if expected["tracks"]==[1520,1520]:
        assert len(seated)==4
        contents={n.get("name",""):n for n in scene["nodes"]}
        assert sum("split backrest hinge" in x for x in contents)==2
        assert sum("rolled wheel-arch liner" in x for x in contents)==4
        assert sum("rubber tread pad" in x for x in contents)==3
    with export.open("rb") as stream:
        checksum=hashlib.file_digest(stream,"sha256").hexdigest()
    return {"glb_sha256":checksum,"exported_triangles":triangles,
            "embedded_textures":len(scene.get("images",[])),
            "body_length_width_height_mm":measured,"wheelbase_mm":round(wheelbase,3),
            "headrests":seated,"wheel_pivots":wheel}


def main():
    outcome={case:validate(HERE/case,dimensions) for case,dimensions in EXPECTED.items()}
    (HERE/"export-check.json").write_text(json.dumps(outcome,indent=2)+"\n")
    for case, result in outcome.items():
        print(case, result["body_length_width_height_mm"],result["exported_triangles"])

if __name__=="__main__":
    main()
