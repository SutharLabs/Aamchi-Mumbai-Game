"""Serviceable Blender hierarchy and independently installable K7 assembly exchanges."""

from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct

import bpy
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree
import numpy as np

from best_k7_boarding import DOOR_LEAVES


WHEELS = ("FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel")
FRAMES = (1, 20, 48, 68, 76, 91, 113)
GLTF_AXES = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))

# The retained factory scene supplies every visible surface. A name outside
# these known component families fails the partition, rather than falling
# into the static body or appearing twice in independent exchanges.
FIXED = {
    "LowFloorDeck": ("Structure", ("Low-floor chassis deck", "Central floor service hatch")),
    "RoofShell": ("Structure", ("Main coach roof", "Aerodynamic crimson cant rail", "Rear roof spoiler cap",
                    "K7 painted windscreen header", "K7 flush rear roof spoiler",
                    "K7 curb rear cant-rail", "K7 traffic rear cant-rail",
                    "K7 curb coach roof", "K7 traffic coach roof")),
    "FrontFascia": ("Exterior", ("Curved fiberglass crimson nose", "Gloss black front headlamp mask",
                      "Front BEST roundel", "Front EV green plate", "K7 front curb lower corner",
                      "K7 front traffic lower corner")),
    "RearCowl": ("Exterior", ("Clean curved EV rear crimson shell", "Rear silver EV accent",
                  "Rear sleek EV bumper", "Rear EV green plate", "ZERO EMISSION ELECTRIC",
                  "K7 rear inspection hatch", "K7 rear curb lower corner", "K7 rear traffic lower corner")),
    "RearGlazing": ("Glazing", ("Rear bonded glass frit", "Rear flush bonded glass")),
    "Windscreen": ("Glazing", ("Raked wraparound panoramic glazing", "K7 bonded windscreen",
                   "K7 curbside sealed A-pillar", "K7 traffic-side sealed A-pillar",
                   "K7 curbside bonded windscreen", "K7 traffic-side bonded windscreen")),
    "FrontRouteDisplay": ("Electrics", ("Front LED black housing", "Upper destination black glass frit")),
    "RearRouteDisplay": ("Electrics", ("A-211 AC",)),
    "CurbsideRouteDisplay": ("Electrics", ("Side LED inner mask",)),
    "RoofHVAC": ("Electrics", ("Sculpted EV battery HVAC fairing", "Sculpted pod side fairing",
                  "HVAC intake vent", "HVAC pod crimson flash", "Roof HVAC fan bay",
                  "K7 roof intake capping", "K7 HVAC pod", "Roof HVAC service louvre")),
    "PassengerHeadlining": ("Interior", ("Formed passenger headlining", "Headlining panel join")),
    "CabinFloorTrim": ("Interior", ("K7 aisle rubber floor edge joint",)),
    "CabinVentilation": ("Interior", ("Overhead passenger duct service panel", "Air distribution slot")),
    "PassengerElectrics": ("Interior", ("K7 passenger USB", "K7 ceiling passenger downlight")),
    "OperatorSeat": ("Cab", ("Operator adjustable seat", "Operator padded seat", "Operator seat back",
                      "Fitted mounting pedestal - driver", "Supporting seat floor plate - driver",
                      "Operator seat slider mounting rail")),
    "CabInstruments": ("Cab", ("Operator instrument pod", "Recessed digital instrument binnacle",
                        "Recessed dark instrument display", "LCD speed digit", "Cluster telltale",
                        "Dash rocker switch", "Rocker switch face", "Parking control",
                        "K7 formed inner footwell", "Service brake support", "Accelerator floor",
                        "Service brake transverse pin", "Service brake pin retaining washer",
                        "Accelerator transverse pin")),
    "CabSteering": ("Cab", ("Steering column", "Steering wheel")),
}


