"""Author Bandra pole, bracket and luminaire variants in metres using Blender."""

from dataclasses import dataclass
from math import cos, pi, radians, sin
from pathlib import Path
import json
import sys

import bmesh
import bpy
from mathutils import Vector


OUTPUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUTPUT.parents[2] / "tools" / "modeling"))
from mumbai_street_furniture_surfaces import apply_weathering, project_weather_uv


@dataclass(frozen=True)
class Variant:
    filename: str
    mesh: str
    stem: float
    reach: float
    rise: float
    bearings: tuple[float, ...]
    base_span: float
    base_height: float
    bottom_radius: float
    top_radius: float
    shaft_sides: int
    shallow_head: bool
    warm_finish: bool = False


VARIANTS = (
    Variant("mumbai-streetlight-curb-single-v001", "SM_MumbaiStreetlightCurbSingle", 7.25, 1.48, 0.53, (0,),
            0.34, 0.11, 0.073, 0.042, 8, False),
    Variant("mumbai-streetlight-median-twin-v001", "SM_MumbaiStreetlightMedianTwin", 8.00, 1.94, 0.48, (0, 180),
            0.31, 0.075, 0.075, 0.042, 8, True),
    Variant("mumbai-streetlight-bandra-fork-v001", "SM_MumbaiStreetlightBandraFork", 8.85, 2.56, 0.44,
            (0, 120, 240), 0.40, 0.145, 0.086, 0.045, 16, True, True),
)


class Mesh:
    def __init__(self, materials):
        self.materials = materials
        self.vertices = []
        self.faces = []
        self.styles = []

    def loft(self, rings, material, *, smooth=False):
        """Add one closed manufactured piece with corresponding section vertices."""
        if len(rings) < 2 or any(len(ring) != len(rings[0]) for ring in rings):
            raise ValueError("A closed lamp part needs matching cross sections.")
        start = len(self.vertices)
        size = len(rings[0])
        self.vertices.extend(point for ring in rings for point in ring)
        self.faces.append(tuple(reversed(range(start, start + size))))
        self.styles.append((material, False))
        for row in range(len(rings) - 1):
            a, b = start + row * size, start + (row + 1) * size
            for i in range(size):
                j = (i + 1) % size
                self.faces.append((a + i, a + j, b + j, b + i))
                self.styles.append((material, smooth))
        self.faces.append(tuple(range(start + (len(rings) - 1) * size, start + len(rings) * size)))
        self.styles.append((material, False))

    def build(self, name, collection):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.vertices, [], self.faces)
        for material in self.materials.values():
            data.materials.append(material)
        indexes = {key: index for index, key in enumerate(self.materials)}
        for polygon, (key, smooth) in zip(data.polygons, self.styles, strict=True):
            polygon.material_index = indexes[key]
            polygon.use_smooth = smooth
        brush = bmesh.new()
        brush.from_mesh(data)
        bmesh.ops.recalc_face_normals(brush, faces=brush.faces[:])
        if any(not edge.is_manifold for edge in brush.edges):
            raise ValueError(f"{name} contains open edges.")
        bmesh.ops.triangulate(brush, faces=brush.faces[:])
        brush.to_mesh(data)
        brush.free()
        if data.validate():
            raise ValueError(f"{name} had invalid mesh topology.")
        data.update()
        project_weather_uv(data)
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        return obj


def material(name, color, metallic, roughness, *, emission=0.0, weather=None):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*color, 1.0)
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if emission:
        shader.inputs["Emission Color"].default_value = (*color, 1.0)
        shader.inputs["Emission Strength"].default_value = emission
    if weather:
        apply_weathering(result, weather, color, roughness, metallic)
    return result


def palette():
    return {
        "concrete": material("Streetlight_Concrete", (0.23, 0.215, 0.188), 0.0, 0.88, weather="concrete"),
        "zinc": material("Streetlight_GalvanizedSteel", (0.41, 0.445, 0.445), 0.67, 0.43, weather="zinc"),
        "aged": material("Streetlight_WeatheredMast", (0.50, 0.438, 0.332), 0.48, 0.58, weather="paint"),
        "hardware": material("Streetlight_Fittings", (0.23, 0.236, 0.222), 0.75, 0.48),
        "gasket": material("Streetlight_RubberSeal", (0.032, 0.034, 0.032), 0.0, 0.82),
        "housing": material("Streetlight_DieCastHousing", (0.052, 0.060, 0.066), 0.34, 0.51, weather="polymer"),
        "optic": material("Streetlight_FrostedOptic", (0.71, 0.66, 0.54), 0.08, 0.24, emission=0.075),
        "diode": material("Streetlight_LEDOptics", (0.58, 0.49, 0.31), 0.10, 0.36),
    }


