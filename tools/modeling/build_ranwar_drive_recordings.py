"""Prepare Ranwar engine loops from the credited public recording files.

Run with the Blender Python interpreter (NumPy) and ffmpeg on PATH. The
source directory contains the filenames in CUTS. The engine WAVs are the
only files written to the output directory.
"""

import argparse
import math
from pathlib import Path
import subprocess
import wave

import numpy as np


RATE = 24_000
# Source file, in/out seconds, high/low pass Hz, target RMS.
CUTS = {
    "activa-idle": ("activa.ogg", 5.58, 7.16, 39, 4100, .135),
    "activa-loaded": ("activa.ogg", 30.02, 31.46, 55, 4400, .16),
    "activa-high": ("activa.ogg", 36.90, 39.10, 64, 4600, .17),
    "bajaj-idle": ("bajaj-idle.mp3", 4.68, 7.12, 41, 4250, .13),
    "bajaj-loaded": ("bajaj-drive.mp3", 9.06, 10.02, 52, 4200, .16),
    "best-electric-idle": ("electric.mp3", 259.65, 263.35, 36, 185, .045),
    "best-electric-loaded": ("electric.mp3", 350.75, 353.10, 50, 315, .072),
    "chetak-idle": ("vespa.mp3", 2.53, 3.28, 42, 2600, .115),
    "chetak-loaded": ("vespa.mp3", 3.46, 4.39, 55, 4600, .16),
    "diesel-bus-idle": ("diesel-bus-idle.mp3", 1.47, 4.45, 39, 2200, .14),
    "diesel-bus-loaded": ("bus-diesel.mp3", 461.08, 463.09, 48, 365, .13),
    "enfield-idle": ("royal.mp3", 11.83, 12.83, 23, 3150, .15),
    "enfield-loaded": ("royal.mp3", 14.91, 15.91, 31, 3850, .17),
    "light-diesel-idle": ("diesel.mp3", 3.68, 6.35, 32, 3950, .13),
    "light-diesel-loaded": ("diesel.mp3", 26.47, 28.56, 36, 4050, .15),
    "pulsar-idle": ("game:scooter-idle.wav", .14, 2.03, 49, 4600, .115),
    "pulsar-loaded": ("pulsar.ogg", 8.08, 10.62, 60, 4500, .16),
    "rx100-idle": ("rx100.ogg", .34, 1.27, 72, 4450, .115),
    "rx100-loaded": ("rx100.ogg", 2.97, 3.75, 62, 4600, .16),
    "rx100-high": ("rx100.ogg", 9.40, 10.61, 71, 4650, .17),
    "thar-idle": ("bmw-idle.mp3", .10, 2.89, 26, 3450, .14),
    "thar-loaded": ("bmw-mid.mp3", .11, 1.98, 31, 3800, .16),
    "thar-high": ("bmw-high.mp3", .10, 1.94, 40, 4200, .18),
}


def decoded_section(path, start, stop, floor, ceiling):
    content = subprocess.check_output([
        "ffmpeg", "-v", "error", "-ss", str(start), "-i", str(path), "-t", str(stop - start),
        "-af", f"highpass=f={floor},lowpass=f={ceiling}", "-ac", "1", "-ar", str(RATE),
        "-f", "f32le", "-",
    ])
    samples = np.frombuffer(content, dtype="<f4").astype(np.float64)
    if samples.size < RATE * .67:
        raise ValueError(f"Short source section in {path}")
    return samples - samples.mean()


def joined_loop(samples, rms):
    # Find the closest phase alignment near the tail. The smooth overlap
    # weights sum to one, so correlated firing pulses keep their level.
    overlap = round(.09 * RATE)
    search = min(round(.065 * RATE), samples.size - overlap - RATE // 2)
    first = samples[:overlap]
    region = samples[-overlap-search:]
    energies = np.convolve(region**2, np.ones(overlap), mode="valid")
    scores = np.correlate(region, first, mode="valid") / np.sqrt(
        np.maximum(energies * np.dot(first, first), 1e-12))
    tail = len(samples) - len(region) + int(np.argmax(scores))
    t = np.linspace(0, 1, overlap)
    blend = .5 - .5 * np.cos(math.pi * t)
    loop = np.concatenate(((1 - blend) * samples[tail:tail+overlap] + blend * first,
                           samples[overlap:tail]))
    loop -= loop.mean()
    signal_rms = math.sqrt(np.mean(loop**2))
    if signal_rms < .0002 or not np.isfinite(signal_rms):
        raise ValueError("Silent or invalid source section")
    loop *= min(rms / signal_rms, .82 / max(np.max(np.abs(loop)), .0002))
    return np.rint(loop * 32767).astype("<i2")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    for name, (file, start, end, floor, ceiling, rms) in CUTS.items():
        source = (args.output_dir / file.removeprefix("game:") if file.startswith("game:")
                  else args.source_dir / file)
        loop = joined_loop(decoded_section(source, start, end, floor, ceiling), rms)
        with wave.open(str(args.output_dir / (name + ".wav")), "wb") as writer:
            writer.setparams((1, 2, RATE, len(loop), "NONE", "not compressed"))
            writer.writeframes(loop.tobytes())
        print(f"{name}: {len(loop) / RATE:.2f}s")


if __name__ == "__main__":
    main()
