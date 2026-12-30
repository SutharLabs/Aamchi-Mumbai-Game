"""Shared surface recipes for the Waroda junction’s street-facing walls."""

from pathlib import Path

from waroda_junction_bazar_finishes import FINISHES as BAZAR
from waroda_junction_island_finishes import FINISHES as ISLAND
from waroda_junction_st_peters_finishes import FINISHES as ST_PETERS


FINISHES = BAZAR | ISLAND | ST_PETERS
if len(FINISHES) != len(BAZAR) + len(ISLAND) + len(ST_PETERS):
    raise ValueError("A Waroda wall has more than one finish recipe.")


def relief_filenames(texture):
    stem = Path(texture).stem
    return f"{stem}_junction_normal.png", f"{stem}_junction_roughness.png"
