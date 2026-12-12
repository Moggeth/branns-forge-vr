"""Bake a short, spatial mono response for each gate (Python + NumPy)."""
from pathlib import Path
import wave

import numpy as np

RATE = 32000
TAU = 2 * np.pi
# MIDI root, rhythm in seconds, melodic intervals, instrument, air colour
CUES = {
    "pinewood_ruins": (57, (0, .32, .75), (0, 7, 14), "wood", 690),
    "sandstone_quarry": (50, (0, .19, .59), (0, 12, 7), "stone", 1250),
    "enchanted_kitchen": (74, (0, .20, .33, .64), (0, 5, 7, 12), "china", 1660),
    "mushroom_glade": (64, (0, .24, .57, .68), (7, 2, 0, 12), "drop", 940),
    "crystal_hollow": (69, (0, .18, .38, .73), (7, 14, 19, 24), "glass", 2430),
    "sky_garden": (62, (0, .43, .85), (0, 12, 19), "flute", 1300),
    "ember_foundry": (45, (0, .24, .53), (0, -5, 7), "brass", 420),
    "forge_yard": (57, (0, .29, .65), (0, 4, 7), "brass", 850),
    "orchard_highlands": (67, (0, .21, .55, .76), (0, 7, 4, 12), "wood", 1270),
    "gloamfen": (52, (0, .53, .86), (12, 3, 0), "flute", 365),
    "starfall_ridge": (76, (0, .16, .36, .52, .82), (12, 7, 2, 0, -5), "glass", 2040),
    "cloudbreak_keep": (43, (0, .37, .65), (0, 7, 12), "stone", 235),
    "museum": (62, (0, .24, .52, .94), (0, 7, 12, 15), "brass", 890),
    "bellworks": (74, (0, .23, .44, .73), (0, 4, 7, 12), "bell", 1530),
}
# Mode ratios, natural decay and mallet rise time
MODES = {
    "glass": ((1, 2.002, 3.65, 5.86), .52, .012),
    "brass": ((1, 1.5, 2.01, 2.77, 4.21, 5.65), .49, .009),
    "china": ((1, 2.7, 4.84, 6.95), .26, .004),
    "wood": ((1, 2, 3.94, 5.1), .27, .009),
    "drop": ((1, 2, 3), .14, .015),
    "flute": ((1, 2, 3), .58, .14),
    "stone": ((1, 2.02, 3.43, 5.08), .32, .016),
    "bell": ((1, 2.004, 2.38, 3.0, 4.0), .47, .007),
}


def voice(name, seed):
    rng = np.random.default_rng(seed)
    t = np.arange(3 * RATE) / RATE
    root, starts, intervals, instrument, colour = CUES[name]
    ratios, decay, rise = MODES[instrument]
    # Air rushing through a tuned cavity before the first strike.
    spectrum = np.fft.rfft(rng.standard_normal(t.size))
    bins = np.fft.rfftfreq(t.size, 1 / RATE)
    air = np.fft.irfft(spectrum * np.exp(-((bins - colour) / (.61 * colour)) ** 2))
    mix = .08 * air / air.std() * np.exp(-((t - .53) / .31) ** 2)
    for delay, semitones in zip(starts, intervals):
        hz = 440 * 2 ** ((root + semitones - 69) / 12)
        age = (t - delay - .25).clip(min=0)
        phase = age + .00037 * np.sin(26 * age) if instrument == "flute" else age
        if instrument == "drop":
            phase = age + .018 * np.exp(-age / .041)
        for i, ratio in enumerate(ratios):
            if ratio * hz > RATE * .44:
                continue
            env = (1 - np.exp(-age / rise)) * np.exp(-age * (1 + i * .54) / decay)
            mix += np.sin(TAU * hz * ratio * phase) * env / (i + 1) ** 1.6
    # Diffuse stereo playback is handled by the in-world source.
    ir = rng.normal(size=t.size) * np.exp(-t / .31)
    ir[:1200] = 0
    ir /= np.linalg.norm(ir)
    wet = np.fft.irfft(np.fft.rfft(mix, t.size * 2) * np.fft.rfft(ir, t.size * 2))
    mix += .32 * wet[:t.size]
    mix *= np.clip(np.minimum(t / .08, (3 - t) / .46), 0, 1)
    return mix * min(.81 / abs(mix).max(), .112 / np.mean(mix ** 2) ** .5)


if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[3] / "godot/portal_kit/chimes"
    folder.mkdir(parents=True, exist_ok=True)
    for seed, name in enumerate(CUES, 427):
        samples = voice(name, seed)
        with wave.open(str(folder / (name + ".wav")), "wb") as file:
            file.setparams((1, 2, RATE, 0, "NONE", "PCM"))
            file.writeframes((samples * 32767).astype("<i2").tobytes())
        print(name, round(float(abs(samples).max()), 3))
