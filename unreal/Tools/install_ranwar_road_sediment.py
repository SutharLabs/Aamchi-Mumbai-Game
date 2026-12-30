"""Add fine road aggregate and tracked-in sediment to the Ranwar wet finish."""

import json
import math
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import zlib

from ranwar_junction_sediment import add_junction_deposits

ROAD = {
    "mat_L1_asphalt": (0.87, 0.44),
    "mat_L1_asphalt_lane": (1.00, 0.82),
    "mat_L2_bandra_Studio_Junction_Asphalt": (0.86, 0.60),
    "mat_L2_village_lane_grey": (0.67, 0.89),
    "mat_L2_village_lane_repairs": (0.79, 0.84),
    "mat_L2_village_lane_gutter": (0.67, 1.00),
}
APRON = {"mat_L1_concrete": (0.50, 0.35), "mat_L1_pavers": (0.45, 0.30)}
MASK_NAME = "T_RanwarRoadEdgeSediment"
COLOR_MARKER = "Ranwar asphalt grain and edge sediment"
ROUGHNESS_MARKER = "Ranwar sediment and rain roughness"
GRAIN = "RoadAggregateStrength"
SAND = "RoadSedimentStrength"

DEPOSIT = """
if (max(Grain, Sand) <= 0.0) return float2(0.0, 0.0);
float2 xy = SurfacePosition.xy;
float2 cells = xy * 0.73;
float2 id = floor(cells);
float3 hash = frac(float3(id.x, id.y, id.x) * float3(0.1031, 0.1030, 0.0973));
hash += dot(hash, hash.yzx + 33.33);
float3 variation = frac((hash.xxy + hash.yxx) * hash.zyx);
float2 grainCenter = 0.23 + 0.54 * variation.xy;
float speck = 1.0 - smoothstep(0.12, 0.38, length(frac(cells) - grainCenter));
float detail = 1.0 - smoothstep(0.46, 1.15, max(length(ddx(cells)), length(ddy(cells))));
float aggregate = (variation.z - 0.48) * speck * detail * Grain;

// Interpolated patch noise breaks up sediment along the paved edge.
float2 q = xy * 0.017;
float2 f = frac(q);
f = f * f * (3.0 - 2.0 * f);
float2 n = floor(q);
float4 shift = float4(0.0, 1.0, 57.0, 58.0);
float4 randoms = frac(52.9829189 * frac((dot(n, float2(1.0, 57.0)) + shift) * 0.06711056));
float patch = lerp(lerp(randoms.x, randoms.y, f.x), lerp(randoms.z, randoms.w, f.x), f.y);
float windblown = smoothstep(0.36, 0.83, patch);
float settled = saturate((0.025 + Edge * 0.81) * windblown * Sand);
return float2(aggregate * (1.0 - 0.59 * saturate(Rain)), settled);
"""

COLOR = """
float rainFade = saturate(Rain);
float3 grains = WeatherColor * (1.0 + Deposit.x * 0.38);
float3 sediment = float3(0.223, 0.166, 0.103) * lerp(1.0, 0.37, rainFade);
return lerp(grains, sediment, Deposit.y * lerp(0.68, 0.45, rainFade));
"""

ROUGHNESS = """
float dry = smoothstep(0.0, 0.52, WeatherRoughness);
return saturate(WeatherRoughness + (Deposit.x * 0.12 + Deposit.y * 0.085) * dry);
"""


def road_faces(tile, airborne=False):
    from ranwar_rain_cover import read_accessor, read_tiles

    with tile.open("rb") as stream:
        model, start, size = read_tiles(stream, tile.stat().st_size)
        for node in model["nodes"]:
            if node["extras"]["section"] != "ground":
                continue
            ox, oy, oz = node["translation"]
            for primitive in model["meshes"][node["mesh"]]["primitives"]:
                material = model["materials"][primitive["material"]]["name"]
                if material not in ROAD and not (airborne and material in APRON):
                    continue
                positions = read_accessor(stream, model, start, size, primitive["attributes"]["POSITION"],
                                          {("VEC3", 5126): "<fff"})
                indices = read_accessor(stream, model, start, size, primitive["indices"],
                                        {("SCALAR", 5123): "<H", ("SCALAR", 5125): "<I"})
                for group in zip(indices[::3], indices[1::3], indices[2::3], strict=True):
                    points = [positions[index] for index, in group]
                    if max(y + oy for _, y, _ in points) <= 0.32 or (airborne and material in ROAD):
                        yield tuple((x + ox, z + oz) for x, _, z in points)