SIDED = {
    "ForwardLampPack": ("Electrics", ("K7 dipped", "K7 main beam", "K7 main optic", "K7 low-set fog",
                          "K7 fog optic", "K7 outer amber indicator", "K7 front lamp bezel")),
    "RearLampPack": ("Electrics", ("K7 molded rear lamp", "K7 rear stop", "K7 rear turn",
                       "K7 rear reverse", "Rear roof LED marker",
                       "K7 rear left bonded lamp carrier", "K7 rear right bonded lamp carrier",
                       "K7 rear left stop", "K7 rear right stop", "K7 rear left turn", "K7 rear right turn",
                       "K7 rear left reverse", "K7 rear right reverse")),
    "RearReflector": ("Electrics", ("K7 rear bumper reflector", "K7 bumper rear",
                        "K7 rear left flush bumper reflector", "K7 rear right flush bumper reflector")),
    "SideMarker": ("Electrics", ("K7 amber side repeater",)),
    "SideCladding": ("Exterior", ("Contoured rocker", "Lower black rub strip", "Silver belt stripe",
                       "Side BEST roundel", "BEST  ELECTRIC  AC", "K7 rear access", "K7 mid service")),
    "SideGlazing": ("Glazing", ("Continuous flush AC glazing", "Bonded glass bottom frit",
                    "Bonded glass top frit", "Flush glass silicone seam", "Interior recessed pillar",
                    "K7 rear curb bonded glazing", "K7 rear traffic bonded glazing")),
    "Mirror": ("Exterior", ("Roof-hung coach mirror stalk", "Radiused coach mirror housing",
               "Inset coach mirror gasket", "Rearward-facing coach mirror lens", "Mirror arm swivel")),
    "PassengerGrabRails": ("Interior", ("Yellow grab rail", "Grab pole with floor foot",
                              "Rubber pole boot", "Flexible overhead grip")),
}


SEATING = ("Injection moulded seat pan", "Seamed woven seat", "Curved polypropylene seat",
           "Wear strip on upper grab edge", "Seat pedestal frame", "Seat support extension",
           "Supporting seat floor plate - steel")
WHEELHOUSE = ("Inner wheel-well return", "Rolled wheel opening", "Wheel arch flare",
              "Closed cabin housing", "Outer corner wheel housing seal")
PORTAL = ("doorway aluminium jamb", "overhead actuator casing", "intermediate threshold",
          "step inner riser", "yellow nosing", "lower boarding tread", "lower boarding sill wrap")


def bounds_centre(obj):
    if not obj.data.vertices:
        return obj.matrix_world.translation.copy()
    return obj.matrix_world @ (sum((Vector(point) for point in obj.bound_box), Vector()) / 8)


def ancestry(obj):
    while obj.parent is not None:
        obj = obj.parent
        yield obj


def label_for(identifier):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", identifier)


def animated_components():
    wings = {key: (key + " pivot", "wheel") for key in WHEELS}
    doors = {key: (pivot, "door") for key, pivot, _, _ in DOOR_LEAVES}
    return {
        **wings, **doors,
        "CurbsideWiper": ("Curbside opposed wiper spindle", "wiper"),
        "DriverSideWiper": ("Driver side opposed wiper spindle", "wiper"),
        "ServiceBrakePedal": ("Service brake pedal pivot", "pedal"),
        "AcceleratorPedal": ("Accelerator pedal pivot", "pedal"),
    }


def seat_rows(objects):
    """Cluster the existing paired seats by longitudinal mounting station and side."""
    rows = defaultdict(list)
    for obj in objects:
        if obj.name.startswith("Injection moulded seat pan"):
            point = bounds_centre(obj)
            side = "Curb" if point.y > 0 else "Traffic"
            rows[(round(point.x, 2), side)].append(point)
    return {f"PassengerSeats{side}{index + 1:02d}": sum(points, Vector()) / len(points)
            for side in ("Curb", "Traffic")
            for index, (_, points) in enumerate(sorted(
                ((x, points) for (x, group), points in rows.items() if group == side), reverse=True))}


def static_group(obj, wheels, seats):
    name = re.sub(r"\.\d{3}$", "", obj.name)
    point = bounds_centre(obj)
    side = "Curb" if point.y > 0 or not obj.data.vertices else "Traffic"
    if name.startswith(WHEELHOUSE):
        nearest = min(wheels, key=lambda key: (point - wheels[key].matrix_world.translation).length)
        return nearest + "house", "Structure"
    if name.startswith(SEATING):
        nearest = min(seats, key=lambda key: abs(point.x - seats[key].x) + 2 * abs(point.y - seats[key].y))
        return nearest, "Interior"
    if any(name.endswith(token) for token in PORTAL) or name.startswith("Entry tread anti-slip"):
        return ("FrontDoorPortal" if point.x > 2 else "CenterDoorPortal"), "Boarding"
    if name.endswith("wiper spindle bearing"):
        return "WiperMounts", "Glazing"
    if name in {"A-211 BANDRA STN (W)", "A-211 BANDRA"}:
        return ("FrontRouteDisplay" if name.endswith("(W)") else "CurbsideRouteDisplay"), "Electrics"
    if name in {"BEST", "MH 01 DR 4412"}:
        if point.x > 3.85:
            return "FrontFascia", "Exterior"
        if point.x < -4.22:
            return "RearCowl", "Exterior"
        return "SideCladding" + side, "Exterior"
    fixed = [(group, system) for group, (system, prefixes) in FIXED.items() if name.startswith(prefixes)]
    sided = [(group + side, system) for group, (system, prefixes) in SIDED.items() if name.startswith(prefixes)]
    matches = fixed + sided
    if len(matches) != 1:
        raise ValueError(f"Expected one fixed K7 assembly for {obj.name!r}, got {matches}")
    return matches[0]


