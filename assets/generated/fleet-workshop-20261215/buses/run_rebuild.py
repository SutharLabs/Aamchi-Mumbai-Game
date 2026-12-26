import sys
from pathlib import Path
directory=Path(__file__).resolve().parent
sys.path.insert(0,str(directory))
from rebuild_buses import build
from workshop_buses import MODELS
args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
wear="--panel-wear" in args
args=[arg for arg in args if arg!="--panel-wear"]
models=args[0].split(",") if args else MODELS
views=args[1].split(",") if len(args)>1 else None
for model in models:
    build(model,views,review_wear=wear)
