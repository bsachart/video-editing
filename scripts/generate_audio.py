#!/usr/bin/env python3
"""Generate copyright-free minimal synth/felt-piano risers with soft bass hits,
frame-locked to our Remotion chart animations (48 kHz, 16-bit stereo WAV).
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

SR = 48_000
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "renderers/remotion/public/audio"


def save_stereo_wav(path: Path, left: list[float], right: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max(max(abs(x) for x in left), max(abs(x) for x in right), 1e-9)
    # Soft-clip warmth + normalize cleanly to -1.5 dBFS (~0.84)
    gain = 0.84 / peak
    frames = bytearray()
    for l_val, r_val in zip(left, right):
        ls = math.tanh(l_val * gain * 1.15) * 0.88
        rs = math.tanh(r_val * gain * 1.15) * 0.88
        frames.extend(
            struct.pack(
                "<hh",
                max(-32767, min(32767, int(ls * 32767))),
                max(-32767, min(32767, int(rs * 32767))),
            )
        )
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(bytes(frames))
    print(f"Wrote {path.relative_to(ROOT)} ({len(left) / SR:.2f}s)")


def add_felt_piano_note(
    left: list[float],
    right: list[float],
    start_s: float,
    freq: float,
    amp: float,
    decay: float = 1.6,
    pan: float = 0.0,
) -> None:
    """Warm felt-piano tone: soft attack, fast-decaying upper harmonics, gentle stereo spread."""
    n_start = int(start_s * SR)
    dur_s = min(4.5, 5.5 / decay)
    n_end = min(len(left), n_start + int(dur_s * SR))
    l_gain = amp * math.sqrt(0.5 * (1.0 - pan))
    r_gain = amp * math.sqrt(0.5 * (1.0 + pan))
    two_pi = 2.0 * math.pi

    for i in range(n_start, n_end):
        t = (i - n_start) / SR
        atk = 1.0 - math.exp(-t * 90.0)  # 11ms soft felt hammer attack
        e1 = math.exp(-t * decay)
        e2 = math.exp(-t * (decay * 2.4))
        e3 = math.exp(-t * (decay * 4.5))
        # Subtle L/R detuning for natural acoustic width
        val_l = atk * (
            math.sin(two_pi * freq * t) * e1
            + 0.28 * math.sin(two_pi * (freq * 2.0) * t) * e2
            + 0.07 * math.sin(two_pi * (freq * 3.0) * t) * e3
        )
        val_r = atk * (
            math.sin(two_pi * (freq + 0.35) * t) * e1
            + 0.28 * math.sin(two_pi * (freq * 2.0 - 0.3) * t) * e2
            + 0.07 * math.sin(two_pi * (freq * 3.0) * t) * e3
        )
        left[i] += val_l * l_gain
        right[i] += val_r * r_gain


def add_soft_bass_hit(
    left: list[float],
    right: list[float],
    start_s: float,
    start_hz: float = 96.0,
    end_hz: float = 49.0,
    amp: float = 0.72,
    decay: float = 1.85,
) -> None:
    """Cinema soft sub-bass hit with smooth pitch drop and zero harsh click."""
    n_start = int(start_s * SR)
    n_end = min(len(left), n_start + int(2.6 * SR))
    phase = 0.0
    two_pi = 2.0 * math.pi

    for i in range(n_start, n_end):
        t = (i - n_start) / SR
        atk = 1.0 - math.exp(-t * 140.0)
        freq = end_hz + (start_hz - end_hz) * math.exp(-t * 22.0)
        phase += two_pi * freq / SR
        env = atk * math.exp(-t * decay)
        # Warm sub + subtle 2nd harmonic so it reads on phone speakers too
        val = (math.sin(phase) + 0.22 * math.sin(2.0 * phase) * math.exp(-t * 4.0)) * env * amp
        left[i] += val
        right[i] += val


def add_subtle_tick(
    left: list[float],
    right: list[float],
    start_s: float,
    amp: float = 0.09,
    pitch_hz: float = 880.0,
) -> None:
    """Tiny woody felt tick for subtle milestone cues."""
    n_start = int(start_s * SR)
    n_end = min(len(left), n_start + int(0.06 * SR))
    two_pi = 2.0 * math.pi

    for i in range(n_start, n_end):
        t = (i - n_start) / SR
        atk = 1.0 - math.exp(-t * 600.0)
        env = atk * math.exp(-t * 95.0)
        val = (
            0.7 * math.sin(two_pi * pitch_hz * t)
            + 0.3 * math.sin(two_pi * pitch_hz * 1.52 * t)
        ) * env * amp
        left[i] += val
        right[i] += val


def add_pad_swell(
    left: list[float],
    right: list[float],
    start_s: float,
    peak_s: float,
    end_s: float,
    freqs: list[float],
    amp: float = 0.16,
) -> None:
    """Minimal warm synth pad that builds steadily to peak_s, then gently decays."""
    n_start = int(start_s * SR)
    n_end = min(len(left), int(end_s * SR))
    two_pi = 2.0 * math.pi
    rise_dur = max(0.1, peak_s - start_s)
    tail_dur = max(0.1, end_s - peak_s)

    for i in range(n_start, n_end):
        t_abs = i / SR
        if t_abs <= peak_s:
            u = (t_abs - start_s) / rise_dur
            # Steady musical build (quadratic curve)
            env = 0.18 + 0.82 * (u * u)
            brightness = 0.08 + 0.24 * (u * u)
        else:
            u = (t_abs - peak_s) / tail_dur
            env = max(0.0, 1.0 - 0.72 * u) * math.exp(-u * 1.1)
            brightness = 0.16 * math.exp(-u * 2.0)

        # Fade in cleanly at very start
        if t_abs - start_s < 0.25:
            env *= (t_abs - start_s) / 0.25

        sl = 0.0
        sr = 0.0
        for fi, f in enumerate(freqs):
            detune = 0.45 + fi * 0.18
            sl += math.sin(two_pi * f * t_abs) + brightness * math.sin(two_pi * (f * 2.0) * t_abs)
            sr += math.sin(two_pi * (f + detune) * t_abs) + brightness * math.sin(
                two_pi * (f * 2.0 - detune) * t_abs
            )
        scale = (amp / len(freqs)) * env
        left[i] += sl * scale
        right[i] += sr * scale


def apply_master_fades(left: list[float], right: list[float], fade_in_s: float = 0.08, fade_out_s: float = 0.45) -> None:
    n = len(left)
    fi = min(n, int(fade_in_s * SR))
    fo = min(n, int(fade_out_s * SR))
    for i in range(fi):
        g = i / max(1, fi)
        left[i] *= g
        right[i] *= g
    for i in range(fo):
        g = i / max(1, fo)
        idx = n - 1 - i
        left[idx] *= g
        right[idx] *= g


def generate_line_chart_track() -> None:
    """7.0s track aligned to LineChart.tsx (draw: 0.56s..5.04s, landing hit: 5.04s, hold: 5.04s..7.0s)."""
    dur_s = 7.0
    n = int(dur_s * SR)
    left = [0.0] * n
    right = [0.0] * n

    hit_s = 5.04  # exact frame drawEnd = 72% of 7.0s

    # Warm minimal D-minor-9 / D-sus2 synth riser building to 5.04s
    add_pad_swell(left, right, 0.0, hit_s, dur_s, [146.83, 220.00, 329.63, 440.00], amp=0.22)

    # Gentle felt-piano pulse notes building quiet momentum during the draw
    add_felt_piano_note(left, right, 0.56, 293.66, 0.16, decay=1.4, pan=-0.20)  # D4
    add_felt_piano_note(left, right, 1.68, 329.63, 0.17, decay=1.4, pan=0.18)   # E4
    add_felt_piano_note(left, right, 2.80, 392.00, 0.19, decay=1.3, pan=-0.16)  # G4
    add_felt_piano_note(left, right, 3.92, 440.00, 0.22, decay=1.2, pan=0.16)   # A4

    # Two subtle milestone ticks (around 2010 and 2020 on the 2000-2026 draw)
    add_subtle_tick(left, right, 2.05, amp=0.075, pitch_hz=880.0)
    add_subtle_tick(left, right, 3.65, amp=0.085, pitch_hz=987.77)

    # Clear, warm landing hit at 5.04s when the line hits the final %
    add_soft_bass_hit(left, right, hit_s, start_hz=98.0, end_hz=49.0, amp=0.72, decay=1.45)
    add_felt_piano_note(left, right, hit_s, 293.66, 0.24, decay=0.95, pan=-0.25)  # D4
    add_felt_piano_note(left, right, hit_s, 440.00, 0.22, decay=0.95, pan=0.25)   # A4
    add_felt_piano_note(left, right, hit_s, 587.33, 0.18, decay=1.05, pan=0.0)    # D5

    apply_master_fades(left, right)
    save_stereo_wav(OUT_DIR / "line-riser-7s.wav", left, right)


def generate_wealth_zoom_track() -> None:
    """11.0s track aligned to StackedAreaZoom.tsx (4 beats: 0.0s, 2.255s, 4.51s, 6.765s; hold: 9.02s..11.0s)."""
    dur_s = 11.0
    n = int(dur_s * SR)
    left = [0.0] * n
    right = [0.0] * n

    beat = (dur_s * 0.82) / 4.0  # 2.255s per wealth tier
    b1, b2, b3 = beat, beat * 2.0, beat * 3.0

    # Continuous minimalist synth build peaking on the Top 1% reveal
    add_pad_swell(left, right, 0.0, b3 + 0.35, dur_s, [130.81, 196.00, 293.66, 392.00], amp=0.22)

    # Beat 0 (Bottom 50%): small, fragile high felt-piano note
    add_felt_piano_note(left, right, 0.15, 523.25, 0.18, decay=1.2, pan=-0.15)  # C5
    add_felt_piano_note(left, right, 1.15, 587.33, 0.15, decay=1.3, pan=0.15)   # D5

    # Beat 1 (Bottom 90% zooms out): deeper piano + light bass step
    add_soft_bass_hit(left, right, b1, start_hz=110.0, end_hz=65.41, amp=0.32, decay=2.2)
    add_felt_piano_note(left, right, b1, 392.00, 0.21, decay=1.1, pan=-0.2)     # G4

    # Beat 2 (Bottom 99% zooms out): heavier bass step + wider harmony
    add_soft_bass_hit(left, right, b2, start_hz=98.0, end_hz=55.0, amp=0.48, decay=1.9)
    add_felt_piano_note(left, right, b2, 329.63, 0.22, decay=1.0, pan=0.2)      # E4
    add_felt_piano_note(left, right, b2, 493.88, 0.17, decay=1.1, pan=-0.2)     # B4

    # Beat 3 (Top 1% — 47% of everything): deepest soft bass hit + full resolving chord
    add_soft_bass_hit(left, right, b3, start_hz=92.0, end_hz=43.65, amp=0.78, decay=1.2)
    add_felt_piano_note(left, right, b3, 261.63, 0.25, decay=0.85, pan=-0.28)   # C4
    add_felt_piano_note(left, right, b3, 392.00, 0.23, decay=0.85, pan=0.28)    # G4
    add_felt_piano_note(left, right, b3, 523.25, 0.19, decay=0.95, pan=0.0)     # C5

    apply_master_fades(left, right)
    save_stereo_wav(OUT_DIR / "zoom-riser-11s.wav", left, right)


if __name__ == "__main__":
    generate_line_chart_track()
    generate_wealth_zoom_track()
