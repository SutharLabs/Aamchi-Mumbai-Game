"""Generate the original Type-C photometry for the Mumbai streetlamp models."""

from math import cos, exp, radians, sin, tan
from pathlib import Path
from textwrap import wrap


OUTPUT = (Path(__file__).resolve().parents[2] / "assets/generated/mumbai-streetlights-v001"
          / "MumbaiRoadwayCutoff.ies")
VERTICAL_ANGLES = tuple(range(0, 181, 2))
HORIZONTAL_ANGLES = tuple(range(0, 361, 5))


def smooth_edge(start, end, value):
    t = min(1.0, max(0.0, (value - start) / (end - start)))
    return t * t * (3.0 - 2.0 * t)


def distribution(along_road, toward_road):
    """Relative intensity for horizontal distances divided by mounting height."""
    center = 0.27
    width = 0.67 if toward_road < center else 1.00
    contour = (along_road / 1.87) ** 2 + ((toward_road - center) / width) ** 2
    soft_cutoff = 1.0 - smooth_edge(0.36, 1.0, contour)
    # A wide batwing distributes more candela down the road past the lens.
    shoulder = 0.62 + 0.38 * (1.0 - exp(-(along_road / 0.78) ** 2))
    return shoulder * soft_cutoff


def intensity(horizontal, vertical):
    if vertical >= 70:
        return 0.0
    # UE Type-C C270 points from the mast toward the road at a downward aim.
    azimuth = radians(horizontal - 180)
    slope = tan(radians(vertical))
    upward_cutoff = 1.0 - smooth_edge(65.0, 70.0, vertical)
    return distribution(cos(azimuth) * slope, sin(azimuth) * slope) * upward_cutoff


def write_profile(destination):
    relative = [[intensity(horizontal, vertical) for vertical in VERTICAL_ANGLES]
                for horizontal in HORIZONTAL_ANGLES]
    scale = 1500.0 / max(max(row) for row in relative)
    contents = [
        "IESNA:LM-63-2002",
        "[TEST] ORIGINAL-RANWAR-ROADWAY-CUTOFF-V001",
        "[MANUF] Aamchi Mumbai Game",
        "[LUMCAT] MUMBAI-ROADWAY-CUTOFF",
        "[LUMINAIRE] Original photometric approximation for a shielded Mumbai roadway LED head",
        "[OTHER] Synthetic Type C distribution, 1500 cd peak before Unreal component scaling",
        "TILT=NONE",
        f"1 -1 1 {len(VERTICAL_ANGLES)} {len(HORIZONTAL_ANGLES)} 1 2 0.24 0.52 0.06",
        "1 1 45",
    ]
    for angles in (VERTICAL_ANGLES, HORIZONTAL_ANGLES):
        contents.extend(wrap(" ".join(str(angle) for angle in angles), width=110))
    for row in relative:
        contents.extend(wrap(" ".join(f"{value * scale:.2f}" for value in row), width=110))
    destination.write_text("\n".join(contents) + "\n", encoding="ascii", newline="\n")


if __name__ == "__main__":
    write_profile(OUTPUT)
