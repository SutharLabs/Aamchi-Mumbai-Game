"""Readable Devanagari from the St. Peter’s Road market photographs."""

from functools import lru_cache
import json
from pathlib import Path

from ranwar_east_retail_signs import WEIGHT, write_outline


LABELS = {
    "meraki": "मेराकी",
    "nagori": "नागोरी टी सेंटर",
    "pork": "वांद्रा पोर्क",
    "market": "मार्केट",
}
OUTLINES = Path(__file__).with_suffix(".json")


@lru_cache(maxsize=1)
def signs():
    data = json.loads(OUTLINES.read_text(encoding="utf-8"))
    labels = {key: value["nfc"] for key, value in data["signs"].items()}
    if (data["language"], data["weight"], labels) != ("mr", WEIGHT, LABELS):
        raise ValueError("Regenerate the St. Peter’s Road market lettering")
    return data["signs"]


def write_market_label(frame, bucket, key, center, bottom, depth, width, height):
    write_outline(frame, bucket, signs()[key], center, bottom, depth, width, height)


if __name__ == "__main__":
    from ranwar_east_retail_signs import bake

    bake(LABELS, OUTLINES, WEIGHT)