def node(part, name, parent, origin=None):
    obj = bpy.data.objects.new(name, None)
    part.collection.objects.link(obj)
    obj.parent = parent
    obj.empty_display_size = .075
    if origin is not None:
        obj.location = parent.matrix_world.inverted() @ origin
    return obj


def pivot_position(identifier, members, wheels, seats):
    if identifier.endswith("Wheelhouse"):
        return wheels[identifier.removesuffix("house")].matrix_world.translation.copy()
    if identifier in seats:
        return Vector((seats[identifier].x, seats[identifier].y, .65))
    if identifier.startswith("Mirror"):
        swivel = next(obj for obj in members if obj.name.startswith("Mirror arm swivel"))
        return bounds_centre(swivel)
    if identifier == "CabSteering":
        return bounds_centre(next(obj for obj in members if obj.name.startswith("Steering wheel hub cover")))
    origin = sum((bounds_centre(obj) for obj in members), Vector()) / len(members)
    if identifier in {"FrontDoorPortal", "CenterDoorPortal"}:
        origin.z = .475
    elif identifier in {"LowFloorDeck", "CabinFloorTrim", "OperatorSeat"}:
        origin.z = .65
    elif identifier == "RoofHVAC":
        origin.z = 2.77
    return origin


def source_poses(scene, objects):
    output = {}
    for frame in FRAMES:
        scene.frame_set(frame)
        output[frame] = {obj.name: obj.matrix_world.copy() for obj in objects}
    return output


def modularize_k7(parts):
    """Partition every source mesh once, keeping exact world poses and original moving pivots."""
    if bpy.data.objects.get("K7 assemblies | Structure"):
        raise ValueError("The K7 factory scene is already partitioned")
    scene = bpy.context.scene
    prior_frame = scene.frame_current
    scene.frame_set(1)
    try:
        objects = sorted((obj for obj in scene.objects if obj.type == "MESH"), key=lambda obj: obj.name)
        dynamic = {kind: (bpy.data.objects[pivot], mechanism)
                   for kind, (pivot, mechanism) in animated_components().items()}
        wheels = {name: dynamic[name][0] for name in WHEELS}
        moving_owner = {anchor: identifier for identifier, (anchor, _) in dynamic.items()}
        solution = {}
        by_component = defaultdict(list)
        systems = {}
        seats = seat_rows(objects)
        for obj in objects:
            moving = [moving_owner[ancestor] for ancestor in ancestry(obj) if ancestor in moving_owner]
            if len(moving) > 1:
                raise ValueError(f"Nested moving K7 assemblies overlap at {obj.name}")
            if moving:
                identifier = moving[0]
            else:
                identifier, system = static_group(obj, wheels, seats)
                systems[identifier] = system
            solution[obj] = identifier
            by_component[identifier].append(obj)
        if missing := set(dynamic) - set(by_component):
            raise ValueError(f"K7 moving pivots have no meshes: {sorted(missing)}")

        checked = [*objects, *(anchor for anchor, _ in dynamic.values())]
        before = source_poses(scene, checked)
        scene.frame_set(1)
        roots = {}
        for system in sorted(set(systems.values())):
            roots[system] = (bpy.data.objects["Cabin and HVAC pivot"] if system == "Interior" else
                             node(parts, f"K7 assemblies | {system}", parts.anchor))
        bpy.context.view_layer.update()

        assemblies = {}
        for identifier, members in sorted(by_component.items()):
            if identifier in dynamic:
                root, motion = dynamic[identifier]
                system = {"wheel": "Wheels", "door": "Boarding", "wiper": "Glazing", "pedal": "Cab"}[motion]
            else:
                system = systems[identifier]
                root = node(parts, f"K7 module | {identifier}", roots[system],
                            pivot_position(identifier, members, wheels, seats))
                motion = "fixed"
            root["k7_assembly_id"] = identifier
            root["k7_assembly_system"] = system
            for obj in members:
                obj["k7_assembly_id"] = identifier
            assemblies[identifier] = {"root": root, "members": tuple(members),
                                      "motion": motion, "system": system}
        bpy.context.view_layer.update()

        for obj, identifier in solution.items():
            root = assemblies[identifier]["root"]
            if root not in moving_owner and solution.get(obj.parent) != identifier:
                obj.parent = root
                obj.matrix_parent_inverse = Matrix.Identity(4)
                obj.matrix_world = before[1][obj.name]
        after = source_poses(scene, checked)
        max_drift = max(abs(old - new)
                        for frame, positions in before.items()
                        for name, rows in positions.items()
                        for old_row, new_row in zip(rows, after[frame][name], strict=True)
                        for old, new in zip(old_row, new_row, strict=True))
        if max_drift > .00004:
            raise ValueError(f"K7 reassembly shifted source geometry or animation by {max_drift:.8f}")
        return {"root": parts.anchor, "assemblies": assemblies, "source_poses": before,
                "checked_meshes": len(objects), "assembly_count": len(assemblies),
                "max_world_matrix_difference": max_drift}
    finally:
        scene.frame_set(prior_frame)


