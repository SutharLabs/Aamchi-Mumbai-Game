"""Reusable, Configurable True-3D Mumbai BEST Bus Shelter Kit.

Each bus stop instance accepts a clean configuration dict:
  - slug:         unique identifier ('st_peters', 'bandstand', 'mehboob', ...)
  - name_en:      English stop name
  - routes:       list of BEST route numbers
  - header_tex:   configurable BEST red/white top header fascia texture
  - routes_tex:   configurable route-number totem texture
  - advert_tex:   configurable backlit advert lightbox poster texture
  - game_xz:      (x, z) placement in game metres
  - yaw_deg:      heading so shelter front opens toward the carriageway
  - footway_y:    optional finished pavement elevation for the heritage shelter without its plinth

Produces true 3D curved ribbed stainless-steel roof canopy, translucent polycarbonate
skylights, bolted tubular columns, mullioned tempered-glass wind-screen, 3D contoured
4-seat stainless bench with armrests, 3D aluminum backlit advert cabinet, 3D top header
box, 3D route totem, BMC cylindrical dustbin, tactile yellow paving strip, and SOLID
collision mesh (bandra_collision = True) so players can never walk through the shelter.
"""

import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from common import pbr

# Reuse ALL FOUR unanimously dual-xhigh-approved Piece-by-Piece 3D Mumbai BEST Bus Stop Variants!
_MODELING_DIR = str(Path(__file__).resolve().parents[6] / "tools" / "modeling")
if _MODELING_DIR not in sys.path:
    sys.path.insert(0, _MODELING_DIR)
from build_best_bus_stop_v2 import build_best_bus_stop_v2_meshes
from build_best_bus_stop_variants import (
    HERITAGE_PLINTH_HEIGHT_M,
    build_variant_heritage_red,
    build_variant_compact_pole,
    build_variant_smart_digital,
)


