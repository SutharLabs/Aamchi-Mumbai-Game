"""Validate the bus wheel-housing exports and unchanged moving assemblies."""
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
BASELINE = ROOT.parents[1] / "buses"
sys.path.insert(0, str(BASELINE))
from verify_workshop import count, digest, glb, matching_vectors


MODELS = {
    "classic-single": "BestBus",
    "classic-double": "BestDoubleDecker",
    "electric-ac": "BestElectricACBus",
}


def anchored_nodes(model):
    return {node["name"]: node for node in model["nodes"] if "original_pivot_unreal_cm" in node.get("extras", {})}


def named_housings(model):
    return {node["name"]: node for node in model["nodes"] if node.get("name", "").startswith("Closed cabin housing")}


def verify(model, stem, final):
    old_model = BASELINE / model
    new_model = (ROOT / "10-final-seams" if final else ROOT) / model
    before_path = old_model / f"{stem}-revised.glb"
    revised_path = new_model / "WheelHousings.glb"
    before = glb(before_path)
    after = glb(revised_path)
    body = glb(new_model / "parts" / "Body.glb")
    expected = json.loads((old_model / "revision.json").read_text(encoding="utf-8"))
    assert digest(before_path) == expected["reassembled_sha256"]
    old_pivots, new_pivots = anchored_nodes(before), anchored_nodes(after)
    assert old_pivots.keys() == new_pivots.keys()
    for name, a in old_pivots.items():
        b = new_pivots[name]
        assert a["extras"]["original_pivot_unreal_cm"] == b["extras"]["original_pivot_unreal_cm"], name
        for kind, fallback in {"translation":[0,0,0],"rotation":[0,0,0,1],"scale":[1,1,1]}.items():
            assert matching_vectors(a.get(kind,fallback), b.get(kind,fallback)), (name,kind)
    assert not anchored_nodes(body)
    assembly_housings, body_housings = named_housings(after), named_housings(body)
    assert len(assembly_housings) == 4 and assembly_housings.keys() == body_housings.keys()
    for name, node in body_housings.items():
        assert "mesh" in node and "above_floor_envelope" in node["extras"], name
        assert node["extras"] == assembly_housings[name]["extras"], name
    revised_parts = [p for p in (new_model / "parts").glob("*.glb") if p.name != "Body.glb"]
    assert len(revised_parts)==len(new_pivots)
    for part in revised_parts:
        assert digest(part) == digest(old_model / "revised-parts" / part.name), part
    audit_folder = "11-final-enclosure-audit" if final else "05-first-enclosure-audit"
    if final and model=="electric-ac":
        audit_folder="16-electric-seal-geometry"
        for assembly in (after,body):
            returns=[n for n in assembly["nodes"] if n.get("name","").startswith("Outer corner wheel housing seal")]
            assert len(returns)==8 and all("mesh" in n and "wheel_housing" in n["extras"] for n in returns)
    audit = json.loads((ROOT / audit_folder / f"{model}.json").read_text(encoding="utf-8"))
    assert audit["passed"]
    surface_errors=[]
    if final:
        surface = json.loads((ROOT/"12-final-material-inspection"/f"{model}.json").read_text(encoding="utf-8"))
        marks={"classic-single":("_40","_49"),"classic-double":("_21",),"electric-ac":("Inner wheel-well return",)}
        limit=1.236 if model=="electric-ac" else 1.218
        for station in surface:
            for material, samples in station["visible_surfaces"].items():
                if any(mark in material for mark in marks[model]):
                    surface_errors.extend({"wheel":station["wheel"],"source":material,"point":pt}
                                          for pt in samples if abs(pt[1])<limit and pt[2]>.9)
        assert not surface_errors, surface_errors
    return {"original_assembled_glb_sha256":digest(before_path),
            "revised_assembled_glb_sha256":digest(revised_path),
            "body_sha256":digest(new_model / "parts" / "Body.glb"),
            "before":count(before),"after":count(after),
            "unchanged_component_files": sorted(p.name for p in revised_parts),
            "verified_pivots":len(old_pivots),"verified_body_housings":len(body_housings),
            "tire_positions_checked":sum(w["tested_tyre_points"] for w in audit["wheels"]),
            "remaining_interior_overlap_samples":len(surface_errors) if final else None}


if __name__ == "__main__":
    final="--final" in sys.argv
    results={model:verify(model,stem,final) for model,stem in MODELS.items()}
    receipt=ROOT/("18-delivery-verification" if final else "08-final-glb-verification")/"verification.json"
    receipt.parent.mkdir(exist_ok=True)
    receipt.write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    for model,item in results.items():
        print(model,item["after"]["triangles"],item["verified_pivots"],item["tire_positions_checked"])
