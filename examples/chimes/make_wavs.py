"""
The two recorded sounds of chimes, made instead of recorded: main/sounds/tick.wav, the clock, and main/sounds/bell.wav.
22050 Hz, 16 bits, mono. They lie there ready; run this after a change here:

    python3 make_wavs.py
"""
import math
import os
import struct
import wave

RATE = 22050


def write(name, seconds, sample):
    """A WAV of sample(t), -1..1, its last 20 ms going down to silence."""
    count = int(seconds * RATE)
    values = [sample(i / RATE) * min(1.0, (count - i) / (0.02 * RATE)) for i in range(count)]
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main", "sounds", name)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", round(32767 * v)) for v in values))


def struck(t, partials):
    """Something struck: partials of (Hz, loudness, the seconds in which it falls to 1/e), begun over 1 ms."""
    return min(1.0, t / 0.001) * sum(a * math.sin(2 * math.pi * hz * t) * math.exp(-t / fall) for hz, a, fall in partials)


# quiet: it comes every second under the music
write("tick.wav", 0.1, lambda t: struck(t, [(2100, 0.10, 0.006), (3350, 0.06, 0.004), (980, 0.05, 0.012)]))
# the partials of a bell are no whole multiples of each other: the hum, the strike, the minor third, the fifth, the octave
write("bell.wav", 0.8, lambda t: struck(t, [(392, 0.12, 0.50), (784, 0.26, 0.32), (932, 0.14, 0.24), (1175, 0.10, 0.18), (1568, 0.14, 0.14), (2093, 0.06, 0.08)]))