def rotate_point(point, angle):
    x, y, z = point
    return x * cos(angle) - y * sin(angle), x * sin(angle) + y * cos(angle), z


def ring(center, u, v, radius_u, radius_v, count=24, phase=0.0):
    c, u, v = Vector(center), Vector(u), Vector(v)
    return [tuple(c + u * (cos(phase + i * 2 * pi / count) * radius_u)
                  + v * (sin(phase + i * 2 * pi / count) * radius_v)) for i in range(count)]


def collar(mesh, xy, heights_radii, material_key, *, sides=16, smooth=True):
    x, y = xy
    rings = [ring((x, y, height), (1, 0, 0), (0, 1, 0), radius, radius, sides, pi / sides)
             for height, radius in heights_radii]
    mesh.loft(rings, material_key, smooth=smooth)


def rounded_rectangle(center, half_x, half_y, corner):
    x, y, z = center
    return [(x + side_x * (half_x - corner) + corner * cos(base + step * pi / 6),
             y + side_y * (half_y - corner) + corner * sin(base + step * pi / 6), z)
            for side_x, side_y, base in ((1, 1, 0), (-1, 1, pi / 2), (-1, -1, pi), (1, -1, 3 * pi / 2))
            for step in range(4)]


def rectangular_stack(mesh, center, sections, key, *, angle=0.0):
    x, y = center
    rings = [rounded_rectangle((x, y, height), half_x, half_y, corner)
             for height, half_x, half_y, corner in sections]
    mesh.loft([[rotate_point(point, angle) for point in outline] for outline in rings], key)


def fastener(mesh, xy, height, radius):
    collar(mesh, xy, ((height, radius), (height + 0.004, radius)), "hardware", sides=12)
    collar(mesh, xy, ((height + 0.004, radius * 0.83), (height + 0.014, radius * 0.79)),
           "zinc", sides=6, smooth=False)
    collar(mesh, xy, ((height + 0.013, radius * 0.45), (height + 0.022, radius * 0.41)), "hardware", sides=10)


def shaft_and_foot(mesh, model, foot_meters):
    half = model.base_span * 0.5
    rectangular_stack(mesh, (0, 0), ((0.0, half, half, 0.023),
                                      (foot_meters - 0.022, half * 0.96, half * 0.96, 0.026),
                                      (foot_meters, half * 0.84, half * 0.84, 0.022)), "concrete")
    plate = half * 0.72
    rectangular_stack(mesh, (0, 0), ((foot_meters + 0.001, plate, plate, 0.014),
                                      (foot_meters + 0.017, plate, plate, 0.014),
                                      (foot_meters + 0.020, plate - 0.004, plate - 0.004, 0.010)), "hardware")
    for dx, dy in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        fastener(mesh, (dx * plate * 0.72, dy * plate * 0.72), foot_meters + 0.018, 0.018)
    finish = "aged" if model.warm_finish else "zinc"
    foot, lower, upper = foot_meters + 0.019, model.bottom_radius, model.top_radius
    collar(mesh, (0, 0), ((foot, lower + 0.011), (foot + 0.020, lower + 0.003)), "hardware", sides=16)
    collar(mesh, (0, 0), ((foot + 0.012, lower), (model.stem - 0.22, upper + 0.002),
                          (model.stem, upper)), finish, sides=model.shaft_sides, smooth=model.shaft_sides > 8)
    for spot in (0.73, 0.83) if model.warm_finish else (0.82,):
        radius = lower + (upper - lower) * spot
        a = model.stem * spot
        collar(mesh, (0, 0), ((a, radius + 0.001), (a + 0.011, radius + 0.004),
                              (a + 0.026, radius + 0.004), (a + 0.033, radius + 0.001)), finish)
    collar(mesh, (0, 0), ((model.stem - 0.18, upper), (model.stem - 0.167, upper + 0.009),
                          (model.stem + 0.10, upper + 0.009), (model.stem + 0.119, upper * 0.82)), finish)
    return finish