def k7_runtime_body_objects(plan):
    """Return the exact fixed runtime body, with the rest-state wipers and cab pedals."""
    selected = {plan["root"]}
    for group in plan["assemblies"].values():
        if group["motion"] not in {"wheel", "door"}:
            root = group["root"]
            selected.update((root, *ancestry(root), *group["members"]))
    return sorted(selected, key=lambda obj: obj.name)


def attributes(path):
    """Read compiled GLB positions, node split and triangle count for an exported module."""
    with path.open("rb") as source:
        magic, version, file_size, json_size, kind = struct.unpack("<4sIII4s", source.read(20))
        if (magic, version, file_size, kind) != (b"glTF", 2, path.stat().st_size, b"JSON"):
            raise ValueError(f"Invalid K7 part GLB: {path}")
        document = json.loads(source.read(json_size))
        binary_size, kind = struct.unpack("<I4s", source.read(8))
        binary = source.read(binary_size)
    if kind != b"BIN\0" or len(binary) != binary_size:
        raise ValueError(f"Missing K7 part binary data: {path}")
    if document.get("animations") or any(set(node) & {"matrix", "translation", "rotation", "scale"}
                                        for node in document["nodes"]):
        raise ValueError(f"Expected a neutral K7 module at its own pivot: {path}")
    if any("bufferView" not in image for image in document.get("images", ())):
        raise ValueError(f"Expected all K7 part textures inside the GLB: {path}")
    accessors, views = document["accessors"], document["bufferViews"]
    positions = []
    triangles = 0
    for mesh in document["meshes"]:
        for primitive in mesh["primitives"]:
            triangles += accessors[primitive["indices"]]["count"] // 3
            accessor = accessors[primitive["attributes"]["POSITION"]]
            view = views[accessor["bufferView"]]
            positions.append(np.ndarray(shape=(accessor["count"], 3), dtype="<f4", buffer=binary,
                                        offset=view.get("byteOffset", 0) + accessor.get("byteOffset", 0),
                                        strides=(view.get("byteStride", 12), 4)))
    return np.concatenate(positions), triangles, len(document.get("materials", ())), len(document.get("images", ()))


def gltf_positions(mesh):
    positions = np.empty(len(mesh.vertices) * 3, dtype="float32")
    mesh.vertices.foreach_get("co", positions)
    return positions.reshape((-1, 3))[:, (0, 2, 1)] * (1, 1, -1)


def limits(positions):
    return {"min": positions.min(axis=0).round(6).tolist(), "max": positions.max(axis=0).round(6).tolist()}


def rows(matrix):
    return [[round(float(value), 8) for value in row] for row in matrix]


def point_distance(actual, expected):
    tree = KDTree(len(expected))
    for index, point in enumerate(expected):
        tree.insert(point, index)
    tree.balance()
    return max(tree.find(point)[2] for point in actual)


