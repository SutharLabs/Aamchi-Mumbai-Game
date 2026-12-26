"""Original paint for the five reviewed Ranwar building façades.

Palette and wear placement follow the dated views in ranwar_footprint_infill.json.
The masks below are painted from scratch. No reference photograph, branding,
perspective shadow, or signage is baked into the game textures.

Run with --bake to regenerate the tracked RGB textures using NumPy and Pillow.
Blender only needs the exported PNGs and the existing common material helper.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple


class Brush(NamedTuple):
    x: float
    y: float
    width: float
    height: float
    angle: float
    opacity: float
    pigment: str


@dataclass(frozen=True)
class PaintTile:
    base: str
    pigments: dict[str, str]
    marks: tuple[Brush, ...]
    ribs: int = 0


TILES = {
    "mariam_concrete": PaintTile("aea89a", {"runoff": "635e52", "mortar": "d2cabb", "redust": "8c7665"}, (
        Brush(.17, .25, .046, .26, -5, .27, "runoff"),
        Brush(.204, .41, .019, .18, -7, .28, "runoff"),
        Brush(.53, .22, .12, .11, 20, .33, "mortar"),
        Brush(.69, .58, .098, .068, -14, .26, "mortar"),
        Brush(.78, .42, .041, .23, 11, .24, "runoff"),
        Brush(.36, .83, .11, .064, 9, .26, "redust"),
        Brush(.89, .87, .13, .045, -10, .26, "redust"),
        Brush(.048, .62, .048, .034, -15, .24, "mortar"),
    )),
    "andrews_grid": PaintTile("bdb6a5", {"settled": "575c50", "skirt": "817b6a", "repair": "d9d0bc"}, (
        Brush(.13, .21, .032, .215, -5, .55, "settled"),
        Brush(.166, .31, .018, .20, -4, .43, "settled"),
        Brush(.49, .11, .075, .049, -7, .48, "skirt"),
        Brush(.55, .25, .052, .17, 2, .33, "settled"),
        Brush(.609, .31, .022, .18, 5, .34, "settled"),
        Brush(.78, .59, .12, .054, 7, .35, "repair"),
        Brush(.28, .66, .048, .065, 15, .33, "repair"),
        Brush(.94, .76, .059, .17, -8, .29, "skirt"),
    )),
    "andrews_eave": PaintTile("c6bdab", {"biogrowth": "5b6254", "runoff": "716b5b", "chalk": "dad2bf"}, (
        Brush(.05, .32, .045, .34, 1, .57, "biogrowth"),
        Brush(.11, .43, .031, .318, -6, .48, "runoff"),
        Brush(.18, .31, .022, .18, 5, .45, "biogrowth"),
        Brush(.42, .28, .056, .27, 5, .59, "runoff"),
        Brush(.47, .44, .014, .235, -5, .48, "biogrowth"),
        Brush(.68, .22, .09, .23, 6, .45, "runoff"),
        Brush(.72, .40, .033, .28, 2, .51, "biogrowth"),
        Brush(.88, .78, .12, .067, 6, .41, "chalk"),
    )),
    "manuel_limewash": PaintTile("c6c3b5", {"lime": "e1dacf", "damp": "7d8071", "plaster": "aa9d87"}, (
        Brush(.11, .16, .12, .078, 19, .35, "lime"),
        Brush(.34, .32, .05, .29, -4, .27, "damp"),
        Brush(.405, .45, .018, .17, 4, .35, "damp"),
        Brush(.72, .58, .145, .10, -10, .28, "lime"),
        Brush(.14, .78, .135, .046, 12, .24, "plaster"),
        Brush(.53, .91, .12, .059, -11, .30, "plaster"),
        Brush(.96, .72, .048, .20, -3, .25, "damp"),
    )),
    "manuel_court": PaintTile("a45d4e", {"worn": "b97d64", "edge": "70483f", "scuff": "bd9781"}, (
        Brush(.24, .22, .18, .10, 25, .31, "worn"),
        Brush(.83, .51, .13, .065, -13, .29, "worn"),
        Brush(.33, .76, .115, .052, 28, .18, "edge"),
        Brush(.79, .76, .12, .15, -18, .24, "edge"),
        Brush(.10, .61, .084, .028, 11, .19, "scuff"),
        Brush(.509, .4, .055, .034, -9, .16, "scuff"),
    )),
    "college_plaster": PaintTile("d0c9b9", {"wash": "e2dacb", "runoff": "8b8473", "primer": "b6aa91"}, (
        Brush(.12, .25, .025, .16, -3, .25, "runoff"),
        Brush(.17, .36, .016, .12, 4, .21, "runoff"),
        Brush(.47, .24, .14, .09, 9, .30, "wash"),
        Brush(.67, .54, .09, .032, -7, .25, "primer"),
        Brush(.74, .34, .035, .195, 6, .24, "runoff"),
        Brush(.33, .82, .09, .044, 14, .28, "wash"),
        Brush(.87, .9, .074, .09, -4, .22, "primer"),
    )),
    "mehboob_render": PaintTile("c3baa7", {"dust": "a59983", "drip": "817d6b", "chalk": "ded3bd"}, (
        Brush(.07, .63, .07, .042, 12, .26, "chalk"),
        Brush(.19, .21, .029, .23, -7, .29, "drip"),
        Brush(.25, .33, .016, .17, 4, .31, "drip"),
        Brush(.412, .28, .16, .075, -6, .26, "chalk"),
        Brush(.662, .57, .073, .12, 19, .23, "dust"),
        Brush(.83, .37, .069, .21, 1, .23, "drip"),
        Brush(.51, .92, .18, .061, -5, .32, "dust"),
    )),
    "mehboob_galvanized": PaintTile("96989a", {"zinc": "b4b7b7", "dust": "807a72", "oxidation": "6c706f"}, (
        Brush(.21, .14, .12, .057, 5, .36, "zinc"),
        Brush(.53, .27, .22, .026, 4, .30, "dust"),
        Brush(.24, .43, .18, .035, -5, .37, "oxidation"),
        Brush(.75, .64, .19, .05, 2, .27, "zinc"),
        Brush(.4, .78, .17, .054, -2, .30, "dust"),
        Brush(.83, .88, .16, .026, 6, .32, "oxidation"),
    ), ribs=13),
    "bazar_cream": PaintTile("d9c79e", {"moss": "787b54", "powder": "ebe0b6", "earth": "9d785f"}, (
        Brush(.15, .24, .09, .18, 20, .48, "moss"),
        Brush(.22, .30, .056, .162, -25, .47, "moss"),
        Brush(.31, .20, .034, .145, 8, .44, "moss"),
        Brush(.71, .57, .143, .06, -13, .42, "powder"),
        Brush(.80, .45, .059, .126, -11, .35, "moss"),
        Brush(.06, .81, .088, .054, 12, .31, "earth"),
        Brush(.47, .87, .16, .047, -9, .33, "earth"),
    )),
    "noor_manzil_plaster": PaintTile("dfd0a7", {"rain": "a89b77", "lime": "f2e4c6", "rust": "996b55"}, (
        Brush(.19, .19, .030, .24, -4, .29, "rain"),
        Brush(.31, .29, .074, .092, -14, .25, "lime"),
        Brush(.56, .40, .046, .27, 11, .38, "rust"),
        Brush(.70, .56, .14, .057, -6, .34, "lime"),
        Brush(.91, .77, .080, .052, 8, .26, "rain"),
    )),
}


def _rgb(hex_triplet):
    return tuple(int(hex_triplet[start:start + 2], 16) / 255 for start in (0, 2, 4))


def _filename(name):
    return f"district_painted_{name}.png"


def _texture_material(name, roughness, normal_strength=.24):
    from common import pbr

    return pbr(f"L2_district_paint_{name}", (1.0, 1.0, 1.0), roughness, tex=_filename(name),
               normal="plaster_normal.png", normal_strength=normal_strength)


def _solid_material(name, color, roughness, metallic=0.0):
    from common import pbr

    return pbr(f"L2_district_paint_{name}", _rgb(color), roughness, metal=metallic)


def facade_paint_materials(way: int):
    """Return only the material channels with a referenced finish for this way."""
    if way == 360330478:
        return {
            "body": _texture_material("mariam_concrete", .91),
            "trim": _solid_material("mariam_slab_rims", "d2cbbd", .89),
            "iron": _solid_material("mariam_enclosure_grilles", "3e3730", .68, .52),
        }
    if way == 360461621:
        return {
            "body": _texture_material("andrews_grid", .89),
            "trim": _texture_material("andrews_eave", .91, .20),
            "glass": _solid_material("andrews_dark_bronze_glazing", "3b3b37", .27),
        }
    if way == 255362201:
        return {
            "body": _texture_material("manuel_limewash", .95),
            "trim": _solid_material("manuel_cement_edges", "d5cec0", .91),
            "accent": _solid_material("manuel_recess_edges", "b3ad9e", .90),
            "roof": _texture_material("manuel_court", .90, .15),
        }
    if way == 358887785:
        return {
            "body": _texture_material("college_plaster", .90),
            "trim": _solid_material("college_light_bands", "dcd5c6", .88),
            "glass": _solid_material("college_dark_windows", "41443d", .26),
        }
    if way == 255363758:
        from common import pbr

        return {
            "body": _texture_material("mehboob_render", .91),
            "roof": pbr("L2_district_paint_mehboob_galvanized", (1.0, 1.0, 1.0), .73,
                        metal=.32, tex=_filename("mehboob_galvanized")),
        }
    return {}


def bazar_frontage_material(way):
    """Use the corresponding wall finish seen from the 215 Bazar Road camera."""
    tiles = {792086687: "bazar_cream", 792086694: "noor_manzil_plaster"}
    return _texture_material(tiles[way], .93)


def _mineral_pattern(np, x, y, random, columns, rows):
    control = random.random((rows, columns), dtype=np.float32)
    u, v = x * columns, y * rows
    i, j = u.astype(np.int32), v.astype(np.int32)
    du, dv = u - i, v - j
    du, dv = du * du * (3 - 2 * du), dv * dv * (3 - 2 * dv)
    right, below = (i + 1) % columns, (j + 1) % rows
    top = control[j, i] * (1 - du) + control[j, right] * du
    bottom = control[below, i] * (1 - du) + control[below, right] * du
    return np.float32(top * (1 - dv) + bottom * dv - .5)


def _paint_tile(tile, size=384):
    import math

    import numpy as np

    t = (np.arange(size, dtype=np.float32) + .5) / size
    x, y = np.meshgrid(t, t)
    angle = 2 * math.pi
    random = np.random.default_rng(int(tile.base, 16))
    tooth = _mineral_pattern(np, x, y, random, 155, 133) * .029
    wash = _mineral_pattern(np, x, y, random, 8, 9) * .043
    fibers = _mineral_pattern(np, x, y, random, 116, 14) * 1.65
    ragged = _mineral_pattern(np, x, y, random, 43, 35) * .24
    color = np.array(_rgb(tile.base), dtype=np.float32) + (tooth + wash)[..., None]
    if tile.ribs:
        wave = angle * tile.ribs * y
        color += (np.cos(wave) * .026 + np.cos(2 * wave + .5) * .009)[..., None]
    for mark in tile.marks:
        dx = (x - mark.x + .5) % 1 - .5
        dy = (y - mark.y + .5) % 1 - .5
        a = math.radians(mark.angle)
        u = (dx * math.cos(a) + dy * math.sin(a)) / mark.width
        v = (dy * math.cos(a) - dx * math.sin(a)) / mark.height
        if mark.height > 2.1 * mark.width:
            u = u / np.clip(1 - v * .30, .54, 1.44)
        brush_edge = np.sqrt(u * u + v * v) + ragged
        opacity = np.clip((1.05 - brush_edge) / .60, 0, 1)
        opacity *= opacity * (1 + fibers * .13) * mark.opacity
        pigment = np.array(_rgb(tile.pigments[mark.pigment]), dtype=np.float32)
        color += (pigment - color) * opacity[..., None]
    return np.rint(np.clip(color, 0, 1) * 255).astype(np.uint8)


def _bake():
    from PIL import Image

    texture_dir = Path(__file__).with_name("tex")
    for name, tile in TILES.items():
        destination = texture_dir / _filename(name)
        Image.fromarray(_paint_tile(tile)).save(destination, optimize=True)
        print(f"{destination.name}: {destination.stat().st_size} bytes")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bake", required=True, action="store_true", help="Regenerate the authored textures.")
    parser.parse_args()
    _bake()
