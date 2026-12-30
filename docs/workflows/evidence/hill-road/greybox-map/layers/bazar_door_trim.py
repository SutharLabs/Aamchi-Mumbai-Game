"""Continue each photographed storefront's finish across its fitted casing."""

import math

import numpy as np


CASING = "mat_L2_wall_off_white"
STEP = "mat_L2_concrete_light"

# These are registered door centres, headings, widths and adjacent façade materials.
FINISHES = (
    (145.49, -501.40, 278.3, 1.10, "bazar_131_laxmi_portal", "bazar_131_laxmi_plinth"),
    (149.91, -508.51, 95.4, 1.00, "bazar131_east_stair_joint", "bazar131_east_stair_stone"),
    (153.71, -487.23, 104.4, 1.10, "bazar_opening_salon_frame", "bazar_opening_threshold"),
    (147.81, -493.24, 273.2, 1.00, "bazar_131_variety_wine", "bazar_131_variety_trim"),
    (155.64, -482.48, 101.6, 1.10, "sanz_cage_iron", "chapel_market_stone"),
)


def trim_groups(vertices_xz, heights, material):
    """Yield material assignments within the jamb or the first stone tread."""
    if material == CASING:
        height_mask = (heights.min(axis=1) >= 0.08) & (heights.max(axis=1) <= 2.53)
        max_depth = .10
    elif material == STEP:
        height_mask = (heights.min(axis=1) >= -.07) & (heights.max(axis=1) <= .24)
        max_depth = .76
    else:
        return
    for x, z, heading, width, casing, step in FINISHES:
        angle = math.radians(heading)
        outward = np.asarray((-math.sin(angle), -math.cos(angle)))
        along = np.asarray((outward[1], -outward[0]))
        relative = vertices_xz - (x, z)
        stations = relative @ along
        depths = relative @ outward
        selected = (height_mask & (np.abs(stations).max(axis=1) < width * .5 + .22)
                    & (depths.min(axis=1) > -.14) & (depths.max(axis=1) < max_depth))
        if selected.any():
            finish = casing if material == CASING else step
            yield 'mat_L2_' + finish, selected


def finish_door_trim(vertices_xz, heights, materials):
    if not np.isin(materials, (CASING, STEP)).any():
        return materials
    updated = materials.astype(object)
    for material in (CASING, STEP):
        indices = np.flatnonzero(materials == material)
        if len(indices):
            for finish, selected in trim_groups(vertices_xz[indices], heights[indices], material):
                updated[indices[selected]] = finish
    return updated
