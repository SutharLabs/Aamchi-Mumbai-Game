"""Ground reused streetscape assets in measured pockets beside the Ranwar v1 routes."""

import hashlib
import math
from pathlib import Path

import unreal

from create_ranwar_level import ground_arrival_civilian, spawn
from import_ranwar_street_life import _ground_prop_extents, _place_mesh


STREET_LIFE = "/Game/Ranwar/StreetLife"
SACKS = f"{STREET_LIFE}/fab_canvas_sandbags/fab_canvas_sandbags/StaticMeshes/fab_canvas_sandbags"
PLANTER = f"{STREET_LIFE}/planter_pot_clay/planter_pot_clay/StaticMeshes/planter_pot_clay"
BENCH = "/Game/City/Props/Bench/SM_Bench"
SUPPORT_TOLERANCE_CM = 2.0
VERIFIED_AREA_SHA256 = "c0b67da97f4b4e08981be99247296ebc2d82672a63463a30530512b1a7d588f4"

# Map-frame (X, Z, elevation) and maximum (width, length, height), in metres.
# These envelopes were checked against the compact area's render and collision.
SITES = (
    ("Wanton House / side apron dressing", (-15.62, 19.08, 0.150), (0.92, 0.96, 0.56),
     ((SACKS, 0.92, 0.80), (PLANTER, 1.16, 1.0))),
    ("Bandstand / promenade apron bench", (16.0, 328.0, 0.036), (0.70, 2.10, 0.95),
     ((BENCH, 1.0, 0.80),)),
)


def fitting_mesh(assets, axes, dimensions, choices):
    """Align each asset's long edge along the apron and keep it within the surveyed volume."""
    width, length, height = dimensions
    allowed = axes.extent((length, width, height))
    along_x, along_y, _ = axes.position((-1.0, 0.0, 0.0))
    heading = math.degrees(math.atan2(along_y, along_x))
    for path, target_scale, minimum_scale in choices:
        mesh = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not isinstance(mesh, unreal.StaticMesh):
            continue
        bounds = mesh.get_bounds().box_extent
        yaw = heading + (90.0 if bounds.y > bounds.x else 0.0)
        half_x, half_y = _ground_prop_extents(mesh, yaw, 1.0)
        size = (2.0 * half_x, 2.0 * half_y, 2.0 * bounds.z)
        if not all(math.isfinite(value) and value > 0.0 for value in size):
            continue
        scale = min(target_scale, *(limit / span for limit, span in zip(allowed, size, strict=True)))
        if scale >= minimum_scale:
            return mesh, yaw, scale, half_x * scale, half_y * scale
    return None


def verified_loaded_tile_support(actors_by_label, axes, position, samples):
    """Use the reviewed collision heights when a loaded commandlet world returns no traces."""
    # Only use the baked survey on the specific map geometry it measured.
    compact = Path(__file__).resolve().parents[2] / "prototype/world/areas/ranwar_v1/ranwar-v1.glb"
    if not compact.is_file():
        return False
    with compact.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != VERIFIED_AREA_SHA256:
            return False

    x, z, _ = position
    tile_x, tile_z = math.floor(x / 100.0), math.floor(z / 100.0)
    tile = actors_by_label.get(f"V1_Tile_{tile_x}_{tile_z}_collision")
    if not isinstance(tile, unreal.StaticMeshActor):
        return False
    expected = unreal.Vector(*axes.position((-(tile_z * 100.0 + 50.0), -(tile_x * 100.0 + 50.0), 0.0)))
    actual = tile.get_actor_location()
    if math.dist((actual.x, actual.y, actual.z), (expected.x, expected.y, expected.z)) > SUPPORT_TOLERANCE_CM:
        return False
    component = tile.static_mesh_component
    mesh = component.get_editor_property("static_mesh")
    body = mesh.get_editor_property("body_setup") if mesh else None
    if (not body or component.get_collision_profile_name() != "BlockAll"
            or body.get_editor_property("collision_trace_flag") != unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE):
        return False
    center, extent = tile.get_actor_bounds(False)
    return all(abs(point.x - center.x) <= extent.x and abs(point.y - center.y) <= extent.y
               and abs(point.z - center.z) <= extent.z + SUPPORT_TOLERANCE_CM for point in samples)


def install_bandra_details(actors, axes):
    """Place the two optional details once in the generated or already loaded Ranwar v1 map."""
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    existing = {actor.get_actor_label(): actor for actor in actors.get_all_level_actors()}
    route = next((actor for actor in existing.values() if isinstance(actor, unreal.RanwarRoute)), None)
    context = route or unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    installed = []
    for label, position, dimensions, choices in SITES:
        if label in existing:
            installed.append(existing[label])
            continue
        fit = fitting_mesh(assets, axes, dimensions, choices)
        if fit is None:
            unreal.log_warning(f"{label}: no staged street mesh fits the verified bounds.")
            continue
        mesh, yaw, scale, half_x, half_y = fit
        x, z, height = position
        base = unreal.Vector(*axes.position((-z, -x, height)))
        # Check the center and rotated bounds corners before spawning anything.
        offsets = [(0.0, 0.0), *((sx * half_x, sy * half_y) for sx in (-1, 1) for sy in (-1, 1))]
        samples = [base + unreal.Vector(dx, dy, 0.0) for dx, dy in offsets]
        support = []
        for point in samples:
            try:
                support.append(ground_arrival_civilian(context, label, point))
            except RuntimeError as error:
                if not str(error).startswith("Could not find pavement below"):
                    unreal.log_warning(f"{label}: support check failed. {error}")
                    break
        else:
            if not support and verified_loaded_tile_support(existing, axes, position, samples):
                unreal.log(f"{label}: headless traces unavailable. Using verified v1 collision surface heights.")
                support = samples
        if len(support) != len(samples):
            unreal.log_warning(f"{label}: support confirmed at {len(support)} of {len(samples)} footprint samples.")
            continue
        if any(abs(point.z - base.z) > SUPPORT_TOLERANCE_CM for point in support):
            unreal.log_warning(f"{label}: loaded apron heights differ from the verified placement.")
            continue
        detail = _place_mesh(actors, spawn, mesh, label, support[0], yaw, scale)
        if choices[0][0] == BENCH:
            unreal.load_module("StaticMeshEditor")
            mesh_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
            simple_shapes = max(0, mesh_editor.get_simple_collision_count(mesh))
            simple_shapes += max(0, mesh_editor.get_convex_collision_count(mesh))
            if simple_shapes == 0:
                mesh_editor.add_simple_collisions(mesh, unreal.ScriptingCollisionShapeType.BOX)
                body = mesh.get_editor_property("body_setup")
                if body is not None:
                    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
                assets.save_loaded_asset(mesh)
                simple_shapes = max(1, mesh_editor.get_simple_collision_count(mesh))
            detail.static_mesh_component.set_collision_profile_name("BlockAll")
            unreal.log(f"{label}: enforced solid BlockAll collision ({simple_shapes} simple shape(s)).")
        detail.set_editor_property("tags", ["RanwarBandraDetail"])
        installed.append(detail)
        unreal.log(f"Bandra detail: {label}, {mesh.get_name()}, scale {scale:.2f}, grounded at {support[0]}.")
    return installed
