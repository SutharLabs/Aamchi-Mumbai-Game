"""Site-specific shop signage at the Bazar Road and Chapel Road junction."""

import math


JEFF_WAY = 636625088
JEFF_EDGE = ((159.03, -479.29), (161.93, -470.41))
JEFF_CENTER = 1.54


def build_junction_shop_signs(collection, scene):
    from bandra_studio import write_sign
    from L2_facades import Bucket, Frame, M

    building = next(row for row in scene["buildings"] if row["way"] == JEFF_WAY)
    if any(list(point) not in building["fp"] for point in JEFF_EDGE):
        raise ValueError("Review the Jeff Caterers fascia against the changed Bazar Road footprint.")
    start, end = JEFF_EDGE
    length = math.dist(start, end)
    direction = tuple((b - a) / length for a, b in zip(start, end, strict=True))
    frame = Frame(start, direction, (-direction[1], direction[0]))
    enamel = Bucket("V1_JeffCaterers_Enamel", M("jeff_caterers_enamel", (0.88, 0.81, 0.66), 0.74))
    frame_ink = Bucket("V1_JeffCaterers_Frame", M("jeff_caterers_frame", (0.18, 0.105, 0.047), 0.68))
    ink = Bucket("V1_JeffCaterers_Lettering", M("jeff_caterers_lettering", (0.21, 0.07, 0.038), 0.72))
    left, right = JEFF_CENTER - 1.11, JEFF_CENTER + 1.11
    frame.box(frame_ink, left - 0.03, right + 0.03, 2.46, 2.94, 0.055, 0.101)
    frame.quad(enamel, left, right, 2.49, 2.91, 0.105)
    # The period photo supplies the broad sign treatment. Use original lettering.
    write_sign(frame, ink, "JEFF CATERERS", JEFF_CENTER, 2.59, 0.108, 2.00, 0.22)
    return [bucket.build(collection) for bucket in (frame_ink, enamel, ink)]
