"""Generate the original Waroda junction albedos with Blender’s NumPy."""

from pathlib import Path
import struct
import zlib

import numpy as np


TEX = Path(__file__).resolve().parent / "tex"
SIZE = 512


def noise(generator, columns, rows):
    grid = generator.random((rows, columns))
    u = np.arange(SIZE) * columns / SIZE
    v = np.arange(SIZE) * rows / SIZE
    ix = u.astype(int)
    iy = v.astype(int)
    u -= ix
    v -= iy
    u = u * u * (3.0 - 2.0 * u)
    v = v * v * (3.0 - 2.0 * v)
    a = grid[iy[:, None], ix[None, :]] * (1.0 - u) + grid[iy[:, None], (ix + 1) % columns] * u
    b = grid[(iy + 1)[:, None] % rows, ix[None, :]] * (1.0 - u)
    b += grid[(iy + 1)[:, None] % rows, (ix + 1) % columns] * u
    return a * (1.0 - v[:, None]) + b * v[:, None]


def chunk(tag, payload):
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload))


def save(texture, pixels):
    rows = b"".join(b"\0" + row.tobytes() for row in pixels.clip(0, 255).astype(np.uint8))
    header = struct.pack(">2I5B", SIZE, SIZE, 8, 2, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9))
    (TEX / texture).write_bytes(data + chunk(b"IEND", b""))


def weathered(name, seed, paint, stain, spread, runs, worn, spalling=0.0, rust=0.0):
    rng = np.random.default_rng(seed)
    large = noise(rng, 5, 5)
    patch = noise(rng, 19, 17)
    pores = noise(rng, 135, 111)
    grain = rng.random((SIZE, SIZE)) - 0.5
    streaks = noise(rng, 43, 4) - 0.5
    if runs > 13:
        streaks = 0.6 * streaks + 0.4 * (noise(rng, 71, 3) - 0.5)
    coverage = np.clip((0.65 * large + 0.35 * patch - 0.49) * spread, 0.0, worn)
    pits = np.clip((.30 - pores) * 2.5, 0.0, .6)
    flaked = np.clip((noise(rng, 10, 9) + .2 * patch - .73) * 10.0, 0.0, 1.0)
    iron = np.clip((noise(rng, 29, 4) - .63) * 1.9, 0.0, .65) * noise(rng, 7, 7)
    values = (3.5 * grain + 10 * (pores - 0.5) + 18 * (patch - 0.5) + runs * streaks)[..., None]
    surface = np.asarray(paint) + coverage[..., None] * (np.asarray(stain) - paint) + values
    surface += spalling * ((flaked - pits)[..., None] * np.array((16.0, 14.0, 10.0)))
    amount = (rust * iron)[..., None]
    surface = surface * (1.0 - amount) + amount * np.array((126.0, 73.0, 45.0))
    save(name, surface)


def main():
    weathered("waroda_shop_limewash.png", 88611, (182, 168, 145), (109, 98, 76), 2.1, 19, .53, .55, .16)
    weathered("waroda_shop_worn_plaster.png", 88612, (155, 142, 122), (75, 74, 63), 3.0, 23, .80, 1.5, .25)
    weathered("waroda_shop_muted_brick.png", 88613, (159, 107, 85), (96, 88, 75), 1.8, 16, .53, .40, .15)
    weathered("waroda_shop_blue_sheet.png", 88614, (69, 116, 140), (120, 94, 73), 2.4, 36, .67, .36, .82)
    weathered("waroda_shop_canvas.png", 88615, (178, 175, 161), (97, 98, 84), 1.3, 23, .51, .03, .06)
    weathered("waroda_shop_jimme_scarlet.png", 88616, (199, 45, 35), (127, 43, 29), 1.1, 8, .30, .14, .08)
    weathered("waroda_shop_worn_cement.png", 88617, (159, 152, 136), (95, 89, 75), 2.7, 17, .65, 1.9, .20)
    weathered("waroda_shop_meraki_shutter.png", 88618, (49, 56, 49), (86, 69, 53), 2.1, 21, .70, .19, .52)
    weathered("waroda_shop_awning_steel.png", 88619, (103, 101, 89), (112, 78, 57), 2.3, 29, .70, .30, .77)
    weathered("waroda_bazar_sage_plaster.png", 88620, (132, 141, 113), (75, 79, 61), 2.0, 15, .52, 1.14, .13)
    weathered("waroda_bazar_salmon_trim.png", 88621, (154, 96, 78), (91, 73, 62), 1.8, 12, .47, .70, .21)
    weathered("waroda_bazar_pink_cement.png", 88622, (172, 151, 138), (107, 88, 77), 2.2, 24, .60, .91, .20)
    weathered("waroda_bazar_stained_cement.png", 88623, (156, 153, 136), (80, 81, 70), 2.9, 24, .71, 1.76, .22)
    weathered("waroda_island_old_limewash.png", 88624, (160, 160, 128), (88, 97, 72), 2.6, 24, .63, 1.15, .13)
    weathered("waroda_island_damp_stone.png", 88625, (129, 126, 112), (63, 65, 51), 2.8, 17, .74, 1.66, .10)
    weathered("waroda_island_worn_ochre.png", 88626, (181, 129, 55), (124, 77, 41), 2.1, 22, .59, .63, .32)
    weathered("waroda_island_green_wood.png", 88627, (63, 81, 56), (89, 70, 48), 2.2, 27, .57, .54, .18)
    weathered("waroda_island_enclosure_cement.png", 88628, (129, 120, 101), (82, 76, 64), 2.7, 22, .67, 2.05, .34)


if __name__ == "__main__":
    main()