def foundation_faces(source):
    if not source.is_file():
        level = json.loads(source.with_name("ranwar-level.json").read_text(encoding="utf-8-sig"))
        for route in (*level["roads"], level["hill_eastbound"], level["hill_west_exit"]):
            half = float(route.get("width_m", 6.5)) / 2.0
            # Invert exchange_position for the FBX manifest's XY coordinates.
            points = [(-p[1], -p[0]) for p in route["points"]]
            for a, b in zip(points, points[1:]):
                dx, dz = b[0] - a[0], b[1] - a[1]
                length = math.hypot(dx, dz)
                if length <= 1e-6:
                    continue
                x, z = -dz * half / length, dx * half / length
                first, second = (a[0] - x, a[1] - z), (a[0] + x, a[1] + z)
                third, fourth = (b[0] + x, b[1] + z), (b[0] - x, b[1] - z)
                yield first, second, third
                yield first, third, fourth
        return
    for mesh in json.loads(source.read_text(encoding="utf-8-sig"))["render_meshes"]:
        if mesh["material"] not in {"m0", "m2"}:
            continue
        vertices, indices = mesh["vertices"], mesh["indices"]
        for index in range(0, len(indices), 3):
            yield tuple((vertices[i][0], vertices[i][2]) for i in indices[index:index + 3])


def write_grayscale_png(output, width, height, rows):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    output.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


