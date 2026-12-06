"""Street-facing Yacht Restobar bay in the green veranda wing of Ferns Mansion."""

from L2_facades import Bucket, M
from ranwar_yacht_interior import ROOM_FLOOR, THRESHOLD_SEAM, build_room


FERNS_WAY = 255362057
SPAN = (18.13, 21.91)
ENTRY = (20.05, 21.32)
SIGN_UVS = ((1, 0), (0, 0), (0, 1), (1, 1))


def patterned_jamb(frame, buckets, start, finish):
    """Grouped original gray and cream tile patterns, with a thin mortar line."""
    frame.quad(buckets["mortar"], start, finish, 0.30, 2.23, 0.624)
    columns = max(1, round((finish - start) / 0.156))
    for column in range(columns):
        a = start + column * (finish - start) / columns + 0.003
        b = start + (column + 1) * (finish - start) / columns - 0.003
        for row in range(12):
            low = 0.309 + row * 0.156
            high = low + 0.150
            mid_x, mid_y = (a + b) / 2, (low + high) / 2
            frame.quad(buckets["cream"], a, b, low, high, 0.628)
            if (row + column) % 3 == 0:
                points = ((a, mid_y), (mid_x, low), (b, mid_y), (mid_x, high))
            elif (row + column) % 3 == 1:
                points = ((a, low), (b, low), (a, high))
            else:
                points = ((a, mid_y), (b, high), (b, mid_y), (a, low))
            buckets["tile"].face([frame.p(x, y, 0.631) for x, y in points], frame.nb)


def build(collection, front):
    """Return bay meshes placed on the supplied established Ferns frontage frame."""
    palette = {
        "wall": ((0.61, 0.565, 0.50), 0.92),
        "mortar": ((0.34, 0.316, 0.290), 0.92),
        "cream": ((0.72, 0.681, 0.630), 0.86),
        "tile": ((0.405, 0.379, 0.354), 0.91),
        "floor": ((0.167, 0.158, 0.147), 0.86),
        "wood": ((0.298, 0.178, 0.116), 0.74),
        "blue": ((0.145, 0.345, 0.485), 0.79),
        "iron": ((0.101, 0.096, 0.081), 0.68),
    }
    buckets = {name: Bucket(f"Ferns_Yacht_{name}", M(f"yacht_{name}", *finish))
               for name, finish in palette.items()}
    artwork = Bucket("Ferns_Yacht_sign", M("yacht_sign", (1, 1, 1), 0.7, tex="ranwar_yacht_sign.png"))
    window_art = Bucket("Ferns_Yacht_Window_Print", M("yacht_window_print", (1, 1, 1), 0.58,
                                                   tex="ranwar_yacht_windows.png"))
    a, b = SPAN
    door_start, door_end = ENTRY
    buckets["sign"] = artwork
    buckets["window_print"] = window_art

    # The host cuts only this door from its ground façade. The visible room
    # extends into the building and has its own enclosing rear wall.
    for start, end in ((a, door_start), (door_end, b)):
        front.box(buckets["wall"], start, end, 0, 2.24, 0.035, 0.611, "FLRTBK")
    treads = ((0.108, 0.089, 0.98), (0.215, 0.089, 0.85), (ROOM_FLOOR, THRESHOLD_SEAM, 0.72))
    for index, (height, trailing_edge, leading_edge) in enumerate(treads):
        front.box(buckets["floor"], door_start - 0.075, door_end + 0.075, index * 0.105,
                  height, trailing_edge, leading_edge, "FLRTBK")
    front.box(buckets["cream"], door_start - 0.05, door_end + 0.056, 2.13, 2.33, 0.10, 0.672, "FLRTBK")
    for edge in ENTRY:
        front.box(buckets["wood"], edge - 0.034, edge + 0.034, 0.32, 2.17,
                  0.55, 0.69, "FLRTBK")
    front.box(buckets["wood"], door_start + 0.03, door_start + 0.072, 0.325, 2.136,
              0.21, 0.664, "FLRTBK")
    for y in (0.49, 1.90):
        front.box(buckets["iron"], door_start + 0.034, door_start + 0.094, y, y + 0.046,
                  0.614, 0.676, "FLRTBK")
    patterned_jamb(front, buckets, 19.76, door_start - 0.057)
    patterned_jamb(front, buckets, door_end + 0.064, b - 0.026)

    # The gold/blue heritage graphics are opaque films on the paired windows.
    for start, end in ((18.22, 18.92), (18.98, 19.70)):
        front.box(buckets["wood"], start, end, 0.81, 2.06, 0.590, 0.669, "FLRTB")
        front.quad(window_art, start + 0.034, end - 0.034, 0.865, 2.016, 0.674, uv=SIGN_UVS)
        front.box(buckets["cream"], start - 0.022, end + 0.022, 2.047, 2.207, 0.59, 0.74, "FLRTB")
    front.box(buckets["blue"], 19.70, 21.89, 2.28, 3.055, 0.025, 0.693, "FLRTBK")
    front.box(buckets["blue"], 19.67, 21.92, 3.047, 3.10, 0.025, 0.727, "FLRTB")
    front.quad(artwork, 19.715, 21.875, 2.293, 3.036, 0.696, uv=SIGN_UVS)
    buckets.update({f"interior_{part}": bucket for part, bucket in build_room(front).items()})

    objects = []
    solid_parts = {"floor", "wall", "wood", "interior_room_shell", "interior_dark_metal",
                   "interior_table_edges", "interior_cold_blue"}
    for part, bucket in buckets.items():
        obj = bucket.build(collection)
        if obj is not None:
            obj.name = f"V1_Yacht_{part}"
            if part in solid_parts:
                obj["osm_way"] = FERNS_WAY
            objects.append(obj)
    return objects
