"""Low shop wings linking Balaji, Mota's and Cheap Jack along Hill Road."""

import math

import numpy as np

from hill_crossing_shopfronts import BALAJI_FITTED_HILL, BALAJI_HILL_DOOR, MOTA_DOOR, MOTA_HILL
from hill_road_cheap_jack import FRONT as CHEAP_JACK_FRONT


# Views 10–12 show the lime gable below the upper-storey break. The bay
# straddles the stagger in the two pinned fronts without following either wall.
GABLE_EDGE = ((BALAJI_FITTED_HILL[1][0] + .22, -483.89), (MOTA_HILL[0][0] + .06, -481.71))
GRAY_EDGE = ((8.075, -470.82), CHEAP_JACK_FRONT[0])
PLINTH = .154


def edge_frame(edge):
    from L2_facades import Frame

    start, end = edge
    span = math.dist(start, end)
    tangent = tuple((b - a) / span for a, b in zip(start, end, strict=True))
    return Frame(start, tangent, (-tangent[1], tangent[0])), span


def materials():
    from L2_facades import Bucket, M, WEA

    palette = {
        'stone': (.65, .576, .475), 'cream': (.83, .737, .587),
        'ochre': (.618, .452, .278), 'lime': (.60, .635, .254),
        'maroon': (.34, .196, .158), 'red_rib': (.414, .24, .192),
        'steel': (.43, .436, .398), 'steel_edge': (.521, .522, .477),
        'shadow': (.232, .221, .194), 'brown': (.394, .287, .205),
        'tarp': (.207, .348, .516), 'tarp_seam': (.251, .407, .586),
    }
    return {key: Bucket(f'V1_WarodaShops_{key}', M(f'waroda_shop_links_{key}', c, .84, **WEA), uv=1.9)
            for key, c in palette.items()}


def slatted_shutter(frame, m, a, b, face, rib, d):
    frame.box(m[face], a, b, PLINTH + .044, 2.43, d - .04, d)
    for row in range(28):
        y = PLINTH + .058 + row * .078
        frame.box(m[rib], a + .035, b - .035, y, y + .018, d - .005, d + .019, faces='FTB')
    frame.box(m['shadow'], a + .03, b - .03, PLINTH + .044, PLINTH + .081, d - .003, d + .021)
    center = .5 * (a + b)
    frame.box(m['shadow'], center - .052, center + .052, .28, .319, d + .018, d + .038)


def lime_gable(frame, m, solid, span):
    frame.box(m['stone'], .02, span - .02, .017, PLINTH, -.66, .19)
    frame.box(m['shadow'], .025, span - .025, PLINTH, 2.64, -1.32, -.29)
    frame.box(solid, .065, span - .065, .12, 2.73, -.41, -.16, faces='FKLRTB')
    for left, right in ((.014, .224), (span - .22, span - .013)):
        frame.box(m['cream'], left, right, PLINTH, 2.73, -.55, .16)
    slatted_shutter(frame, m, .23, span - .23, 'maroon', 'red_rib', -.108)
    frame.box(m['ochre'], .01, span - .01, 2.48, 2.92, -.42, .133)
    frame.box(m['cream'], .015, span - .015, 2.83, 2.92, .115, .190)

    center = span * .53
    eave, peak = 2.90, 3.45
    frame.prism(m['lime'], [(.045, eave), (span - .04, eave), (center, peak - .04)], -.026, .162)
    p = frame.p
    for a, b, ya, yb in ((-.05, center, eave, peak), (center, span + .05, peak, eave)):
        m['brown'].face([p(a, ya, -.57), p(b, yb, -.57), p(b, yb, .275), p(a, ya, .275)], (0, 0, 1))
        m['cream'].face([p(a, ya - .043, .276), p(b, yb - .043, .276),
                         p(b, yb, .276), p(a, ya, .276)], frame.nb)
    # The folded sheet is tied close to the Mota's jamb, just past the gable.
    m['tarp'].face([p(span - .34, 3.038, .23), p(span + .07, 3.15, .17),
                    p(span + .056, 3.029, .428), p(span - .39, 2.941, .405)], (0, 0, 1))
    m['tarp_seam'].face([p(span - .15, 3.091, .201), p(span - .113, 3.099, .199),
                         p(span - .147, 2.985, .421), p(span - .184, 2.976, .419)], (0, 0, 1))


def shutter_bay(frame, m, solid, span):
    frame.box(m['shadow'], .018, span - .012, PLINTH, 2.80, -.30, .023)
    frame.box(m['brown'], span - .142, span + .025, PLINTH, 2.85, -.26, .140)
    frame.box(m['stone'], .01, span - .024, .022, PLINTH, -.28, .163)
    slatted_shutter(frame, m, .108, span - .15, 'steel', 'steel_edge', .061)
    # Short blocking at the actual parcel seam. The visible shutter spans the
    # Mota's outer bay while its existing entrance and wall collision stay set.
    frame.box(solid, span - .254, span - .036, .12, 2.73, -.25, .018, faces='FKLRTB')

    p = frame.p
    count = 16
    for index in range(count):
        a = -.05 + (span + .13) * index / count
        b = -.05 + (span + .13) * (index + 1) / count
        upper = a + .38 * (b - a)
        step = a + .73 * (b - a)
        for i, j, y0, y1 in ((a, upper, 0, .023), (upper, step, .023, .023), (step, b, .023, 0)):
            material = m['steel_edge' if y0 == y1 else 'steel']
            material.face([p(i, 3.051 + y0, -.075), p(j, 3.051 + y1, -.075),
                           p(j, 2.835 + y1, .47), p(i, 2.835 + y0, .47)], (0, 0, 1))
    frame.box(m['shadow'], -.052, span + .080, 2.795, 2.834, .425, .465)


def build(collection, scene, keep_out):
    from L2_facades import Bucket

    m = materials()
    solid = Bucket('V1_WarodaShops_collision', m['stone'].mat)
    gable, gable_span = edge_frame(GABLE_EDGE)
    gray, gray_span = edge_frame(GRAY_EDGE)
    # The panel starts beyond the active Mota's door. This also protects the
    # last Balaji door from the new masonry and projecting gable.
    for frame, doorway in ((gable, BALAJI_HILL_DOOR), (gray, MOTA_DOOR)):
        offset = (np.array(doorway) - frame.o) @ np.array(frame.t)
        if offset > -.72:
            raise ValueError('A Hill Road shop link would overlap a restored door.')
    lime_gable(gable, m, solid, gable_span)
    shutter_bay(gray, m, solid, gray_span)

    for bucket in (*m.values(), solid):
        points = np.asarray(bucket.v)
        if not len(points):
            continue
        probes = points[points[:, 2] < 4.5][:, (0, 1)] * (1, -1)
        if len(probes) and keep_out.mask(probes).any():
            raise ValueError(f'{bucket.name} intersects a protected Hill Road or St. Peter’s Road corridor.')
        obj = bucket.build(collection)
        obj.name = bucket.name
        obj['bandra_section'] = 'collision' if bucket is solid else 'architecture'
        obj['bandra_collision'] = bucket is solid
        yield obj
