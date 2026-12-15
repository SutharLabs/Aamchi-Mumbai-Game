"""Refresh the Activa native profile directly from the verified model source."""

from pathlib import Path
import sys

import unreal

project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
sys.path.insert(0, str(project / "Tools"))
from import_ranwar_vehicles import import_activa_6g

import_activa_6g(project.parent)
