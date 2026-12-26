#!/usr/bin/env python3
"""Generate distinct, copyright-free, data-matched audio tracks for each video
(48 kHz, 16-bit stereo WAV), frame-locked to Remotion chart animations.
"""

from __future__ import annotations

import json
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
    gain = 0.84 / peak
    frames = bytearray()
    for l_val, r_val in zip(left, right):
        ls = math.tanh(l_val * gain * 1.12) * 0.88
        rs = math.tanh(r_val * gain * 1.12) * 0.88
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


def apply_master_fades(
    left: list[float], right: list[float], fade_in_s: float = 0.08, fade_out_s: float = 0.45
) -> None:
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


def add_felt_piano(
    left: list[float],
    right: list[float],
    start_s: float,
    freq: float,
    amp: float,
    decay: float = 1.6,
    pan: float = 0.0,
) -> None:
    n_start = int(start_s * SR)
    dur_s = min(4.5, 5.5 / decay)
    n_end = min(len(left), n_start + int(dur_s * SR))
    l_gain = amp * math.sqrt(0.5 * (1.0 - pan))
    r_gain = amp * math.sqrt(0.5 * (1.0 + pan))
    two_pi = 2.0 * math.pi

    for i in range(n_start, n_end):
        t = (i - n_start) / SR
        atk = 1.0 - math.exp(-t * 85.0)
        e1 = math.exp(-t * decay)
        e2 = math.exp(-t * (decay * 2.5))
        e3 = math.exp(-t * (decay * 4.8))
        val_l = atk * (
            math.sin(two_pi * freq * t) * e1
            + 0.26 * math.sin(two_pi * (freq * 2.0) * t) * e2
            + 0.06 * math.sin(two_pi * (freq * 3.0) * t) * e3
        )
        val_r = atk * (
            math.sin(two_pi * (freq + 0.35) * t) * e1
            + 0.26 * math.sin(two_pi * (freq * 2.0 - 0.3) * t) * e2
            + 0.06 * math.sin(two_pi * (freq * 3.0) * t) * e3
        )
        left[i] += val_l * l_gain
        right[i] += val_r * r_gain


def add_marimba(
    left: list[float],
    right: list[float],
    start_s: float,
    freq: float,
    amp: float,
    decay: float = 4.2,
    pan: float = 0.0,
) -> None:
    """Soft wooden marimba note (fundamental + 4th harmonic woody overtone)."""
    n_start = int(start_s * SR)
    n_end = min(len(left), n_start + int(1.4 * SR))
    l_gain = amp * math.sqrt(0.5 * (1.0 - pan))
    r_gain = amp * math.sqrt(0.5 * (1.0 + pan))
    two_pi = 2.0 * math.pi

    for i in range(n_start, n_end):
        t = (i - n_start) / SR
        atk = 1.0 - math.exp(-t * 160.0)
        val = atk * (
            math.sin(two_pi * freq * t) * math.exp(-t * decay)
            + 0.16 * math.sin(two_pi * (freq * 3.98) * t) * math.exp(-t * (decay * 5.0))
        )
        left[i] += val * l_gain
        right[i] += val * r_gain


def add_soft_bass_hit(
    left: list[float],
    right: list[float],
    start_s: float,
    start_hz: float = 96.0,
    end_hz: float = 49.0,
    amp: float = 0.72,
    decay: float = 1.6,
) -> None:
    n_start = int(start_s * SR)
    n_end = min(len(left), n_start + int(2.6 * SR))
    phase = 0.0
    two_pi = 2.0 * math.pi

    for i in range(n_start, n_end):
        t = (i - n_start) / SR
        atk = 1.0 - math.exp(-t * 130.0)
        freq = end_hz + (start_hz - end_hz) * math.exp(-t * 22.0)
        phase += two_pi * freq / SR
        env = atk * math.exp(-t * decay)
        val = (math.sin(phase) + 0.22 * math.sin(2.0 * phase) * math.exp(-t * 4.0)) * env * amp
        left[i] += val
        right[i] += val


