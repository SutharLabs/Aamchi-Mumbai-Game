"""Compare mapped parcels with wall sections from the active Ranwar exchange."""

import argparse
from collections import Counter, defaultdict
import csv
import json
import math
import mmap
from pathlib import Path
import re
import struct

import numpy as np
import shapely
from shapely.geometry import Polygon, shape
from shapely.strtree import STRtree

from vaidya_context import MODERN, WIDE, load_map


LAYERS = Path(__file__).resolve().parent
RADIUS_M = 4.0
FIT_M = 0.45
WALL_HEIGHTS = {"architecture": (0.83, 1.43), "collision": (0.83, 1.43)}


def project(coords):
    east = (coords[:, 0] - 72.8260536) * 105220.0
    north = (coords[:, 1] - 19.0546940) * 111320.0
    return np.column_stack((0.11401 * east - 0.99347 * north,
                            -0.99347 * east - 0.11401 * north))


def wall_sections(triangles, height):
    normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    vertical = np.abs(normal[:, 1]) < 0.36 * np.linalg.norm(normal, axis=1)
    above = triangles[:, :, 1] > height
    triangles = triangles[vertical & above.any(axis=1) & (~above).any(axis=1)]
    if not len(triangles):
        return np.empty((0, 2, 2))
    second = np.roll(triangles, -1, axis=1)
    first, second = (points[((triangles[:, :, 1] > height) !=
                              (second[:, :, 1] > height))] for points in (triangles, second))
    fraction = (height - first[:, 1]) / (second[:, 1] - first[:, 1])
    intersect = first[:, (0, 2)] + (second[:, (0, 2)] - first[:, (0, 2)]) * fraction[:, None]
    return intersect.reshape(-1, 2, 2)


def extract_walls(path):
    grouped = {name: [] for name in WALL_HEIGHTS}
    roofs = []
    with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as asset:
        magic, version, size, header_size, header_type = struct.unpack_from("<4sIII4s", asset)
        if magic != b"glTF" or version != 2 or size != len(asset) or header_type != b"JSON":
            raise ValueError(f"Invalid Ranwar GLB header in {path}")
        doc = json.loads(asset[20 : 20 + header_size])
        data_offset = 28 + header_size

        def read(accessor_id):
            accessor = doc["accessors"][accessor_id]
            view = doc["bufferViews"][accessor["bufferView"]]
            dtype = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[accessor["componentType"]]
            stride = {"SCALAR": 1, "VEC3": 3}[accessor["type"]]
            offset = data_offset + accessor.get("byteOffset", 0) + view.get("byteOffset", 0)
            if view.get("byteStride", stride * np.dtype(dtype).itemsize) != stride * np.dtype(dtype).itemsize:
                raise ValueError("The map export unexpectedly has interleaved position or index buffers.")
            return np.frombuffer(asset, dtype=dtype, count=accessor["count"] * stride,
                                 offset=offset).reshape(-1, stride).copy()

        for node in doc["nodes"]:
            section = node["name"].rsplit("_", 1)[-1]
            if section not in grouped:
                continue
            if set(node) & {"matrix", "rotation", "scale"}:
                raise ValueError("The tile footprint check expects translation-only exchange transforms.")
            translation = np.asarray(node.get("translation", [0, 0, 0]), dtype=np.float64)
            for primitive in doc["meshes"][node["mesh"]]["primitives"]:
                vertices = read(primitive["attributes"]["POSITION"])
                faces = read(primitive["indices"]).reshape(-1, 3)
                triangles = vertices[faces] + translation
                low, high = triangles[:, :, 1].min(axis=1), triangles[:, :, 1].max(axis=1)
                if section == "architecture":
                    raised = triangles[low > 2.2]
                    outlines = raised[:, :, (0, 2)]
                    determinant = np.linalg.det(outlines[:, 1:] - outlines[:, 0:1])
                    roofs.append(outlines[np.abs(determinant) > 0.025])
                # Ignore isolated steps and small fascia pieces. A wall must span most of storey height.
                triangles = triangles[(high - low > 0.78) & (low < 1.43) & (high > 0.83)]
                for height in WALL_HEIGHTS[section]:
                    grouped[section].append(wall_sections(triangles, height))

    result = {}
    for section, parts in grouped.items():
        segments = np.concatenate(parts)
        vector = segments[:, 1] - segments[:, 0]
        lengths = np.linalg.norm(vector, axis=1)
        valid = lengths > 0.045
        result[section] = (STRtree(shapely.linestrings(segments[valid])),
                           vector[valid] / lengths[valid, None])
    return result, STRtree(shapely.polygons(np.concatenate(roofs)))


