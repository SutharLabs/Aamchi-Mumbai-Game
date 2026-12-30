"""Compose the authored Hill Road, St. Peter's Road and Chapel Road reference layers."""

from functools import cache
from importlib import import_module

import numpy as np


SITE_MODULES = (
    'hill_road_landmark',
    'hill_road_landmark_links',
    'hill_market_bougainvillea',
    'hill_road_school_frontage',
    'hill_road_cheap_jack',
    'hill_road_convent_gate',
    'st_peters_corner_retail',
    'st_peters_retail_frontage',
    'hill_waroda_shop_links',
    'hill_waroda_convent_links',
    'hill_waroda_plaza_frontage',
    'hill_waroda_plaza_reference',
    'hill_waroda_convent_reference',
    'hill_waroda_shop_reference',
    'st_peters_waroda_street_props',
    'st_peters_waroda_market_frontage',
    'st_peters_waroda_utility_props',
    'chapel_junction_lane_tony',
    'chapel_junction_lane_shops',
    'chapel_junction_lane_houses',
)


def layers():
    return tuple(import_module(name) for name in SITE_MODULES)


def build(collection, scene, keep_out):
    for layer in layers():
        for obj in layer.build(collection, scene, keep_out):
            obj['hill_road_photo_site'] = True
            yield obj


@cache
def current_masks():
    modules = layers()
    renders = tuple(layer.stock_face_mask for layer in modules if hasattr(layer, 'stock_face_mask'))
    collisions = tuple(layer.collision_face_mask for layer in modules if hasattr(layer, 'collision_face_mask'))
    return renders, collisions


def remove_stock(obj, section, triangles, names, render_kept, collision_kept, partial, collision_partial, masks):
    if obj.get('hill_road_photo_site') or section in {'ground', 'collision'}:
        return
    x, blender_y, _ = triangles.mean(axis=1).T
    site = np.flatnonzero((x > -52.0) & (x < 186.0) & (blender_y > 375.0) & (blender_y < 542.0))
    if not site.size:
        return
    points = triangles[site][:, :, (0, 2, 1)].copy()
    points[:, :, 2] *= -1.0
    renders, collisions = masks
    for material in np.unique(names[site]):
        material_faces = np.flatnonzero(names[site] == material)
        for mask in renders:
            removed = site[material_faces[mask(points[material_faces], material)]]
            render_kept[removed] = False
            for face in removed:
                partial.pop(face, None)
    for mask in collisions:
        removed = site[mask(points)]
        collision_kept[removed] = False
        for face in removed:
            collision_partial.pop(face, None)