def maintenance_door(mesh, model, foot_meters, finish):
    # The long narrow access door sits behind the first outreach arm.
    angle = pi
    x = model.bottom_radius * cos(pi / model.shaft_sides) - 0.001
    center_z = foot_meters + 0.53
    for key, relief, width, length in (("gasket", 0.002, 0.032, 0.185), (finish, 0.0045, 0.028, 0.178)):
        panel = rounded_rectangle((0, center_z, 0), width, length, 0.013)
        mesh.loft([[rotate_point((x + depth, u, v), angle) for u, v, _ in panel]
                   for depth in (relief - 0.002, relief)], key)
    for where in (center_z - 0.151, center_z + 0.151):
        a, b = (rotate_point((x + offset, 0, where), angle) for offset in (0.004, 0.009))
        mesh.loft([ring(center, (0, 1, 0), (0, 0, 1), 0.0062, 0.0062, 10) for center in (a, b)], "hardware")


def sweep_arm(mesh, samples, angle, steel, radius):
    points = [Vector((x, 0, z)) for x, z in samples]
    rings = []
    for index, point in enumerate(points):
        direction = (points[min(index + 1, len(points) - 1)] - points[max(0, index - 1)]).normalized()
        across = direction.cross(Vector((0, 1, 0)))
        width = radius * (1.00 - 0.24 * index / (len(points) - 1))
        rings.append([rotate_point(p, angle) for p in ring(point, (0, 1, 0), across, width, width, 20)])
    mesh.loft(rings, steel, smooth=True)


def fixture(mesh, x, z, angle, compact):
    # Taper behind the gear box and roll into the oval optical tray.
    mid = z - 0.066
    length = 0.50 if compact else 0.53
    height = 0.032 if compact else 0.056
    sections = ((-0.095, 0.031, 0.030, 0.041), (-0.008, 0.050, 0.039, 0.037),
                (0.085, 0.085, height, 0.014), (0.230, 0.112, height, 0.004),
                (0.382, 0.104, height * 0.75, 0.0), (length - 0.035, 0.058, height * 0.55, 0.0),
                (length, 0.018, 0.012, 0.003))
    mesh.loft([[rotate_point(point, angle) for point in ring(
        (x + station, 0, mid + lift), (0, 1, 0), (0, 0, 1), wide, tall, 24)]
        for station, wide, tall, lift in sections], "housing", smooth=True)
    shade_length = 0.15 if compact else 0.158
    rectangular_stack(mesh, (x + 0.268, 0), ((mid - 0.058, shade_length, 0.081, 0.032),
                                              (mid - 0.018, shade_length + 0.012, 0.091, 0.032)),
                      "gasket", angle=angle)
    glass_bottom = mid - 0.072 if compact else mid - 0.105
    rectangular_stack(mesh, (x + 0.268, 0), ((glass_bottom, shade_length - 0.023, 0.066, 0.027),
                                              (glass_bottom + 0.007, shade_length - 0.014, 0.073, 0.028),
                                              (mid - 0.057, shade_length - 0.004, 0.077, 0.032)),
                      "optic", angle=angle)
    for dx in (-0.080, -0.027, 0.027, 0.080):
        for y in (-0.034, 0.0, 0.034):
            rectangular_stack(mesh, (x + 0.268 + dx, y), ((glass_bottom - 0.0014, 0.010, 0.010, 0.004),
                                                           (glass_bottom + 0.001, 0.010, 0.010, 0.004)),
                              "diode", angle=angle)
    for dx in (0.050, 0.082, 0.114, 0.146):
        rectangular_stack(mesh, (x + dx, 0), ((mid + height + 0.007, 0.007, 0.034, 0.003),
                                              (mid + height + 0.018, 0.005, 0.033, 0.002)),
                          "housing", angle=angle)
    return rotate_point((x + 0.268, 0, glass_bottom), angle)


def fixture_arm(mesh, model, bearing, steel):
    angle = radians(bearing)
    if model.warm_finish:
        travel = ((0, -0.09), (0.10, -0.08), (0.38, 0.04), (0.78, 0.29), (0.94, 0.41), (1, 0.44))
    else:
        travel = ((0, -0.10), (0.09, -0.04), (0.18, 0.15), (0.29, 0.37),
                  (0.43, 0.63), (0.61, 0.83), (0.79, 0.95), (0.91, 1), (1, 1))
    if model.warm_finish:
        samples = [(max(0.035, along * model.reach), model.stem + lift) for along, lift in travel]
    else:
        samples = [(max(0.035, along * model.reach), model.stem + lift * model.rise) for along, lift in travel]
    sweep_arm(mesh, samples, angle, steel, 0.034 if model.warm_finish else 0.029)
    x, z = samples[-1]
    sleeve = [(x - 0.14, z - 0.008), (x - 0.119, z - 0.005), (x + 0.012, z)]
    sweep_arm(mesh, sleeve, angle, "hardware", 0.032)
    return fixture(mesh, x, z, angle, model.shallow_head)