def bake_sediment(tile, foundation, output, *, airborne=False):
    from ranwar_rain_cover import rasterize

    faces = [*road_faces(tile, airborne), *foundation_faces(foundation)]
    if not faces:
        raise ValueError("The road sediment mask requires the paved Ranwar district.")
    points = [point for face in faces for point in face]
    xmin, xmax, zmin, zmax = bounds = tuple(
        value for axis in (0, 1) for value in (math.floor(min(p[axis] for p in points)) - 2,
                                              math.ceil(max(p[axis] for p in points)) + 2)
    )
    width, height = (min(4096, 1 << math.ceil(math.log2(3 * span)))
                     for span in (xmax - xmin, zmax - zmin))
    raster = bytearray(width * height)
    for face in faces:
        rasterize(raster, width, height, tuple(((x - xmin) * width / (xmax - xmin),
                                               (z - zmin) * height / (zmax - zmin)) for x, z in face))
    # Process each row as 8-bit-wide binary pixels. Distance bands cover about
    # 0.3–0.9 m at this mask density. One light outer texel catches the apron.
    packed = [int.from_bytes(raster[i:i + width], "little") for i in range(0, len(raster), width)]
    full = (1 << (8 * width)) - 1

    def shrink(rows):
        return [0, *(mid & (mid << 8) & (mid >> 8) & previous & following
                     for previous, mid, following in zip(rows, rows[1:], rows[2:])), 0]

    def grow(rows):
        return [0, *((mid | (mid << 8) | (mid >> 8) | previous | following) & full
                     for previous, mid, following in zip(rows, rows[1:], rows[2:])), 0]

    covered = shrink(grow(packed))  # close tiny breaks between separately tiled road meshes
    if airborne:
        # Keep paved alleys and pedestrian approaches, including roads surfaced in concrete.
        step_x, step_y = max(1, width // 2048), max(1, height // 2048)
        rows = (b"\0" + row.to_bytes(width, "little")[step_x // 2::step_x]
                for row in covered[step_y // 2::step_y])
        write_grayscale_png(output, width // step_x, height // step_y, rows)
    else:
        inside = shrink(covered)
        center = shrink(inside)
        outside = grow(covered)
        weights = [int.from_bytes(bytes([level]) * width, "little") for level in (44, 240, 133)]
        rows = (b"\0" + (((a ^ b) & weights[0]) | ((b ^ c) & weights[1])
                         | ((c ^ d) & weights[2])).to_bytes(width, "little")
                for a, b, c, d in zip(outside, covered, inside, center, strict=True))
        write_grayscale_png(output, width, height, add_junction_deposits(bounds, width, height, rows))
    return bounds, (width, height, len(faces))


def sediment_basis(unreal, textured, bounds, axes=None):
    from install_ranwar_wet_surfaces import coverage_basis

    if axes is not None:
        return coverage_basis(axes, bounds)
    xmin, xmax, zmin, zmax = bounds
    world_axes = []
    for name in ("MaskU", "MaskV"):
        value = unreal.MaterialEditingLibrary.get_material_default_vector_parameter_value(textured, name)
        length = math.hypot(value.r, value.g)
        if length <= 1e-9:
            raise RuntimeError("The wet pavement is missing its registered XY basis.")
        world_axes.append((value.r / length, value.g / length))
    u, v = world_axes
    return (tuple(100.0 * (a * xmin + b * zmin) for a, b in zip(u, v, strict=True)),
            tuple(a / (100.0 * (xmax - xmin)) for a in u),
            tuple(b / (100.0 * (zmax - zmin)) for b in v))


def attach_detail(unreal, material, mask, basis, strengths):
    edit = unreal.MaterialEditingLibrary
    properties = unreal.MaterialProperty
    base, roughness = properties.MP_BASE_COLOR, properties.MP_ROUGHNESS
    old_color = edit.get_material_property_input_node(material, base)
    if (isinstance(old_color, unreal.MaterialExpressionCustom)
            and old_color.get_editor_property("description") == COLOR_MARKER):
        return
    old_roughness = edit.get_material_property_input_node(material, roughness)
    if not old_color or not old_roughness:
        raise ValueError(f"Expected a wet road graph in {material.get_name()}.")

    def node(kind, x, y, **properties):
        expression = edit.create_material_expression(material, kind, x, y)
        for key, value in properties.items():
            expression.set_editor_property(key, value)
        return expression

    def connect(source, output, target, port):
        if not edit.connect_material_expressions(source, output, target, port):
            raise RuntimeError(f"Could not connect {port} in {material.get_name()}.")

    def custom(description, code, count, x, y, inputs):
        result = node(unreal.MaterialExpressionCustom, x, y, description=description, code=code,
                      output_type=getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{count}"))
        args = []
        for port, _, _ in inputs:
            arg = unreal.CustomInput()
            arg.set_editor_property("input_name", port)
            args.append(arg)
        result.set_editor_property("inputs", args)
        for port, source, output in inputs:
            connect(source, output, result, port)
        return result

    from install_ranwar_wet_surfaces import COVER_UV

    world = node(unreal.MaterialExpressionWorldPosition, -950, 1100)
    origin, axis_u, axis_v = [node(unreal.MaterialExpressionConstant3Vector, -950, 1220 + i * 90,
                                  constant=unreal.LinearColor(*xy, 0.0, 1.0)) for i, xy in enumerate(basis)]
    uv = custom("World position in the road sediment mask", COVER_UV, 2, -700, 1150,
                (("SurfacePosition", world, ""), ("MaskOrigin", origin, ""),
                 ("MaskU", axis_u, ""), ("MaskV", axis_v, "")))
    edge = node(unreal.MaterialExpressionTextureSample, -450, 1150, texture=mask,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    connect(uv, "", edge, "UVs")
    collection = unreal.load_asset("/Game/Ranwar/V1/WetSurfaces/RanwarSurfaceWeather")
    rain = node(unreal.MaterialExpressionCollectionParameter, -450, 950,
                collection=collection, parameter_name="RoadWetness")
    if strengths:
        grain, sand = [node(unreal.MaterialExpressionConstant, -450, 1440 + i * 90, r=value)
                       for i, value in enumerate(strengths)]
    else:
        grain, sand = [node(unreal.MaterialExpressionScalarParameter, -450, 1440 + i * 90,
                            parameter_name=name, default_value=0.0) for i, name in enumerate((GRAIN, SAND))]
    deposit = custom("World aligned aggregate and broken up edge dust", DEPOSIT, 2, -150, 1170,
                     (("SurfacePosition", world, ""), ("Edge", edge, "R"), ("Rain", rain, ""),
                      ("Grain", grain, ""), ("Sand", sand, "")))
    color = custom(COLOR_MARKER, COLOR, 3, 200, 1020,
                   (("WeatherColor", old_color, ""), ("Deposit", deposit, ""), ("Rain", rain, "")))
    finish = custom(ROUGHNESS_MARKER, ROUGHNESS, 1, 200, 1250,
                    (("WeatherRoughness", old_roughness, ""), ("Deposit", deposit, "")))
    for expression, prop in ((color, base), (finish, roughness)):
        if not edit.connect_material_property(expression, "", prop):
            raise RuntimeError(f"Could not set {prop} on {material.get_name()}.")
    edit.recompile_material(material)


def install_road_sediment(tile, foundation, directory, axes=None):
    import unreal
    from create_ranwar_level import import_task, imported
    from install_ranwar_road_dust import MASK_NAME as DUST_MASK_NAME, install_road_dust_material
    from install_ranwar_wet_surfaces import IMPORTED_MATERIALS

    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    editing = unreal.MaterialEditingLibrary
    output = f"{directory}/WetSurfaces"
    textured = assets.load_asset(f"{output}/M_RanwarRainPavementTextured")
    plain = assets.load_asset(f"{output}/M_RanwarRainPavementPlain")
    with TemporaryDirectory(prefix="ranwar-road-sediment-") as work:
        image = Path(work) / f"{MASK_NAME}.png"
        dust_coverage = Path(work) / f"{DUST_MASK_NAME}.png"
        bounds, (width, height, faces) = bake_sediment(tile, foundation, image)
        dust_bounds, _ = bake_sediment(tile, foundation, dust_coverage, airborne=True)
        basis = sediment_basis(unreal, textured, bounds, axes)
        install_road_dust_material(dust_coverage, sediment_basis(unreal, textured, dust_bounds, axes))
        task = import_task(image, output, MASK_NAME)
        asset_tools.import_asset_tasks([task])
        mask = imported(task, unreal.Texture2D)
    mask.set_editor_property("srgb", False)
    mask.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
    mask.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    mask.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    mask.set_editor_property("never_stream", True)
    if not assets.save_loaded_asset(mask):
        raise RuntimeError("Could not save the Ranwar road edge mask.")

    masters = [(textured, None), (plain, None)]
    masters.extend((assets.load_asset(f"{directory}/BaseMaterials/{name}"), strength) for name, strength in (
        ("Ranwar_m0", (0.91, 0.44)), ("Ranwar_m2", (0.85, 0.54))))
    for material, strength in masters:
        if not isinstance(material, unreal.Material):
            raise RuntimeError("Install the original Ranwar wet surface materials before sediment.")
        attach_detail(unreal, material, mask, basis, strength)
        if not assets.save_loaded_asset(material):
            raise RuntimeError(f"Could not save road detail on {material.get_name()}.")
    for name, strength in (ROAD | APRON).items():
        instance = assets.load_asset(f"{directory}/{IMPORTED_MATERIALS}/{name}")
        if not isinstance(instance, unreal.MaterialInstanceConstant):
            raise RuntimeError(f"Missing Ranwar road material {name}.")
        for parameter, value in zip((GRAIN, SAND), strength, strict=True):
            editing.set_material_instance_scalar_parameter_value(instance, parameter, value)
            if not math.isclose(editing.get_material_instance_scalar_parameter_value(instance, parameter),
                                value, abs_tol=1e-5):
                raise RuntimeError(f"Could not register {parameter} on {name}.")
        editing.update_material_instance(instance)
        if not assets.save_loaded_asset(instance):
            raise RuntimeError(f"Could not save the sediment instance {name}.")
    unreal.log(f"Ranwar road sediment installed: {width}x{height} edge mask from {faces} paved triangles, "
               f"{len(ROAD) + len(APRON)} material instances and two foundation roads.")


if __name__ == "__main__":
    tools = Path(__file__).resolve().parent
    sys.path.insert(0, str(tools))
    root = tools.parents[1]
    install_road_sediment(root / "prototype/world/areas/ranwar_v1/ranwar-v1.glb",
                          root / "builds/local/unreal-ranwar-v1/ranwar-source.json", "/Game/Ranwar/V1")
