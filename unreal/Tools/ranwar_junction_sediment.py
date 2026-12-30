"""Ground-only dust deposits mapped from the Chapel and Waroda junction views."""

import math


# Each stroke is a line along a photographed accumulation zone. The endpoints,
# half-widths and density are authored in Ranwar game metres. Traffic sweeps the
# middle of the carriageway, so the largest deposits trace its edges and corners.
SEDIMENT_STROKES = (
    ((139.80, -472.97), (149.07, -473.87), 0.65, 236),  # Pharmacy steps and door apron.
    ((144.07, -473.11), (150.79, -475.08), 0.33, 245),  # Runoff toward St Peter's.
    ((149.12, -472.31), (148.08, -466.30), 0.95, 254),  # Tree-wall and stalls on Waroda Road.
    ((148.08, -466.30), (148.05, -456.10), 0.73, 233),
    ((151.07, -471.42), (154.20, -475.25), 0.94, 204),  # Inside the fork beside the island.
    ((158.30, -473.52), (164.30, -467.30), 0.49, 230),  # Caterers' apron and Chapel approach.
    ((158.37, -476.28), (155.24, -483.21), 0.65, 240),  # Bazar shopfront shoulder.
    ((153.77, -478.10), (151.24, -486.88), 0.85, 242),  # Older surface at the blue fence.
    ((154.26, -478.16), (147.41, -475.83), 1.02, 168),  # Faint tracked-out dust at the join.
)


def add_junction_deposits(bounds, width, height, mask_rows):
    """Blend authored dirt into the generated world-space road-edge mask."""
    xmin, xmax, zmin, zmax = bounds
    dx, dz = (xmax - xmin) / width, (zmax - zmin) / height
    prepared = []
    for (sx, sz), (ex, ez), radius, strength in SEDIMENT_STROKES:
        vx, vz = ex - sx, ez - sz
        left = max(0, math.floor((min(sx, ex) - radius - xmin) / dx))
        right = min(width, math.ceil((max(sx, ex) + radius - xmin) / dx))
        low, high = min(sz, ez) - radius, max(sz, ez) + radius
        prepared.append((sx, sz, vx, vz, vx * vx + vz * vz, radius, strength, left, right, low, high))

    for j, scanline in enumerate(mask_rows):
        z = zmin + (j + 0.5) * dz
        row_strokes = [stroke for stroke in prepared if stroke[-2] <= z <= stroke[-1]]
        if not row_strokes:
            yield scanline
            continue
        pixels = bytearray(scanline)
        for sx, sz, vx, vz, span, radius, strength, left, right, _, _ in row_strokes:
            for i in range(left, right):
                x = xmin + (i + 0.5) * dx
                t = min(1.0, max(0.0, ((x - sx) * vx + (z - sz) * vz) / span))
                distance = math.hypot(x - (sx + t * vx), z - (sz + t * vz))
                edge = max(0.0, 1.0 - distance / radius)
                across_stroke = edge * edge * (3.0 - 2.0 * edge)
                breakup = 0.81 + 0.11 * math.sin(6.1 * x + 7.0 * z) + 0.08 * math.sin(4.8 * x - 2.9 * z)
                coverage = round(strength * across_stroke * breakup)
                pixels[i + 1] = max(pixels[i + 1], coverage)  # Byte zero is the PNG row filter.
        yield bytes(pixels)
