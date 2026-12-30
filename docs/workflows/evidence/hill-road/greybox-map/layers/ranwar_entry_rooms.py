"""Geometry for walk-in Ranwar rooms behind the fitted street doors."""

from dataclasses import dataclass


ROOM_STYLES = ("timber sitting room", "pale green kitchen", "family dining room",
               "reading room", "cotton bedroom")
JAMB_DEPTH = .24
WALL_THICKNESS = .065


@dataclass(frozen=True)
class RoomLayout:
    half_width: float
    depth: float
    style: int
    mirrored: bool


def fit_room(center, along, outward, footprint, seed):
    """Fit the complete floor and all walls inside the original mapped shell."""
    from shapely.geometry import Polygon

    style = (seed // 4) % len(ROOM_STYLES)
    for width, depth in ((1.34, 3.34), (1.26, 3.15), (1.18, 2.85), (1.10, 2.55)):
        h = width + WALL_THICKNESS
        d = depth + WALL_THICKNESS
        boundary = Polygon([center + along * a - outward * inset
                            for a, inset in ((-h, .075), (h, .075), (h, d), (-h, d))])
        if footprint.covers(boundary):
            return RoomLayout(width, depth, style, bool((seed >> 10) & 1))
    return None


def build_room(layout, half, sill, head, box):
    """Share the same meter-scale surfaces between the Blender and portable bakes."""
    edge, rear, style = layout.half_width, layout.depth, layout.style
    ceiling = max(sill + 2.51, head + .29)
    wall = ("cream", "mint", "cream", "plaster", "plaster")[style]
    accent = ("blue", "mint", "rust", "blue", "rust")[style]
    throat = half - .009
    front = -JAMB_DEPTH

    def make(material, left, right, low, high, near, far, faces="FLRTB", solid=False):
        box(material, left, right, sill + low, sill + high, -far, -near, faces, solid)

    # Keep the baked jamb opening and take the raised stone landing through the threshold.
    box("entry_foyer_limewash", -half - .04, -throat, sill, head, front, .019, "R", True)
    box("entry_foyer_limewash", throat, half + .04, sill, head, front, .019, "L", True)
    box("entry_foyer_limewash", -half, half, head, head + .045, front, .020, "B", True)
    box("entry_foyer_stone", -half, half, sill - .05, sill, front, .026, "FT", True)

    # Closed wing walls meet the opening without placing a solid across it.
    box(wall, -edge, -throat, sill, ceiling, front, front + WALL_THICKNESS, "K", True)
    box(wall, throat, edge, sill, ceiling, front, front + WALL_THICKNESS, "K", True)
    box(wall, -throat, throat, head, ceiling, front, front + WALL_THICKNESS, "K", True)
    box(wall, -edge, edge, sill, ceiling, -rear - WALL_THICKNESS, -rear, "F", True)
    box(wall, -edge - WALL_THICKNESS, -edge, sill, ceiling, -rear, front, "R", True)
    box(wall, edge, edge + WALL_THICKNESS, sill, ceiling, -rear, front, "L", True)
    box("floor", -edge, edge, sill - .07, sill, -rear, front, "T", True)
    box("light", -edge, edge, ceiling, ceiling + .05, -rear, front, "B", True)

    # Skirting, narrow grout lines and an inset rug give scale to the doorway view.
    make("timber", -edge, edge, .001, .095, rear - .024, rear, "F")
    make("timber", -edge, -edge + .021, .001, .095, JAMB_DEPTH, rear, "R")
    make("timber", edge - .021, edge, .001, .095, JAMB_DEPTH, rear, "L")
    for idx in range(1, 6):
        z = JAMB_DEPTH + idx * (rear - JAMB_DEPTH) / 6
        make("dark", -edge, edge, .002, .004, z - .003, z + .003, "T")
    for idx in range(1, 5):
        a = -edge + idx * (2 * edge / 5)
        make("dark", a - .003, a + .003, .004, .006, JAMB_DEPTH, rear, "T")
    make(accent, -.41, .41, .007, .014, .57, 1.75, "FT")
    for z in (.63, .69, 1.63, 1.69):
        make("light", -.395, .395, .014, .015, z, z + .012, "T")

    def prop(material, left, right, low, high, near, far, faces="FLRTB", solid=False):
        if layout.mirrored:
            left, right = -right, -left
        make(material, left, right, low, high, near, far, faces, solid)

    def round_prop(material, center, width, low, high, depth, solid=False):
        # Stepped shoulders on cushions and the lamp shade soften their silhouettes.
        prop(material, center - width * .44, center + width * .44,
             low, low + (high - low) * .12, *depth, solid=solid)
        prop(material, center - width * .5, center + width * .5,
             low + (high - low) * .12, high - (high - low) * .12,
             depth[0] - .013, depth[1] + .013, solid=solid)
        prop(material, center - width * .44, center + width * .44,
             high - (high - low) * .12, high, *depth, solid=solid)

    if style == 0:
        prop("timber", -.99, .77, .09, .34, rear - .73, rear - .065, solid=True)
        prop(accent, -.99, .77, .39, .87, rear - .25, rear - .055, solid=True)
        for a in (-.60, -.12, .36):
            round_prop(accent, a, .46, .34, .46, (rear - .67, rear - .22), True)
        for left, right in ((-.99, -.83), (.61, .77)):
            prop("timber", left, right, .34, .62, rear - .73, rear - .10, solid=True)
        prop("light", -.71, -.37, .49, .69, rear - .33, rear - .22)
        prop("rust", .30, .57, .49, .65, rear - .34, rear - .22)
    elif style == 1:
        prop("mint", -.98, 1.03, .045, .855, rear - .61, rear - .045, solid=True)
        prop("light", -1.01, 1.06, .855, .92, rear - .64, rear - .035, solid=True)
        for a in (-.76, -.24, .25, .76):
            prop("blue", a - .205, a + .205, .145, .77, rear - .625, rear - .60)
            prop("timber", a - .065, a + .065, .63, .66, rear - .641, rear - .624)
        prop("dark", -.62, -.12, .92, .945, rear - .50, rear - .18)
        prop("dark", .54, .573, .92, 1.10, rear - .21, rear - .18)
        prop("dark", .49, .573, 1.07, 1.106, rear - .23, rear - .16)
        prop("timber", -.97, .91, 1.41, 1.46, rear - .29, rear - .06)
        for i, a in enumerate((-.70, -.44, -.15, .42)):
            round_prop(("rust", "light", "blue", "light")[i], a, .12,
                       1.46, 1.61 + .035 * (i % 2), (rear - .24, rear - .12))
    elif style == 2:
        prop("timber", -.70, .73, .72, .77, rear - .97, rear - .24, solid=True)
        for a in (-.66, .60):
            for d in (rear - .91, rear - .35):
                prop("timber", a, a + .061, .015, .72, d, d + .061, solid=True)
        prop("light", -.23, .25, .771, .789, rear - .91, rear - .30)
        round_prop("rust", .04, .22, .79, 1.02, (rear - .65, rear - .48))
        for a in (-.40, .36):
            prop("timber", a - .22, a + .22, .38, .43, rear - .45, rear - .055, solid=True)
            for leg in (a - .20, a + .17):
                prop("timber", leg, leg + .042, .015, .38, rear - .44, rear - .40, solid=True)
                prop("timber", leg, leg + .042, .015, .87, rear - .106, rear - .064, solid=True)
            prop("timber", a - .22, a + .22, .67, .87, rear - .107, rear - .067)
    elif style == 3:
        prop("timber", .39, 1.04, .045, 1.77, rear - .26, rear - .04, solid=True)
        for y in (.27, .73, 1.19, 1.57):
            prop("timber", .41, 1.06, y, y + .044, rear - .30, rear - .043)
            for i, a in enumerate((.46, .52, .59, .68, .78, .86)):
                prop(("blue", "rust", "light")[i % 3], a, a + .037,
                     y + .044, y + .18 + (i % 3) * .042, rear - .28, rear - .17)
        prop("timber", -.92, .11, .745, .795, rear - .61, rear - .055, solid=True)
        for left in (-.89, .015):
            prop("timber", left, left + .065, .023, .75, rear - .54, rear - .12, solid=True)
        prop("dark", -.68, -.64, .795, 1.06, rear - .29, rear - .25)
        round_prop("lamp", -.66, .19, 1.03, 1.18, (rear - .37, rear - .17))
        prop("light", -.34, -.10, .796, .827, rear - .48, rear - .29)
    else:
        prop("timber", -.83, .65, .085, .36, rear - 1.48, rear - .035, solid=True)
        prop("timber", -.85, .67, .36, .97, rear - .14, rear - .04, solid=True)
        prop("light", -.81, .63, .36, .485, rear - 1.46, rear - .128, solid=True)
        prop(accent, -.815, .635, .485, .514, rear - 1.47, rear - .61)
        for a in (-.48, .29):
            round_prop("light", a, .55, .485, .559, (rear - .47, rear - .20))
        prop("timber", .71, 1.05, .045, .58, rear - .54, rear - .12, solid=True)
        prop("dark", .87, .90, .58, .78, rear - .32, rear - .28)
        round_prop("lamp", .885, .19, .75, .91, (rear - .41, rear - .19))

    # A warm pendant and framed print remain in view through the far side of the doorway.
    lamp_y = ceiling - sill
    prop("dark", -.016, .016, lamp_y - .43, lamp_y, 1.94, 1.973)
    round_prop("lamp", 0.0, .28, lamp_y - .53, lamp_y - .41, (1.83, 2.08))
    prop("timber", -.35, .28, 1.53, 1.99, rear - .040, rear - .015)
    prop("light", -.32, .25, 1.56, 1.96, rear - .042, rear - .039)
    prop("blue", -.29, .21, 1.60, 1.92, rear - .044, rear - .041)
    prop("cream", -.29, .21, 1.60, 1.68, rear - .046, rear - .043)
    prop("rust", -.17, .04, 1.66, 1.81, rear - .046, rear - .043)
