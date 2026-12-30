"""Photo-fitted upper Sarkar Plaza and the low Balaji turn annex."""

import math

import numpy as np

from st_peters_corner_retail import PLAZA, edge_axes


PLAZA_FOOTPRINT = ((11.49, -536.20), (11.05, -512.02), (24.74, -511.78), (25.18, -535.96))
TOWER_FOOTPRINT = ((12.24, -533.47), (11.99, -512.92), (21.89, -512.73), (22.43, -533.32))
TOWER_HEIGHT = 21.43
TERRACE_HEIGHT = 4.89
ANNEX_FROM = (13.96, -495.29)
ANNEX_TO = (17.89, -493.79)
STOCK_BALCONY = ('mat_L2_balcony_', 'mat_V1_mat_balcony_')
STOCK_UPPER = frozenset({
    'mat_L2_concrete_light', 'mat_L2_facade_lod1_card', 'mat_L2_glass', 'mat_L2_iron',
    'mat_L2_roof_concrete', 'mat_L2_wall_off_white', 'mat_L2_wall_pale_yellow',
    'mat_V1_mat_alley_ac_body', 'mat_V1_mat_alley_ac_grille', 'mat_V1_mat_alley_drainpipe',
    'mat_V1_mat_alley_wire_black', 'mat_V1_mat_bandra_cornice_cream', 'mat_V1_mat_shop3d_granite_step',
    'mat_L3_tank',
})


def stock_face_mask(points, material):
    """Retire stock roof/wall skins and flat blue balcony modules on this parcel."""
    if material not in STOCK_UPPER and not material.startswith(STOCK_BALCONY):
        return np.zeros(len(points), dtype=bool)
    from shapely import Polygon, contains_xy

    x, height, z = points.mean(axis=1).T
    bottom, top = points[:, :, 1].min(axis=1), points[:, :, 1].max(axis=1)
    upper = top > 4.36
    if material == 'mat_L2_wall_pale_yellow':
        upper &= top > 9.0
    elif material.startswith(STOCK_BALCONY):
        upper = (bottom >= 2.80) & (top > 3.58)
    else:
        upper &= bottom > 3.75
    selected = np.flatnonzero(upper & (x > 9.5) & (x < 27.0) & (z > -537.75) & (z < -510.1)
                              & (height < 16.0))
    result = np.zeros(len(points), dtype=bool)
    if len(selected):
        footprint = Polygon(PLAZA_FOOTPRINT).buffer(1.57, join_style='mitre')
        result[selected] = contains_xy(footprint, x[selected], z[selected])
    if material == 'mat_L2_wall_off_white':
        # The former mid-floor infill projects above the relocated bakery roof.
        bakery_panel = ((points >= (11.12, 3.68, -521.70))
                        & (points <= (11.18, 6.07, -519.90))).all(axis=(1, 2))
        result |= bakery_panel
    return result


def outline_frames(footprint):
    from L2_facades import Frame

    for a, b in zip(footprint, (*footprint[1:], footprint[0]), strict=True):
        length, tangent, outward = edge_axes((a, b))
        yield Frame(a, tangent, outward), length


def sash(frame, parts, centre, floor, half, arched):
    left, right = centre-half, centre+half
    sill, spring = floor+.48, floor+1.78
    frame.box(parts['reveal'], left-.105, right+.105, sill-.135, spring+.15, 0.025, .095)
    frame.quad(parts['glass'], left, right, sill, spring, .105)
    for x in (left-.035, centre-.025, right):
        frame.box(parts['sash'], x, x+.046, sill, spring, .109, .154)
    for height in (sill-.017, sill+.635, spring-.032):
        frame.box(parts['sash'], left, right, height, height+.042, .106, .155)
    if arched:
        rise = .46
        angles = [math.pi*i/10 for i in range(11)]
        points = [(centre+half*math.cos(a), spring+rise*math.sin(a)) for a in angles]
        frame.prism(parts['reveal'], points, .027, .107)
        for a, b in zip(angles, angles[1:]):
            band = [(centre+r*math.cos(t), spring+(rise+(r-half)*.85)*math.sin(t))
                    for r,t in ((half,a), (half+.117,a), (half+.117,b), (half,b))]
            frame.prism(parts['trim'], band, .109, .197)
        frame.box(parts['trim'], left-.13, left-.018, sill-.069, spring+.03, .103, .186)
        frame.box(parts['trim'], right+.018, right+.13, sill-.069, spring+.03, .103, .186)
        frame.box(parts['ledge'], left-.17, right+.17, sill-.135, sill-.022, .071, .308)
        for x in np.linspace(left+.025, right-.025, 11):
            frame.box(parts['rail'], x, x+.015, sill-.021, sill+.68, .285, .307, faces='FLT')
        frame.box(parts['rail'], left-.01, right+.031, sill+.66, sill+.707, .272, .317)
    else:
        frame.box(parts['trim'], left-.085, right+.085, spring, spring+.118, .079, .192)
        frame.box(parts['ledge'], left-.14, right+.14, sill-.119, sill-.015, .079, .24)


