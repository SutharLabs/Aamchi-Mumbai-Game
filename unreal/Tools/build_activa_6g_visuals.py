"""Split the verified, rigid-skinned Activa GLB into native vehicle components."""

import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re

from build_ranwar_vehicle_visuals import (IDENTITY, PartFile, SourceModel, rotate, unreal_axes,
                                         vector_add, vector_subtract)


FOLDER = "assets/generated/mumbai-honda-activa-6g"
MODEL = "MumbaiHondaActiva6G.glb"
DASHBOARD = "activa_6g_instruments.json"
PROFILE = "Activa6GProfile"
PARTS = {
    "Body": ("Body", "Seat"),
    "Fork": ("Steer",),
    "FrontWheel": ("FrontWheel",),
    "RearWheel": ("RearWheel",),
}
METER_MATERIAL_NAMES = {
    "Instruments | clear molded polycarbonate meter cover": "MeterCover",
    "Instruments | dark green molded socket connector": "MeterConnector",
}


def _rest_origin(source, name):
    point = (0.0, 0.0, 0.0)
    while name is not None:
        node = source.nodes[name]
        if "matrix" in node or node.get("scale", [1, 1, 1]) != [1, 1, 1]:
            raise ValueError(f"Unexpected scale or matrix on the Activa rig node {name}.")
        point = vector_add(rotate(point, node.get("rotation", IDENTITY)), node.get("translation", (0, 0, 0)))
        name = source.parents.get(name)
    return point


def _material(source, part, material):
    descriptor = deepcopy(material)
    # Interchange shortens the long meter part names when creating material
    # instances in the finish staging folder. Use stable native slot names.
    name = material["name"]
    exported_name = METER_MATERIAL_NAMES.get(name) or re.sub(r"[^a-zA-Z0-9_]+", "_", name.removeprefix("Activa | "))
    descriptor["name"] = "Activa6G_" + exported_name

    def remap(value):
        for key, child in value.items():
            if not isinstance(child, dict):
                continue
            if not key.endswith("Texture") or "index" not in child:
                remap(child)
                continue
            texture = source.content["textures"][child["index"]]
            image = source.content["images"][texture["source"]]
            if image.get("mimeType") != "image/png" or "uri" in image:
                raise ValueError("Activa material must use an embedded PNG.")
            sampler = source.content["samplers"][texture["sampler"]]
            if sampler != {"magFilter": 9729, "minFilter": 9987}:
                raise ValueError("Unexpected Activa sampler.")
            data = source.bytes_for_view(source.content["bufferViews"][image["bufferView"]])
            child["index"] = part.texture(data, image["name"], 0)

    remap(descriptor)
    return descriptor


def _rigid_surface(source, bone, primitive):
    # The exported vertices are in the resting model's +X-forward glTF frame.
    attributes = primitive["attributes"]
    skin = source.content["skins"][0]
    joints = source.values(attributes["JOINTS_0"])
    weights = source.values(attributes["WEIGHTS_0"])
    names = source.content["nodes"]
    if len(joints) != len(weights) or any(
        vertex_weights != (1.0, 0.0, 0.0, 0.0) or names[skin["joints"][vertex_joints[0]]]["name"] != bone
        for vertex_joints, vertex_weights in zip(joints, weights)
    ):
        raise ValueError(f"Activa mesh {bone} no longer has one rigid joint per vertex.")
    return {key: source.values(attributes[key]) for key in ("POSITION", "NORMAL", "TEXCOORD_0")}


def _write_part(source, part_name, bones, pivot, output):
    name = "Activa6G" + part_name
    part = PartFile(name)
    part.document["samplers"] = deepcopy(source.content["samplers"])
    part.document["extensionsUsed"] = source.content.get("extensionsUsed", [])
    slots = {}
    surfaces = {}
    count = 0
    for bone in bones:
        mesh_name = bone + "_Mesh"
        node = source.nodes[mesh_name]
        if node != {"mesh": node["mesh"], "name": mesh_name, "skin": 0}:
            raise ValueError(f"Unexpected Activa mesh transform on {mesh_name}.")
        for primitive, material in source.surface(mesh_name):
            source_slot = primitive["material"]
            if source_slot not in slots:
                slots[source_slot] = part.material(_material(source, part, material))
            attributes = _rigid_surface(source, bone, primitive)
            attributes["POSITION"] = [vector_subtract(point, pivot) for point in attributes["POSITION"]]
            indices = source.values(primitive["indices"])
            count += len(indices) // 3
            if source_slot not in surfaces:
                surfaces[source_slot] = (attributes, indices)
                continue
            combined, combined_indices = surfaces[source_slot]
            if attributes.keys() != combined.keys():
                raise ValueError(f"Activa {part_name} shares a finish across incompatible vertex layouts.")
            vertex_offset = len(combined["POSITION"])
            for attribute, rows in attributes.items():
                combined[attribute].extend(rows)
            combined_indices.extend((index + vertex_offset,) for (index,) in indices)
    for source_slot, (attributes, indices) in surfaces.items():
        part.add_geometry(slots[source_slot], attributes, indices)
    return {"sha256": part.save(output / (name + ".glb")), "triangles": count}


def _cross(a, b):
    x, y, z = a
    j, k, m = b
    return (y * m - z * k, z * j - x * m, x * k - y * j)


