"""Ground-floor Wanton House restaurant at Sham's Palace, 98 Hill Road."""

from L2_facades import Frame
from wanton_house_exterior import DOOR_CENTER, FRONT_OPENING, OPENING_HEIGHT, SIDE_OPENING, build as build_exterior
from wanton_house_interior import build as build_interior


def build(collection, frontage, east, boundary, way_id, *, address_frame=None):
    # Keep the existing dining layout and align its aisle axis with the narrower storefront.
    shift = DOOR_CENTER - 6.10
    x, neg_z, _ = frontage.p(shift, 0.0, 0.0)
    dining = Frame((x, -neg_z), frontage.t, frontage.n)
    limits = (FRONT_OPENING[0] - shift, FRONT_OPENING[1] - shift)
    return (build_exterior(collection, frontage, east, boundary, way_id, address_frame=address_frame)
            + build_interior(collection, dining, way_id, limits))
