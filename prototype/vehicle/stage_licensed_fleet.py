"""Stage reviewed vehicle assemblies and their gameplay specifications for Godot."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SPECS = ROOT / "assets" / "generated" / "licensed-ranwar-vehicles" / "specifications.json"
EXCHANGES = ROOT / "builds" / "local"
ARRIVAL_MOTORCYCLE = "royal-enfield-bullet-350"
OUTPUT = ROOT / "prototype" / "vehicle" / "models" / "licensed"
CAR_RUNTIME = {"hindustan-ambassador", "tata-nano", "mahindra-thar", "ertiga-tour-m", "tata-ace-gold", "premier-padmini-taxi"}
TWO_WHEELER_RUNTIME = {"tvs-jupiter-grande", "yamaha-rx100", "pulsar-135-ls-2", "royal-enfield-classic-350", "indian-bicycle", ARRIVAL_MOTORCYCLE}
RICKSHAW_RUNTIME = {"sai-rickshaw", "bhushan-rickshaw", "bajaj-re-v2"}
BUS_RUNTIME = {"best-electric-ac-bus"}
SPLIT_RUNTIME = {
    "bajaj-re-v2": ("Body", "Fork", "FrontWheel", "RearLeftWheel", "RearRightWheel"),
    "best-electric-ac-bus": ("Body", "FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel"),
}
K7_DOORS = ("FrontDoorForwardLeaf", "FrontDoorRearLeaf", "CenterDoorForwardLeaf", "CenterDoorRearLeaf")
ALIASES = {"pulsar-135-ls-2": "bajaj-pulsar-135", "bhushan-rickshaw": "sai-rickshaw"}


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_model(model, entry):
    if model.resolve() != model:
        raise ValueError(f"Vehicle inputs must stay within the approved exchange: {model}")
    size = model.stat().st_size
    if entry.get("file") != model.name or size != entry["bytes"] or not 20 <= size <= 128 * 1024 * 1024:
        raise ValueError(f"Invalid vehicle GLB size or filename: {model}")
    with model.open("rb") as stream:
        if struct.unpack("<4sII", stream.read(12)) != (b"glTF", 2, size):
            raise ValueError(f"Invalid GLB header: {model}")
        json_size, chunk_kind = struct.unpack("<I4s", stream.read(8))
        if chunk_kind != b"JSON" or not 0 < json_size <= min(size - 20, 8 * 1024 * 1024):
            raise ValueError(f"Invalid GLB JSON chunk: {model}")
        gltf = json.loads(stream.read(json_size))
        for section in ("buffers", "images"):
            if any("uri" in resource for resource in gltf.get(section, [])):
                raise ValueError(f"All GLB buffers and textures must be embedded: {model}")
    digest = file_digest(model)
    if digest != entry["sha256"]:
        raise ValueError(f"Vehicle model does not match its recorded digest: {model}")
    return digest


def verified_split_models(candidate, record, required_parts):
    files = {}
    parts = []
    if set(record["parts"]) != set(required_parts):
        raise ValueError(f"Unexpected vehicle parts: {candidate}")
    for name in required_parts:
        entry = record["parts"][name]
        parent = entry["parent"]
        pivot = entry["pivot_gltf_m"]
        if (name == "Body" and parent is not None) or (
            name != "Body" and f"{parent}.glb" not in files
        ) or len(pivot) != 3 or any(not math.isfinite(axis) or abs(axis) > 12.0 for axis in pivot):
            raise ValueError(f"Invalid vehicle hierarchy or pivot: {candidate}/{name}")
        model = candidate / f"{name}.glb"
        digest = validate_model(model, entry)
        files[model.name] = (model, digest)
        parts.append({"name": name, "parent": parent, "pivot": pivot, "sha256": digest})
    return files, parts


def load_verified_vehicle(exchange, vehicle_id, specs):
    candidate = exchange / vehicle_id
    manifest = candidate / "vehicle.json"
    if not manifest.is_file():
        return None
    for path in (candidate, manifest):
        if path.resolve() != path:
            raise ValueError(f"Vehicle inputs must stay within the approved exchange: {path}")
    if manifest.stat().st_size > 128 * 1024:
        raise ValueError(f"Oversized exchange manifest: {vehicle_id}")
    record = json.loads(manifest.read_text(encoding="utf-8"))
    if record.get("schema") != 1 or record.get("id") != vehicle_id:
        raise ValueError(f"Unexpected exchange manifest: {vehicle_id}")
    if record.get("status") != "rig_ready":
        return None
    split_parts = SPLIT_RUNTIME.get(vehicle_id)
    if split_parts:
        if vehicle_id == "best-electric-ac-bus" and record.get("bus_doors"):
            split_parts += K7_DOORS
        models, parts = verified_split_models(candidate, record, split_parts)
    else:
        model = candidate / "Vehicle.glb"
        models = {"Vehicle.glb": (model, validate_model(model, record["assembly"]))}
        parts = []
    spec = specs[vehicle_id if vehicle_id in specs else ALIASES[vehicle_id]]
    return models, spec, record, parts


def stage_model(directory, model, digest):
    destination = directory / model.name
    if directory.resolve() != directory or destination.resolve() != destination:
        raise ValueError(f"Reparse points are not supported in staged vehicle paths: {destination}")
    if destination.is_file() and file_digest(destination) == digest:
        return
    with tempfile.NamedTemporaryFile(dir=directory, prefix=".vehicle-", suffix=".tmp", delete=False) as target:
        temporary = Path(target.name)
        try:
            with model.open("rb") as source:
                shutil.copyfileobj(source, target)
        except BaseException:
            target.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        if file_digest(temporary) != digest:
            raise ValueError(f"Vehicle changed during staging: {model}")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exchange", nargs="*", type=Path, help="Reviewed exchange directories inside builds/local, highest priority first")
    project = parser.add_mutually_exclusive_group()
    project.add_argument("--arrival-only", action="store_true", help="Update the authored arrival motorcycle from project assets")
    project.add_argument("--project-vehicle", action="append", choices=sorted(CAR_RUNTIME | TWO_WHEELER_RUNTIME | RICKSHAW_RUNTIME | BUS_RUNTIME),
                         help="Update a named rig from project assets and preserve the other staged models")
    args = parser.parse_args()
    project_ids = [ARRIVAL_MOTORCYCLE] if args.arrival_only else sorted(set(args.project_vehicle or ()))
    if bool(project_ids) == bool(args.exchange):
        parser.error("Supply reviewed exchanges, --arrival-only or one or more --project-vehicle options.")
    exchanges = [path.resolve(strict=True) for path in args.exchange]
    workspace_exchanges = EXCHANGES.resolve()
    if any(directory.parent != workspace_exchanges or not directory.name.startswith("licensed-vehicle-exchange") for directory in exchanges):
        parser.error("Expected reviewed licensed-vehicle-exchange directories inside this project's builds/local.")
    specs = json.loads(SPECS.read_text(encoding="utf-8"))["vehicles"]
    prepared = {}
    vehicle_ids = project_ids or sorted(CAR_RUNTIME | TWO_WHEELER_RUNTIME | RICKSHAW_RUNTIME)
    for vehicle_id in vehicle_ids:
        sources = [SPECS.parent, *exchanges] if project_ids or vehicle_id == ARRIVAL_MOTORCYCLE else exchanges
        for exchange in sources:
            result = load_verified_vehicle(exchange, vehicle_id, specs)
            if result is not None:
                prepared[vehicle_id] = result
                break
    if project_ids and (missing := set(project_ids) - prepared.keys()):
        parser.error(f"Missing rig-ready project assets for {', '.join(sorted(missing))}.")
    if not prepared:
        parser.error("The exchange contains no rig-ready vehicles.")
    if OUTPUT.resolve() != OUTPUT:
        parser.error("The Godot staging directory must be inside the project.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    index_path = OUTPUT / "fleet.json"
    index = {}
    if project_ids and index_path.is_file():
        previous = json.loads(index_path.read_text(encoding="utf-8"))
        if previous.get("schema") != 1 or not isinstance(previous.get("vehicles"), dict):
            parser.error("Expected an existing schema-1 Godot fleet index.")
        index.update(previous["vehicles"])
    for vehicle_id, (models, spec, record, parts) in prepared.items():
        directory = OUTPUT / vehicle_id
        directory.mkdir(exist_ok=True)
        for model, digest in models.values():
            stage_model(directory, model, digest)
        index[vehicle_id] = {
            "spec": spec,
            "source": record["source"],
            "creator": record["creator"],
            "license": record["license"],
            "license_url": record["license_url"],
            "source_sha256": record["source_sha256"],
            "changes": record.get("notes", []),
        }
        if parts:
            index[vehicle_id]["model_parts"] = parts
        else:
            index[vehicle_id]["assembly_sha256"] = models["Vehicle.glb"][1]
        if vehicle_id in BUS_RUNTIME:
            bounds = record["dimensions_m"]
            index[vehicle_id]["model_body_m"] = [bounds["body_width"], bounds["height"], bounds["length"]]
        for hint in ("driver_hip_unreal_cm", "driver_right_grip_unreal_cm", "driver_right_grip_inward_unreal",
                     "steering_axis_gltf", "mirror_lenses", "instruments", "physics", "road_instruments", "road_load",
                     "bicycle_drive", "bicycle_dynamics"):
            if hint in record:
                index[vehicle_id][hint] = record[hint]
        parts = record.get("parts", {})
        if vehicle_id in CAR_RUNTIME or vehicle_id in BUS_RUNTIME:
            wheels = ("FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel")
            if all(name in parts for name in wheels):
                index[vehicle_id]["road_wheel_radii_m"] = [parts[name]["radius_m"] for name in wheels]
        if vehicle_id in TWO_WHEELER_RUNTIME and all(wheel in parts for wheel in ("FrontWheel", "RearWheel")):
            radii = [parts[wheel].get("radius_m") for wheel in ("FrontWheel", "RearWheel")]
            if all(type(radius) in (int, float) and 0.12 <= radius <= 0.55 for radius in radii):
                index[vehicle_id]["model_wheel_radii_m"] = radii
        print(f"Staged {vehicle_id} ({sum(model.stat().st_size for model, _ in models.values()):,} bytes)")
    temporary = OUTPUT / "fleet.json.tmp"
    with temporary.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({"schema": 1, "vehicles": index}, stream, indent=2)
        stream.write("\n")
    temporary.replace(index_path)


if __name__ == "__main__":
    main()