def samples(footprint):
    edges = np.asarray(footprint.exterior.coords)
    for first, second in zip(edges, edges[1:]):
        direction = second - first
        length = float(np.linalg.norm(direction))
        if length < 0.24:
            continue
        n = max(1, math.ceil(length / 1.5))
        for i in range(n):
            yield first + direction * (i + 0.5) / n, direction / length, length / n


def wall_alignment(footprint, wall):
    tree, directions = wall
    sampled = list(samples(footprint))
    xy, tangents, weights = map(np.asarray, zip(*sampled))
    points = shapely.points(xy)
    input_idx, wall_idx = tree.query(points, predicate="dwithin", distance=RADIUS_M)
    parallel = np.abs(np.einsum("ij,ij->i", tangents[input_idx], directions[wall_idx])) >= 0.85
    input_idx, wall_idx = input_idx[parallel], wall_idx[parallel]
    nearest = np.full(len(points), RADIUS_M + 0.01)
    np.minimum.at(nearest, input_idx, shapely.distance(points[input_idx], tree.geometries[wall_idx]))
    return round(float(weights[nearest <= FIT_M].sum() / weights.sum()), 3), round(float(np.median(nearest)), 2)


def alternate_footprints(path, *, independent=False):
    data = json.loads(path.read_text(encoding="utf-8"))
    rows, geometries = [], []
    for feature in data["features"]:
        properties = feature["properties"]
        if independent and source_dataset(properties).get("dataset") == "OpenStreetMap":
            continue
        footprint = shapely.transform(shape(feature["geometry"]), project)
        if footprint.is_valid and footprint.area >= 2.0:
            rows.append(properties)
            geometries.append(footprint)
    return rows, STRtree(geometries)


def source_dataset(row):
    provenance = row.get("sources") or []
    root_sources = [source for source in provenance if not source.get("property") or source["property"] == "geometry"]
    return next(iter(root_sources or provenance), {})


def roof_coverage(footprint, roofs):
    search = footprint.buffer(-0.35)
    if search.is_empty:
        search = footprint
    hits = roofs.query(search, predicate="intersects")
    if not len(hits):
        return 0.0
    # Union before measuring so awnings, balcony slabs and multiple storeys cannot double count.
    surface = shapely.union_all(shapely.intersection(roofs.geometries[hits], search))
    return round(surface.area / search.area, 3)


