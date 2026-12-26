"""Metric, independently placeable metal roof and flat grille modules."""

from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class Part:
    name: str
    finish: str
    vertices: tuple
    faces: tuple


FINISHES = {
    "sheet": ((0.26, 0.17, 0.12), 0.77, 0.54),
    "frame": ((0.17, 0.29, 0.28), 0.78, 0.34),
    "trim": ((0.20, 0.20, 0.17), 0.75, 0.54),
    "grille": ((0.12, 0.15, 0.14), 0.68, 0.48),
}


def _sweep(name, finish, low, high, section):
    """Sweep a depth-height profile along the width, with outward face winding."""
    edges = zip(section, section[1:] + section[:1])
    if sum(y0 * z1 - y1 * z0 for (y0, z0), (y1, z1) in edges) < 0:
        section = section[::-1]
    count = len(section)
    vertices = tuple((x, y, z) for x in (low, high) for y, z in section)
    caps = tuple(reversed(range(count))), tuple(range(count, 2 * count))
    sides = tuple((i, (i + 1) % count, (i + 1) % count + count, i + count)
                  for i in range(count))
    return Part(name, finish, vertices, (*caps, *sides))


def _box(name, finish, x0, x1, y0, y1, z0, z1):
    return _sweep(name, finish, x0, x1, ((y0, z0), (y1, z0), (y1, z1), (y0, z1)))


def corrugated_panel(width=1.20, depth=2.40, ribs=8, fall=0.20):
    """Closed sheet with ribbed sides, starting at the underside of its rear edge."""
    pattern = ((0.0, 0.0), (0.18, 0.0), (0.36, 0.021), (0.64, 0.021), (0.82, 0.0))
    profile = [((i + p) * width / ribs, h)
               for i in range(ribs) for p, h in pattern] + [(width, 0.0)]
    vertices = tuple(vertex for x, h in profile for vertex in (
        (x, 0, h), (x, depth, h - fall), (x, 0, h + 0.004), (x, depth, h - fall + 0.004),
    ))
    faces = [(1, 0, 2, 3)]
    for i in range(0, len(vertices) - 4, 4):
        faces.extend(((i, i + 1, i + 5, i + 4), (i + 2, i + 6, i + 7, i + 3),
                      (i, i + 4, i + 6, i + 2), (i + 5, i + 1, i + 3, i + 7)))
    last = len(vertices) - 4
    faces.append((last, last + 1, last + 3, last + 2))
    return (Part("Corrugated Panel", "sheet", vertices, tuple(faces)),)


def support_post(height=1.96):
    """A square post and bearing plates on a deck-height, centreline pivot."""
    return (
        _box("Bearing Post", "frame", -0.036, 0.036, -0.036, 0.036, 0.009, height - 0.008),
        _box("Post Base Plate", "trim", -0.062, 0.062, -0.062, 0.062, 0, 0.009),
        _box("Post Head Plate", "frame", -0.045, 0.045, -0.054, 0.054, height - 0.008, height),
    )


def beam(length=4.80, depth=0.115, height=0.095):
    return (_box("Bearing Beam", "frame", 0, length, -depth / 2, depth / 2, 0, height),)


def purlin(length=4.80):
    return (_box("Purlin", "frame", 0, length, -0.021, 0.021, 0, 0.032),)


def sloped_rafter(depth=2.40, fall=0.20):
    return (_sweep("Sloped Rafter", "frame", -0.023, 0.023,
                   ((0, -0.062), (depth, -fall - 0.062), (depth, -fall), (0, 0))),)


def wall_flashing(length=4.80):
    """The return rises against the wall while the apron covers the rear ribs."""
    profile = ((-0.106, -0.106), (-0.102, -0.106), (-0.102, 0.022),
               (0.20, 0.006), (0.20, 0.012), (-0.106, 0.029))
    return (_sweep("Folded Wall Flashing", "trim", 0, length, profile),)


def drip_edge(length=4.80):
    """A thin folded edge under the front of the roof sheet."""
    profile = ((-0.068, 0.002), (0.012, 0.002), (0.012, -0.054),
               (0.022, -0.060), (0.018, -0.065), (0.005, -0.058),
               (0.005, -0.005), (-0.068, -0.005))
    return (_sweep("Folded Drip Edge", "trim", 0, length, profile),)


def flat_window_grille(width=1.45, height=1.60, *, clip_left=True, clip_right=True):
    """Straight steel bars and a rectangular frame with optional jamb mounting tabs."""
    stile = 0.032
    rail = (-0.018, 0.018)
    parts = [
        _box("Sill Rail", "grille", 0, width, *rail, 0, stile),
        _box("Head Rail", "grille", 0, width, *rail, height - stile, height),
        _box("Left Stile", "grille", 0, stile, *rail, stile, height - stile),
        _box("Right Stile", "grille", width - stile, width, *rail, stile, height - stile),
        _box("Centre Tie", "grille", stile, width - stile, -0.016, -0.002,
             height / 2 - 0.007, height / 2 + 0.007),
    ]
    clear = width - 2 * stile
    bays = ceil(clear / 0.13)
    for i in range(1, bays):
        x = stile + clear * i / bays
        parts.append(_box(f"Straight Bar {i}", "grille", x - 0.0075, x + 0.0075, -0.0075, 0.0075,
                          stile, height - stile))
    for side, enabled, start, stop in (("Left", clip_left, -0.022, stile),
                                       ("Right", clip_right, width - stile, width + 0.022)):
        if enabled:
            for z in (0.18, height - 0.20):
                parts.append(_box(f"{side} Jamb Tab", "grille", start, stop, -0.038, 0.012, z, z + 0.023))
    return tuple(parts)


def standard_modules():
    """Default freestanding module dimensions for the library exports."""
    return {
        "corrugated-roof-panel": (corrugated_panel(), "Rear-left underside of roofing sheet."),
        "post-with-plates": (support_post(), "Centre of bearing plate at deck height."),
        "bearing-beam": (beam(), "Left end on the lower centreline."),
        "purlin": (purlin(), "Left end on the lower centreline."),
        "sloped-rafter": (sloped_rafter(), "Rear end on the upper centreline."),
        "wall-flashing": (wall_flashing(), "Left end at the datum of the roof's rear edge."),
        "front-drip-edge": (drip_edge(), "Left end at the datum of the roof's front edge."),
        "flat-window-grille": (flat_window_grille(), "Lower-left corner on the guards' centre plane."),
    }