def grouped_plant(frame, parts, centre, bottom, depth, sequence):
    frame.box(parts['planter'], centre-.228, centre+.226, bottom, bottom+.19, depth-.18, depth+.17)
    for i in range(7):
        x = centre+((i*7+sequence*3)%13-6)*.038
        y = bottom+.23+((i*3+sequence)%5)*.034
        d = depth+((i*5+sequence)%7-3)*.047
        points = [frame.p(x-.075, y-.055, d-.02), frame.p(x+.078, y-.06, d+.028),
                  frame.p(x+.092, y+.07, d-.04), frame.p(x-.038, y+.119, d+.012)]
        part = parts['bloom' if (i+sequence)%7 == 0 else ('leaves_light' if i%3 else 'leaves')]
        part.face(points, frame.nb)
        part.face(points[::-1], (-frame.nb[0], -frame.nb[1], 0))


def plaza(parts):
    # The apartments have a separate ground volume and upper terrace behind the shops.
    for side, (frame, width) in enumerate(outline_frames(TOWER_FOOTPRINT)):
        frame.quad(parts['podium_back'], 0, width, .105, 4.86, -.037)
        frame.box(parts['podium'], -.025, width+.04, 4.64, TERRACE_HEIGHT-.06, -.53, .198)
        frame.box(parts['ledge'], -.047, width+.062, TERRACE_HEIGHT-.081, TERRACE_HEIGHT+.035, -.64, .249)
        if side <= 1:
            frame.box(parts['rail'], .06, width-.071, TERRACE_HEIGHT+.54, TERRACE_HEIGHT+.60, -.018, .024)
            for x in np.arange(.087, width-.054, .238):
                frame.box(parts['rail'], x, x+.018, TERRACE_HEIGHT+.032, TERRACE_HEIGHT+.59, -.017, .022)
            for index, x in enumerate(np.arange(.40, width-.41, .57)):
                grouped_plant(frame, parts, x, TERRACE_HEIGHT+.039, -.232, index+side)

    for side, (frame, width) in enumerate(outline_frames(TOWER_FOOTPRINT)):
        frame.quad(parts['wall'], 0, width, TERRACE_HEIGHT+.028, TOWER_HEIGHT, 0.001)
        frame.box(parts['trim'], -.028, width+.028, TOWER_HEIGHT-.18, TOWER_HEIGHT+.035, -.148, .176)
        bays = (6, 4, 5, 4)[side]
        spacing = width/bays
        for x in (0.14, *(spacing * i for i in range(1, bays)), width-.14):
            frame.box(parts['pier'], x-.095, x+.093, 5.08, TOWER_HEIGHT-.165, -.019, .155)
        for level in range(6):
            floor = 5.31+level*2.61
            frame.box(parts['course'], .112, width-.097, floor-.072, floor-.022, .012, .055)
            for index in range(bays):
                centre = spacing*(index+.5)
                arched = side <= 2 and ((index+level)%4 in (1, 2)) and level not in (0, 5)
                sash(frame, parts, centre, floor, min(.76, spacing*.274), arched)
                if (level*3+index+side)%5 == 2:
                    x = centre+.81
                    frame.box(parts['ac'], x, x+.40, floor+.47, floor+.77, .11, .26)
                    frame.quad(parts['reveal'], x+.065, x+.34, floor+.532, floor+.695, .263)
    parts['slab'].face([(x, -z, TOWER_HEIGHT) for x,z in TOWER_FOOTPRINT], (0, 0, 1))


