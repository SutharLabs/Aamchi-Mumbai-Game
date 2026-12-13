"""Build the stable Mumbai Premier Padmini taxi authoring package."""

from functools import partial
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mumbai_premier_padmini_taxi_v3 import main
from build_mumbai_premier_padmini_taxi_v5 import render_proofs
from padmini_taxi_windscreen_v5 import build


OUT = Path(__file__).resolve().parents[2] / "assets/generated/mumbai-premier-padmini-taxi"
FILES = {suffix: f"MumbaiPremierPadminiTaxi.{suffix}" for suffix in ("blend", "glb", "fbx")}


if __name__ == "__main__":
    main(directory=OUT, front_windscreen=build, separate_front_sash=True,
         proofs=partial(render_proofs, directory=OUT), files=FILES)
