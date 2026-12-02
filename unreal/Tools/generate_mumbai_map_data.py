"""Compile the saved Mumbai public-map sources into the offline Unreal map."""

import argparse
import json
from itertools import pairwise
from pathlib import Path

from shapely import (
    constrained_delaunay_triangles,
    force_2d,
    get_parts,
    line_merge,
    transform,
    union_all,
)
from shapely.geometry import LineString, Point, Polygon, box, shape


REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "docs/workflows/city-map"
OUTPUT = REPO / "unreal/Source/MumbaiPilot/MumbaiMapData.h"
VAIDYA_LAYOUT = REPO / "prototype/world/areas/ranwar_v1/vaidya-roads.json"
WARD_CODES = set("A B C D E F/N F/S G/N G/S H/E H/W K/E K/W L M/E M/W N P/N P/S R/N R/C R/S S T".split())
PLACE_NAMES = (
    "Borivali East", "Malad West", "Andheri West", "Bandra West",
    "Dadar West", "Worli", "Byculla East", "Colaba", "Powai", "Kurla East",
    "Chembur", "Mulund West", "Ghatkopar",
)
ACTIVE_RANWAR_ROADS = {"Hill Road", "St Peter's Road", "Waroda Road", "Nagrana Lane"}
RANWAR_BUILDING_LABELS = {
    511064344: "St Peter's Church",
    255362025: "St Stanislaus",
    255362104: "Meena",
    1225441925: "Waroda Mosque",
    1019698315: "Veronica's",
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def primitives(geometry, kind):
    if geometry.is_empty:
        return
    if geometry.geom_type == kind:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from primitives(part, kind)


def vector(coordinates):
    return f"{{{coordinates[0]:.3f}, {coordinates[1]:.3f}}}"


def serialize_array(name, kind, values, row_size):
    rows = [
        "        " + ", ".join(values[start : start + row_size]) + ","
        for start in range(0, len(values), row_size)
    ]
    qualifier = "constexpr" if kind == "uint16" else "const"
    return f"    inline {qualifier} {kind} {name}[] =\n    {{\n" + "\n".join(rows) + "\n    };"


def projected_line_segments(geometry, tolerance):
    lines = line_merge(geometry)
    segments = []
    for line in primitives(lines.simplify(tolerance), "LineString"):
        for first, second in pairwise(line.coords):
            if first != second:
                segments.extend((first, second))
    return segments


def ranwar_scene(source, game_bounds):
    directory = source.parent / "evidence/hill-road/greybox-map"
    scene = load(directory / "scene.json")
    if scene["bounds_xz"] != game_bounds:
        raise ValueError("The city registry and Ranwar street scene disagree on the playable bounds.")
    return directory, scene


def unreal_cm(coordinates):
    x, z = coordinates
    return -z * 100, x * 100


def ranwar_streets(scene, game_bounds):
    area = box(*game_bounds)
    streets = [
        LineString(road["xz"]).intersection(area)
        for road in scene["road_lines"]
        if road["hw"] in {"secondary", "tertiary", "residential", "living_street"}
    ]
    # A small static layer gives street context without filling the HUD with alleys.
    segments = projected_line_segments(union_all(streets), 6.5)
    return [unreal_cm(point) for point in segments]


def named_ranwar_streets(scene, game_bounds):
    area = box(*game_bounds)
    by_name = {}
    for road in scene["road_lines"]:
        if road["name"] and road["name"] not in ACTIVE_RANWAR_ROADS:
            by_name.setdefault(road["name"], []).append(LineString(road["xz"]).intersection(area))
    segments = []
    for name, parts in sorted(by_name.items()):
        points = projected_line_segments(union_all(parts), 3.5)
        for a, b in zip(points[::2], points[1::2]):
            segments.append((name, unreal_cm(a), unreal_cm(b)))
    return segments


def ranwar_landmarks(directory, scene, game_bounds):
    by_way = {building["way"]: building for building in scene["buildings"]}
    anchors = [
        (name, Polygon(by_way[way]["fp"]).representative_point())
        for way, name in RANWAR_BUILDING_LABELS.items()
    ]
    kits = load(directory / "kits.json")["groups"]
    church = next(group for group in kits if group["name"] == "st_andrews_church")
    turf = load(directory / "layers/site_st_peters.json")["turf"]["centre_xz"]
    cross = next(shrine["xz"] for shrine in scene["shrines"] if shrine["kind"] == "cross"
                 and 75.0 < shrine["xz"][0] < 85.0 and -135.0 < shrine["xz"][1] < -120.0)
    playground = next(space for space in scene["opens"] if space["name"] == "General Arun Kumar Vaidya Playground")
    playground_shape = union_all([Polygon(triangle) for triangle in playground["tris"]])
    anchors.extend((
        ("St Andrew's Church", Point(church["prims"][0]["c"])),
        ("Astro Turf", Point(turf)),
        ("Wayside Cross", Point(cross)),
        ("Vaidya Playground", playground_shape.representative_point()),
        ("Ranwar Village Square", Point(125.343, -148.029)),  # OSM node 9404702300, game x/z metres.
    ))
    area = box(*game_bounds)
    if not all(area.covers(point) for _, point in anchors):
        raise ValueError("A local landmark label is outside Ranwar v1.")
    return [(name, unreal_cm((point.x, point.y))) for name, point in anchors]


def bake(source, output):
    ward_data = load(source / "bmc-wards.geojson")["features"]
    ward_by_code = {
        feature["properties"]["NAME2"].strip(): force_2d(shape(feature["geometry"]))
        for feature in ward_data
    }
    if ward_by_code.keys() != WARD_CODES or len(ward_data) != len(WARD_CODES):
        raise ValueError("Expected all 24 Mumbai wards.")
    if not all(ward.is_valid for ward in ward_by_code.values()):
        raise ValueError("Invalid ward geometry.")
    city = union_all(list(ward_by_code.values()))
    west, south, east, north = city.bounds
    padding = 0.85  # Kilometres of water and context padding around the ward envelope.

    def project(coordinates):
        result = coordinates.copy()
        result[:, 0] = (coordinates[:, 0] - west) * 105.220 + padding
        result[:, 1] = (north - coordinates[:, 1]) * 111.320 + padding
        return result

    wards = [transform(ward_by_code[code], project) for code in sorted(WARD_CODES)]
    land = transform(city, project)
    reduced_land = land.simplify(0.045, preserve_topology=True)
    triangles = constrained_delaunay_triangles(reduced_land)
    if abs(triangles.area - land.area) / land.area > 0.004:
        raise ValueError("Triangulated city differs by more than 0.4% from source area.")
    vertex_by_point = {}
    indices = []
    for triangle in get_parts(triangles):
        points = [tuple(round(value, 3) for value in point) for point in triangle.exterior.coords[:-1]]
        if len(set(points)) == 3:
            indices.extend(vertex_by_point.setdefault(point, len(vertex_by_point)) for point in points)
    if len(vertex_by_point) > 65535:
        raise ValueError("Mumbai scene exceeds the Slate index limit.")

    ward_lines = union_all([ward.boundary for ward in wards])
    borders = projected_line_segments(ward_lines, 0.090)
    context = load(source / "osm/context.geojson")["features"]
    place_coordinates = {}
    for feature in context:
        properties = feature["properties"]
        name = properties.get("name")
        if properties["layer"] == "places" and name in PLACE_NAMES:
            point = transform(shape(feature["geometry"]), project)
            if land.covers(point):
                place_coordinates.setdefault(name, (point.x, point.y))
    labels = [
        f'{{TEXT("{name}"), {vector(place_coordinates[name])}}}'
        for name in PLACE_NAMES if name in place_coordinates
    ]

    registry = load(source / "areas.json")["areas"]
    unlocked = [area for area in registry if not area["locked"]]
    if len(unlocked) != 1 or unlocked[0]["id"] != "ranwar-hill-road" or unlocked[0]["status"] != "v1":
        raise ValueError("Update the runtime map before adding another unlocked area.")
    game_bounds = unlocked[0]["game_frame_bounds_xz"]
    game_xmin, game_zmin, game_xmax, game_zmax = game_bounds
    district = shape(unlocked[0]["lonlat_polygon"])
    if VAIDYA_LAYOUT.is_file():
        east_boundary = load(VAIDYA_LAYOUT)["east_boundary"]
        outline = [(game_xmin, game_zmin), (game_xmax, game_zmin), *east_boundary,
                   (game_xmax, game_zmax), (game_xmin, game_zmax)]
        district = Polygon([
            (72.8260536 + (0.11401 * x - 0.99347 * z) / 105220,
             19.0546940 + (-0.99347 * x - 0.11401 * z) / 111320)
            for x, z in outline
        ])
    ranwar = transform(district, project)
    if not land.covers(ranwar):
        raise ValueError("Ranwar must lie within Mumbai.")
    xmin, ymin, xmax, ymax = ranwar.bounds
    unreal_min = (-game_zmax * 100, game_xmin * 100)
    unreal_max = (-game_zmin * 100, game_xmax * 100)
    directory, scene = ranwar_scene(source, game_bounds)
    streets = ranwar_streets(scene, game_bounds)
    named_streets = named_ranwar_streets(scene, game_bounds)
    landmarks = ranwar_landmarks(directory, scene, game_bounds)
    map_size = ((east - west) * 105.220 + 2 * padding, (north - south) * 111.320 + 2 * padding)

    arrays = [
        serialize_array("Vertices", "FVector2D", [vector(point) for point in vertex_by_point], 5),
        serialize_array("Indices", "uint16", [str(index) for index in indices], 15),
        serialize_array("Borders", "FVector2D", [vector(point) for point in borders], 4),
        serialize_array("RanwarStreets", "FVector2D", [vector(point) for point in streets], 3),
        serialize_array("RanwarNamedRoads", "FRanwarNamedSegment", [
            f'{{TEXT({json.dumps(name)}), {vector(a)}, {vector(b)}}}'
            for name, a, b in named_streets
        ], 1),
        serialize_array("RanwarLandmarks", "FLabel", [
            f'{{TEXT({json.dumps(name)}), {vector(point)}}}' for name, point in landmarks
        ], 2),
        serialize_array("RanwarOutline", "FVector2D", [vector(point) for point in ranwar.exterior.coords], 5),
        serialize_array("Labels", "FLabel", labels, 2),
    ]
    header = [
        "#pragma once",
        "",
        '#include "CoreMinimal.h"',
        "",
        "// Generated by unreal/Tools/generate_mumbai_map_data.py from the saved Mumbai map.",
        "// BMC wards via OpenCity/Bharatlas (CC0). Streets and place names © OpenStreetMap contributors (ODbL).",
        "namespace MumbaiMapData",
        "{",
        f"    inline const FVector2D MapSize{vector(map_size)};",
        f"    inline const FVector2D RanwarStart{vector((xmin, ymin))};",
        f"    inline const FVector2D RanwarEnd{vector((xmax, ymax))};",
        f"    inline const FBox2D RanwarBoundsCm(FVector2D{vector(unreal_min)}, FVector2D{vector(unreal_max)});",
        "",
        "    struct FLabel",
        "    {",
        "        const TCHAR* Text;",
        "        FVector2D Position;",
        "    };",
        "",
        "    struct FRanwarNamedSegment",
        "    {",
        "        const TCHAR* Text;",
        "        FVector2D A;",
        "        FVector2D B;",
        "    };",
        "",
        "\n\n".join(arrays),
        "}",
    ]
    output.write_text("\n".join(header) + "\n", encoding="utf-8", newline="\n")
    print(
        f"{len(wards)} wards, {len(indices) // 3:,} land triangles, "
        f"{len(borders) // 2:,} boundary segments, {len(labels)} place labels and "
        f"{len(streets) // 2:,} local street segments, "
        f"{len(named_streets)} named-road segments and {len(landmarks)} Ranwar landmarks."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--city-source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    bake(args.city_source, args.output)