def overlap_match(footprint, alternate):
    if alternate is None:
        return {}
    rows, tree = alternate
    hits = []
    for idx in tree.query(footprint, predicate="intersects"):
        other = tree.geometries[idx]
        intersection = footprint.intersection(other).area
        if intersection < 1.0:
            continue
        iou = intersection / (footprint.area + other.area - intersection)
        hits.append((iou, idx, intersection / footprint.area))
    if not hits:
        return {"reference_status": "no overlapping reference outline"}
    iou, idx, covered = max(hits)
    row, other = rows[idx], tree.geometries[idx]
    source = source_dataset(row)
    return {"reference_status": "similar outline" if iou >= 0.75 else "outline needs comparison",
            "reference_iou": round(iou, 3), "reference_osm_area_coverage": round(covered, 3),
            "reference_primary_dataset": source.get("dataset", ""), "reference_id": row.get("id", ""),
            "reference_date": source.get("update_time", ""),
            "reference_center_delta_m": round(footprint.centroid.distance(other.centroid), 2),
            "reference_area_m2": round(other.area, 1), "reference_footprints_overlapping": len(hits)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--alternate", type=Path, help="Overture Buildings GeoJSON with source metadata")
    parser.add_argument("--independent", type=Path, help="Second open footprint layer without OSM outlines")
    parser.add_argument("--omissions", type=Path, help="Source-face accounting from this exact bake")
    args = parser.parse_args()

    manifest = json.loads(args.asset.with_name("area.json").read_text(encoding="utf-8"))
    playable = Polygon(manifest["playable_outline_xz"])
    infill = set(manifest.get("footprint_infill_ways", ()))
    if not playable.is_valid:
        raise ValueError("The shipped playable outline is invalid.")
    base = json.loads((LAYERS.parent / "scene.json").read_text(encoding="utf-8"))
    district = {obj["way"]: obj for obj in base["buildings"]}
    profile = json.loads((LAYERS / "bandra_building_profile.json").read_text(encoding="utf-8"))["buildings"]
    context = json.loads((LAYERS / "out/vaidya-context.json").read_text(encoding="utf-8-sig"))
    context_sites = {row["way"]: row for row in context["buildings"] if row["way"] is not None}
    omitted = defaultdict(list)
    if args.omissions:
        for row in json.loads(args.omissions.read_text(encoding="utf-8")):
            if row["section"] == "architecture":
                ids = re.findall(r"(?<!\d)\d{6,}(?!\d)", row["name"])
                if ids:
                    omitted[int(ids[0])].append(row)

    older, recent = load_map(WIDE), load_map(MODERN)
    mapped = older | recent
    footprints = []
    for way, (tags, points) in mapped.items():
        if tags.get("building") in (None, "no") or len(points) < 4 or points[0] != points[-1]:
            continue
        polygon = Polygon(points)
        if not polygon.is_valid or polygon.area < 1.0:
            continue
        overlap = playable.intersection(polygon).area
        if overlap >= 1.0:
            footprints.append((way, tags, polygon, overlap))

    walls, roofs = extract_walls(args.asset)
    alternate = alternate_footprints(args.alternate) if args.alternate else None
    independent = alternate_footprints(args.independent, independent=True) if args.independent else None
    records = []
    for way, tags, polygon, overlap in sorted(footprints):
        architecture, visual_median = wall_alignment(polygon, walls["architecture"])
        collision, collision_median = wall_alignment(polygon, walls["collision"])
        row = {"osm_way": way, "name": tags.get("name", ""), "osm_building": tags["building"],
               "osm_source": "2026-11-20" if way in recent else "2026-07-15",
               "osm_levels": tags.get("building:levels", ""),
               "scene_group": "district" if way in district else "Vaidya context" if way in context_sites
               else "footprint infill" if way in infill else "profile" if str(way) in profile else "unregistered",
               "osm_area_m2": round(polygon.area, 1), "playable_overlap_m2": round(overlap, 1),
               "game_x": round(polygon.centroid.x, 2), "game_z": round(polygon.centroid.y, 2),
               "visible_wall_match": architecture, "collision_wall_match": collision,
               "visible_median_distance_m": visual_median, "collision_median_distance_m": collision_median,
               "registered_mesh_clips": len(omitted[way]),
               "raised_surface_coverage": roof_coverage(polygon, roofs),
               "placement_review": "strong wall alignment" if architecture >= 0.8 and collision >= 0.8
               else "spot check irregular walls" if max(architecture, collision) >= 0.60
               else "inspect shape or missing shell"}
        row.update(overlap_match(polygon, alternate))
        row.update({"independent_" + key.removeprefix("reference_"): value
                    for key, value in overlap_match(polygon, independent).items()})
        records.append(row)

    args.output.mkdir(exist_ok=True, parents=True)
    fields = list(dict.fromkeys(key for row in records for key in row))
    with (args.output / "footprints.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)
    summary = {"map_sha256": manifest["asset_sha256"], "mapped_shells_intersecting_playable": len(records),
               "wall_alignment_m": FIT_M, "maximum_wall_search_m": RADIUS_M,
               "placement_review": Counter(row["placement_review"] for row in records),
               "scene_groups": Counter(row["scene_group"] for row in records),
               "reference_comparison": Counter(row.get("reference_status", "no external layer") for row in records),
               "reference_sources": Counter(row.get("reference_primary_dataset", "") for row in records),
               "independent_reference_comparison": Counter(row.get("independent_status", "no external layer") for row in records),
               "limits": ["Sections compare wall-edge evidence, not individual mesh IDs deleted by tile batching.",
                          "Roof overhangs, setbacks, closed shutters, level changes, and adjoining walls can affect the result.",
                          "Footprint comparison cannot verify façade, height, entrances, or interior access."]}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
