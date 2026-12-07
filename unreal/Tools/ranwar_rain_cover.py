"""Bake rain cover from low roofs, awnings and shelters in the authored Ranwar tile GLB."""

import json
import math
import struct
import zlib


COVER_MATERIALS = frozenset({
    "mat_L2_roof_clay",
    "mat_L2_roof_concrete",
    "mat_L2_roof_corrugated_brown",
    "mat_L2_bandra_Galaxy_Folded_Window_Awning",
    "mat_L2_bandra_Hill_Shelter_Deep_Green",
    "mat_L2_royal_manor_shade",
    "mat_L2_shams_drive_roof",
    "mat_L2_vaidya_context_Marian_Sheet_Roof",
    "mat_L2_wanton_entry_canvas_red",
    "mat_L2_wanton_entry_canvas_gold",
    "mat_L2_wanton_entry_cover_red",
    "mat_L2_wanton_entry_cover_gold",
})


def read_tiles(stream, size):
    magic, version, total, length, kind = struct.unpack("<4sIII4s", stream.read(20))
    if (magic, version, total, kind) != (b"glTF", 2, size, b"JSON") or not 0 < length <= 8 * 1024 * 1024:
        raise ValueError("The Ranwar rain mask requires a bounded Ranwar v1 GLB.")
    model = json.loads(stream.read(length))
    length, kind = struct.unpack("<I4s", stream.read(8))
    start = stream.tell()
    if kind != b"BIN\0" or start + length != total:
        raise ValueError("The Ranwar rain mask requires one complete binary GLB buffer.")
    return model, start, length


def read_accessor(stream, model, bin_start, bin_size, index, formats):
    accessor = model["accessors"][index]
    view = model["bufferViews"][accessor["bufferView"]]
    fmt = struct.Struct(formats.get((accessor["type"], accessor["componentType"]), "<"))
    count = accessor["count"]
    byte_offset = accessor.get("byteOffset", 0)
    view_offset = view.get("byteOffset", 0)
    length = count * fmt.size
    if (not fmt.size or not 0 < count <= 250_000 or view["buffer"] != 0 or "sparse" in accessor
            or view.get("byteStride", fmt.size) != fmt.size
            or not 0 <= byte_offset <= view["byteLength"] - length
            or not 0 <= view_offset + byte_offset <= bin_size - length):
        raise ValueError("Unsupported Ranwar rain-cover mesh accessor.")
    stream.seek(bin_start + view_offset + byte_offset)
    return list(fmt.iter_unpack(stream.read(length)))


def low_cover_triangles(stream, model, bin_start, bin_size):
    names = [material["name"] for material in model["materials"]]
    for node in model["nodes"]:
        if node["extras"]["section"] not in {"architecture", "near", "props"}:
            continue
        ox, oy, oz = node["translation"]
        for primitive in model["meshes"][node["mesh"]]["primitives"]:
            if "material" not in primitive or names[primitive["material"]] not in COVER_MATERIALS:
                continue
            pos_index = primitive["attributes"]["POSITION"]
            accessor = model["accessors"][pos_index]
            if accessor["min"][1] + oy > 6.20 or accessor["max"][1] + oy < 1.85:
                continue
            vertices = read_accessor(stream, model, bin_start, bin_size, pos_index, {("VEC3", 5126): "<fff"})
            indices = read_accessor(stream, model, bin_start, bin_size, primitive["indices"],
                                    {("SCALAR", 5123): "<H", ("SCALAR", 5125): "<I"})
            for a, b, c in zip(indices[::3], indices[1::3], indices[2::3], strict=True):
                points = tuple(vertices[index] for index, in (a, b, c))
                if not all(1.85 <= y + oy <= 6.20 for _, y, _ in points):
                    continue
                (x0, _, z0), (x1, _, z1), (x2, _, z2) = points
                projected_area = abs((x1 - x0) * (z2 - z0) - (x2 - x0) * (z1 - z0))
                if projected_area > 0.0004:
                    yield names[primitive["material"]], tuple((x + ox, z + oz) for x, _, z in points)


def rasterize(raster, width, height, points):
    # Pixel-center scan conversion. Shared triangle edges agree without dilation into the street.
    row_min = max(0, math.ceil(min(y for _, y in points) - 0.5))
    row_max = min(height, math.ceil(max(y for _, y in points) - 0.5))
    edges = tuple(zip(points, (*points[1:], points[0]), strict=True))
    for row in range(row_min, row_max):
        y = row + 0.5
        crosses = [x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                   for (x0, y0), (x1, y1) in edges if min(y0, y1) <= y < max(y0, y1)]
        if len(crosses) != 2:
            continue
        left = max(0, math.ceil(min(crosses) - 0.5))
        right = min(width, math.ceil(max(crosses) - 0.5))
        if left < right:
            offset = row * width
            raster[offset + left:offset + right] = b"\xff" * (right - left)


def bake_cover(source, output):
    with source.open("rb") as stream:
        model, bin_start, bin_size = read_tiles(stream, source.stat().st_size)
        triangles = list(low_cover_triangles(stream, model, bin_start, bin_size))
    if not triangles:
        raise ValueError("No low rain covers were found in the Ranwar tile model.")
    points = [point for _, triangle in triangles for point in triangle]
    bounds = tuple(
        value for axis in (0, 1)
        for value in (math.floor(min(point[axis] for point in points)) - 1,
                      math.ceil(max(point[axis] for point in points)) + 1)
    )
    xmin, xmax, zmin, zmax = bounds
    # Fit the known cover footprint in one power-of-two mask at roughly 50 cm or better,
    # with a transparent pixel border that keeps uncovered world coordinates dry-free.
    width, height = (min(2048, 1 << math.ceil(math.log2(2 * span)))
                     for span in (xmax - xmin, zmax - zmin))
    raster = bytearray(width * height)
    for _, triangle in triangles:
        rasterize(raster, width, height, tuple(((x - xmin) * width / (xmax - xmin),
                                               (z - zmin) * height / (zmax - zmin)) for x, z in triangle))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\0" + raster[offset:offset + width] for offset in range(0, len(raster), width))
    output.write_bytes(b"\x89PNG\r\n\x1a\n"
                       + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress(rows))
                       + chunk(b"IEND", b""))
    return model["materials"], bounds, (width, height, len(triangles), raster.count(255))
