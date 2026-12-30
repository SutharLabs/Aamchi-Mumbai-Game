"""Photograph-fitted utility cabinets on the two Waroda approach frontages."""

import numpy as np

from hill_waroda_plaza_reference import physical_road_overlap
from st_peters_waroda_market_frontage import MARKET_SCREEN, frontage
from waroda_neighbor_alignment import SOURCE_CHEMIST_SIDE


def fence_cabinet(parts):
    # SW34 places the orange cabinet against the mixed blue and gray end panel.
    frame, _ = frontage(*MARKET_SCREEN[-2:], 1)
    left, right = .95, 1.82
    frame.box(parts['base'], left + .028, right - .027, .057, .19, .050, .275)
    frame.box(parts['orange'], left, right, .173, 1.377, .052, .321)
    frame.box(parts['rust'], left - .014, right + .014, 1.343, 1.397, .043, .339)
    frame.box(parts['rust'], left + .017, right - .017, .175, .243, .311, .328, faces='F')
    midpoint = (left + right) / 2
    frame.box(parts['base'], midpoint - .008, midpoint + .008, .245, 1.336, .321, .326, faces='F')
    for x in (left + .119, right - .103):
        frame.box(parts['rust'], x - .017, x + .017, .39, .468, .319, .334)
        frame.box(parts['rust'], x - .017, x + .017, 1.105, 1.176, .319, .334)
    for x, y, width, height in ((left + .123, .82, .191, .12), (right - .277, 1.12, .132, .104),
                                 (left + .20, .57, .109, .075)):
        frame.quad(parts['paper'], x, x + width, y, y + height, .323)
        frame.quad(parts['base'], x + .016, x + width - .02, y + height * .60, y + height * .69, .326)


def chemist_pier_boxes(parts):
    # SW35 shows two pale boxes stacked on the masonry beside the kiosk.
    # Mount on the solid gable end, beyond the last counter and off the front stair.
    frame, length = frontage(*SOURCE_CHEMIST_SIDE, -1)
    left, right = length - .382, length - .061
    frame.box(parts['pale'], left, right, .785, 1.093, .014, .115)
    frame.box(parts['pale'], left, right, 1.111, 1.568, .014, .133)
    frame.quad(parts['dark_glass'], left + .044, right - .048, 1.383, 1.503, .135)
    frame.quad(parts['paper'], left + .102, right - .090, .899, .971, .118)
    frame.quad(parts['paper'], left + .096, right - .081, 1.220, 1.280, .136)
    for y, face in ((.843, .118), (1.176, .136)):
        frame.box(parts['base'], right - .066, right - .043, y, y + .041, face - .003, face + .007)
    frame.box(parts['base'], right - .071, right - .050, .568, .784, .023, .050)


def build(collection, scene, keep_out):
    from L2_facades import Bucket, M

    colors = {
        'orange': (.65, .285, .154), 'rust': (.371, .192, .137), 'base': (.225, .220, .176),
        'paper': (.764, .724, .594), 'pale': (.686, .671, .588), 'dark_glass': (.158, .187, .162),
    }
    parts = {name: Bucket(f'V1_WarodaUtility_{name}', M(f'waroda_utility_{name}', tone, .85))
             for name, tone in colors.items()}
    fence_cabinet(parts)
    chemist_pier_boxes(parts)
    for name, bucket in parts.items():
        points = np.asarray(bucket.v)[:, :2] * (1, -1)
        if physical_road_overlap(points, keep_out):
            raise ValueError(f'Waroda utility {name} enters a protected carriageway.')
        obj = bucket.build(collection)
        obj.name = bucket.name
        obj['bandra_section'] = 'props'
        obj['bandra_collision'] = False
        yield obj