def build_best_bus_stop(collection, cfg):
    """Build one configurable dual-approved true-3D Mumbai BEST Bus Stop variant + walkable plinth collision
    + flush shadow-free road bay markings (`ground`, z = +0.004 m)."""
    slug = cfg["slug"]
    variant = cfg.get("variant", "modern_canopy")
    gx, gz = cfg["game_xz"]
    yaw_rad = math.radians(cfg["yaw_deg"])
    footway_y = cfg.get("footway_y")
    if footway_y is not None and variant != "heritage_red":
        raise ValueError("A finished footway elevation is supported by the Heritage Red variant.")
    elevation = float(footway_y) - HERITAGE_PLINTH_HEIGHT_M if footway_y is not None else 0.0
    xform = Matrix.Translation(Vector((gx, -gz, elevation))) @ Euler((0.0, 0.0, yaw_rad), "XYZ").to_matrix().to_4x4()

    if variant == "heritage_red":
        vis_obj, col_obj, _rep = build_variant_heritage_red(
            collection=collection, header_tex=cfg["header_tex"], advert_tex=cfg["advert_tex"],
            material_prefix=cfg.get("material_prefix", "V_Heritage"), include_plinth=footway_y is None)
        vis_obj.name = f"BestBusStop_HeritageRed_{slug}"
        col_obj.name = f"BestBusStop_HeritageRed_{slug}_col"
    elif variant == "compact_pole":
        vis_obj, col_obj, _rep = build_variant_compact_pole(collection=collection)
        vis_obj.name = f"BestBusStop_CompactPole_{slug}"
        col_obj.name = f"BestBusStop_CompactPole_{slug}_col"
    elif variant == "smart_digital":
        vis_obj, col_obj, _rep = build_variant_smart_digital(
            collection=collection, header_tex=cfg["header_tex"], advert_tex=cfg["advert_tex"])
        vis_obj.name = f"BestBusStop_SmartDigital_{slug}"
        col_obj.name = f"BestBusStop_SmartDigital_{slug}_col"
    else:
        vis_obj, col_obj, _rep = build_best_bus_stop_v2_meshes(
            slug=slug,
            header_tex=cfg["header_tex"],
            routes_tex=cfg["routes_tex"],
            advert_tex=cfg["advert_tex"],
            collection=collection,
        )
    # Bake exact world placement into both visual shelter and solid walkable plinth+structure collision mesh
    for o in (vis_obj, col_obj):
        for v in o.data.vertices:
            v.co = xform @ v.co
        o.data.update()
    vis_obj["bandra_section"] = "props"
    col_obj["bandra_section"] = "collision"
    col_obj["bandra_collision"] = True

    if variant == "compact_pole" or cfg.get("skip_bay_markings"):
        return [vis_obj, col_obj]

    # Separate Z-fighting-free yellow Mumbai BUS STOP road-bay markings in `ground` (shadow-free!)
    # Elevated +17..19 mm cleanly above local asphalt (0.015 m foundation Hill Rd / 0.047 m B.J. Rd)!
    bm_bay = bmesh.new()
    uv_bay = bm_bay.loops.layers.uv.new("UVMap")
    bay_mat = pbr("V1_mat_best_bay_paint", (0.88, 0.68, 0.08), 0.84)
    bay_z = float(cfg.get("bay_z", 0.066 if gz > 140.0 else 0.032))
    for qpts in (
        ((-5.20, -4.60, bay_z), (5.00, -4.60, bay_z), (5.00, -4.44, bay_z), (-5.20, -4.44, bay_z)),
        ((-5.20, -4.60, bay_z), (-5.04, -4.60, bay_z), (-5.04, -1.30, bay_z), (-5.20, -1.30, bay_z)),
        (( 4.84, -4.60, bay_z), ( 5.00, -4.60, bay_z), ( 5.00, -1.30, bay_z), ( 4.84, -1.30, bay_z)),
    ):
        try:
            fq = bm_bay.faces.new([bm_bay.verts.new(xform @ Vector(p)) for p in qpts])
            fq.material_index = 0
            for loop, uvc in zip(fq.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                loop[uv_bay].uv = uvc
        except ValueError:
            pass
    bay_mesh = bpy.data.meshes.new(f"V1_BestBusBayMarkings_{slug}")
    bm_bay.to_mesh(bay_mesh)
    bm_bay.free()
    bay_mesh.materials.append(bay_mat)
    bay_obj = bpy.data.objects.new(f"V1_BestBusBayMarkings_{slug}", bay_mesh)
    bay_obj["bandra_section"] = "ground"
    collection.objects.link(bay_obj)

    return [vis_obj, col_obj, bay_obj]


DEFAULT_BANDRA_STOPS = (
    {
        "slug": "st_peters",
        "variant": "modern_canopy",
        "name_en": "St. Peter's Church",
        "routes": ["211", "214", "222", "A-211"],
        "header_tex": "best_stop_header_st_peters.png",
        "routes_tex": "best_stop_routes_st_peters.png",
        "advert_tex": "best_stop_advert_st_peters.png",
        # Faces directly OUT onto straight real-world Hill Road westbound (-X)! Flush with St. Peter's sidewalk!
        "game_xz": (17.2, -351.8),
        "yaw_deg": -86.6,
    },
    {
        "slug": "bandstand",
        "variant": "smart_digital",
        "name_en": "Bandra Bandstand",
        "routes": ["211", "222", "C-211", "A-211"],
        "header_tex": "best_stop_header_bandstand.png",
        "routes_tex": "best_stop_routes_bandstand.png",
        "advert_tex": "best_stop_advert_bandstand.png",
        # Supported sidewalk bay with an independent passenger approach and compound clearance.
        "game_xz": (29.916, 294.842),
        "yaw_deg": -86.0,
    },
    {
        "slug": "mehboob",
        "variant": "heritage_red",
        "name_en": "Mehboob Studio",
        "routes": ["211", "214", "1-LTD", "222"],
        "header_tex": "best_stop_header_mehboob.png",
        "routes_tex": "best_stop_routes_mehboob.png",
        "advert_tex": "best_stop_advert_mehboob.png",
        # Classic Mumbai Heritage Red Pitched-Roof BEST Shelter facing directly OUT onto Hill Road!
        "game_xz": (14.8, -42.0),
        "yaw_deg": -86.0,
    },
    {
        "slug": "waroda_lane",
        "variant": "compact_pole",
        "name_en": "Waroda Road",
        "routes": ["211", "214", "222", "A-211"],
        "header_tex": "best_stop_header_st_peters.png",
        "routes_tex": "best_stop_routes_st_peters.png",
        "advert_tex": "best_stop_advert_st_peters.png",
        # Fit the full plinth along the curb and leave the inboard sidewalk clear.
        "game_xz": (76.570, -166.959),
        "yaw_deg": 81.42,
    },
)


def build_all_best_bus_stops(collection, keep_out=None):
    """Build all configured reusable 3D BEST Bus Stops."""
    objs = []
    for cfg in DEFAULT_BANDRA_STOPS:
        objs.extend(build_best_bus_stop(collection, cfg))
    print(f"[BestBusStopKit] Built {len(DEFAULT_BANDRA_STOPS)} configurable 3D BEST Bus Shelters with solid collision", flush=True)
    return objs
