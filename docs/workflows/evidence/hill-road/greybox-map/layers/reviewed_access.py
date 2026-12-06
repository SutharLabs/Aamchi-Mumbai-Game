"""Reviewed access anchors shared by the area exporter and staging check."""

import json
from math import atan2, degrees
from pathlib import Path


VERONICAS_WAY = "1019698315"
BANKS = Path(__file__).resolve().parents[6] / "prototype/world/areas/ranwar_v1/bank-frontages.json"
CLOSED_INFERRED = {("545339676", 136.55, -472.11), ("255362057", -23.07, 51.21)}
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
              if point != bakery[1] and (point["owner"], point["x"], point["z"]) not in CLOSED_INFERRED]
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
