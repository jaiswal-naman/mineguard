"""Make app/assets/siren.wav: a two-tone siren, 3 seconds, our own sound (no licence)."""
from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

RATE = 22050
SECONDS = 3.0
OUT = Path(__file__).resolve().parent.parent / "app" / "assets" / "siren.wav"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    phase = 0.0
    for i in range(int(RATE * SECONDS)):
        t = i / RATE
        freq = 800 + 400 * (1 if int(t * 2.5) % 2 == 0 else 0)  # 800 Hz and 1200 Hz, 2.5 swaps a second
        phase += 2 * math.pi * freq / RATE
        fade = min(1.0, t / 0.05, (SECONDS - t) / 0.05)
        frames += struct.pack("<h", int(0.6 * 32767 * fade * math.sin(phase)))
    with wave.open(str(OUT), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(frames))
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