def balaji_annex(parts, collision):
    from L2_facades import Frame

    span, along, inward = edge_axes((ANNEX_FROM, ANNEX_TO))
    frame = Frame(ANNEX_FROM, along, tuple(-v for v in inward))
    frame.box(parts['annex_plaster'], 0, span, .07, 2.45, -2.40, -.12, faces='FKLRTB')
    frame.box(collision, .02, span-.025, .05, 2.36, -2.35, -.13, faces='FKLRTB')
    for start,end in ((.14, 1.65), (1.75, span-.17)):
        frame.box(parts['reveal'], start-.04, end+.04, .175, 2.16, -.127, -.08)
        frame.quad(parts['annex_panel'], start, end, .24, 2.04, -.068)
        for h in np.arange(.32,2.035,.116):
            frame.box(parts['sash'], start+.035, end-.039, h, h+.018, -.066, -.047, faces='FTB')
    frame.box(parts['pier'], -.012, span+.018, .086, .233, -.24, -.034)
    frame.box(parts['annex_fascia'], -.015, span+.018, 2.24, 2.51, -.21, .025)
    for i in range(math.ceil(span/.156)):
        start, end = -.225+i*.156, -.225+(i+1)*.156
        # Corrugated sloping roof joins the existing return at the corner.
        part = parts['roof' if i%4 != 2 else 'roof_dark']
        for a,b,raised in ((start, start+.043, .026), (start+.043,end, 0.0)):
            part.face([frame.p(a,3.32+raised,-2.55), frame.p(b,3.32+raised,-2.55),
                       frame.p(b,2.52+raised,.118), frame.p(a,2.52+raised,.118)], (0,0,1))
    frame.prism(parts['roof_dark'], ((-.21,2.48),(span+.12,2.48),(span+.12,2.57),(-.21,2.57)), .105, .134)


def build(collection, scene, keep_out):
    from L2_facades import Bucket, M, WEA

    surveyed = next(building['fp'] for building in scene['buildings'] if building['way'] == PLAZA)
    if {tuple(point) for point in surveyed} != set(PLAZA_FOOTPRINT):
        raise ValueError('The Sarkar Plaza footprint changed and needs a new frontage fit.')
    tones = {
        'wall': (.623,.547,.429), 'podium_back': (.452,.405,.333), 'podium': (.505,.475,.401),
        'pier': (.699,.604,.468), 'trim': (.734,.649,.510), 'course': (.566,.486,.372),
        'slab': (.481,.450,.390), 'ledge': (.698,.624,.499), 'reveal': (.236,.206,.181),
        'glass': (.285,.302,.306), 'sash': (.363,.343,.299), 'rail': (.219,.232,.189),
        'planter': (.354,.267,.215), 'leaves': (.183,.249,.116), 'leaves_light': (.272,.325,.149),
        'bloom': (.600,.289,.234), 'ac': (.602,.574,.503), 'annex_plaster': (.553,.516,.438),
        'annex_panel': (.249,.282,.247), 'annex_fascia': (.364,.284,.228),
        'roof': (.432,.361,.298), 'roof_dark': (.330,.288,.260),
    }
    clean = {'glass', 'leaves', 'leaves_light', 'bloom', 'reveal'}
    parts = {key: Bucket(key, M(f'hill_waroda_plaza_{key}', color,
                               .35 if key=='glass' else .86, **({} if key in clean else WEA)), uv=2.25)
             for key,color in tones.items()}
    collision = Bucket('annex_collision', parts['annex_plaster'].mat)
    plaza(parts)
    balaji_annex(parts, collision)
    for name, bucket in (*parts.items(), ('collision', collision)):
        points = np.array(bucket.v)
        if not len(points):
            continue
        low = points[points[:,2]<4.5][:,(0,1)] * (1,-1)
        if len(low) and keep_out.mask(low).any():
            raise ValueError(f'{name} overlaps a protected Hill Road corner route.')
        obj = bucket.build(collection)
        obj.name = f'V1_HillWarodaPlaza_{name}'
        obj['bandra_section'] = 'collision' if name == 'collision' else 'architecture'
        obj['bandra_collision'] = name == 'collision'
        yield obj
