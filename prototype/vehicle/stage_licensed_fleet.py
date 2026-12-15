"""Stage reviewed vehicle assemblies and their gameplay specifications for Godot."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SPECS = ROOT / "assets" / "generated" / "licensed-ranwar-vehicles" / "specifications.json"
EXCHANGES = ROOT / "builds" / "local"
OUTPUT = ROOT / "prototype" / "vehicle" / "models" / "licensed"
CAR_RUNTIME = {"hindustan-ambassador", "tata-nano", "mahindra-thar"}
TWO_WHEELER_RUNTIME = {"tvs-jupiter-grande", "yamaha-rx100", "pulsar-135-ls-2", "royal-enfield-classic-350", "indian-bicycle"}
RICKSHAW_RUNTIME = {"sai-rickshaw", "bhushan-rickshaw"}
ALIASES = {"pulsar-135-ls-2": "bajaj-pulsar-135", "bhushan-rickshaw": "sai-rickshaw"}


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_verified_vehicle(exchange, vehicle_id, specs):
    candidate = exchange / vehicle_id
    manifest = candidate / "vehicle.json"
    if not manifest.is_file():
        return None
    model = candidate / "Vehicle.glb"
    for path in (candidate, manifest, model):
        if path.resolve() != path:
            raise ValueError(f"Vehicle inputs must stay within the approved exchange: {path}")
    if manifest.stat().st_size > 128 * 1024:
        raise ValueError(f"Oversized exchange manifest: {vehicle_id}")
    record = json.loads(manifest.read_text(encoding="utf-8"))
    if record.get("schema") != 1 or record.get("id") != vehicle_id:
        raise ValueError(f"Unexpected exchange manifest: {vehicle_id}")
    if record.get("status") != "rig_ready":
        return None
    assembly = record["assembly"]
    size = model.stat().st_size
    if assembly.get("file") != "Vehicle.glb" or size != assembly["bytes"] or not 20 <= size <= 128 * 1024 * 1024:
        raise ValueError(f"Invalid vehicle GLB size or filename: {vehicle_id}")
    with model.open("rb") as stream:
        if struct.unpack("<4sII", stream.read(12)) != (b"glTF", 2, size):
            raise ValueError(f"Invalid GLB header: {vehicle_id}")
        json_size, chunk_kind = struct.unpack("<I4s", stream.read(8))
        if chunk_kind != b"JSON" or not 0 < json_size <= min(size - 20, 8 * 1024 * 1024):
            raise ValueError(f"Invalid GLB JSON chunk: {vehicle_id}")
        gltf = json.loads(stream.read(json_size))
        for section in ("buffers", "images"):
            if any("uri" in resource for resource in gltf.get(section, [])):
                raise ValueError(f"All GLB buffers and textures must be embedded: {vehicle_id}")
    if file_digest(model) != assembly["sha256"]:
        raise ValueError(f"Vehicle assembly does not match its recorded digest: {vehicle_id}")
    spec = specs[vehicle_id if vehicle_id in specs else ALIASES[vehicle_id]]
    return model, spec, record, assembly["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exchange", nargs="+", type=Path, help="Reviewed exchange directories inside builds/local, highest priority first")
    args = parser.parse_args()
    exchanges = [path.resolve(strict=True) for path in args.exchange]
    workspace_exchanges = EXCHANGES.resolve(strict=True)
    if any(directory.parent != workspace_exchanges or not directory.name.startswith("licensed-vehicle-exchange") for directory in exchanges):
        parser.error("Expected reviewed licensed-vehicle-exchange directories inside this project's builds/local.")
    specs = json.loads(SPECS.read_text(encoding="utf-8"))["vehicles"]
    prepared = {}
    for vehicle_id in sorted(CAR_RUNTIME | TWO_WHEELER_RUNTIME | RICKSHAW_RUNTIME):
        for exchange in exchanges:
            result = load_verified_vehicle(exchange, vehicle_id, specs)
            if result is not None:
                prepared[vehicle_id] = result
                break
    if not prepared:
        parser.error("The exchange contains no rig-ready vehicles.")
    if OUTPUT.resolve() != OUTPUT:
        parser.error("The Godot staging directory must be inside the project.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    index = {}
    for vehicle_id, (model, spec, record, digest) in prepared.items():
        directory = OUTPUT / vehicle_id
        destination = directory / "Vehicle.glb"
        if directory.resolve() != directory or destination.resolve() != destination:
            raise ValueError(f"Reparse points are not supported in staged vehicle paths: {vehicle_id}")
        directory.mkdir(exist_ok=True)
        if not destination.is_file() or file_digest(destination) != digest:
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
                    raise ValueError(f"Vehicle changed during staging: {vehicle_id}")
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
        index[vehicle_id] = {
            "spec": spec,
            "source": record["source"],
            "creator": record["creator"],
            "license": record["license"],
            "license_url": record["license_url"],
            "assembly_sha256": digest,
            "source_sha256": record["source_sha256"],
            "changes": record.get("notes", []),
        }
        if "driver_hip_unreal_cm" in record:
            index[vehicle_id]["driver_hip_unreal_cm"] = record["driver_hip_unreal_cm"]
        print(f"Staged {vehicle_id} ({record['assembly']['bytes']:,} bytes)")
    index_path = OUTPUT / "fleet.json"
    temporary = OUTPUT / "fleet.json.tmp"
    with temporary.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({"schema": 1, "vehicles": index}, stream, indent=2)
        stream.write("\n")
    temporary.replace(index_path)


if __name__ == "__main__":
    main()
