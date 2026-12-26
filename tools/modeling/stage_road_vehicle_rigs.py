"""Stage calibrated body-space road instruments and independently rigged wheels."""

import argparse
import json
from pathlib import Path
import shutil
import struct

from assemble_road_vehicle import PARTS, assemble, part_receipt, read_glb, receipt, write_glb
from four_wheeler_load_profiles import TRIMS, build_load_profile


ROOT = Path(__file__).resolve().parents[2]
FLEET = ROOT / "assets/generated/licensed-ranwar-vehicles"
STOCK_PROFILE = ROOT / "prototype/vehicle/models/wagonr_road_profile.json"
NORMAL, UP = [-1, 0, 0], [0, 1, 0]


def screen(name, center, color):
    return {f"{name}_center_gltf_m": center, f"{name}_normal_gltf": NORMAL,
            f"{name}_up_gltf": UP, f"{name}_color_rgb": color}


def odometer(center, height, pitch, color, scale=1):
    return {**screen("odometer", center, color), "odometer_digit_spacing_m": pitch,
            "odometer_glyph_height_m": height, "odometer_digit_count": 6,
            "odometer_units_per_kilometre": scale}


def fuel_bars(center, width, height, count, color):
    return {**screen("fuel_display", center, color), "fuel_display_width_m": width,
            "fuel_display_height_m": height, "fuel_bar_count": count}


INSTRUMENTS = {
    "ertiga-tour-m": {
        "max_speed_kph": 180,
        "speed_needle_pose": {"center_gltf_m": [.685, 1.157, .436], "tip_gltf_m": [.685, 1.141, .415],
                              "axis_gltf": NORMAL, "sweep_degrees_gltf": -250, "width_m": .0023,
                              "color_rgb": [.97, .38, .15]},
        **odometer([.687, 1.140, .370], .004, .0034, [.68, .88, .97]),
        **fuel_bars([.686, 1.151, .370], .028, .005, 6, [.41, .75, .98]),
    },
    "premier-padmini-taxi": {
        "max_speed_kph": 100,
        "speed_marker_pose": {"center_gltf_m": [.339, .842, .216], "tip_gltf_m": [.339, .861, .216],
                              "travel_gltf_m": [0, 0, .205], "axis_gltf": NORMAL, "width_m": .003,
                              "color_rgb": [.92, .24, .12]},
        **odometer([.345, .826, .314], .009, .007, [.81, .77, .62]),
        **fuel_bars([.345, .830, .404], .037, .005, 5, [.84, .65, .30]),
    },
    "tata-ace-gold": {
        "max_speed_kph": 100,
        **screen("digital_speed", [1.373, 1.218, .381], [1, .26, .071]),
        "digital_speed_glyph_height_m": .024,
        **odometer([1.375, 1.176, .307], .008, .007, [.12, .14, .08]),
        **fuel_bars([1.374, 1.206, .294], .057, .008, 6, [.79, .87, .45]),
    },
    "wagonr-taxi": {
        "max_speed_kph": 160,
        "speed_needle_pose": {"center_gltf_m": [.547, 1.168, .350], "tip_gltf_m": [.547, 1.121, .301],
                              "axis_gltf": NORMAL, "sweep_degrees_gltf": -276, "width_m": .0036,
                              "color_rgb": [.91, .13, .055]},
        **odometer([.542, 1.133, .350], .010, .0076, [.96, .59, .22]),
        **fuel_bars([.549, 1.222, .463], .034, .007, 6, [.96, .52, .14]),
    },
}

# Drop the obsolete pointers/figures from the playable split GLB. The material
# slots and every triangle outside these dashboard volumes are preserved.
BAKED_READOUTS = {
    "premier-padmini-taxi": {
        "Lamps | ruby rear lens": ((.338, .839, .251), (.344, .847, .309)),
    },
    "tata-ace-gold": {
        "TataAceGold_RedLedSpeedometerFigures": ((1.372, 1.194, .362), (1.377, 1.243, .408)),
        "TataAceGold_InstrumentGraphics": ((1.374, 1.170, .269), (1.379, 1.182, .366)),
    },
}