def _scale(vector, magnitude):
    return tuple(value * magnitude for value in vector)


def _unit(vector):
    return _scale(vector, 1 / math.hypot(*vector))


def _write_needle(name, pose, output):
    front = tuple(pose["axis_gltf"])
    tip = vector_subtract(pose["tip_gltf_m"], pose["center_gltf_m"])
    span = _unit(tip)
    width = pose["width_m"]
    edge = _scale(_unit(_cross(span, front)), width * .5)
    root = _scale(span, -.002)
    head = _scale(edge, .19)
    shape = [vector_add(root, edge), vector_subtract(root, edge),
             vector_subtract(tip, head), vector_add(tip, head)]
    vertices = shape + [vector_subtract(point, _scale(front, .00036)) for point in shape]
    faces = ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    positions, normals, uvs, indices = [], [], [], []
    for face in faces:
        corners = [vertices[i] for i in face]
        direction = _unit(_cross(vector_subtract(corners[1], corners[0]), vector_subtract(corners[2], corners[0])))
        start = len(positions)
        positions.extend(corners)
        normals.extend([direction] * 4)
        uvs.extend(((0, 0), (1, 0), (1, 1), (0, 1)))
        indices.extend((start + i,) for i in (0, 1, 2, 0, 2, 3))
    part = PartFile(name)
    material = part.material({"name": "ActivaGaugeNeedle", "pbrMetallicRoughness": {
        "baseColorFactor": [*pose["color_rgb"], 1.0], "roughnessFactor": .47, "metallicFactor": 0}})
    part.add_geometry(material, {"POSITION": positions, "NORMAL": normals, "TEXCOORD_0": uvs}, indices)
    return {"sha256": part.save(output / (name + ".glb")), "triangles": len(indices) // 3}


def _prepare_instruments(path, pivot, output):
    data = path.read_bytes()
    record = json.loads(data)
    dashboard = record["instruments"]
    parts = {}
    for field, mesh_name, pose_key in (("needle", "SpeedometerNeedle", "speed_needle_pose"),
                                        ("fuel_needle", "FuelGaugeNeedle", "fuel_needle_pose")):
        pose = dashboard[pose_key]
        parts[mesh_name] = _write_needle(mesh_name, pose, output)
        dashboard[field + "_center_fork_unreal_cm"] = unreal_axes(vector_subtract(pose["center_gltf_m"], pivot))
        dashboard[field + "_axis_unreal"] = unreal_axes(pose["axis_gltf"], unit=1)
        dashboard[field + "_sweep_degrees_unreal"] = -pose["sweep_degrees_gltf"]
    dashboard["odometer_center_fork_unreal_cm"] = unreal_axes(
        vector_subtract(dashboard["odometer_center_fork_gltf_m"], pivot))
    for field in ("odometer_normal", "odometer_up"):
        dashboard[field + "_unreal"] = unreal_axes(dashboard[field + "_gltf"], unit=1)
    return {**record, "parts": parts, "dashboard_sha256": hashlib.sha256(data).hexdigest()}


def prepare(repo, output):
    folder = repo / FOLDER
    verification = json.loads((folder / "export-verification.json").read_text(encoding="utf-8"))
    metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    source = SourceModel(folder / MODEL, verification["animated_sha256"])
    pivots = {name: _rest_origin(source, bone) for name, bone in (
        ("Fork", "Steer"), ("FrontWheel", "FrontWheel"), ("RearWheel", "RearWheel"),
    )}
    pivots["Body"] = (0.0, 0.0, 0.0)
    front_radius = metadata["rolling_radius_m"]["FrontWheel"]
    rear_radius = metadata["rolling_radius_m"]["RearWheel"]
    if (abs(pivots["FrontWheel"][1] - front_radius) > 0.0001 or
            abs(pivots["RearWheel"][1] - rear_radius) > 0.0001 or
            abs(pivots["FrontWheel"][0] - pivots["RearWheel"][0] - metadata["wheelbase_m"]) > 0.0001):
        raise ValueError("Activa wheel axes do not match the verified radii and wheelbase.")
    output.mkdir(parents=True, exist_ok=True)
    receipt = {
        "schema": 1, "profile": PROFILE, "source_sha256": source.digest,
        "parts": {name: _write_part(source, name, bones, pivots[name], output) for name, bones in PARTS.items()},
        "fork_pivot_cm": unreal_axes(pivots["Fork"]),
        "front_wheel_pivot_cm": unreal_axes(pivots["FrontWheel"]),
        "rear_wheel_pivot_cm": unreal_axes(pivots["RearWheel"]),
        "front_wheel_radius_cm": front_radius * 100.0,
        "rear_wheel_radius_cm": rear_radius * 100.0,
        "steering_axis": metadata["steering_axis_blender"],
        "driver_hip_cm": [-23.0, 0.0, 84.0],
        "dashboard": _prepare_instruments(folder / DASHBOARD, pivots["Fork"], output),
    }
    manifest = output / "manifest.json"
    staging = manifest.with_suffix(".json.tmp")
    staging.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    staging.replace(manifest)
    return receipt


if __name__ == "__main__":
    flags = argparse.ArgumentParser(description=__doc__)
    flags.add_argument("output", type=Path)
    args = flags.parse_args()
    print(json.dumps(prepare(Path(__file__).resolve().parents[2], args.output.resolve()), indent=2))