def add_clock_tick(
    left: list[float],
    right: list[float],
    start_s: float,
    amp: float = 0.10,
    pitch_hz: float = 1040.0,
) -> None:
    """Crisp Swiss-watch analog tick."""
    n_start = int(start_s * SR)
    n_end = min(len(left), n_start + int(0.045 * SR))
    two_pi = 2.0 * math.pi

    for i in range(n_start, n_end):
        t = (i - n_start) / SR
        atk = 1.0 - math.exp(-t * 900.0)
        env = atk * math.exp(-t * 120.0)
        val = (
            0.65 * math.sin(two_pi * pitch_hz * t)
            + 0.35 * math.sin(two_pi * (pitch_hz * 1.48) * t)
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
    amp: float = 0.18,
) -> None:
    n_start = int(start_s * SR)
    n_end = min(len(left), int(end_s * SR))
    two_pi = 2.0 * math.pi
    rise_dur = max(0.1, peak_s - start_s)
    tail_dur = max(0.1, end_s - peak_s)

    for i in range(n_start, n_end):
        t_abs = i / SR
        if t_abs <= peak_s:
            u = (t_abs - start_s) / rise_dur
            env = 0.18 + 0.82 * (u * u)
            brightness = 0.06 + 0.22 * (u * u)
        else:
            u = (t_abs - peak_s) / tail_dur
            env = max(0.0, 1.0 - 0.72 * u) * math.exp(-u * 1.1)
            brightness = 0.14 * math.exp(-u * 2.0)

        if t_abs - start_s < 0.25:
            env *= (t_abs - start_s) / 0.25

        sl = 0.0
        sr = 0.0
        for fi, f in enumerate(freqs):
            detune = 0.4 + fi * 0.16
            sl += math.sin(two_pi * f * t_abs) + brightness * math.sin(two_pi * (f * 2.0) * t_abs)
            sr += math.sin(two_pi * (f + detune) * t_abs) + brightness * math.sin(
                two_pi * (f * 2.0 - detune) * t_abs
            )
        scale = (amp / len(freqs)) * env
        left[i] += sl * scale
        right[i] += sr * scale


def draw_time_for_progress(u: float, dur_s: float = 7.0) -> float:
    """Invert easeOutCubic(t) = 1 - (1 - t)^3 to find the exact second when LineChart passes fraction u."""
    u = max(0.0, min(1.0, u))
    t_norm = 1.0 - ((1.0 - u) ** (1.0 / 3.0))
    draw_start = dur_s * 0.08
    draw_end = dur_s * 0.72
    return draw_start + t_norm * (draw_end - draw_start)


def track_01_foreign_share() -> None:
    """01-foreign-share: Swiss-watch minimalism synced to 5-year ticks (2005..2025) + quiet big-news hit at 18.1%."""
    dur_s = 7.0
    n = int(dur_s * SR)
    left, right = [0.0] * n, [0.0] * n
    hit_s = dur_s * 0.72  # 5.04s

    # Low editorial drone in D
    add_pad_swell(left, right, 0.0, hit_s, dur_s, [73.42, 146.83, 220.00, 329.63], amp=0.20)

    # Exact ticks when line crosses 2005, 2010, 2015, 2020, 2025 (on 2000..2026.5)
    for idx, yr in enumerate([2005, 2010, 2015, 2020, 2025]):
        u = (yr - 2000.0) / 26.5
        t_tick = draw_time_for_progress(u, dur_s)
        add_clock_tick(left, right, t_tick, amp=0.09 + idx * 0.01, pitch_hz=920.0 + idx * 70.0)

    # Landing soft bass hit + crisp open D-fifth chord at 5.04s
    add_soft_bass_hit(left, right, hit_s, start_hz=96.0, end_hz=48.99, amp=0.72, decay=1.45)
    add_felt_piano(left, right, hit_s, 293.66, 0.24, decay=0.95, pan=-0.22)  # D4
    add_felt_piano(left, right, hit_s, 440.00, 0.22, decay=0.95, pan=0.22)   # A4
    add_felt_piano(left, right, hit_s, 587.33, 0.17, decay=1.05, pan=0.0)    # D5

    apply_master_fades(left, right)
    save_stereo_wav(OUT_DIR / "01-foreign-share.wav", left, right)


