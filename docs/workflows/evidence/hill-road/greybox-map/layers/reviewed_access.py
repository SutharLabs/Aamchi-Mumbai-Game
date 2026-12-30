"""Reviewed access anchors shared by the area exporter and staging check."""

import json
from math import atan2, degrees, dist
from pathlib import Path

from chapel_junction_lane_houses import ARCH_HOUSE, front_frame
from chapel_timber_site import DOOR_PANEL_OFFSET, DOOR_STATION, DOOR_WIDTH, FRONT_INWARD, PORCH_DEPTH, WAY_ID, point_xz
from scarlett_heritage import gate_anchor

VERONICAS_WAY = "1019698315"
BANKS = Path(__file__).resolve().parents[6] / "prototype/world/areas/ranwar_v1/bank-frontages.json"
CLOSED_INFERRED = {("545339676", 136.55, -472.11), ("255362057", -23.07, 51.21)}
CHAPEL_WINDOW_PARCEL = "913464144"
CHAPEL_WINDOW_DOOR = f"ranwar_entry_{CHAPEL_WINDOW_PARCEL}"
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


def without_chapel_window_access(points):
    """The photographed frontage has a barred window at this inferred entrance."""
    result = [point for point in points if (point["owner"], point.get("entrance"), point["kind"])
              != (CHAPEL_WINDOW_PARCEL, "main", "building_door")]
    if len(result) != len(points) - 1:
        raise ValueError("Expected one inherited access anchor at the Chapel Road window.")
    return result


def with_chapel_market_return(points, anchor):
    indexes = [i for i, point in enumerate(points) if point["owner"] == "636625088" and point.get("entrance") == "side"]
    if len(indexes) != 1 or set(anchor) != {"x", "z", "heading_deg"}:
        raise ValueError("Expected one relocated Chapel market entrance anchor.")
    index = indexes[0]
    result = points.copy()
    result[index] = dict(points[index], **anchor)
    return result


def with_scarlett_gate(points):
    result = points.copy()
    indexes = [i for i, point in enumerate(result) if point["owner"] == str(WAY_ID)]
    if len(indexes) != 1:
        raise ValueError("Expected one Chapel Road access anchor on the Scarlett Heritage parcel.")
    index = indexes[0]
    result[index] = dict(result[index], **gate_anchor())
    return result


def with_relocated_annie_villa(points):
    owner = "913464153"
    matches = [i for i, point in enumerate(points)
               if point["owner"] == owner and point.get("entrance") == "main"]
    if len(matches) != 1:
        raise ValueError("Expected one inherited Annie Villa entrance.")
    origin, tangent, outward = front_frame(ARCH_HOUSE)
    station = ARCH_HOUSE.width / 2 - .38
    x, z = (round(value + along * station, 3) for value, along in zip(origin, tangent, strict=True))
    heading = round(degrees(atan2(-outward[0], -outward[1])) % 360, 2)
    result = points.copy()
    index, = matches
    result[index] = dict(result[index], x=x, z=z, heading_deg=heading)
    return result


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
