"""Refine the retained Mumbai Olectra-BYD K7 factory model into a local review build."""

import argparse
import json
import math
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Vector
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
FACTORY = ROOT / "assets/generated/fleet-workshop-20261215/factory-variants/buses"
SOURCE = FACTORY / "electric-ac"
DEFAULT_OUTPUT = ROOT / "builds/local/best-k7-handpaint-review"
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(FACTORY))

from best_k7_surface_bake import (  # noqa: E402
    apply_wheel_surface_maps, bake_relief, embed_solid_paint, high_detail_master, repair_relief_uvs,
)
from build_factory_buses import Pieces, export, meshes, studio  # noqa: E402
import review_factory_exports as audit  # noqa: E402


WHEELS = ("FrontLeftWheel", "FrontRightWheel", "RearLeftWheel", "RearRightWheel")
REFERENCES = {
    "oem_k7": "https://www.urbanmobilityindia.in/Upload/Conference/cc66d6c0-5212-4669-9ba1-ec0d1aca44e7.pdf#page=6",
    "oem_best_rear_photo": "https://nsearchives.nseindia.com/corporate/OLECTRA_02022022170745_outcome_02022022.pdf#page=5",
    "oem_indian_midi_dimensions": "https://oglold1.olectra.com/electric-bus-ix/",
    "best_operator_fleet": "https://eveytrans.com/mumbai/",
    "best_delivery": "https://www.autocarpro.in/news-national/olectrabyd-supplies-10-ebuzz-k7-electric-buses-to-best-44052",
    "mumbai_2019_front_quarter": "https://www.carandbike.com/news/best-deploys-10-olectra-byd-ebuzz-k7-electric-buses-in-mumbai-2098496",
    "best_k7_rear_family": "https://www.autocarpro.in/news-national/goldstonedeliversbus-27010",
    "indian_k7_cab_and_lamps": "https://www.team-bhp.com/forum/commercial-vehicles/195310-goldstone-byd-electric-buses-auto-expo-2018-a.html?nojs=1",
    "mumbai_passenger_location": "https://bestpedia.in/2020/01/",
    "mumbai_2019_cabin_walkthrough": "https://www.youtube.com/watch?v=cqyOxkfwINQ",
}


def make_material(name, rgb, roughness, metallic=0.0, emission=0.0):
    material = bpy.data.materials.new("K7 / " + name)
    material.diffuse_color = (*rgb, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Emission Color"].default_value = (*rgb, 1.0)
    shader.inputs["Emission Strength"].default_value = emission
    return material


def paint_image(path, pixels, colorspace):
    size = pixels.shape[0]
    image = bpy.data.images.new(path.stem, width=size, height=size, alpha=False)
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(pixels, 0.0, 1.0)
    image.colorspace_settings.name = colorspace
    image.pixels.foreach_set(rgba.reshape(-1))
    image.filepath_raw = str(path)
    image.file_format = "PNG"
    image.save()
    image.pack()
    return image


def hand_painted_finish(folder, name, rgb, roughness, brushes, grain):
    """Draw tinted brush masks in atlas units and bake them into reusable PBR inputs."""
    u, v = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 256))
    wash = np.zeros_like(u)
    for x, y, width, height, amount in brushes:
        distance = ((u - x) / width) ** 2 + ((v - y) / height) ** 2
        wash += amount * np.exp(-distance)
    wash += grain * (np.sin(77 * u + 21 * v) + 0.41 * np.sin(161 * u - 47 * v))
    color = np.array(rgb)[None, None, :] + wash[:, :, None] * np.array([1.0, .73, .58])
    rough = np.repeat((roughness - 0.8 * wash)[:, :, None], 3, axis=2)
    material = make_material(name, rgb, roughness)
    shader = material.node_tree.nodes.get("Principled BSDF")
    for suffix, data, space, socket in (
        ("albedo", color, "sRGB", "Base Color"),
        ("roughness", rough, "Non-Color", "Roughness"),
    ):
        node = material.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = paint_image(folder / f"{name}-{suffix}.png", data, space)
        material.node_tree.links.new(node.outputs["Color"], shader.inputs[socket])
    return material


