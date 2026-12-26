"""Reviewed access anchors shared by the area exporter and staging check."""

import json
from math import atan2, degrees, dist
from pathlib import Path

from chapel_timber_site import DOOR_PANEL_OFFSET, DOOR_STATION, DOOR_WIDTH, FRONT_INWARD, PORCH_DEPTH, WAY_ID, point_xz

VERONICAS_WAY = "1019698315"
BANKS = Path(__file__).resolve().parents[6] / "prototype/world/areas/ranwar_v1/bank-frontages.json"
CLOSED_INFERRED = {("545339676", 136.55, -472.11), ("255362057", -23.07, 51.21)}
# The rebuilt Sham's Palace and Carmel elevations replaced their generic stair
# doors. The school compound has its own separately surveyed gate anchors.
REBUILT_SHOP_STAIRS = {"255362038", "255362148"}
# Shared with the facade and its carved leaves so the anchor follows the built doorway.
SHAMS_PALACE_FOOTPRINT = ((-15.843, 11.707), (-20.321, 34.133), (-56.765, 26.858), (-52.287, 4.432))
WANTON_DOOR_CENTER = 4.37
WANTON_DOOR_WIDTH = 1.58
WANTON_DOOR_DEPTH = -0.41
FERNS_SHOPS = (
    ("nostalgia", -22.734, 52.607, 1.30),
    ("yacht", -25.327, 60.603, 1.27),
)


def with_reviewed_shop_access(points):
    bakery = [point for point in points if point["owner"] == VERONICAS_WAY]
    if len(bakery) != 2 or {point["entrance"] for point in bakery} != {"main", "side"}:
        raise ValueError("Unexpected inherited entrance anchors at Veronica's.")
    verified = dict(next(point for point in bakery if point["entrance"] == "main"),
                    x=69.07, z=-71.57, heading_deg=82.0, width=1.18)
    result = [verified if point == bakery[0] else point for point in points
              if point != bakery[1] and (point["owner"], point["x"], point["z"]) not in CLOSED_INFERRED
              and (point["kind"] != "shop_stair_door" or point["owner"] not in REBUILT_SHOP_STAIRS)]
    chapel = next(i for i, point in enumerate(result) if point["owner"] == str(WAY_ID))
    x, z = point_xz(DOOR_STATION, PORCH_DEPTH - DOOR_PANEL_OFFSET)
    heading = degrees(atan2(*FRONT_INWARD)) % 360.0
    result[chapel] = dict(result[chapel], x=round(x, 3), z=round(z, 3), heading_deg=round(heading, 2),
                          width=DOOR_WIDTH, kind="building_door")
    start, end = SHAMS_PALACE_FOOTPRINT[:2]
    length = dist(start, end)
    tx, tz = ((b - a) / length for a, b in zip(start, end))
    x = start[0] + WANTON_DOOR_CENTER * tx + WANTON_DOOR_DEPTH * tz
    z = start[1] + WANTON_DOOR_CENTER * tz - WANTON_DOOR_DEPTH * tx
    heading = degrees(atan2(-tz, tx)) % 360.0
    result.append(dict(x=round(x, 3), z=round(z, 3), heading_deg=round(heading, 2), width=WANTON_DOOR_WIDTH,
                       kind="public_shop_door", owner="255362038", layer=2, entrance="wanton-house"))
    for name, x, z, width in FERNS_SHOPS:
        result.append(dict(x=x, z=z, heading_deg=252.78, width=width, kind="public_shop_door",
                           owner="255362057", layer=2, entrance=name))
    for site in json.loads(BANKS.read_text(encoding="utf-8"))["branches"]:
        x, z = site["xz"]
        nx, nz = site["normal"]
        heading = degrees(atan2(-nx, -nz)) % 360.0
        result.append(dict(x=x, z=z, heading_deg=round(heading, 2), width=site["width"],
                           kind="scheduled_bank_door", owner=str(site["way"]), layer=2, entrance=site["id"]))
    return result
