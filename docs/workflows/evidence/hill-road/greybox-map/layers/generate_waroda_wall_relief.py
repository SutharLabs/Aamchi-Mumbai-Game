"""Generate tangent-space normals and packed roughness for the Waroda finishes."""

from math import sqrt
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

from waroda_junction_wall_finishes import FINISHES, relief_filenames


TEXTURES = Path(__file__).resolve().parent / "tex"


def blurred_periodic(surface, radius):
    width, height = surface.size
    pad = 24
    tiled = Image.new("L", (width + 2 * pad, height + 2 * pad))
    for y in (-1, 0, 1):
        for x in (-1, 0, 1):
            tiled.paste(surface, (pad + x * width, pad + y * height))
    return tiled.filter(ImageFilter.GaussianBlur(radius)).crop((pad, pad, pad + width, pad + height))


def material_response(name):
    if "scarlet" in name or "glazed" in name:
        return 0.45, 0.60, 0.13
    if any(term in name for term in ("steel", "shutter", "sheet", "iron", "rust", "blue_")):
        return 0.95, 0.75, 0.16
    if any(term in name for term in ("canvas", "cloth", "tarp")):
        return 0.30, 0.84, 0.08
    return 1.55, 0.90, 0.08


def make_relief(filename):
    with Image.open(TEXTURES / filename) as source:
        tonal = ImageOps.grayscale(source).resize((512, 512), Image.Resampling.LANCZOS)
    width, height = tonal.size
    original = tonal.tobytes()
    medium = blurred_periodic(tonal, 1.8).tobytes()
    broad = blurred_periodic(tonal, 8.0).tobytes()
    strength, rough, range_ = material_response(filename)
    # Reject broad lighting and damp stains when deriving physical relief.
    heights = [(a - b + 0.36 * (b - c)) * strength / 40.0
               for a, b, c in zip(original, medium, broad)]
    normals = bytearray()
    roughness = bytearray()
    for y in range(height):
        row = y * width
        above = ((y - 1) % height) * width
        below = ((y + 1) % height) * width
        for x in range(width):
            nx = (heights[row + (x - 1) % width] - heights[row + (x + 1) % width]) * 0.5
            ny = (heights[below + x] - heights[above + x]) * 0.5
            unit = 1.0 / sqrt(1.0 + nx * nx + ny * ny)
            normals.extend(round(127.5 * (1.0 + v * unit)) for v in (nx, ny, 1.0))
            detail = abs(original[row + x] - medium[row + x]) / 15.0
            rough_value = min(0.99, max(.18, rough + range_ * (min(1.0, detail) - .28)))
            roughness.extend((255, round(255 * rough_value), 255))
    normal_name, roughness_name = relief_filenames(filename)
    Image.frombytes("RGB", (width, height), bytes(normals)).save(TEXTURES / normal_name)
    # glTF samples roughness from green and metallic from blue.
    Image.frombytes("RGB", (width, height), bytes(roughness)).save(TEXTURES / roughness_name)


if __name__ == "__main__":
    for filename in sorted({filename for filename, _ in FINISHES.values()}):
        make_relief(filename)