class Finishes:
    def __init__(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        self.finish = {
            "crimson-frp": hand_painted_finish(folder, "crimson-frp", (.69, .052, .061), .37,
                [(.24, .76, .43, .28, .048), (.81, .10, .31, .14, -.030),
                 (.11, .23, .16, .15, -.016), (.89, .58, .18, .24, .012)], .005),
            "silver-brushed": hand_painted_finish(folder, "silver-brushed", (.59, .63, .66), .45,
                [(.42, .67, .60, .19, .07), (.17, .12, .39, .10, -.07),
                 (.79, .45, .24, .22, -.026)], .009),
            "cabin-rubber": hand_painted_finish(folder, "cabin-rubber", (.215, .229, .242), .78,
                [(.49, .49, .10, .58, .026), (.09, .34, .13, .49, -.034),
                 (.88, .69, .15, .31, -.026), (.42, .22, .20, .10, .013)], .009),
            "cabin-polymer": hand_painted_finish(folder, "cabin-polymer", (.20, .218, .235), .62,
                [(.28, .69, .25, .36, .045), (.84, .22, .16, .22, -.032)], .008),
            "coal": make_material("coal molding", (.018, .023, .029), .46),
            "gray": make_material("anodized fastener", (.31, .34, .37), .35, .48),
            "warm-white": make_material("clear lamp optic", (.85, .90, .91), .25, .11),
            "red-lens": make_material("ruby rear optics", (.37, .012, .02), .24),
            "passive-reflector": make_material("rear red passive reflector", (.27, .012, .018), .45),
            "amber-lens": make_material("amber reflector", (.81, .29, .02), .29),
            "marker-light": make_material("cabin marker light", (.70, .74, .76), .33, 0.0, .15),
        }

    def material(self, label):
        return self.finish[label]


def update_materials(finishes):
    finishes.material("silver-brushed").node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = .46
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        if obj.name.startswith(("K7 dipped beam domed", "K7 main beam domed", "K7 low-set fog lamp domed")):
            obj.data.materials[0] = finishes.material("warm-white")
        for index, slot in enumerate(obj.material_slots):
            material = slot.material.name if slot.material else ""
            if material == "electric-ac / red" or material.startswith("electric-ac / red."):
                obj.data.materials[index] = finishes.material("crimson-frp")
            if obj.name.startswith(("Silver belt stripe", "Rear silver EV accent")):
                obj.data.materials[index] = finishes.material("silver-brushed")
        if obj.name == "Low-floor chassis deck":
            obj.data.materials[0] = finishes.material("cabin-rubber")


def front_panel_x(y, z):
    graph = bpy.context.evaluated_depsgraph_get()
    hits = []
    for name in ("Curved fiberglass crimson nose", "Gloss black front headlamp mask"):
        panel = bpy.data.objects[name].evaluated_get(graph)
        inverse = panel.matrix_world.inverted_safe()
        hit, point, _, _ = panel.ray_cast(inverse @ Vector((6, y, z)),
                                         inverse.to_3x3() @ Vector((-1, 0, 0)))
        if hit:
            hits.append((panel.matrix_world @ point).x)
    if not hits:
        raise ValueError(f"No K7 nose panel behind lamp at y={y:.3f}, z={z:.3f}")
    return max(hits)


def close_lamp_gaps():
    """Seat the lens groups in the curved nose while retaining their separate optics."""
    for component, ring, y, z, projection in (
        ("dipped beam", "dipped", .87, .762, .018),
        ("main beam", "main", .655, .758, .018),
        ("low-set fog lamp", "fog", .875, .423, .013),
    ):
        for suffix, side in (("", -1), (".001", 1)):
            prefix = f"K7 {component}"
            pieces = [bpy.data.objects[f"{prefix} {part}{suffix}"] for part in
                      ("recessed housing", "reflector", "domed optic")]
            carrier = bpy.data.objects[f"K7 {ring} optic retaining ring{suffix}"]
            panel = front_panel_x(side * y, z)
            outer_face = max(point.x for point in box_points(pieces[-1]))
            adjustment = panel + projection - outer_face
            for obj in (*pieces, carrier):
                obj.location.x += adjustment


def exterior(parts):
    for obj in list(bpy.context.scene.objects):
        if obj.name.startswith(("Rear tall LED tower", "Tall ruby LED bar", "Tall amber LED turn")):
            bpy.data.objects.remove(obj, do_unlink=True)

    for side in (-1, 1):
        points = ((.558, .707), (.551, .795), (.578, .848), (.713, .884),
                  (.978, .902), (1.023, .871), (1.010, .751), (.943, .649), (.735, .641))
        profile = [(front_panel_x(side * y, z) + .003, side * y, z) for y, z in points]
        parts.tube("K7 front lamp bezel gasket", profile, .009, "coal", closed=True)
        for name, y, z, radius, finish in (
            ("dipped", .87, .762, .094, "silver-brushed"),
            ("main", .655, .758, .078, "silver-brushed"),
            ("fog", .875, .423, .054, "coal"),
        ):
            ring_x = {"dipped": 4.426, "main": 4.455, "fog": 4.431}[name]
            parts.ring(f"K7 {name} optic retaining ring", (ring_x, side * y, z), radius, .003, "X", finish)

        parts.box("K7 rear inspection hatch fastener", (-4.356, side * .283, .706), (.018, .037, .020), "gray", .003)

        parts.box("K7 amber side repeater seating", (1.36, side * 1.216, .691), (.156, .015, .054), "coal", .006)
        parts.box("K7 amber side repeater lens", (1.36, side * 1.227, .691), (.119, .010, .034), "amber-lens", .006)
        for name, centre, width in (("rear access", -3.52, .58), ("mid service", -1.17, .79)):
            z = .659
            a, b = centre - width / 2, centre + width / 2
            points = [(a, z - .126), (b, z - .126), (b, z + .126), (a, z + .126)]
            parts.tube(f"K7 {name} panel joint", [(x, side * 1.219, h) for x, h in points],
                       .004, "coal", closed=True)
            parts.box(f"K7 {name} flush latch", (b - .10, side * 1.222, z + .055),
                      (.073, .013, .028), "cabin-polymer", .005)
        for x in (-1.25, -.63, 1.47, 2.14):
            parts.box("K7 roof intake capping", (x, side * 1.028, 2.853), (.059, .029, .034), "silver-brushed", .005)
    close_lamp_gaps()


def cabin(parts):
    for side in (-1, 1):
        for x in (-3.38, -2.67, -1.79, -.92, -.12, 1.50, 2.32):
            y = side * 1.154
            parts.box("K7 passenger USB wall module", (x, y, 1.189), (.093, .035, .059), "cabin-polymer", .007)
            for delta in (-.018, .018):
                parts.box("K7 passenger USB exposed port surround", (x + delta, y - side * .019, 1.189),
                          (.023, .008, .013), "gray", .002)
                parts.box("K7 passenger USB socket aperture", (x + delta, y - side * .023, 1.189),
                          (.017, .004, .007), "coal", .001)
        for x in (-2.54, -.48, 1.52):
            parts.box("K7 ceiling passenger downlight insert", (x, side * .35, 2.509),
                      (.224, .056, .015), "marker-light", .007)
    for side in (-1, 1):
        parts.box("K7 aisle rubber floor edge joint", (-.23, side * .39, .652),
                  (6.86, .016, .006), "coal", .002)


def render_views(output, suffix, views):
    scene, camera, bounce = studio()
    scene.render.threads = 3
    scene.cycles.samples = 5
    scene.render.resolution_x, scene.render.resolution_y = 680, 430
    positions = {
        "front": ((11.1, 7.4, 3.3), (.38, 0, 1.47), 48, 1, False),
        "rear": ((-10.9, -7.4, 3.7), (-.65, 0, 1.52), 48, 1, False),
        "side": ((.60, 11.35, 2.55), (.42, 0, 1.38), 42, 1, False),
        "left-pillar": ((6.25, 2.60, 1.95), (4.20, 1.13, 1.87), 55, 1, False),
        "right-pillar": ((6.25, -2.60, 1.95), (4.20, -1.13, 1.87), 55, 1, False),
        "cap-front": ((8.25, 0, 2.88), (3.87, 0, 2.50), 55, 1, False),
        "cap-left": ((6.50, 3.6, 3.18), (3.80, .59, 2.48), 55, 1, False),
        "cap-right": ((6.50, -3.6, 3.18), (3.80, -.59, 2.48), 55, 1, False),
        "front-wheel": ((2.85, -3.85, .72), (2.26, -1.18, .50), 55, 1, False),
        "rear-wheel": ((-2.75, -3.85, .72), (-2.14, -1.18, .50), 55, 1, False),
        "cabin": ((-3.02, 0.0, 1.90), (3.0, 0.04, 1.64), 18, 1, True),
        "roof": ((-4.1, -6.0, 10.3), (0, 0, 1.8), 44, 1, False),
        "door-open": ((2.52, 9.2, 2.52), (1.2, .84, 1.43), 43, 68, False),
    }
    for name in views:
        eye, focus, lens, frame, inside = positions[name]
        scene.frame_set(frame)
        for light in bounce:
            light.hide_render = not inside
        camera.location = eye
        camera.rotation_euler = (Vector(focus) - camera.location).to_track_quat("-Z", "Y").to_euler()
        camera.data.lens = lens
        camera.data.clip_start = .045 if inside else .10
        scene.render.filepath = str(output / f"{suffix}-{name}.png")
        bpy.ops.render.render(write_still=True)


def box_points(obj):
    return [obj.matrix_world @ Vector(v) for v in obj.bound_box]


def gltf_point(point):
    return [round(point.x, 6), round(point.z, 6), round(-point.y, 6)]


def runtime_parts(output, assemblies):
    from best_k7_boarding import export_k7_door_leaves
    from best_k7_modular import k7_runtime_body_objects

    runtime = output / "runtime"
    runtime.mkdir(exist_ok=True)
    bpy.context.scene.frame_set(1)
    anchors = {name: bpy.data.objects[name + " pivot"] for name in WHEELS}
    source_objects = meshes()
    export(runtime / "Body.glb", k7_runtime_body_objects(assemblies))
    doors = export_k7_door_leaves(runtime, export)
    wheel_data = {}
    for name, anchor in anchors.items():
        file = runtime / (name + ".glb")
        coords = [point for obj in anchor.children_recursive if obj.type == "MESH" for point in box_points(obj)]
        origin = anchor.matrix_world.translation.copy()
        location, rotation = anchor.location.copy(), anchor.rotation_euler.copy()
        try:
            anchor.location = (0, 0, 0)
            anchor.rotation_euler = (0, 0, 0)
            bpy.context.view_layer.update()
            export(file, [anchor, *anchor.children_recursive])
        finally:
            anchor.location = location
            anchor.rotation_euler = rotation
            bpy.context.view_layer.update()
        wheel_data[name] = {
            "file": file.name,
            "sha256": audit.digest(file),
            "pivot_gltf_m": gltf_point(origin),
            "radius_m": round(max(max(point.z for point in coords) - origin.z,
                                  origin.z - min(point.z for point in coords)), 6),
        }
    seat = bpy.data.objects["Operator padded seat"]
    points = box_points(seat)
    hip = [(.5 * (min(v.x for v in points) + max(v.x for v in points)) - .04) * 100,
           -(.5 * (min(v.y for v in points) + max(v.y for v in points))) * 100,
           (max(v.z for v in points) + .14) * 100]
    all_points = [gltf_point(v) for obj in source_objects if obj.type == "MESH" for v in box_points(obj)]
    body_file = runtime / "Body.glb"
    body = audit.glb(body_file)
    receipt = {
        "source_family": "2019 BEST Olectra-BYD eBuzz K7 AC, workshop approximation",
        "axes_gltf": {"forward": "+X", "up": "+Y", "right": "+Z", "units": "metres"},
        "body_origin_gltf_m": gltf_point(bpy.data.objects["Body pivot"].matrix_world.translation),
        "body_sha256": audit.digest(body_file),
        "body_triangles": audit.count(body)["triangles"],
        "body_materials": len(body.get("materials", [])),
        "body_embedded_images": len(body.get("images", [])),
        "wheelbase_m": round(anchors["FrontLeftWheel"].location.x - anchors["RearLeftWheel"].location.x, 6),
        "bounds_gltf_m": {"min": [min(v[i] for v in all_points) for i in range(3)],
                          "max": [max(v[i] for v in all_points) for i in range(3)]},
        "driver_hip_unreal_cm": [round(x, 2) for x in hip],
        "driver_hip_method": "Estimated from the retained right-side seat cushion, 14 cm above its top",
        "wheels": wheel_data,
        "doors": doors,
    }
    return receipt


def main():
    from best_k7_boarding import prepare_k7_boarding
    from best_k7_handpaint import paint_workshop
    from best_k7_livery import fit_k7_livery_stripe, fit_k7_side_best_badges
    from best_k7_modular import export_k7_assemblies, modularize_k7
    from best_k7_perimeter import fit_perimeter
    from best_k7_tail_lamps import fit_k7_tail_lamps
    from best_k7_wheels import rebuild_k7_wheels
    from best_k7_windshield import fit_front_route_display, fit_windshield

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--views", default="front,rear,side,cabin,roof,door-open")
    parser.add_argument("--before", action="store_true")
    parser.add_argument("--reuse-normal-bakes", action="store_true",
                        help="Use normal maps already baked with this recipe after a geometry-only revision.")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    local_root = (ROOT / "builds/local").resolve()
    output = args.output.resolve() / "electric-ac"
    if not output.is_relative_to(local_root):
        raise ValueError(f"Write workshop copies below {local_root}")
    output.mkdir(parents=True, exist_ok=True)
    views = tuple(filter(None, args.views.split(",")))
    if args.before:
        prior = ROOT / "builds/local/best-k7-factory-review/electric-ac/FactoryBus.blend"
        bpy.ops.wm.open_mainfile(filepath=str(prior if prior.is_file() else SOURCE / "FactoryBus.blend"), load_ui=False)
        render_views(output, "before", views)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE / "FactoryBus.blend"), load_ui=False)
    bpy.context.scene.frame_set(1)
    body = bpy.data.objects["Body pivot"]
    finishes = Finishes(output / "paint")
    parts = Pieces(body.users_collection[0], body, finishes)
    update_materials(finishes)
    livery = fit_k7_livery_stripe()
    exterior(parts)
    cabin(parts)
    windshield = fit_windshield(parts)
    route_display = fit_front_route_display(parts)
    perimeter = fit_perimeter(parts)
    tail_lamps = fit_k7_tail_lamps(parts)
    wheels = rebuild_k7_wheels()
    boarding = prepare_k7_boarding(parts)
    side_badges = fit_k7_side_best_badges()
    bpy.context.view_layer.update()
    repaired_uvs = repair_relief_uvs(finishes.finish)
    bake = bake_relief(output / "paint", finishes.finish, reuse=args.reuse_normal_bakes)
    apply_wheel_surface_maps(output / "paint", paint_image)
    solids = embed_solid_paint(output / "paint", paint_image)
    handpaint = paint_workshop(output / "paint" / "handpainted", paint_image)
    assemblies = modularize_k7(parts)
    bpy.context.view_layer.update()
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "FactoryBus.blend"), compress=True)
    export(output / "FactoryBus.glb", meshes(), True)
    receipt = runtime_parts(output, assemblies)
    audit.json_receipt(output / "runtime" / "geometry.json", receipt)
    modules = export_k7_assemblies(output / "assemblies", assemblies, export)
    high_poly = high_detail_master(output / "FactoryBus-high-poly.blend", finishes.finish)
    audit.json_receipt(output / "detail-verification.json", {
        "windshield": windshield, "front_route_display": route_display, "livery_stripe": livery,
        "side_best_badges": side_badges,
        "perimeter": perimeter, "tail_lamps": tail_lamps, "wheels": wheels,
        "boarding": boarding, "surface_normal_bakes": bake,
        "modular_assembly": modules, "handpainted_finishes": handpaint,
        "repaired_relief_uv_faces": repaired_uvs,
        "opaque_solid_pigments_baked": solids, "high_poly_master": high_poly,
    })

    revision = json.loads((SOURCE / "revision.json").read_text(encoding="utf-8"))
    revision["appearance_references"] = REFERENCES
    revision["limitations"] = ["No factory sectional drawings for the Mumbai donor.",
        "Round rear optics use the related documented K7 family layout.",
        "The retained driver seat supplies an estimated hip point."]
    audit.json_receipt(output / "revision.json", revision)
    audit.ROOT = output.parent
    audit.review("electric-ac")
    verification_file = output / "verification.json"
    verification = json.loads(verification_file.read_text(encoding="utf-8"))
    for name, wheel in receipt["wheels"].items():
        shutil.copy2(output / "runtime" / wheel["file"], output / "parts" / wheel["file"])
        verification["parts"][name].update(
            sha256=wheel["sha256"], kept_existing_mesh_bytes=False,
            triangles=audit.count(audit.glb(output / "runtime" / wheel["file"]))["triangles"],
        )
    verification["runtime_doors"] = receipt["doors"]
    audit.json_receipt(verification_file, verification)
    if views:
        render_views(output, "reworked", views)


if __name__ == "__main__":
    main()