def track_03_household_equities() -> None:
    """03-household-equities-nw: Data-sonified rising marimba following the actual 1952-2026 curve."""
    dur_s = 7.0
    n = int(dur_s * SR)
    left, right = [0.0] * n, [0.0] * n
    hit_s = dur_s * 0.72

    props = json.loads((ROOT / "projects/2026-12-citadel-household-equities-nw/props.json").read_text())
    pts = props["series"][0]["points"]

    # Subtle rising harmonic bed in G major / E minor
    add_pad_swell(left, right, 0.0, hit_s, dur_s, [98.00, 146.83, 246.94, 293.66], amp=0.17)

    # Pentatonic scale (G3..B5) mapped directly to the real equity/net-worth % curve
    scale = [196.00, 220.00, 246.94, 293.66, 329.63, 392.00, 440.00, 493.88, 587.33, 659.25, 783.99]
    vals = [p["value"] for p in pts]
    v_min, v_max = min(vals), max(vals)

    # Sample 16 evenly-spaced moments across the 4.5s line draw
    num_notes = 16
    for k in range(num_notes):
        t_note = 0.56 + (k / num_notes) * (hit_s - 0.56)
        # Map wall-clock time back to eased curve index
        t_norm = (t_note - 0.56) / (hit_s - 0.56)
        eased = 1.0 - (1.0 - t_norm) ** 3
        p = pts[min(len(pts) - 1, int(eased * (len(pts) - 1)))]
        norm_v = (p["value"] - v_min) / max(1e-6, v_max - v_min)
        freq = scale[min(len(scale) - 1, int(round(norm_v * (len(scale) - 1))))]
        pan = -0.25 + 0.50 * (k / max(1, num_notes - 1))
        add_marimba(left, right, t_note, freq, amp=0.16 + 0.08 * norm_v, decay=4.0, pan=pan)

    # Resolving bass hit + bright G-major-9 chord on 38.2% all-time high
    add_soft_bass_hit(left, right, hit_s, start_hz=104.0, end_hz=49.0, amp=0.70, decay=1.45)
    add_felt_piano(left, right, hit_s, 196.00, 0.22, decay=0.95, pan=-0.25)  # G3
    add_felt_piano(left, right, hit_s, 293.66, 0.21, decay=0.95, pan=0.25)   # D4
    add_felt_piano(left, right, hit_s, 392.00, 0.20, decay=1.0, pan=-0.1)    # G4
    add_felt_piano(left, right, hit_s, 493.88, 0.16, decay=1.1, pan=0.15)    # B4

    apply_master_fades(left, right)
    save_stereo_wav(OUT_DIR / "03-household-equities-nw.wav", left, right)


def track_04_household_cash() -> None:
    """04-household-cash: Swells to the 1984 peak (25.1%), then descends quietly to the 13.1% low."""
    dur_s = 7.0
    n = int(dur_s * SR)
    left, right = [0.0] * n, [0.0] * n
    hit_s = dur_s * 0.72

    props = json.loads((ROOT / "projects/2026-12-citadel-household-cash/props.json").read_text())
    pts = props["series"][0]["points"]

    # Find exact moment the line crosses the 1984 peak
    peak_idx = max(range(len(pts)), key=lambda i: pts[i]["value"])
    peak_t = draw_time_for_progress(peak_idx / (len(pts) - 1), dur_s)

    # Pad rises to 1984 peak, then gently drains downward with household cash
    add_pad_swell(left, right, 0.0, peak_t, dur_s, [110.00, 164.81, 220.00, 329.63], amp=0.20)

    # A minor pentatonic descending/arcing felt-piano notes tracking real cash share
    scale = [164.81, 196.00, 220.00, 261.63, 293.66, 329.63, 392.00, 440.00, 523.25]
    vals = [p["value"] for p in pts]
    v_min, v_max = min(vals), max(vals)

    num_notes = 12
    for k in range(num_notes):
        t_note = 0.56 + (k / num_notes) * (hit_s - 0.56)
        t_norm = (t_note - 0.56) / (hit_s - 0.56)
        eased = 1.0 - (1.0 - t_norm) ** 3
        p = pts[min(len(pts) - 1, int(eased * (len(pts) - 1)))]
        norm_v = (p["value"] - v_min) / max(1e-6, v_max - v_min)
        freq = scale[min(len(scale) - 1, int(round(norm_v * (len(scale) - 1))))]
        pan = -0.22 + 0.44 * (k / max(1, num_notes - 1))
        add_felt_piano(left, right, t_note, freq, amp=0.14 + 0.07 * norm_v, decay=2.0, pan=pan)

    # Soft shimmer accent right on 1984 peak
    add_felt_piano(left, right, peak_t, 523.25, 0.16, decay=1.4, pan=0.0)

    # Low, quiet, serious landing thump at 13.1% trough
    add_soft_bass_hit(left, right, hit_s, start_hz=82.0, end_hz=41.20, amp=0.66, decay=1.35)
    add_felt_piano(left, right, hit_s, 110.00, 0.24, decay=0.95, pan=-0.2)   # A2
    add_felt_piano(left, right, hit_s, 164.81, 0.20, decay=1.0, pan=0.2)     # E3
    add_felt_piano(left, right, hit_s, 261.63, 0.15, decay=1.1, pan=0.0)     # C4

    apply_master_fades(left, right)
    save_stereo_wav(OUT_DIR / "04-household-cash.wav", left, right)