def lens_overlay(model, lamps, finish, collection):
    # A separate lower optical surface lets the native clock drive material slot 0.
    mesh = Mesh({"lens": finish})
    for bearing, (x, y, z) in zip(model.bearings, lamps, strict=True):
        center = (x * cos(radians(bearing)) + y * sin(radians(bearing)), 0.0)
        rectangular_stack(mesh, center, ((z - 0.0035, 0.121, 0.061, 0.024),
                                          (z - 0.0025, 0.121, 0.061, 0.024)),
                          "lens", angle=radians(bearing))
    return mesh.build(f"{model.mesh}Lens", collection)


def create(model, materials, collection, lens_finish):
    mesh = Mesh(materials)
    foot = model.base_height
    steel = shaft_and_foot(mesh, model, foot)
    maintenance_door(mesh, model, foot, steel)
    lamps = [fixture_arm(mesh, model, bearing, steel) for bearing in model.bearings]
    obj = mesh.build(model.mesh, collection)
    data = obj.data
    data.calc_loop_triangles()
    bounds = [[round(min(vertex.co[axis] for vertex in data.vertices), 5) for axis in range(3)],
              [round(max(vertex.co[axis] for vertex in data.vertices), 5) for axis in range(3)]]
    if bounds[0][2] != 0.0 or len(data.loop_triangles) > 9000:
        raise ValueError(f"{model.mesh} violates the grounded pivot or triangle budget.")
    overlay = lens_overlay(model, lamps, lens_finish, collection)
    return obj, overlay, {
        "file": f"{model.filename}.glb", "static_mesh": model.mesh,
        "lens_file": f"{model.filename.removesuffix('-v001')}-lens-v001.glb", "lens_mesh": overlay.name,
        "lens_material_slot": 0,
        "approximate_dimensions": True,
        "blender_bounds_m": bounds, "triangles": len(data.loop_triangles),
        "base_collision_box_m": [model.base_span, model.base_span, model.base_height],
        "shaft_collision_height_m": round(model.stem - model.base_height, 3),
        "shaft_collision_radius_m": model.bottom_radius,
        "emitters_gltf_m": [{"name": f"Lamp_{i:02d}",
                             "position": [round(x, 5), round(z, 5), round(-y, 5)],
                             "direction": [0, -1, 0]}
                            for i, (x, y, z) in enumerate(lamps, 1)],
    }


def export_collection():
    # Keep unrelated Blender scenes out of the dedicated source file.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    collection = bpy.data.collections.new("Mumbai streetlights")
    scene.collection.children.link(collection)
    materials = palette()
    lens_finish = material("Streetlight_DynamicLens", (0.71, 0.66, 0.54), 0.0, 0.29)
    results = [create(model, materials, collection, lens_finish) for model in VARIANTS]
    for obj, overlay, metadata in results:
        for part, filename in ((obj, metadata["file"]), (overlay, metadata["lens_file"])):
            bpy.ops.object.select_all(action="DESELECT")
            part.select_set(True)
            bpy.context.view_layer.objects.active = part
            bpy.ops.export_scene.gltf(filepath=str(OUTPUT / filename), export_format="GLB",
                                      use_selection=True, export_yup=True, export_tangents=True, export_animations=False,
                                      export_cameras=False, export_lights=False)
    (OUTPUT / "manifest.json").write_text(json.dumps({
        "units": "metres",
        "axes": "GLB right-handed +Y up, +X primary arm. Blender +Z up and local -Y becomes GLB +Z.",
        "pivot": "Pole center at the bottom of the concrete footing. Place on finished surface.",
        "models": [metadata for _, _, metadata in results],
    }, indent=2) + "\n", encoding="utf-8")
    for index, (obj, overlay, _) in enumerate(results):
        obj.location.x = overlay.location.x = index * 7.2
        overlay.hide_render = True
        overlay.hide_set(True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT / "mumbai-streetlights-v001.blend"))


if __name__ == "__main__":
    export_collection()
