"""Plan line traced from the Waroda player-camera markup."""

import math


# Back-projecting the long red stroke onto the raised curb gives this local axis.
AXIS_ORIGIN = (157.820, -465.756)
AXIS_BEARING = math.radians(4.12)
WARODA_ALONG = (math.sin(AXIS_BEARING), math.cos(AXIS_BEARING))
WARODA_OUT = (-WARODA_ALONG[1], WARODA_ALONG[0])
CURB_END_Z = -464.68
SHOP_APRON = .25


def curb_edge_at(z):
    x, origin_z = AXIS_ORIGIN
    return (x + (z - origin_z) * math.tan(AXIS_BEARING), z)


# The small step leaves the tile path and shop apron as distinct surfaces. Their
# street-side arrises and the extended tangent share the same plan alignment.
JUICE_APRON_START = curb_edge_at(CURB_END_Z + .04)
JUICE_START = tuple(edge - SHOP_APRON * normal
                    for edge, normal in zip(JUICE_APRON_START, WARODA_OUT, strict=True))