def export_k7_assemblies(output, plan, export):
    """Publish neutral part GLBs and validate every component's fit from decoded vertex positions."""
    directory = Path(output)
    directory.mkdir(parents=True, exist_ok=True)
    context = bpy.context
    scene = context.scene
    frame = scene.frame_current
    selection = tuple(context.selected_objects)
    active = context.view_layer.objects.active
    staging = bpy.data.collections.new("K7 neutral part exchange")
    scene.collection.children.link(staging)
    scene.frame_set(1)
    components = {}
    expected_world = []
    imported_world = []
    empty = []
    try:
        bus = plan["root"].matrix_world
        graph = context.evaluated_depsgraph_get()
        for identifier, group in plan["assemblies"].items():
            root, motion = group["root"], group["motion"]
            inverse = root.matrix_world.inverted()
            local_to_bus = GLTF_AXES @ bus.inverted() @ root.matrix_world @ GLTF_AXES.inverted()
            install = np.array(local_to_bus, dtype=float)
            path = directory / (identifier + ".glb")
            clones, samples = [], []
            triangles = 0
            try:
                for member in group["members"]:
                    evaluated = member.evaluated_get(graph)
                    if not len(evaluated.data.polygons):
                        empty.append(member.name)
                        continue
                    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
                    matrix = inverse @ evaluated.matrix_world
                    mesh.transform(matrix)
                    if matrix.to_3x3().determinant() < 0:
                        mesh.flip_normals()
                    mesh.calc_loop_triangles()
                    triangles += len(mesh.loop_triangles)
                    clone = bpy.data.objects.new(member.name + " | K7 exchange", mesh)
                    staging.objects.link(clone)
                    clones.append(clone)
                    samples.append(gltf_positions(mesh))
                if not clones:
                    raise ValueError(f"Can't export an empty module: {identifier}")
                export(path, clones)
                actual, actual_triangles, material_count, image_count = attributes(path)
                expected = np.concatenate(samples)
                expected_world.append(expected @ install[:3, :3].T + install[:3, 3])
                imported_world.append(actual @ install[:3, :3].T + install[:3, 3])
                shift = max(point_distance(actual, expected),
                            np.abs(actual.min(axis=0) - expected.min(axis=0)).max(),
                            np.abs(actual.max(axis=0) - expected.max(axis=0)).max())
                if shift > .00005 or actual_triangles != triangles:
                    raise ValueError(f"K7 exchange changed geometry: {identifier}, {shift:.8f} m, "
                                     f"{actual_triangles} vs {triangles} triangles")
                with path.open("rb") as artifact:
                    digest = hashlib.file_digest(artifact, "sha256").hexdigest()
                chain = [ancestor.get("k7_assembly_id") for ancestor in ancestry(root)
                         if ancestor.get("k7_assembly_id")]
                poses = {}
                if motion in {"door", "wiper", "pedal"}:
                    poses = {sample: rows(GLTF_AXES @ bus.inverted() @ transforms[root.name] @ GLTF_AXES.inverted())
                             for sample, transforms in plan["source_poses"].items()}
                components[identifier] = {
                    "name": label_for(identifier), "system": group["system"], "motion": motion,
                    "file": path.name, "sha256": digest, "source_anchor": root.name,
                    "parent_assembly": chain[0] if chain else None,
                    "assembly_to_bus_gltf": rows(local_to_bus),
                    "anchor_gltf_m": list(install[:3, 3].round(6)),
                    "local_bounds_gltf_m": limits(actual), "triangles": actual_triangles,
                    "maximum_exchanged_vertex_difference_m": float(shift),
                    "materials": material_count, "embedded_images": image_count,
                    "mesh_names": [obj.name for obj in group["members"]],
                    "mesh_to_assembly_gltf": {
                        obj.name: rows(GLTF_AXES @ inverse @ obj.matrix_world @ GLTF_AXES.inverted())
                        for obj in group["members"]
                    },
                    "world_poses_by_factory_frame": poses,
                }
            finally:
                for clone in clones:
                    cloned_mesh = clone.data
                    bpy.data.objects.remove(clone, do_unlink=True)
                    bpy.data.meshes.remove(cloned_mesh)
        placed, source = np.concatenate(imported_world), np.concatenate(expected_world)
        max_delta = max(np.abs(placed.min(axis=0) - source.min(axis=0)).max(),
                        np.abs(placed.max(axis=0) - source.max(axis=0)).max())
        if max_delta > .00005:
            raise ValueError(f"Reassembled K7 bounds shifted by {max_delta:.8f} m")
        manifest = {
            "schema": 1, "vehicle": "BEST Olectra-BYD eBuzz K7",
            "axes": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
            "matrix_layout": "row-major, multiply a column vector",
            "rest_factory_frame": 1,
            "source_mesh_count": plan["checked_meshes"], "assembly_count": len(components),
            "maximum_factory_pose_matrix_difference": plan["max_world_matrix_difference"],
            "maximum_reassembled_gltf_bound_shift_m": float(max_delta),
            "reassembled_gltf_bounds_m": limits(placed),
            "empty_source_meshes_assigned": empty,
            "runtime_body_assemblies": [key for key, value in components.items()
                                        if value["motion"] not in {"wheel", "door"}],
            "assemblies": components,
        }
        (directory / "assemblies.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return manifest
    finally:
        bpy.data.collections.remove(staging)
        bpy.ops.object.select_all(action="DESELECT")
        for obj in selection:
            obj.select_set(True)
        context.view_layer.objects.active = active
        scene.frame_set(frame)

