"""Attach factory-style and custom finish choices to the unmodified animation and mesh buffers."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent
EXT = "KHR_materials_variants"
PRESETS = {
    "ertiga-tour-m": {
        "allowed_materials": {"ErtigaTourM_BodyEnamel"},
        "variants": (
            ("Arctic White", (.82,.84,.86,1), .28,.20),
            ("Splendid Silver", (.43,.46,.49,1), .27,.52),
            ("Bluish Black", (.009,.016,.027,1), .29,.32),
            ("Custom satin blue fleet wrap", (.035,.174,.268,1), .63,0),
        ),
    },
    "wagonr-taxi": {
        "allowed_materials": {"Hatchback_Finish_00","Hatchback_Finish_03"},
        "variants": (
            ("Solid White", (.81,.83,.85,1), .35,.05),
            ("Metallic Silky Silver", (.46,.49,.51,1), .27,.55),
            ("Pearl Bluish Black", (.009,.016,.025,1), .28,.27),
            ("Custom satin blue fleet wrap", (.035,.174,.268,1), .63,0),
        ),
    },
}


def glb_chunks(path):
    data=path.read_bytes()
    magic, version, length, json_length, key=struct.unpack_from("<4sIII4s", data)
    if (magic,version,length,key)!=(b"glTF",2,len(data),b"JSON"):
        raise ValueError(f"Invalid GLB {path}")
    end = 20+json_length
    return json.loads(data[20:end]),data[end:]


def emit_glb(path, scene, binary):
    content=json.dumps(scene,separators=(",",":"),ensure_ascii=False).encode("utf-8")
    content+=b" "*((-len(content))%4)
    header=struct.pack("<4sIII4s",b"glTF",2,20+len(content)+len(binary),len(content),b"JSON")
    path.write_bytes(header+content+binary)


def variant_asset(model, rules):
    directory=ROOT/model
    source, binary=glb_chunks(directory/"Mechanisms.glb")
    presets=rules["variants"]
    original=[(i,doc) for i,doc in enumerate(source["materials"]) if doc["name"] in rules["allowed_materials"]]
    if not original:
        raise ValueError("No paint slots match the intended vehicle model.")
    source.setdefault("extensionsUsed",[]).append(EXT)
    source.setdefault("extensions",{})[EXT] = {"variants":[{"name":key[0]} for key in presets]}
    mapping={}
    for i,original_material in original:
        table=[]
        for index,(name,paint,rough,metal) in enumerate(presets):
            clone=deepcopy(original_material)
            clone["name"]=f"{original_material['name']} | {name}"
            # The legacy dark taxi color map belongs to its base slot. Use an independent variant tint.
            pbr=clone.setdefault("pbrMetallicRoughness",{})
            pbr.pop("baseColorTexture",None)
            pbr.update({"baseColorFactor":paint,"roughnessFactor":rough,"metallicFactor":metal})
            table.append({"material":len(source["materials"]),"variants":[index]})
            source["materials"].append(clone)
        mapping[i]=table
    affected=0
    for current_mesh in source["meshes"]:
        for primitive in current_mesh["primitives"]:
            if primitive.get("material") in mapping:
                primitive.setdefault("extensions",{})[EXT]={"mappings":mapping[primitive["material"]]}
                affected+=1
    if not affected:
        raise ValueError(f"Variant setup found no editable surfaces for {model}.")
    output=directory/"PaintAndWrapOptions.glb"
    emit_glb(output,source,binary)
    checked, checked_binary=glb_chunks(output)
    if checked_binary!=binary or checked.get("animations")!=source.get("animations"):
        raise ValueError("GLB motion data changed while applying paint presets.")
    return {"affected_primitives":affected,"options":[preset[0] for preset in presets],
            "selected_by_default":"Existing fleet/game paint",
            "shade_precision":"Material values are artist approximations of published color names.",
            "shared_geometry_and_animation_sha256":hashlib.sha256(binary).hexdigest()}


if __name__=="__main__":
    for model,rules in PRESETS.items():
        receipt=variant_asset(model,rules)
        (ROOT/model/"paint-options.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
        print(model,receipt,flush=True)
