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
# Source file, in/out seconds, high/low pass Hz and target RMS.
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

# The last field is the nominal donor firing rate. Unreal sets the playback rate.
ENFIELD_CUTS = {
    "enfield-idle": ("royal.mp3", 11.96, 12.43, 19, 2900, .145, 925 / 120),
    "enfield-loaded": ("royal.mp3", 13.26, 13.73, 25, 3500, .17, 2220 / 120),
    "enfield-high": ("royal.mp3", 14.88, 15.24, 28, 4200, .19, 3780 / 120),
}
ENFIELD_CYCLE_SAMPLES = 512


def decoded_section(path, start, stop, floor, ceiling, minimum_seconds=.67):
    content = subprocess.check_output([
        "ffmpeg", "-v", "error", "-ss", str(start), "-i", str(path), "-t", str(stop - start),
        "-af", f"highpass=f={floor},lowpass=f={ceiling}", "-ac", "1", "-ar", str(RATE),
        "-f", "f32le", "-",
    ])
    samples = np.frombuffer(content, dtype="<f4").astype(np.float64)
    if samples.size < RATE * minimum_seconds:
        raise ValueError(f"Short source section in {path}")
    return samples - samples.mean()


def normalized_pcm(samples, rms):
    centered = samples - samples.mean()
    signal_rms = math.sqrt(np.mean(centered**2))
    if signal_rms < .0002 or not np.isfinite(signal_rms):
        raise ValueError("Silent or invalid source section")
    centered *= min(rms / signal_rms, .82 / max(np.max(np.abs(centered)), .0002))
    return np.rint(centered * 32767).astype("<i2")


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
    return normalized_pcm(loop, rms)


def recorded_exhaust_cycle(samples, nominal_hz, ceiling):
    # Find the strongest common firing rate in the short cut. The lower engine
    # harmonics are more reliable than the attenuated fundamental.
    window = np.hanning(len(samples))
    weighted = samples * window
    spectrum_size = 2**17
    frequency_bins = np.fft.rfftfreq(spectrum_size, 1 / RATE)
    magnitudes = np.abs(np.fft.rfft(weighted, n=spectrum_size))
    rates = nominal_hz * np.linspace(.90, 1.10, 129)
    calibration_orders = np.arange(2, 14)
    order_magnitudes = np.interp(rates[:, None] * calibration_orders, frequency_bins, magnitudes)
    strength = np.sum(order_magnitudes**2 / calibration_orders, axis=1)
    firing_hz = rates[np.argmax(strength)]

    # Retain the recording's engine harmonics at this rate. Unrelated noise and
    # the rise and fall across the source cut do not belong in a firing cycle.
    phase = np.arange(len(weighted)) * (firing_hz / RATE)
    orders = np.arange(1, 1 + min(ENFIELD_CYCLE_SAMPLES // 2 - 1, int(ceiling / firing_hz)))
    harmonics = np.exp(-2j * np.pi * np.outer(orders, phase)) @ weighted
    coefficients = np.zeros(ENFIELD_CYCLE_SAMPLES // 2 + 1, dtype=complex)
    coefficients[orders] = harmonics * (ENFIELD_CYCLE_SAMPLES / window.sum())
    return np.fft.irfft(coefficients, n=ENFIELD_CYCLE_SAMPLES)


def enfield_cycles(source_dir):
    cycles = {}
    for name, (file, start, end, floor, ceiling, rms, firing_hz) in ENFIELD_CUTS.items():
        samples = decoded_section(source_dir / file, start, end, floor, ceiling, minimum_seconds=.30)
        cycles[name] = recorded_exhaust_cycle(samples, firing_hz, ceiling), rms

    reference, _ = cycles["enfield-loaded"]
    reference = np.roll(reference, -np.argmax(reference))
    reference_spectrum = np.fft.rfft(reference)
    for name, (cycle, rms) in cycles.items():
        alignment = np.fft.irfft(np.conj(reference_spectrum) * np.fft.rfft(cycle))
        yield name, normalized_pcm(np.roll(cycle, -np.argmax(alignment)), rms)


def write_pcm(output_dir, name, samples):
    with wave.open(str(output_dir / (name + ".wav")), "wb") as writer:
        writer.setparams((1, 2, RATE, len(samples), "NONE", "not compressed"))
        writer.writeframes(samples.tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--enfield-only", action="store_true")
    args = parser.parse_args()
    for name, cycle in enfield_cycles(args.source_dir):
        write_pcm(args.output_dir, name, cycle)
        print(f"{name}: one {len(cycle)}-sample exhaust cycle")
    if not args.enfield_only:
        for name, (file, start, end, floor, ceiling, rms) in CUTS.items():
            source = (args.output_dir / file.removeprefix("game:") if file.startswith("game:")
                      else args.source_dir / file)
            loop = joined_loop(decoded_section(source, start, end, floor, ceiling), rms)
            write_pcm(args.output_dir, name, loop)
            print(f"{name}: {len(loop) / RATE:.2f}s")


if __name__ == "__main__":
    main()
