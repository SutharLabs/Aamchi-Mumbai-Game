"""Ease surveyed road bends while keeping connections and protected edges."""

import math

from shapely.geometry import LineString, Point
from shapely.strtree import STRtree


def ease_road_lines(records, obstacles):
    """Return (name, samples, width) for each road, plus the accepted bend count.

    Junction approaches stay on their surveyed lines. Each eased bend must keep
    its original centerline within the road and its added pavement clear of parcels.
    """
    roads = [(name, tuple(map(tuple, points)), width) for name, points, width in records]
    source_lines = [LineString(points) for _, points, _ in roads]
    blocked = STRtree([shape.buffer(.18) for shape in obstacles if shape.is_valid and not shape.is_empty])
    eased = []
    count = 0
    for road_index, (name, points, width) in enumerate(roads):
        result = [points[0]]
        connected = source_lines[:road_index] + source_lines[road_index + 1:]
        for previous, corner, following in zip(points, points[1:], points[2:]):
            approach = tuple(b - a for a, b in zip(previous, corner))
            departure = tuple(b - a for a, b in zip(corner, following))
            approach_length = math.hypot(*approach)
            departure_length = math.hypot(*departure)
            shorter = min(approach_length, departure_length)
            if shorter < 1.2:
                result.append(corner)
                continue

            entering = tuple(v / approach_length for v in approach)
            leaving = tuple(v / departure_length for v in departure)
            cosine = sum(a * b for a, b in zip(entering, leaving))
            if not math.cos(math.radians(105)) < cosine < math.cos(math.radians(11)):
                result.append(corner)
                continue

            # A quadratic joins each straight at its tangent. Bound the centerline
            # deviation even for a wide or unusually long bend.
            per_metre = .25 * math.hypot(*(b - a for a, b in zip(entering, leaving)))
            lead = min(shorter * .40, 3.0, .34 / per_metre)
            start = tuple(c - d * lead for c, d in zip(corner, entering))
            stop = tuple(c + d * lead for c, d in zip(corner, leaving))
            sample_count = max(5, math.ceil(2 * lead / .24))
            arc = []
            for index in range(sample_count + 1):
                portion = index / sample_count
                remainder = 1.0 - portion
                arc.append(tuple(remainder**2 * a + 2 * remainder * portion * b + portion**2 * c
                                 for a, b, c in zip(start, corner, stop)))

            curve = LineString(arc)
            original = LineString((start, corner, stop))
            if any(original.distance(other) < .85 for other in connected):
                result.append(corner)
                continue
            radius = width * .5
            proposed = curve.buffer(radius, cap_style="flat", quad_segs=6)
            old = original.buffer(radius, cap_style="flat", quad_segs=6)
            gain = proposed.difference(old)
            if (not proposed.covers(Point(corner)) or gain.difference(old.buffer(.38)).area > .001
                    or len(blocked.query(gain, predicate="intersects"))):
                result.append(corner)
                continue
            result.extend(arc)
            count += 1
        result.append(points[-1])
        eased.append((name, tuple(result), width))
    return eased, count
