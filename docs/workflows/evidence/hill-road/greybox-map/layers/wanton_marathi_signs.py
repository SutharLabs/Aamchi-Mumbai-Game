"""HarfBuzz outlines for Wanton House's photographed English and Marathi fascia.

The October 2025 photograph shows वोंटन with an o-matra and anusvara.
Regenerate with the same dependencies listed in ranwar_east_retail_signs.py.
"""

import json
from pathlib import Path

TITLE_FIRST = "वोंटन"
TITLE_SECOND = "हाउस"
SUBTITLE = "चायनीज आणि थाई"
LABELS = {text: text for text in (TITLE_FIRST, TITLE_SECOND, SUBTITLE)}
FACES = Path(__file__).with_suffix(".json")
WEIGHT = 700

if __name__ == "__main__":
    from ranwar_east_retail_signs import bake

    bake(LABELS, FACES, WEIGHT)
else:
    data = json.loads(FACES.read_text(encoding="utf-8"))
    if (data["language"], data["weight"], set(data["signs"])) != ("mr", WEIGHT, set(LABELS)):
        raise ValueError("Regenerate the Wanton Marathi fascia outlines")
    SHAPED_SIGNS = {key: (sign["vertices"], sign["faces"]) for key, sign in data["signs"].items()}
