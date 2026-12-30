"""Bougainvillea spilling over the boundary behind the reusable BEST stop."""

from math import cos, pi, sin
from random import Random


def build(collection, scene, keep_out):
    from L2_facades import Bucket, M

    palette = (
        ('leaf_shadow', (0.105, 0.16, 0.07)), ('leaf_light', (0.22, 0.29, 0.10)),
        ('bract_dark', (0.46, 0.10, 0.22)), ('bract_pink', (0.64, 0.18, 0.34)),
        ('bract_light', (0.75, 0.31, 0.43)),
    )
    buckets = [Bucket(name, M(f'hill_market_bougainvillea_{name}', color, 0.90)) for name, color in palette]
    rng = Random(3719)

    def blade(bucket, x, z, height, radius, angle):
        dx, dz = radius * cos(angle), radius * sin(angle)
        width = rng.uniform(0.44, 0.59)
        points = [(x - dx, -z - dz, height - radius * 0.21),
                  (x + dz * width, -z - dx * width, height),
                  (x + dx, -z + dz, height + radius * 0.36),
                  (x - dz * width, -z + dx * width, height - radius * 0.11)]
        bucket.face(points, (0.0, 0.0, 1.0))

    for offset, centre_height in ((-1.8, 3.05), (-0.85, 3.65), (0.05, 4.05), (1.0, 3.75), (1.95, 3.29)):
        for _ in range(120):
            twist = rng.uniform(0.0, 2.0 * pi)
            spread = rng.uniform(0.15, 1.0)
            z = -484.75 + offset + 1.18 * spread * cos(twist)
            x = -20.80 + 1.52 * spread * sin(twist)
            height = centre_height + rng.uniform(-0.65, 0.75)
            blade(buckets[rng.randrange(2)], x, z, height, rng.uniform(0.07, 0.18), rng.uniform(0.0, 2.0 * pi))
            if rng.random() < 0.68:
                for petal in range(3):
                    angle = twist + petal * (2.0 * pi / 3.0)
                    blade(buckets[rng.randrange(2, 5)], x + 0.07 * cos(angle), z + 0.07 * sin(angle),
                          height + 0.04, rng.uniform(0.035, 0.077), angle)

    for (name, _), bucket in zip(palette, buckets, strict=True):
        obj = bucket.build(collection)
        obj.name = f'V1_HillMarketBougainvillea_{name}'
        obj['bandra_section'] = 'vegetation'
        yield obj
