"""Give the Ranwar tiling and retained foundation the same native asphalt finish."""

from collections import Counter
from pathlib import Path
import math

import unreal

from install_ranwar_road_sediment import (
    GRAIN, MASK_NAME as SEDIMENT_MASK, SAND, attach_detail, road_faces, sediment_basis,
)
from install_ranwar_wet_surfaces import (
    COLLECTION_NAME, FOUNDATION_ASPHALT, IMPORTED_MATERIALS, MASK_BASIS_NAMES,
    MASK_NAME as ROOF_MASK, attach_pavement_finish,
)


CONTENT = "/Game/Ranwar/V1"
LEVEL = "/Game/Ranwar/RanwarV1"
CANONICAL_ASPHALT = "mat_L1_asphalt"
ASPHALT_SURFACES = {
    CANONICAL_ASPHALT,
    "mat_L1_asphalt_lane",
    "mat_L2_bandra_Studio_Junction_Asphalt",
    "mat_L2_village_lane_grey",
    "mat_L2_village_lane_repairs",
    *FOUNDATION_ASPHALT,
}
ASPHALT_REPEAT_CM = 280.0
MASTER_NAME = "M_RanwarContinuousAsphalt"
FINISH_NAME = "MI_RanwarContinuousAsphalt"
TEXTURE_PARAMETERS = ("BaseColorTexture", "NormalTexture")
SCALAR_PARAMETERS = ("RoughnessFactor", "NormalScale", "WetResponse", "FilmRoughness")


def road_coverage_bounds(actors):
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    source = project.parent / "prototype/world/areas/ranwar_v1/ranwar-v1.glb"
    points = [point for face in road_faces(source) for point in face]
    if not points:
        raise ValueError("Continuous asphalt requires the shared Ranwar road faces.")
    for actor in actors:
        component = actor.static_mesh_component
        mesh = component.get_editor_property("static_mesh")
        if mesh is None:
            continue
        names = {slot.get_editor_property("material_interface").get_name()
                 for slot in mesh.get_editor_property("static_materials")
                 if slot.get_editor_property("material_interface") is not None}
        if names.isdisjoint(FOUNDATION_ASPHALT):
            continue
        origin, extent = actor.get_actor_bounds(False)
        points.extend((((origin.y - extent.y) / 100.0, -(origin.x + extent.x) / 100.0),
                       ((origin.y + extent.y) / 100.0, -(origin.x - extent.x) / 100.0)))
    return tuple(value for axis in (0, 1) for value in (
        math.floor(min(point[axis] for point in points)) - 2,
        math.ceil(max(point[axis] for point in points)) + 2))


def asphalt_finish(actors):
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    output = f"{CONTENT}/WetSurfaces"
    destination = f"{output}/{FINISH_NAME}"
    if assets.does_asset_exist(destination):
        existing = assets.load_asset(destination)
        if not isinstance(existing, unreal.MaterialInstanceConstant):
            raise RuntimeError(f"Invalid native Ranwar asphalt asset at {destination}.")
        return existing

    edit = unreal.MaterialEditingLibrary
    source = assets.load_asset(f"{CONTENT}/{IMPORTED_MATERIALS}/{CANONICAL_ASPHALT}")
    wet_master = assets.load_asset(f"{output}/M_RanwarRainPavementTextured")
    collection = assets.load_asset(f"{output}/{COLLECTION_NAME}")
    roof_mask = assets.load_asset(f"{output}/{ROOF_MASK}")
    sediment_mask = assets.load_asset(f"{output}/{SEDIMENT_MASK}")
    if not (isinstance(source, unreal.MaterialInstanceConstant)
            and isinstance(wet_master, unreal.Material)
            and isinstance(collection, unreal.MaterialParameterCollection)
            and all(isinstance(mask, unreal.Texture2D) for mask in (roof_mask, sediment_mask))):
        raise RuntimeError("Install the existing Ranwar rain and sediment finish before continuous asphalt.")
    textures = tuple(edit.get_material_instance_texture_parameter_value(source, name) for name in TEXTURE_PARAMETERS)
    if not all(isinstance(texture, unreal.Texture2D) for texture in textures):
        raise RuntimeError("The canonical Ranwar asphalt is missing its existing diffuse or normal texture.")
    coverage = tuple(edit.get_material_default_vector_parameter_value(wet_master, name)
                     for name in MASK_BASIS_NAMES)
    roof_basis = tuple((value.r, value.g) for value in coverage)
    road_basis = sediment_basis(unreal, wet_master, road_coverage_bounds(actors))
    strengths = tuple(edit.get_material_instance_scalar_parameter_value(source, name) for name in (GRAIN, SAND))
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    master_path = f"{output}/{MASTER_NAME}"
    master = (assets.load_asset(master_path) if assets.does_asset_exist(master_path) else
              tools.create_asset(MASTER_NAME, output, unreal.Material, unreal.MaterialFactoryNew()))
    if not isinstance(master, unreal.Material):
        raise RuntimeError(f"Could not create the asphalt material at {master_path}.")
    edit.delete_all_material_expressions(master)
    master.set_editor_property("two_sided", True)
    attach_pavement_finish(master, collection, roof_mask, roof_basis, textures=textures,
                           world_asphalt_repeat_cm=ASPHALT_REPEAT_CM)
    attach_detail(unreal, master, sediment_mask, road_basis, strengths)
    finish = tools.create_asset(FINISH_NAME, output, unreal.MaterialInstanceConstant,
                                unreal.MaterialInstanceConstantFactoryNew())
    if not isinstance(finish, unreal.MaterialInstanceConstant):
        raise RuntimeError(f"Could not create the asphalt material instance at {destination}.")
    edit.set_material_instance_parent(finish, master)
    tint = edit.get_material_instance_vector_parameter_value(source, "BaseColorFactor")
    edit.set_material_instance_vector_parameter_value(finish, "BaseColorFactor", tint)
    for name in SCALAR_PARAMETERS:
        value = edit.get_material_instance_scalar_parameter_value(source, name)
        edit.set_material_instance_scalar_parameter_value(finish, name, value)
    edit.update_material_instance(finish)
    if not assets.save_loaded_asset(master) or not assets.save_loaded_asset(finish):
        raise RuntimeError("Could not save the continuous Ranwar asphalt finish.")
    return finish


def apply_road_continuity(world, *, require_existing_level=True):
    """Override carriageway slots in the Ranwar map without rebuilding static meshes."""
    if require_existing_level and world.get_path_name().split(".", 1)[0] != LEVEL:
        raise ValueError("Continuous asphalt is scoped to the Ranwar v1 map.")
    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = [actor for actor in subsystem.get_all_level_actors() if isinstance(actor, unreal.StaticMeshActor)]
    finish = asphalt_finish(actors)
    counts = Counter()
    for actor in actors:
        component = actor.static_mesh_component
        for index in range(component.get_num_materials()):
            current = component.get_material(index)
            if current == finish:
                counts["retained"] += 1
            elif current is not None and current.get_name() in ASPHALT_SURFACES:
                component.set_material(index, finish)
                if component.get_material(index) != finish:
                    raise RuntimeError(f"Could not update road slot {index} on {actor.get_actor_label()}.")
                counts[current.get_name()] += 1
    if not counts:
        raise RuntimeError("No native Ranwar road slots were found for the asphalt finish.")
    unreal.log(f"RANWAR_CONTINUOUS_ASPHALT_READY {sum(counts.values())} slots: {dict(counts)}")
    return counts
