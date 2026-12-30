"""Shaped lettering transcribed from the two Cell City corner views.

Regenerate with the dependencies listed in ranwar_east_retail_signs.py.
"""

from functools import lru_cache
import json
from pathlib import Path

from ranwar_east_retail_signs import WEIGHT, write_outline


LABELS = {
    "bakery": "ला’ब्राको",
    "cell_city": "सेल सिटी",
    "samsung": "सॅमसंग",
    "xiaomi": "शाओमी",
    "utsav": "उत्सव",
}
FACES = Path(__file__).with_suffix(".json")


@lru_cache(maxsize=1)
def signs():
    baked = json.loads(FACES.read_text(encoding="utf-8"))
    labels = {key: sign["nfc"] for key, sign in baked["signs"].items()}
    if (baked["language"], baked["weight"], labels) != ("mr", WEIGHT, LABELS):
        raise ValueError("Regenerate the St. Peter’s Road corner sign outlines")
    return baked["signs"]


def write_corner_label(frame, ink, key, center, bottom, depth, width, height):
    write_outline(frame, ink, signs()[key], center, bottom, depth, width, height)


if __name__ == "__main__":
    from ranwar_east_retail_signs import bake

    bake(LABELS, FACES, WEIGHT)
