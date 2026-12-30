"""Apply the shared Ranwar asphalt finish at one map-space texture scale."""

from copy import deepcopy

import numpy as np

from waroda_crossing_grade import append_attribute, read_attribute


CANONICAL_ASPHALT = "mat_L1_asphalt"
ASPHALT_SURFACES = {
    CANONICAL_ASPHALT,
    "mat_L1_asphalt_lane",
    "mat_L2_bandra_Studio_Junction_Asphalt",
    "mat_L2_village_lane_grey",
    "mat_L2_village_lane_repairs",
}
ASPHALT_REPEAT_M = 2.8


def apply_road_continuity(document, arena):
    """Match the asphalt and its UV origin across ground batches. Return affected node names."""
    materials = document["materials"]
    asphalt = next(material for material in materials if material["name"] == CANONICAL_ASPHALT)
    if "baseColorTexture" not in asphalt["pbrMetallicRoughness"] or "normalTexture" not in asphalt:
        raise ValueError("The common Ranwar asphalt requires its diffuse and normal maps.")
    road_ids = {index for index, material in enumerate(materials) if material["name"] in ASPHALT_SURFACES}
    # Keep slot names for wet-surface registration and the editor's native material overrides.
    for index in road_ids:
        materials[index] = dict(deepcopy(asphalt), name=materials[index]["name"])

    sections = set()
    mesh_owners = {}
    for node in document["nodes"]:
        if node.get("extras", {}).get("section") != "ground":
            continue
        mesh_id = node["mesh"]
        origin = tuple(node["translation"])
        if mesh_id in mesh_owners:
            if mesh_owners[mesh_id] != origin:
                raise ValueError("A road mesh is instanced at different ground tile positions.")
            sections.add(node["name"])
            continue
        for primitive in document["meshes"][mesh_id]["primitives"]:
            if primitive.get("material") not in road_ids:
                continue
            attributes = primitive["attributes"]
            position = read_attribute(document, arena, attributes["POSITION"])
            uv = ((position[:, (0, 2)] + np.asarray(origin)[[0, 2]]) / ASPHALT_REPEAT_M).astype("<f4")
            del position  # The bytearray must be free to grow when appending the new UV accessor.
            if "TANGENT" in attributes:
                # Its baked tangent frame belongs to the earlier local projection.
                del attributes["TANGENT"]
            attributes["TEXCOORD_0"] = append_attribute(document, arena, uv, 5126, "VEC2", 34962)
            sections.add(node["name"])
            mesh_owners[mesh_id] = origin
    if not sections:
        raise ValueError("The Ranwar area has no paved ground batches.")
    return sections