def remove_static_readouts(path, regions):
    model, binary = read_glb(path)
    payload = bytearray(binary)
    accessors = model["accessors"]
    views = model["bufferViews"]
    removed = 0
    for mesh in model["meshes"]:
        for primitive in mesh["primitives"]:
            name = model["materials"][primitive["material"]]["name"]
            if name not in regions:
                continue
            bounds_min, bounds_max = regions[name]
            vertices = accessors[primitive["attributes"]["POSITION"]]
            position_view = views[vertices["bufferView"]]
            position_at = position_view.get("byteOffset", 0) + vertices.get("byteOffset", 0)
            stride = position_view.get("byteStride", 12)
            indices = accessors[primitive["indices"]]
            index_view = views[indices["bufferView"]]
            index_at = index_view.get("byteOffset", 0) + indices.get("byteOffset", 0)
            fmt = "<" + {5121: "B", 5123: "H", 5125: "I"}[indices["componentType"]]
            triangle_at = struct.calcsize(fmt) * 3
            inside = set()
            for i in range(vertices["count"]):
                p = struct.unpack_from("<3f", payload, position_at + stride * i)
                if all(lo <= value <= hi for lo, value, hi in zip(bounds_min, p, bounds_max, strict=True)):
                    inside.add(i)
            keep = []
            for start in range(index_at, index_at + indices["count"] // 3 * triangle_at, triangle_at):
                triangle = [i[0] for i in struct.iter_unpack(fmt, payload[start:start + triangle_at])]
                if inside.issuperset(triangle):
                    removed += 1
                else:
                    keep.extend(triangle)
            if not keep:
                raise ValueError(f"The readout filter emptied a material slot: {path} {name}")
            struct.pack_into(f"<{len(keep)}{fmt[-1]}", payload, index_at, *keep)
            indices.update({"count": len(keep), "min": [min(keep)], "max": [max(keep)]})
    if removed:
        write_glb(path, model, payload)
    return removed


def save_json(path, record):
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def wagonr_manifest(exchange, folder):
    source = ROOT / "assets/generated/wagonr-taxi-v001/Hatchback.glb"
    wheel_metadata = json.loads((exchange / "wagonr-road.json").read_text(encoding="utf-8"))["wheels"]
    parts = {}
    minimum, maximum = [float("inf")] * 3, [-float("inf")] * 3
    for name in PARTS:
        path = folder / f"{name}.glb"
        shutil.copyfile(exchange / path.name, path)
        wheel = wheel_metadata.get(name, {})
        pivot = [round(value, 6) for value in wheel.get("pivot_gltf_m", [0, 0, 0])]
        unx, unz, uny = [100.0 * value for value in pivot]
        parts[name] = {**part_receipt(path), "pivot_gltf_m": pivot,
                       "pivot_unreal_cm": [unx, uny, unz], "parent": None if name == "Body" else "Body"}
        if wheel:
            parts[name].update(radius_m=wheel["radius_m"], roll_axis_gltf=[0, 0, 1])
        model, _ = read_glb(path)
        for mesh in model["meshes"]:
            for primitive in mesh["primitives"]:
                points = model["accessors"][primitive["attributes"]["POSITION"]]
                for i, shift in enumerate(pivot):
                    minimum[i] = min(minimum[i], points["min"][i] + shift)
                    maximum[i] = max(maximum[i], points["max"][i] + shift)
    url = "https://github.com/SutharLabs/Aamchi-Mumbai-Game"
    return {"schema": 1, "id": "wagonr-taxi", "status": "rig_ready",
            "axes_gltf": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
            "source_uid": "sutharlabs-wagonr-taxi-v001", "source": url, "creator": "SutharLabs",
            "license": "Original project asset", "license_url": url, "source_sha256": receipt(source)["sha256"],
            "bounds_m": {"min": minimum, "max": maximum}, "wheelbase_m": 2.43,
            "parts": parts, "notes": ["Four independent wheels from the original procedural WagonR taxi."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vehicles", nargs="+", choices=TRIMS)
    parser.add_argument("--wagonr-exchange", type=Path)
    args = parser.parse_args()
    if "wagonr-taxi" in args.vehicles and args.wagonr_exchange is None:
        parser.error("Include the results of export_ranwar_vehicles.gd --wagonr-road.")
    spec_path = FLEET / "specifications.json"
    registry = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    specs = registry["vehicles"]
    for model_id in args.vehicles:
        folder = FLEET / model_id
        path = folder / "vehicle.json"
        if model_id == "wagonr-taxi":
            folder.mkdir(exist_ok=True)
            manifest = wagonr_manifest(args.wagonr_exchange, folder)
            specs[model_id] = {"label": "Maruti WagonR Tour H3 Taxi", "family": "Hatchback",
                "standalone": True, "dimensions_m": [3.655, 1.620, 1.675], "mass_kg": 810,
                "wheelbase_m": 2.435, "wheel_radii_m": [.289, .289], "speed_kph": 130,
                "reverse_kph": 17, "launch_mps2": 2.8, "brake_mps2": 6.6,
                "grip": .82, "steer_degrees": 34, "reference": TRIMS[model_id][-1]}
        else:
            manifest = json.loads(path.read_text(encoding="utf-8-sig"))
        if regions := BAKED_READOUTS.get(model_id):
            body = folder / manifest["parts"]["Body"]["file"]
            print(f"{model_id}: removed {remove_static_readouts(body, regions)} static readout triangles")
            manifest["parts"]["Body"].update(part_receipt(body))
        manifest["road_load"] = build_load_profile(model_id)
        if hip := manifest.get("driver_hip_unreal_cm"):
            manifest["road_load"]["rider_center_unreal_cm"] = [*hip[:2], round(hip[2] + 15, 3)]
        specs[model_id]["mass_kg"] = manifest["road_load"]["kerb_mass_kg"]
        if model_id in INSTRUMENTS:
            manifest["road_instruments"] = INSTRUMENTS[model_id]
        if not manifest.get("road_instruments"):
            raise ValueError(f"Missing the model-specific cockpit coordinates for {model_id}.")
        if model_id == "wagonr-taxi":
            save_json(STOCK_PROFILE, {key: manifest[key] for key in ("road_load", "road_instruments")})
        else:
            manifest["assembly"] = assemble(folder, manifest)
        save_json(path, manifest)
        print(f"{model_id}: {manifest['road_load']['dry_mass_kg']} kg dry, "
              f"dry CoG {manifest['road_load']['dry_center_unreal_cm']} cm")
    save_json(spec_path, registry)


if __name__ == "__main__":
    main()