def track_08_wealth_cohorts() -> None:
    """08-wealth-cohorts-zoom: Neo-classical felt-piano arpeggio deepening on each zoom-out beat."""
    dur_s = 11.0
    n = int(dur_s * SR)
    left, right = [0.0] * n, [0.0] * n

    beat = (dur_s * 0.82) / 4.0  # 2.255s per wealth tier
    b1, b2, b3 = beat, beat * 2.0, beat * 3.0

    add_pad_swell(left, right, 0.0, b3 + 0.4, dur_s, [65.41, 130.81, 196.00, 293.66], amp=0.20)

    # Quiet repeating 4-note arpeggio (Nils Frahm / Max Richter feel) stepping every 0.375s
    arp_high = [523.25, 587.33, 659.25, 587.33]  # C5 D5 E5 D5
    arp_mid = [392.00, 440.00, 493.88, 440.00]   # G4 A4 B4 A4
    step_s = 0.375
    t = 0.12
    step_idx = 0
    while t < b3:
        if t < b1:
            f = arp_high[step_idx % 4]
            add_felt_piano(left, right, t, f, 0.14, decay=2.4, pan=(-0.18 if step_idx % 2 == 0 else 0.18))
        elif t < b2:
            f = arp_high[step_idx % 4] * 0.75  # down a fourth
            add_felt_piano(left, right, t, f, 0.16, decay=2.1, pan=(-0.22 if step_idx % 2 == 0 else 0.22))
        else:
            f = arp_mid[step_idx % 4]
            add_felt_piano(left, right, t, f, 0.18, decay=1.9, pan=(-0.25 if step_idx % 2 == 0 else 0.25))
        t += step_s
        step_idx += 1

    # Progressive bass hits on each zoom-out step
    add_soft_bass_hit(left, right, b1, start_hz=110.0, end_hz=65.41, amp=0.34, decay=2.1)
    add_soft_bass_hit(left, right, b2, start_hz=98.0, end_hz=55.00, amp=0.50, decay=1.8)

    # Deepest hit + wide C-major-9 resolving piano chord on Top 1% reveal
    add_soft_bass_hit(left, right, b3, start_hz=90.0, end_hz=43.65, amp=0.78, decay=1.15)
    add_felt_piano(left, right, b3, 130.81, 0.25, decay=0.80, pan=-0.28)  # C3
    add_felt_piano(left, right, b3, 196.00, 0.23, decay=0.85, pan=0.28)   # G3
    add_felt_piano(left, right, b3, 293.66, 0.20, decay=0.90, pan=-0.12)  # D4
    add_felt_piano(left, right, b3, 329.63, 0.18, decay=0.95, pan=0.14)   # E4
    add_felt_piano(left, right, b3, 523.25, 0.15, decay=1.05, pan=0.0)    # C5

    apply_master_fades(left, right)
    save_stereo_wav(OUT_DIR / "08-wealth-cohorts.wav", left, right)


if __name__ == "__main__":
    track_01_foreign_share()
    track_03_household_equities()
    track_04_household_cash()
    track_08_wealth_cohorts()
