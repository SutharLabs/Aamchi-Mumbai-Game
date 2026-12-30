"""Shared map-frame placement for the archival Chapel Road residence."""

import math


WAY_ID = 357472050
FOOTPRINT = ((184.77, -401.50), (182.51, -410.22), (168.24, -406.02), (167.91, -399.26))
FRONT_LENGTH = math.dist(*FOOTPRINT[:2])
FRONT_TANGENT = tuple((b - a) / FRONT_LENGTH for a, b in zip(*FOOTPRINT[:2], strict=True))
FRONT_INWARD = FRONT_TANGENT[1], -FRONT_TANGENT[0]

# The frontage narrows slightly at the back of the porch.
PORCH_LEFT, PORCH_WIDTH, PORCH_DEPTH = 0.325, 8.60, 2.70
PORCH_RIGHT = PORCH_LEFT + PORCH_WIDTH
DOOR_STATION = PORCH_LEFT + 2.32
DOOR_WIDTH, DOOR_PANEL_OFFSET = 1.07, 0.062
ENTRY_STATION = PORCH_LEFT + 4.25
ENTRY_WIDTH, ENTRY_APPROACH, PLINTH = 1.16, 0.68, 0.34
GALLERY_HEIGHT, EAVE, RIDGE_HEIGHT = 3.40, 5.79, 7.10
TURN_STATION, TURN_LENGTH = PORCH_LEFT + 7.20, 1.22
# The tribunal's 830 ft² enclosed ground-floor figure gives a 12.48 m run
# when the covered porch is excluded and the mapped side taper is retained.
HISTORIC_DEPTH = 12.48


def _cut_side(front, back):
    reach = sum((b - a) * inward for a, b, inward in zip(front, back, FRONT_INWARD, strict=True))
    scale = HISTORIC_DEPTH / reach
    return tuple(a + (b - a) * scale for a, b in zip(front, back, strict=True))


SHELL_FOOTPRINT = (FOOTPRINT[0], FOOTPRINT[1], _cut_side(FOOTPRINT[1], FOOTPRINT[2]),
                   _cut_side(FOOTPRINT[0], FOOTPRINT[3]))


def point_xz(station, inward):
    """World XZ for a position relative to the left end of the mapped front."""
    return tuple(origin + station * along + inward * depth
                 for origin, along, depth in zip(FOOTPRINT[0], FRONT_TANGENT, FRONT_INWARD, strict=True))
