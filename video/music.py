"""Subtle original background bed: tanpura-like drone + soft warm pad. Writes audio/music.wav."""
import math
import pathlib
import random
import struct
import wave

SR, DUR = 22050, 185
OUT = pathlib.Path(__file__).parent / "audio" / "music.wav"
random.seed(7)
SA = 130.81  # C3
# Pad chords (ratios to Sa): I, vi, IV, V  (warm, hopeful)
CHORDS = [[1, 5 / 4, 3 / 2], [5 / 6, 1, 5 / 4], [4 / 3, 5 / 3, 2], [3 / 2, 15 / 8, 9 / 4]]
CHORD_LEN = 8.0
PLUCKS = [(SA * 3 / 2 / 2, 0.0), (SA, 1.0), (SA, 2.0), (SA / 2, 3.0)]  # Pa, Sa, Sa, low Sa every 4 s

frames = bytearray()
for n in range(SR * DUR):
    t = n / SR
    v = 0.0
    # drone plucks with harmonics and slow decay
    cyc = t % 4.0
    for f, at in PLUCKS:
        d = cyc - at
        if d >= 0:
            env = math.exp(-d * 1.1)
            for h, a in ((1, 1), (2, 0.5), (3, 0.3), (4, 0.15)):
                v += 0.05 * a * env * math.sin(2 * math.pi * f * h * t)
    # pad: crossfaded chords, gentle tremolo
    ci = int(t // CHORD_LEN)
    ph = (t % CHORD_LEN) / CHORD_LEN
    for k, w in ((ci, 1 - max(0, ph - 0.85) / 0.15), (ci + 1, max(0, ph - 0.85) / 0.15)):
        for r in CHORDS[k % 4]:
            f = SA * 2 * r
            v += 0.03 * w * (math.sin(2 * math.pi * f * t) + 0.3 * math.sin(2 * math.pi * f * 2.003 * t))
    v *= 0.85 + 0.15 * math.sin(2 * math.pi * 0.1 * t)
    fade = min(1, t / 3, (DUR - t) / 4)
    s = max(-1, min(1, v * fade))
    frames += struct.pack("<h", int(s * 32767))
with wave.open(str(OUT), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(bytes(frames))
print("ok", OUT)
