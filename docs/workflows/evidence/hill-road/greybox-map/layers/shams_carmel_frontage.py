"""Shared Hill Road setback for the Sham's Palace and Carmel entrance walls."""

import math

from L2_facades import Frame


TERRACE_START = (-14.72, 4.24)
TERRACE_END = (-15.53, 31.44)
ADDRESS_PIER = 8.12
# Combined curb chord across the two gate frontages, where the roadway bends.
GATE_CHORD_DEGREES = -3.714


def terrace_frame():
    span = math.dist(TERRACE_START, TERRACE_END)
    tangent = tuple((end - start) / span for start, end in zip(TERRACE_START, TERRACE_END))
    return Frame(TERRACE_START, tangent, (tangent[1], -tangent[0]))


def gate_frontage_frame():
    terrace = terrace_frame()
    x, neg_z, _ = terrace.p(ADDRESS_PIER, 0.0, 0.0)
    angle = math.radians(GATE_CHORD_DEGREES)
    tangent = (math.sin(angle), math.cos(angle))
    # Keep the existing address-pier center and its join to the restaurant terrace.
    origin = (x - ADDRESS_PIER * tangent[0], -neg_z - ADDRESS_PIER * tangent[1])
    return Frame(origin, tangent, (tangent[1], -tangent[0]))
