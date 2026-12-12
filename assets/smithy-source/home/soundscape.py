"""Build original, periodic mono source beds with Python 3 and NumPy."""
import argparse
import wave
from pathlib import Path
import numpy as np

RATE = 24000
N = RATE * 24
T = np.arange(N) / RATE
TAU = 2 * np.pi
RNG = np.random.default_rng(2472)


def bed(lo, hi):
    # Circular band-limited noise avoids a seam on the sample boundary.
    freq = np.fft.rfftfreq(N, 1 / RATE)
    shape = (1 - np.exp(-(freq / lo)**4)) / np.sqrt(1 + (freq / hi)**5)
    sig = np.fft.irfft(shape * np.fft.rfft(RNG.standard_normal(N)))
    return sig / sig.std()


def event(out, start, sig):
    ids = (round(start * RATE) + np.arange(len(sig))) % N
    out[ids] += sig


def water():
    rush = .31 * bed(100, 350) + .16 * bed(650, 2600) + .08 * bed(3800, 7200)
    rush *= .82 + .13 * np.cos(TAU * T * .75) + .05 * np.sin(TAU * T * 5 / 24)
    for i in range(620):
        # Air pockets released under the paddles.
        t = np.arange(2400) / RATE
        f = RNG.uniform(340, 1450)
        sig = np.sin(TAU * f * (t + 1.3 * t*t))
        event(rush, RNG.uniform(0, 24), sig * RNG.uniform(.05, .34) * np.exp(-t * 66))
    for i in range(18):
        t = np.arange(4800) / RATE
        event(rush, i / .75 + .12, .32 * np.sin(TAU * (117*t + 6*t*t)) * np.exp(-t*30))
    return rush


def coals():
    glow = (.21 * bed(66, 182) + .086 * bed(560, 2600)) * (1 + .15 * np.sin(TAU*T/3))
    for i in range(254):
        t = np.arange(3000) / RATE
        crackle = RNG.standard_normal(t.size) + .6 * np.sin(TAU * RNG.uniform(510, 2340)*t)
        sig = crackle * np.exp(-t * RNG.uniform(70, 395)) * RNG.uniform(.03, .65)
        start = RNG.uniform(0, 24)
        event(glow, start, sig)
        if i % 4 == 0:
            event(glow, start + RNG.uniform(.03, .105), sig*.46)
    return glow


def canopy():
    wind = (.21*bed(170, 740) + .08*bed(1850, 3200))
    wind *= .67 + .19*np.sin(TAU*T*3/24) + .14*np.sin(TAU*T*5/24)
    for start, f in ((1.5, 2200), (8.5, 1720), (17.7, 2310)):
        for i in range(3):
            t = np.arange(3800) / RATE
            freq = f + i * 90 + 300 * np.sin(t * 24 + i) + 33 * np.sin(184*t)
            phase = TAU * np.cumsum(freq) / RATE
            event(wind, start + .24*i, .22 * (np.sin(phase) + .10 * np.sin(phase*2)) * np.sin(np.pi*t/t[-1])**2)
    return wind


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("output", type=Path)
    folder = ap.parse_args().output
    folder.mkdir(parents=True, exist_ok=True)
    for name, generator in (("water", water), ("coals", coals), ("canopy", canopy)):
        samples = generator()
        samples = np.tanh(samples * .16 / samples.std())
        data = np.rint(samples * 29000).astype("<i2")
        with wave.open(str(folder / (name + ".wav")), "wb") as w:
            w.setparams((1, 2, RATE, N, "NONE", "PCM"))
            w.writeframes(data.tobytes())
        print(name, len(data), "peak", abs(data).max())