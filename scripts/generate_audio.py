#!/usr/bin/env python3
"""Generate silky, warm, studio-mastered, copyright-free, frame-locked audio tracks
for short-form finance chart animations (48 kHz, 16-bit stereo WAV):
  1. 01-foreign-share.wav         (7.0s)  Warm Dreamwave / Smooth Synthwave -> lands @ 5.040s
  2. 03-household-equities-nw.wav (7.0s)  Silky Nu-Jazz / Velvet Rhodes Groove -> lands @ 5.040s
  3. 04-household-cash.wav        (7.0s)  Sleek Liquid Dark Electronic -> Dot-com cue @ 3.230s, lands @ 5.040s
  4. 08-wealth-cohorts.wav        (11.0s) Velvet Felt Piano + Warm Bass Hybrid -> zoom beats @ 0.000, 2.255, 4.510, 6.765s
"""

from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np
from scipy import signal

SR = 48_000
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "renderers/remotion/public/audio"


# ---------------------------------------------------------------------------
# Core Stereo Buffer & Silky Studio DSP Utilities
# ---------------------------------------------------------------------------

def make_bus(dur_s: float) -> np.ndarray:
    """Return a zeroed stereo buffer of shape (2, N) float64."""
    return np.zeros((2, int(round(dur_s * SR))), dtype=np.float64)


def pan_gains(pan: float) -> tuple[float, float]:
    """Equal-power stereo panning (-1.0 = left, +1.0 = right)."""
    p = max(-1.0, min(1.0, pan))
    angle = (p + 1.0) * 0.25 * math.pi
    return math.cos(angle), math.sin(angle)


def add_mono_to_bus(bus: np.ndarray, mono: np.ndarray, start_s: float, pan: float = 0.0) -> None:
    i0 = int(round(start_s * SR))
    if i0 >= bus.shape[1] or i0 + len(mono) <= 0:
        return
    src0 = max(0, -i0)
    dst0 = max(0, i0)
    length = min(len(mono) - src0, bus.shape[1] - dst0)
    if length <= 0:
        return
    lg, rg = pan_gains(pan)
    seg = mono[src0 : src0 + length]
    bus[0, dst0 : dst0 + length] += seg * lg
    bus[1, dst0 : dst0 + length] += seg * rg


def add_stereo_to_bus(bus: np.ndarray, stereo: np.ndarray, start_s: float) -> None:
    i0 = int(round(start_s * SR))
    n_src = stereo.shape[1]
    if i0 >= bus.shape[1] or i0 + n_src <= 0:
        return
    src0 = max(0, -i0)
    dst0 = max(0, i0)
    length = min(n_src - src0, bus.shape[1] - dst0)
    if length <= 0:
        return
    bus[:, dst0 : dst0 + length] += stereo[:, src0 : src0 + length]


def biquad_filter(
    x: np.ndarray,
    cutoff_hz: float | tuple[float, float],
    btype: str = "lowpass",
    order: int = 2,
) -> np.ndarray:
    nyq = 0.5 * SR
    if isinstance(cutoff_hz, tuple):
        wn = (max(20.0, cutoff_hz[0]) / nyq, min(nyq * 0.96, cutoff_hz[1]) / nyq)
    else:
        wn = max(20.0, min(nyq * 0.96, cutoff_hz)) / nyq
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfilt(sos, x, axis=-1)


def smooth_cosine_env(n: int, atk_s: float, rel_s: float) -> np.ndarray:
    """Click-free raised-cosine attack and release envelope."""
    env = np.ones(n, dtype=np.float64)
    na = min(n, max(1, int(round(atk_s * SR))))
    nr = min(n, max(1, int(round(rel_s * SR))))
    if na > 1:
        t = np.linspace(0.0, math.pi, na)
        env[:na] *= 0.5 * (1.0 - np.cos(t))
    if nr > 1:
        t = np.linspace(0.0, math.pi, nr)
        env[n - nr :] *= 0.5 * (1.0 + np.cos(t))
    return env


def smooth_lowpass_morph(
    x: np.ndarray,
    f_start: float,
    f_end: float,
    curve: np.ndarray | None = None,
    n_bands: int = 5,
) -> np.ndarray:
    """Butter-smooth continuous lowpass filter glide (zero stepping, zero zipper noise)."""
    n = x.shape[-1]
    if curve is None:
        prog = np.linspace(0.0, 1.0, n, dtype=np.float64)
    else:
        prog = np.clip(curve, 0.0, 1.0)
    centers = np.linspace(0.0, 1.0, n_bands)
    out = np.zeros_like(x, dtype=np.float64)
    w_sum = np.zeros(n, dtype=np.float64)
    ratio = max(1.01, f_end / max(40.0, f_start))
    sigma = 1.0 / max(1.5, (n_bands - 1) * 0.85)
    for c in centers:
        fc = f_start * (ratio ** c)
        filt = biquad_filter(x, fc, "lowpass", order=2)
        wt = np.exp(-0.5 * ((prog - c) / sigma) ** 2)
        if x.ndim == 2:
            out += filt * wt[None, :]
        else:
            out += filt * wt
        w_sum += wt
    if x.ndim == 2:
        return out / np.maximum(w_sum[None, :], 1e-6)
    return out / np.maximum(w_sum, 1e-6)


def apply_sidechain(
    bus: np.ndarray,
    kick_times: list[float],
    depth: float = 0.20,
    release_s: float = 0.24,
    attack_s: float = 0.014,
) -> np.ndarray:
    """Ultra-gentle, silky rhythmic breathing synced to kicks (never choppy or pumping)."""
    eff_depth = min(depth, 0.24)
    eff_rel = max(release_s, 0.22)
    n = bus.shape[1]
    env = np.ones(n, dtype=np.float64)
    atk_n = max(1, int(round(attack_s * SR)))
    rel_n = max(1, int(round(eff_rel * SR)))
    # Smooth cosine down & raised-cosine / smooth ease-out recovery
    t_atk = np.linspace(0.0, math.pi, atk_n, dtype=np.float64)
    atk = 1.0 - eff_depth * 0.5 * (1.0 - np.cos(t_atk))
    t_rel = np.linspace(0.0, math.pi, rel_n, dtype=np.float64)
    rec = (1.0 - eff_depth) + eff_depth * 0.5 * (1.0 - np.cos(t_rel))
    shape = np.concatenate([atk, rec])
    s_len = len(shape)
    for kt in kick_times:
        i0 = int(round(kt * SR))
        if i0 < 0 or i0 >= n:
            continue
        end = min(n, i0 + s_len)
        seg = shape[: end - i0]
        env[i0:end] = np.minimum(env[i0:end], seg)
    return bus * env[None, :]


def velvet_reverb(
    bus: np.ndarray,
    wet: float = 0.26,
    rt60: float = 1.65,
    hp_hz: float = 200.0,
    lp_hz: float = 4200.0,
    predelay_s: float = 0.018,
    seed: int = 42,
) -> np.ndarray:
    """Silky studio-plate / lush-hall stereo convolution reverb (zero metallic comb ringing!).
    Uses frequency-dependent natural air damping so highs melt away smoothly like a real hall.
    """
    n = bus.shape[1]
    ir_dur = min(2.8, max(0.85, rt60 * 1.35))
    n_ir = int(round(ir_dur * SR))
    t = np.arange(n_ir, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)

    # Smooth bloom attack (eliminates slapback/harsh onset)
    bloom = 0.5 * (1.0 - np.cos(np.minimum(1.0, t / 0.028) * math.pi))
    tail_fade = np.minimum(1.0, (ir_dur - t) / 0.15)

    ir = np.zeros((2, n_ir), dtype=np.float64)
    for ch in range(2):
        w = rng.standard_normal(n_ir)
        # 3 natural acoustic bands: warm lows decay longest, silk highs decay fastest
        b_warm = biquad_filter(w, (hp_hz, 950.0), "bandpass", order=2) * np.exp(-6.91 * t / rt60)
        b_mid = biquad_filter(w, (900.0, 2600.0), "bandpass", order=2) * np.exp(-6.91 * t / (rt60 * 0.72))
        b_air = biquad_filter(w, (2400.0, lp_hz), "bandpass", order=2) * np.exp(-6.91 * t / (rt60 * 0.42))
        ch_ir = (0.72 * b_warm + 0.52 * b_mid + 0.26 * b_air) * bloom * tail_fade
        rms = math.sqrt(float(np.mean(ch_ir * ch_ir))) + 1e-12
        # Consistent perceptual wetness normalization
        ir[ch] = ch_ir / (rms * math.sqrt(n_ir)) * 1.15

    # Gentle stereo cross-glue in IR so reflections feel wide and cohesive
    ir_l = 0.88 * ir[0] + 0.12 * ir[1]
    ir_r = 0.88 * ir[1] + 0.12 * ir[0]

    src = biquad_filter(bus, hp_hz, "highpass", order=2)
    pd = int(round(predelay_s * SR))
    if 0 < pd < n:
        padded = np.zeros_like(src)
        padded[:, pd:] = src[:, : n - pd]
        src = padded

    wet_l = signal.fftconvolve(src[0], ir_l, mode="full")[:n]
    wet_r = signal.fftconvolve(src[1], ir_r, mode="full")[:n]
    wet_out = biquad_filter(np.vstack([wet_l, wet_r]), lp_hz, "lowpass", order=1)
    return bus + wet * wet_out


def warm_tape_delay(
    bus: np.ndarray,
    delay_s: float,
    feedback: float = 0.32,
    wet: float = 0.22,
    hp_hz: float = 320.0,
    lp_hz: float = 2800.0,
) -> np.ndarray:
    """Warm analog tape-filtered ping-pong echo (each tap gets darker and silkier)."""
    n = bus.shape[1]
    d = max(1, int(round(delay_s * SR)))
    src = biquad_filter(bus, (hp_hz, lp_hz), btype="bandpass", order=2)
    mono_in = 0.5 * (src[0] + src[1])
    out = np.zeros_like(bus)
    cur = mono_in.copy()
    gain = 1.0
    cur_lp = lp_hz
    for tap in range(1, 7):
        offset = tap * d
        if offset >= n:
            break
        gain *= feedback if tap > 1 else 1.0
        ch = (tap - 1) % 2
        other = 1 - ch
        seg = cur[: n - offset] * gain
        out[ch, offset:] += seg * 0.78
        out[other, offset:] += seg * 0.28
        cur_lp = max(650.0, cur_lp * 0.78)
        cur = biquad_filter(cur, cur_lp, btype="lowpass", order=1)
    return bus + wet * out


def master_and_save(
    path: Path,
    bus: np.ndarray,
    fade_in_s: float = 0.045,
    fade_out_s: float = 0.65,
    drive: float = 1.04,
    stereo_width: float = 1.08,
    silk_lp_hz: float = 8800.0,
) -> None:
    """Ultra-smooth studio mastering chain:
    - Clean sub-HPF (28 Hz) + silky top rolloff (8.5–9.2 kHz)
    - Mono bass (< 125 Hz) + gentle cohesive stereo width
    - Virtually transparent warm glue (drive <= 1.05, zero crunch)
    - Smooth cosine fade-in & fade-out
    """
    # 1. Remove sub-sonic rumble and apply silky warm top-end polish
    x = biquad_filter(bus, 28.0, btype="highpass", order=2)
    x = biquad_filter(x, min(9500.0, max(8200.0, silk_lp_hz)), btype="lowpass", order=2)

    # 2. Keep bass < 125 Hz tight & centered, gently widen upper spectrum
    lows = biquad_filter(x, 125.0, btype="lowpass", order=2)
    highs = x - lows
    low_mono = 0.5 * (lows[0] + lows[1])
    mid = 0.5 * (highs[0] + highs[1])
    side = 0.5 * (highs[0] - highs[1]) * stereo_width
    x = np.vstack([low_mono + mid + side, low_mono + mid - side])

    # 3. Gentle warm transparent leveling (drive <= 1.05, open dynamics)
    eff_drive = min(drive, 1.05)
    peak = max(float(np.max(np.abs(x))), 1e-9)
    x = x * (0.91 / peak)
    x = np.tanh(x * eff_drive) / math.tanh(eff_drive) * 0.90

    # 4. Smooth raised-cosine fade-in & fade-out
    n = x.shape[1]
    fi = min(n, int(round(fade_in_s * SR)))
    fo = min(n, int(round(fade_out_s * SR)))
    if fi > 0:
        t_fi = np.linspace(0.0, math.pi, fi)
        x[:, :fi] *= (0.5 * (1.0 - np.cos(t_fi)))[None, :]
    if fo > 0:
        t_fo = np.linspace(0.0, math.pi, fo)
        x[:, n - fo :] *= (0.5 * (1.0 + np.cos(t_fo)))[None, :]

    # 5. Write 16-bit stereo WAV
    path.parent.mkdir(parents=True, exist_ok=True)
    interleaved = np.empty(n * 2, dtype=np.int16)
    interleaved[0::2] = np.clip(np.round(x[0] * 32767.0), -32767, 32767).astype(np.int16)
    interleaved[1::2] = np.clip(np.round(x[1] * 32767.0), -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(interleaved.tobytes())
    rms_db = 20.0 * math.log10(max(float(np.sqrt(np.mean(x * x))), 1e-9))
    print(f"Wrote {path.relative_to(ROOT)} ({n / SR:.2f}s, RMS {rms_db:.1f} dBFS)")


# ---------------------------------------------------------------------------
# Silky Drum & Percussion Synthesizers (Zero Harsh Clicks / Zero Metallic Fizz)
# ---------------------------------------------------------------------------

def add_soft_kick(
    bus: np.ndarray,
    start_s: float,
    amp: float = 0.62,
    start_hz: float = 128.0,
    end_hz: float = 47.0,
    decay: float = 10.5,
    warmth: float = 0.24,
) -> None:
    """Silky rounded analog kick: smooth sub sweep + warm wooly low-mid body, zero harsh click."""
    dur = 0.45
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Smooth 4.5ms raised-cosine onset (zero high-frequency click!)
    atk = 0.5 * (1.0 - np.cos(np.minimum(1.0, t / 0.0045) * math.pi))
    rel = np.minimum(1.0, (dur - t) / 0.04)
    freq = end_hz + (start_hz - end_hz) * np.exp(-t * 36.0)
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    sub = np.sin(phase) * np.exp(-t * decay)
    # Soft phone-audible 2nd harmonic warmth (low-passed so never buzzy)
    body = np.sin(phase * 2.0) * np.exp(-t * (decay * 2.1)) * warmth
    sig = biquad_filter((sub + body) * atk * rel, 650.0, "lowpass", 2) * amp
    add_mono_to_bus(bus, sig, start_s, pan=0.0)


def add_velvet_clap(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.30,
    decay: float = 13.5,
    tone_hz: float = 195.0,
    pan: float = 0.0,
) -> None:
    """Warm, silky layered studio brush-snare / soft stereo clap (tamed < 5.2 kHz)."""
    dur = 0.36
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    atk = 0.5 * (1.0 - np.cos(np.minimum(1.0, t / 0.0065) * math.pi))
    # Warm rounded drum shell body
    body_f = tone_hz * (1.0 + 0.25 * np.exp(-t * 42.0))
    body = np.sin(2.0 * math.pi * np.cumsum(body_f) / SR) * np.exp(-t * 20.0) * 0.50

    # Soft diffused stereo clap taps (filtered warm, no shrill hiss)
    clap_l = np.zeros(n, dtype=np.float64)
    clap_r = np.zeros(n, dtype=np.float64)
    for idx, ms in enumerate([0.0, 9.0, 17.5]):
        off = int(ms * 0.001 * SR)
        m = n - off
        if m <= 8:
            continue
        tt = np.arange(m, dtype=np.float64) / SR
        tap_atk = 0.5 * (1.0 - np.cos(np.minimum(1.0, tt / 0.005) * math.pi))
        d_rate = 68.0 if idx < 2 else decay
        env = tap_atk * np.exp(-tt * d_rate)
        nl = biquad_filter(rng.standard_normal(m), (750.0, 4600.0), "bandpass", 2) * env
        nr = biquad_filter(rng.standard_normal(m), (750.0, 4600.0), "bandpass", 2) * env
        wt = 0.32 if idx < 2 else 0.72
        clap_l[off:] += nl * wt
        clap_r[off:] += nr * wt

    lg, rg = pan_gains(pan)
    sig_l = (body * atk + 0.55 * clap_l) * amp * lg * 1.25
    sig_r = (body * atk + 0.55 * clap_r) * amp * rg * 1.25
    add_stereo_to_bus(bus, np.vstack([sig_l, sig_r]), start_s)


def add_warm_rim(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.24,
    pan: float = -0.14,
) -> None:
    """Mellow wooden sidestick / soft rim tap (warm, never sharp or clicky)."""
    dur = 0.14
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    atk = 0.5 * (1.0 - np.cos(np.minimum(1.0, t / 0.004) * math.pi))
    wood = (
        0.65 * np.sin(2.0 * math.pi * 540.0 * t) * np.exp(-t * 52.0)
        + 0.38 * np.sin(2.0 * math.pi * 1080.0 * t) * np.exp(-t * 78.0)
        + 0.20 * np.sin(2.0 * math.pi * 320.0 * t) * np.exp(-t * 42.0)
    )
    brush = biquad_filter(rng.standard_normal(n), (900.0, 3100.0), "bandpass", 2) * np.exp(-t * 95.0) * 0.22
    sig = biquad_filter((wood + brush) * atk, 2800.0, "lowpass", 2) * amp
    add_mono_to_bus(bus, sig, start_s, pan=pan)


def add_velvet_shaker(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.085,
    pan: float = 0.18,
    dur_s: float = 0.11,
) -> None:
    """Silky brushed shaker / soft hat texture (strictly tamed below 7.6 kHz, zero metallic buzz)."""
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)
    bp = biquad_filter(noise, (3000.0, 7400.0), "bandpass", 2)
    # Soft natural brush rise peaking around 16ms
    peak_t = 0.016
    env = (t / peak_t) * np.exp(1.0 - t / peak_t)
    env = np.clip(env, 0.0, 1.0) ** 1.25
    env *= np.minimum(1.0, (dur_s - t) / 0.025)
    add_mono_to_bus(bus, bp * env * amp, start_s, pan=pan)


def add_brushed_hat(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.095,
    decay: float = 34.0,
    pan: float = 0.18,
    open_hat: bool = False,
) -> None:
    """Silky warm brushed hi-hat (pure filtered air, zero square-wave metallic aliasing, < 7.8 kHz)."""
    dur = 0.42 if open_hat else 0.14
    d = min(decay, 9.0) if open_hat else decay
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    atk = 0.5 * (1.0 - np.cos(np.minimum(1.0, t / 0.008) * math.pi))
    rel = np.minimum(1.0, (dur - t) / 0.035)
    noise = rng.standard_normal(n)
    bp = biquad_filter(noise, (3600.0, 7600.0), "bandpass", 2)
    sig = bp * atk * rel * np.exp(-t * d) * amp
    add_mono_to_bus(bus, sig, start_s, pan=pan)


def add_silk_cymbal_bloom(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.095,
    decay: float = 1.4,
) -> None:
    """Gentle warm stereo air shimmer at landing hits (soft 30ms bloom, never a harsh crash blast)."""
    dur = 2.0
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    atk = 0.5 * (1.0 - np.cos(np.minimum(1.0, t / 0.032) * math.pi))
    rel = np.minimum(1.0, (dur - t) / 0.25)
    nl = biquad_filter(rng.standard_normal(n), (2600.0, 7200.0), "bandpass", 2)
    nr = biquad_filter(rng.standard_normal(n), (2600.0, 7200.0), "bandpass", 2)
    env = atk * rel * np.exp(-t * decay)
    add_stereo_to_bus(bus, np.vstack([nl, nr]) * env[None, :] * amp, start_s)


# ---------------------------------------------------------------------------
# Silky Legato Melodic, Bass & Harmonic Synthesizers
# ---------------------------------------------------------------------------

def bandlimited_saw(freq: float, t: np.ndarray, max_harm: int = 8) -> np.ndarray:
    """Warm, gently rolled-off additive sawtooth (smooth upper harmonics, zero aliasing)."""
    sig = np.zeros_like(t)
    nyq = 0.42 * SR
    for h in range(1, max_harm + 1):
        fh = freq * h
        if fh >= nyq:
            break
        sign = 1.0 if (h % 2 == 1) else -1.0
        # Gentle natural analog taper on upper harmonics
        roll = 1.0 / (h ** 1.12)
        sig += (sign * roll) * np.sin(2.0 * math.pi * fh * t)
    return sig * 0.62


def add_legato_bass_line(
    bus: np.ndarray,
    notes: list[tuple[float, float, float, float]],
    cutoff_start: float = 480.0,
    cutoff_end: float = 950.0,
    saw_mix: float = 0.35,
    glide_s: float = 0.045,
    atk_s: float = 0.024,
    rel_s: float = 0.085,
) -> None:
    """Continuous-phase monophonic legato bass with smooth portamento glides & warm harmonics.
    Eliminates machine-gun staccato clicks while staying warm, bouncy, and clear on phone speakers.
    notes: list of (start_s, end_s, freq_hz, amp)
    """
    if not notes:
        return
    t0 = notes[0][0]
    t1 = max(e for _, e, _, _ in notes) + rel_s
    n = int(round((t1 - t0) * SR))
    if n <= 16:
        return

    freq_arr = np.full(n, notes[0][2], dtype=np.float64)
    amp_arr = np.zeros(n, dtype=np.float64)

    for idx, (st, en, f_hz, a_val) in enumerate(notes):
        i0 = max(0, int(round((st - t0) * SR)))
        i1 = min(n, int(round((en - t0) * SR)))
        if i1 <= i0:
            continue

        # Smooth portamento glide from previous note frequency if connected/close
        prev_end = notes[idx - 1][1] if idx > 0 else -10.0
        prev_f = notes[idx - 1][2] if idx > 0 else f_hz
        connected = (idx > 0) and (st - prev_end <= 0.08)

        if connected and abs(prev_f - f_hz) > 0.1:
            g_n = min(i1 - i0, max(1, int(round(glide_s * SR))))
            gt = np.linspace(0.0, math.pi, g_n)
            blend = 0.5 * (1.0 - np.cos(gt))
            freq_arr[i0 : i0 + g_n] = prev_f + (f_hz - prev_f) * blend
            freq_arr[i0 + g_n : i1] = f_hz
        else:
            freq_arr[i0:i1] = f_hz
        # Keep frequency constant through release tail
        if idx == len(notes) - 1:
            freq_arr[i1:] = f_hz

        # Smooth note envelope (gentle breathing dip between connected notes, never zero click)
        seg_len = i1 - i0
        seg_env = np.full(seg_len, a_val, dtype=np.float64)
        na = min(seg_len // 2, max(1, int(round(atk_s * SR))))
        if connected:
            # Subtle warm legato articulation dip (down to 72% then smoothly blooms)
            t_a = np.linspace(0.0, math.pi, na)
            seg_env[:na] *= 0.72 + 0.28 * 0.5 * (1.0 - np.cos(t_a))
        else:
            t_a = np.linspace(0.0, math.pi, na)
            seg_env[:na] *= 0.5 * (1.0 - np.cos(t_a))

        # Smooth release into tail or next note
        next_start = notes[idx + 1][0] if idx + 1 < len(notes) else 1e9
        if next_start - en > 0.06:
            r_end = min(n, i1 + int(round(rel_s * SR)))
            r_len = r_end - i1
            if r_len > 1:
                t_r = np.linspace(0.0, math.pi, r_len)
                tail = a_val * 0.5 * (1.0 + np.cos(t_r))
                amp_arr[i1:r_end] = np.maximum(amp_arr[i1:r_end], tail)

        amp_arr[i0:i1] = np.maximum(amp_arr[i0:i1], seg_env)

    # Extra 4ms smoothing on amp_arr to guarantee zero discontinuities
    smooth_win = max(3, int(0.004 * SR))
    kernel = np.hanning(smooth_win)
    kernel /= np.sum(kernel)
    amp_arr = np.convolve(amp_arr, kernel, mode="same")

    # Continuous phase accumulation -> zero phase clicks!
    ph = 2.0 * math.pi * np.cumsum(freq_arr) / SR
    sub = np.sin(ph)
    # Warm phone-audible 2nd & 3rd harmonics
    warm_h = 0.42 * np.sin(2.0 * ph) + 0.16 * np.sin(3.0 * ph)
    # Smooth band-limited saw flavor (harmonics 1..6 via continuous phase)
    saw_body = np.zeros(n, dtype=np.float64)
    if saw_mix > 0.0:
        for h in range(1, 7):
            sign = 1.0 if (h % 2 == 1) else -1.0
            saw_body += (sign / (h ** 1.15)) * np.sin(h * ph)
        saw_body *= 0.55

    raw = 0.68 * sub + 0.34 * warm_h + saw_mix * saw_body
    filtered = smooth_lowpass_morph(raw, cutoff_start, cutoff_end, n_bands=5)
    sig = np.tanh(filtered * 1.05) * amp_arr
    add_mono_to_bus(bus, sig, t0, pan=0.0)


def add_warm_sub_bloom(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    start_hz: float,
    end_hz: float,
    amp: float = 0.62,
    decay: float = 0.85,
    atk_s: float = 0.020,
) -> None:
    """Silky, deep, phone-audible landing bass bloom (smooth 20ms attack, warm harmonics, zero buzz)."""
    n = int(round(dur_s * SR))
    if n <= 16:
        return
    t = np.arange(n, dtype=np.float64) / SR
    env = smooth_cosine_env(n, atk_s=atk_s, rel_s=min(0.28, dur_s * 0.25)) * np.exp(-t * decay)
    freq = end_hz + (start_hz - end_hz) * np.exp(-t * 16.0)
    ph = 2.0 * math.pi * np.cumsum(freq) / SR
    # Clean fundamental + smooth phone-audible 2nd & subtle 3rd overtone
    sig = (
        0.76 * np.sin(ph)
        + 0.36 * np.sin(2.0 * ph) * np.exp(-t * 0.9)
        + 0.14 * np.sin(3.0 * ph) * np.exp(-t * 1.8)
    )
    sig = biquad_filter(sig, 420.0, "lowpass", 2) * env * amp
    add_mono_to_bus(bus, sig, start_s, pan=0.0)


def add_velvet_pad(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    freqs: list[float],
    amp: float = 0.28,
    cutoff_start: float = 650.0,
    cutoff_end: float = 1250.0,
    attack_s: float = 0.065,
    release_s: float = 0.24,
    detune_amt: float = 0.0042,
) -> None:
    """Silky warm detuned analog ensemble pad with continuous filter glide & raised-cosine envelope."""
    n = int(round(dur_s * SR))
    if n <= 16:
        return
    t = np.arange(n, dtype=np.float64) / SR
    env = smooth_cosine_env(n, atk_s=attack_s, rel_s=release_s)

    detunes = [-detune_amt, -detune_amt * 0.45, 0.0, detune_amt * 0.45, detune_amt]
    pans = [-0.68, -0.34, 0.0, 0.34, 0.68]
    out = np.zeros((2, n), dtype=np.float64)
    scale = amp / max(1, len(freqs)) / len(detunes) * 2.15

    for f in freqs:
        for dt, p in zip(detunes, pans):
            # Mix warm sine body + soft rolled-off analog saw for lush smoothness
            f_v = f * (1.0 + dt)
            voice = 0.42 * np.sin(2.0 * math.pi * f_v * t) + 0.58 * bandlimited_saw(f_v, t, max_harm=7)
            lg, rg = pan_gains(p)
            out[0] += voice * lg * scale
            out[1] += voice * rg * scale

    if abs(cutoff_end - cutoff_start) > 25.0:
        out = smooth_lowpass_morph(out, cutoff_start, cutoff_end, n_bands=5)
    else:
        out = biquad_filter(out, cutoff_start, "lowpass", 2)

    out = out * env[None, :]
    add_stereo_to_bus(bus, out, start_s)


def add_harmonic_swell(
    bus: np.ndarray,
    end_s: float,
    dur_s: float,
    freqs: list[float],
    amp: float = 0.24,
    f_start: float = 340.0,
    f_end: float = 1550.0,
    saw_mix: float = 0.50,
) -> None:
    """Butter-smooth musical harmonic pad crescendo (replaces harsh white-noise risers!).
    Blooms smoothly up to end_s and tapers gracefully over 75ms right across the downbeat.
    """
    tail_s = 0.075
    total_s = dur_s + tail_s
    start_s = end_s - dur_s
    n = int(round(total_s * SR))
    if n <= 32:
        return
    t = np.arange(n, dtype=np.float64) / SR
    prog = np.clip(t / dur_s, 0.0, 1.0)
    # Smooth exponential musical bloom + gentle cosine fade across the downbeat
    swell = (0.5 * (1.0 - np.cos(prog * math.pi))) ** 1.6
    tail_env = np.where(t <= dur_s, 1.0, 0.5 * (1.0 + np.cos(np.minimum(1.0, (t - dur_s) / tail_s) * math.pi)))
    env = swell * tail_env

    out = np.zeros((2, n), dtype=np.float64)
    scale = amp / max(1, len(freqs)) * 1.15
    sine_mix = 1.0 - saw_mix
    for idx, f in enumerate(freqs):
        pan = -0.45 + 0.90 * (idx / max(1, len(freqs) - 1))
        lg, rg = pan_gains(pan)
        s_l = np.sin(2.0 * math.pi * (f * 0.997) * t) + 0.22 * np.sin(2.0 * math.pi * (f * 1.997) * t)
        s_r = np.sin(2.0 * math.pi * (f * 1.003) * t) + 0.22 * np.sin(2.0 * math.pi * (f * 2.003) * t)
        if saw_mix > 0.0:
            v_l = sine_mix * s_l + saw_mix * bandlimited_saw(f * 0.998, t, max_harm=6)
            v_r = sine_mix * s_r + saw_mix * bandlimited_saw(f * 1.002, t, max_harm=6)
        else:
            v_l = s_l
            v_r = s_r
        out[0] += v_l * lg * scale
        out[1] += v_r * rg * scale

    out = smooth_lowpass_morph(out, f_start, f_end, curve=prog ** 1.3, n_bands=5)
    out *= env[None, :]
    add_stereo_to_bus(bus, out, start_s)


def add_silky_lead_note(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    freq: float,
    amp: float = 0.19,
    cutoff_hz: float = 1450.0,
    atk_s: float = 0.022,
    rel_s: float = 0.16,
    pan: float = 0.0,
) -> None:
    """Warm, singing analog synth lead/bell note with silky 22ms attack & gentle vibrato."""
    total_s = dur_s + rel_s
    n = int(round(total_s * SR))
    if n <= 16:
        return
    t = np.arange(n, dtype=np.float64) / SR
    env = smooth_cosine_env(n, atk_s=atk_s, rel_s=rel_s) * np.exp(-t * 0.85)
    # Subtle warm expressive pitch vibrato fading in gently
    vib_depth = 0.0028 * np.minimum(1.0, t / 0.22)
    f_arr = freq * (1.0 + vib_depth * np.sin(2.0 * math.pi * 5.2 * t))
    ph = 2.0 * math.pi * np.cumsum(f_arr) / SR

    # Warm sine + gentle soft-filtered dual saw sheen
    saw_like = 0.0
    for h in range(1, 6):
        sign = 1.0 if (h % 2 == 1) else -1.0
        saw_like = saw_like + (sign / (h ** 1.25)) * np.sin(h * ph)
    raw = 0.55 * np.sin(ph) + 0.45 * (saw_like * 0.62)
    body = biquad_filter(raw, cutoff_hz, "lowpass", 2)
    add_mono_to_bus(bus, body * env * amp, start_s, pan=pan)


def add_velvet_rhodes(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    freqs: list[float],
    amp: float = 0.34,
    roll_s: float = 0.020,
    trem_hz: float = 3.2,
    atk_s: float = 0.018,
) -> None:
    """Silky, warm stereo Rhodes electric piano with gentle mellow tine & lush legato sustain."""
    rel_s = 0.24
    n_total = int(round((dur_s + roll_s * len(freqs) + rel_s) * SR))
    out = np.zeros((2, n_total), dtype=np.float64)
    per = amp / max(1, len(freqs)) * 1.32

    for idx, f in enumerate(freqs):
        off = int(round(idx * roll_s * SR))
        m = n_total - off
        if m <= 16:
            continue
        t = np.arange(m, dtype=np.float64) / SR
        env = smooth_cosine_env(m, atk_s=atk_s, rel_s=rel_s) * np.exp(-t * 0.72)

        # Mellow velvet Rhodes FM tine (warm, zero harsh clang)
        mod_idx = 0.28 * np.exp(-t * 11.0)
        fm = np.sin(2.0 * math.pi * f * t + mod_idx * np.sin(2.0 * math.pi * (f * 2.0) * t))
        warm_2nd = 0.22 * np.sin(2.0 * math.pi * (f * 2.0) * t) * np.exp(-t * 2.4)
        soft_3rd = 0.07 * np.sin(2.0 * math.pi * (f * 3.0) * t) * np.exp(-t * 6.5)
        note = (fm + warm_2nd + soft_3rd) * env * per

        base_pan = -0.38 + 0.76 * (idx / max(1, len(freqs) - 1))
        pan_pos = np.clip(base_pan + 0.10 * np.sin(2.0 * math.pi * trem_hz * t), -0.85, 0.85)
        pan_l = np.sqrt(0.5 * (1.0 - pan_pos))
        pan_r = np.sqrt(0.5 * (1.0 + pan_pos))
        out[0, off:] += note * pan_l
        out[1, off:] += note * pan_r

    out = biquad_filter(out, 2500.0, "lowpass", 2)
    add_stereo_to_bus(bus, out, start_s)


def add_felt_piano_note(
    bus: np.ndarray,
    start_s: float,
    freq: float,
    rng: np.random.Generator,
    amp: float = 0.22,
    decay: float = 0.78,
    warmth: float = 0.85,
    pan: float = 0.0,
) -> None:
    """Ultra-smooth modern felt piano (Nils Frahm / Olafur Arnalds style):
    soft 16ms felt hammer bloom, warm rolled-off string harmonics, gentle stereo unison.
    """
    dur = min(4.6, 4.8 / max(0.35, decay))
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    env_atk = smooth_cosine_env(n, atk_s=0.016, rel_s=0.25)

    # Gentle piano string warmth + subtle natural detune
    b_inh = 0.00012
    sig_l = np.zeros(n, dtype=np.float64)
    sig_r = np.zeros(n, dtype=np.float64)
    # Soft felt damper suppresses harsh upper partials (> 4th harmonic)
    weights = [1.0, 0.40 * warmth, 0.16 * warmth, 0.06 * warmth, 0.02 * warmth]
    for h_idx, w in enumerate(weights, start=1):
        fh = freq * h_idx * math.sqrt(1.0 + b_inh * h_idx * h_idx)
        if fh >= SR * 0.40:
            break
        env_h = np.exp(-t * (decay * (1.0 + 0.65 * (h_idx - 1))))
        sig_l += w * np.sin(2.0 * math.pi * fh * t) * env_h
        sig_r += w * np.sin(2.0 * math.pi * (fh * 1.0009 + 0.10) * t) * env_h

    # Subtle cozy felt damper thump (strictly low-mid warmth, never clicky)
    felt = biquad_filter(rng.standard_normal(n), (160.0, 680.0), "bandpass", 2) * np.exp(-t * 58.0) * 0.06
    sig_l = (sig_l + felt) * env_atk * amp
    sig_r = (sig_r + felt) * env_atk * amp

    lg, rg = pan_gains(pan)
    add_stereo_to_bus(bus, np.vstack([sig_l * lg * 1.22, sig_r * rg * 1.22]), start_s)


def add_felt_piano_chord(
    bus: np.ndarray,
    start_s: float,
    freqs: list[float],
    rng: np.random.Generator,
    amp: float = 0.36,
    decay: float = 0.72,
    warmth: float = 0.84,
    roll_s: float = 0.022,
) -> None:
    per = amp / max(1, len(freqs)) * 1.32
    for idx, f in enumerate(freqs):
        pan = -0.32 + 0.64 * (idx / max(1, len(freqs) - 1))
        add_felt_piano_note(
            bus,
            start_s + idx * roll_s,
            f,
            rng,
            amp=per,
            decay=decay,
            warmth=warmth,
            pan=pan,
        )


def add_warm_reese_pad(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    freq: float,
    amp: float = 0.24,
    cutoff_start: float = 240.0,
    cutoff_end: float = 480.0,
    atk_s: float = 0.14,
    rel_s: float = 0.25,
) -> None:
    """Silky continuous dark stereo Reese bass pad with smooth filter glide."""
    n = int(round(dur_s * SR))
    if n <= 16:
        return
    t = np.arange(n, dtype=np.float64) / SR
    env = smooth_cosine_env(n, atk_s=atk_s, rel_s=rel_s)

    s_l = bandlimited_saw(freq * 0.995, t, max_harm=7) + 0.45 * bandlimited_saw(freq * 2.003, t, max_harm=5)
    s_r = bandlimited_saw(freq * 1.005, t, max_harm=7) + 0.45 * bandlimited_saw(freq * 1.997, t, max_harm=5)
    sub = np.sin(2.0 * math.pi * freq * t) * 0.72
    out = np.vstack([s_l * 0.65 + sub, s_r * 0.65 + sub])
    if abs(cutoff_end - cutoff_start) > 20.0:
        out = smooth_lowpass_morph(out, cutoff_start, cutoff_end, n_bands=5)
    else:
        out = biquad_filter(out, cutoff_start, "lowpass", 2)
    out *= env[None, :] * amp
    add_stereo_to_bus(bus, out, start_s)


def add_smooth_warning_chime(
    bus: np.ndarray,
    start_s: float,
    base_hz: float = 523.25,
    amp: float = 0.22,
) -> None:
    """Silky glassy-warm harmonic chime for the 3.230s Dot-com trough cue (zero harsh metallic screech)."""
    dur = 1.45
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    # Smooth 22ms velvet bell attack
    env = smooth_cosine_env(n, atk_s=0.022, rel_s=0.35)
    # Pure warm harmonic glass/marimba partials (fundamental + soft octave + gentle fifth shimmer)
    p1 = np.sin(2.0 * math.pi * base_hz * t) * np.exp(-t * 2.1)
    p2 = 0.30 * np.sin(2.0 * math.pi * (base_hz * 2.0) * t) * np.exp(-t * 4.2)
    p3 = 0.16 * np.sin(2.0 * math.pi * (base_hz * 1.498) * t) * np.exp(-t * 3.4)
    sig_l = (p1 + p2 + p3) * env * amp
    sig_r = (
        np.sin(2.0 * math.pi * (base_hz * 1.0012) * t) * np.exp(-t * 2.1)
        + 0.30 * np.sin(2.0 * math.pi * (base_hz * 1.999) * t) * np.exp(-t * 4.2)
        + 0.16 * np.sin(2.0 * math.pi * (base_hz * 1.501) * t) * np.exp(-t * 3.4)
    ) * env * amp
    out = biquad_filter(np.vstack([sig_l, sig_r]), 2800.0, "lowpass", 2)
    add_stereo_to_bus(bus, out, start_s)


# ---------------------------------------------------------------------------
# 4 Silky, Smooth, Frame-Locked Genre Soundtracks
# ---------------------------------------------------------------------------

def track_01_synthwave() -> None:
    """01-foreign-share.wav (7.0s): Warm Dreamwave / Silky Synthwave pulse -> lands @ 5.040s."""
    rng = np.random.default_rng(101)
    dur_s = 7.0
    hit_s = 5.040
    # Exact grid lock: 10 beats = 5.040s (119.0476 BPM)
    beat = hit_s / 10.0  # 0.504s
    eighth = beat / 2.0

    drums = make_bus(dur_s)
    bass = make_bus(dur_s)
    synths = make_bus(dur_s)
    fx = make_bus(dur_s)
    kicks: list[float] = []

    # 1. Lush overlapping warm velvet synthwave pads (Dm9 -> Bbmaj7 -> C6 -> A7sus4)
    # Note: slight 0.18s overlap between chords so harmony glides like silk!
    chord_blocks = [
        (0.0, 4 * beat + 0.18, [146.83, 220.00, 293.66, 329.63, 349.23], 680.0, 960.0),
        (4 * beat, 2 * beat + 0.18, [116.54, 174.61, 220.00, 293.66, 349.23], 820.0, 1120.0),
        (6 * beat, 2 * beat + 0.18, [130.81, 196.00, 220.00, 261.63, 329.63], 920.0, 1280.0),
        (8 * beat, 2 * beat + 0.08, [110.00, 164.81, 220.00, 293.66, 329.63], 1020.0, 1480.0),
    ]
    for st, d, freqs, f0, f1 in chord_blocks:
        add_velvet_pad(synths, st, d, freqs, amp=0.25, cutoff_start=f0, cutoff_end=f1, attack_s=0.065, release_s=0.22)

    # 2. Smooth continuous legato synthwave bassline (flowing gliding 8ths/quarters — ZERO machine-gun!)
    bass_notes = [
        # Dm (bars 1: beats 0..4)
        (0.0, 1.5 * beat, 73.42, 0.42),
        (1.5 * beat, 2.0 * beat, 110.00, 0.35),
        (2.0 * beat, 3.5 * beat, 73.42, 0.42),
        (3.5 * beat, 4.0 * beat, 65.41, 0.38),
        # Bb (beats 4..6)
        (4.0 * beat, 5.5 * beat, 58.27, 0.43),
        (5.5 * beat, 6.0 * beat, 87.31, 0.36),
        # C (beats 6..8)
        (6.0 * beat, 7.5 * beat, 65.41, 0.44),
        (7.5 * beat, 8.0 * beat, 98.00, 0.37),
        # A build (beats 8..9.72 — smooth breathing taper into 5.04s)
        (8.0 * beat, 9.0 * beat, 55.00, 0.44),
        (9.0 * beat, hit_s - 0.14, 82.41, 0.39),
    ]
    add_legato_bass_line(bass, bass_notes, cutoff_start=460.0, cutoff_end=980.0, saw_mix=0.34, glide_s=0.055, atk_s=0.025, rel_s=0.11)

    # 3. Immediate beat-1 singing Dreamwave melody hook (legato overlapping phrases, warm cutoff)
    lead_seq = [
        (0.0, 0.72 * beat, 587.33, 0.19, -0.14),       # D5 (instant warm hook!)
        (0.75 * beat, 0.72 * beat, 523.25, 0.17, 0.14), # C5
        (1.50 * beat, 1.40 * beat, 440.00, 0.18, -0.10),# A4
        (3.00 * beat, 0.95 * beat, 523.25, 0.17, 0.14), # C5
        (4.00 * beat, 1.40 * beat, 587.33, 0.19, -0.14),# D5
        (5.50 * beat, 0.50 * beat, 659.25, 0.18, 0.14), # E5
        (6.00 * beat, 1.40 * beat, 698.46, 0.20, -0.10),# F5
        (7.50 * beat, 0.50 * beat, 659.25, 0.19, 0.12), # E5
        (8.00 * beat, 1.55 * beat, 587.33, 0.20, 0.0),  # D5 -> lifts smoothly into drop!
    ]
    for t_st, d_n, f_n, a_n, p_n in lead_seq:
        add_silky_lead_note(synths, t_st, d_n, f_n, amp=a_n, cutoff_hz=1420.0, atk_s=0.024, rel_s=0.18, pan=p_n)

    # 4. Silky warm four-on-the-floor drums (soft rounded kick, velvet clap, brushed off-beat hats)
    # Stops cleanly 140ms before 5.040s for a smooth natural breath while pads swell seamlessly!
    for b_idx in range(10):
        tb = b_idx * beat
        t_off = tb + eighth
        if tb < hit_s - 0.15:
            add_soft_kick(drums, tb, amp=0.58, start_hz=132.0, end_hz=48.0, decay=10.5, warmth=0.26)
            kicks.append(tb)
        if b_idx % 2 == 1 and tb < hit_s - 0.15:
            add_velvet_clap(drums, tb, rng, amp=0.30, decay=12.0, tone_hz=190.0)
        if t_off < hit_s - 0.16:
            add_brushed_hat(drums, t_off, rng, amp=0.095, decay=28.0, pan=0.18)
            add_velvet_shaker(drums, tb + 0.01, rng, amp=0.065, pan=-0.20)

    # 5. Smooth musical harmonic swell into 5.040s (ZERO white-noise hiss, ZERO hard mute cut!)
    add_harmonic_swell(fx, hit_s, 1.15, [220.00, 329.63, 440.00, 587.33], amp=0.22, f_start=380.0, f_end=1500.0)

    # 6. LUSH, SILKY DREAMWAVE LANDING @ 5.040s (lands on 18.1%)
    add_soft_kick(drums, hit_s, amp=0.64, start_hz=138.0, end_hz=46.0, decay=9.5, warmth=0.28)
    kicks.append(hit_s)
    add_warm_sub_bloom(bass, hit_s, dur_s=dur_s - hit_s, start_hz=96.0, end_hz=48.99, amp=0.62, decay=0.80, atk_s=0.022)
    add_silk_cymbal_bloom(fx, hit_s, rng, amp=0.09, decay=1.35)
    # Lush soaring warm Dm9 pad + singing high A5/D5 resolution
    add_velvet_pad(
        synths,
        hit_s,
        dur_s - hit_s,
        [146.83, 220.00, 293.66, 329.63, 440.00, 587.33],
        amp=0.34,
        cutoff_start=1450.0,
        cutoff_end=920.0,
        attack_s=0.045,
        release_s=0.45,
    )
    add_silky_lead_note(synths, hit_s, 1.20, 880.00, amp=0.15, cutoff_hz=1550.0, atk_s=0.028, rel_s=0.45, pan=0.0)
    add_silky_lead_note(synths, hit_s + beat, 0.85, 659.25, amp=0.12, cutoff_hz=1380.0, atk_s=0.028, rel_s=0.35, pan=-0.20)
    add_silky_lead_note(synths, hit_s + 1.5 * beat, 0.90, 587.33, amp=0.12, cutoff_hz=1320.0, atk_s=0.028, rel_s=0.40, pan=0.20)
    # Soft gliding pulse at +2 beats so the 2s hold breathes warmly
    add_soft_kick(drums, hit_s + 2 * beat, amp=0.38, start_hz=120.0, end_hz=48.0, decay=11.0, warmth=0.22)
    add_brushed_hat(drums, hit_s + 1.5 * beat, rng, amp=0.075, decay=16.0, pan=0.18, open_hat=True)

    # 7. Silky spatial polish: warm tape delay + gentle breathing sidechain (<=0.22) + velvet hall reverb
    synths = warm_tape_delay(synths, delay_s=beat * 0.75, feedback=0.30, wet=0.22, lp_hz=2400.0)
    synths = apply_sidechain(synths, kicks, depth=0.20, release_s=0.24)
    bass = apply_sidechain(bass, kicks, depth=0.18, release_s=0.22)
    synths = velvet_reverb(synths, wet=0.30, rt60=1.70, hp_hz=220.0, lp_hz=3800.0, seed=101)
    drums = velvet_reverb(drums, wet=0.14, rt60=0.90, hp_hz=300.0, lp_hz=3400.0, seed=102)

    master_and_save(OUT_DIR / "01-foreign-share.wav", drums + bass + synths + fx, drive=1.04, silk_lp_hz=8800.0)


def track_03_nujazz() -> None:
    """03-household-equities-nw.wav (7.0s): Silky Nu-Jazz / Velvet Rhodes Groove -> lands @ 5.040s."""
    rng = np.random.default_rng(303)
    dur_s = 7.0
    hit_s = 5.040
    # Exact grid lock: 2 full bars (8 beats) = 5.040s (95.2381 BPM)
    beat = hit_s / 8.0  # 0.630s

    drums = make_bus(dur_s)
    bass = make_bus(dur_s)
    keys = make_bus(dur_s)
    fx = make_bus(dur_s)
    kicks: list[float] = []

    # 1. Lush overlapping Velvet Rhodes jazz chords (Gmaj9 -> Em9 -> Am9 -> D13)
    # Full legato bar sustains with 0.16s overlap -> zero choppiness!
    chords = [
        (0 * beat, 2 * beat + 0.14, [196.00, 246.94, 293.66, 369.99, 440.00]),  # Gmaj9
        (2 * beat, 2 * beat + 0.14, [164.81, 196.00, 246.94, 293.66, 369.99]),  # Em9
        (4 * beat, 2 * beat + 0.14, [220.00, 261.63, 329.63, 392.00, 493.88]),  # Am9
        (6 * beat, 2 * beat + 0.06, [146.83, 246.94, 293.66, 369.99, 440.00]),  # D13
    ]
    for st, dur, freqs in chords:
        add_velvet_rhodes(keys, st, dur, freqs, amp=0.34, roll_s=0.022, trem_hz=3.0, atk_s=0.020)

    # Warm background velvet pad bed so the chords sit on a cushion of silk
    add_velvet_pad(keys, 0.0, hit_s + 0.25, [196.00, 293.66, 369.99], amp=0.10, cutoff_start=580.0, cutoff_end=880.0, attack_s=0.14, release_s=0.30)

    # 2. Silky continuous legato fingered bass with smooth jazz slides!
    bass_notes = [
        (0.0 * beat, 1.35 * beat, 98.00, 0.38),   # G2
        (1.35 * beat, 2.00 * beat, 110.00, 0.32), # A2 glide
        (2.00 * beat, 3.35 * beat, 82.41, 0.38),  # E2
        (3.35 * beat, 4.00 * beat, 98.00, 0.32),  # G2 glide
        (4.00 * beat, 5.35 * beat, 110.00, 0.38), # A2
        (5.35 * beat, 6.00 * beat, 123.47, 0.33), # B2 glide
        (6.00 * beat, 7.25 * beat, 73.42, 0.38),  # D2
        (7.25 * beat, hit_s - 0.13, 82.41, 0.33), # E2 smooth lift into G landing
    ]
    add_legato_bass_line(bass, bass_notes, cutoff_start=420.0, cutoff_end=580.0, saw_mix=0.08, glide_s=0.065, atk_s=0.026, rel_s=0.12)

    # 3. Soulful, silky Rhodes top-line hook (immediate beat-1 catchiness, smooth legato sustain)
    melody = [
        (0.00, 0.58, 587.33, 0.17),  # D5 hook on beat 1!
        (0.38, 0.52, 659.25, 0.15),  # E5
        (0.63, 0.95, 739.99, 0.16),  # F#5
        (1.62, 0.65, 587.33, 0.15),  # D5
        (2.52, 0.85, 659.25, 0.16),  # E5
        (3.15, 0.65, 783.99, 0.16),  # G5
        (3.78, 0.85, 659.25, 0.16),  # E5
        (4.41, 0.68, 587.33, 0.16),  # D5
    ]
    for tm, dm, fm, am in melody:
        add_velvet_rhodes(keys, tm, dm, [fm], amp=am, roll_s=0.0, trem_hz=3.5, atk_s=0.020)

    # 4. Silky swung Nu-Jazz brushed drums (58% J-Dilla pocket, ZERO metallic hats, ZERO vinyl clicks!)
    swing = 0.58
    for b_idx in range(8):
        tb = b_idx * beat
        t_and = tb + beat * swing
        t_a = tb + beat * 0.80

        if b_idx in (0, 2, 4, 6) and tb < hit_s - 0.15:
            add_soft_kick(drums, tb, amp=0.56, start_hz=122.0, end_hz=49.0, decay=11.5, warmth=0.22)
            kicks.append(tb)
        if b_idx in (1, 5) and t_and < hit_s - 0.16:
            add_soft_kick(drums, t_and, amp=0.42, start_hz=118.0, end_hz=49.0, decay=12.5, warmth=0.18)
            kicks.append(t_and)

        # Warm wooden sidestick + soft brushed backbeat on 2 & 4
        if b_idx % 2 == 1 and tb < hit_s - 0.15:
            add_warm_rim(drums, tb, rng, amp=0.26, pan=-0.14)
            add_velvet_clap(drums, tb, rng, amp=0.20, decay=15.0, tone_hz=205.0, pan=0.10)

        # Silky brushed shakers & soft brushed hats
        if tb < hit_s - 0.16:
            add_velvet_shaker(drums, tb + 0.010, rng, amp=0.075, pan=0.22)
        if t_and < hit_s - 0.16:
            is_open = b_idx in (1, 5)
            add_brushed_hat(drums, t_and, rng, amp=0.085 if is_open else 0.068, decay=12.0 if is_open else 38.0, pan=-0.18, open_hat=is_open)
        if t_a < hit_s - 0.16:
            add_velvet_shaker(drums, t_a, rng, amp=0.055, pan=-0.24)

    # 4b. Special silky Rhodes bell sparkle right on the 2000 dot-com peak (30.9% @ exact 3.247s!)
    peak_2000_s = 3.247
    add_velvet_rhodes(
        keys,
        peak_2000_s,
        1.15,
        [587.33, 739.99, 880.00, 1174.66],  # shimmering D6/F#5/A5/D5 jazz bell chord
        amp=0.22,
        roll_s=0.022,
        trem_hz=3.4,
        atk_s=0.012,
    )
    add_silk_cymbal_bloom(fx, peak_2000_s, rng, amp=0.055, decay=1.8)

    # 5. Smooth organic Rhodes/organ harmonic swell into 5.040s (zero saw buzz, zero noise hiss!)
    add_harmonic_swell(fx, hit_s, 0.85, [293.66, 369.99, 440.00, 587.33], amp=0.16, f_start=360.0, f_end=1200.0, saw_mix=0.0)

    # 6. WARM, JOYFUL NU-JAZZ LANDING @ 5.040s (lands on 38.2%)
    add_soft_kick(drums, hit_s, amp=0.60, start_hz=126.0, end_hz=49.0, decay=10.5, warmth=0.24)
    kicks.append(hit_s)
    add_warm_sub_bloom(bass, hit_s, dur_s=dur_s - hit_s, start_hz=98.0, end_hz=49.00, amp=0.58, decay=0.92, atk_s=0.022)
    add_silk_cymbal_bloom(fx, hit_s, rng, amp=0.08, decay=1.6)
    add_warm_rim(drums, hit_s, rng, amp=0.20, pan=0.14)
    # Lush rolled Gmaj13 chord + smooth sparkling jazz resolution
    add_velvet_rhodes(keys, hit_s, dur_s - hit_s, [196.00, 246.94, 329.63, 369.99, 440.00, 587.33], amp=0.40, roll_s=0.026, trem_hz=2.9, atk_s=0.022)
    add_velvet_rhodes(keys, hit_s + 0.45, 1.45, [739.99, 880.00], amp=0.15, roll_s=0.075, trem_hz=3.2, atk_s=0.024)
    # Gentle pocket nod across the 2s hold
    add_velvet_shaker(drums, hit_s + beat * 0.58, rng, amp=0.068, pan=-0.20)
    add_warm_rim(drums, hit_s + beat, rng, amp=0.18, pan=0.16)
    add_brushed_hat(drums, hit_s + beat * 1.58, rng, amp=0.075, decay=14.0, pan=-0.18, open_hat=True)

    # 7. Cozy velvet studio glue: subtle tape delay + ultra-gentle sidechain + warm room reverb
    keys = warm_tape_delay(keys, delay_s=beat * 0.75, feedback=0.24, wet=0.16, lp_hz=2200.0)
    keys = apply_sidechain(keys, kicks, depth=0.16, release_s=0.25)
    bass = apply_sidechain(bass, kicks, depth=0.16, release_s=0.23)
    keys = velvet_reverb(keys, wet=0.28, rt60=1.55, hp_hz=210.0, lp_hz=3400.0, seed=303)
    drums = velvet_reverb(drums, wet=0.13, rt60=0.80, hp_hz=320.0, lp_hz=3200.0, seed=304)

    master_and_save(OUT_DIR / "03-household-equities-nw.wav", drums + bass * 1.08 + keys + fx, drive=1.03, silk_lp_hz=8600.0)


def track_04_electronic() -> None:
    """04-household-cash.wav (7.0s): Sleek Liquid Dark Electronic ->
    - Smooth harmonic warning swell + glassy chime at exact 3.230s (Dot-com trough 12.8%)
    - Silky dark melodic build -> smooth deep landing @ 5.040s (13.1%).
    """
    rng = np.random.default_rng(404)
    dur_s = 7.0
    hit_s = 5.040
    warn_s = 3.230     # exact Dot-com trough (12.8%) cue timestamp!
    rebound_s = 3.780  # exact Beat 9 downbeat (9 * 0.420s)
    # Exact grid lock: 12 beats = 5.040s (beat = 0.420s)
    beat = hit_s / 12.0  # 0.420s
    eighth = beat / 2.0  # 0.210s

    drums = make_bus(dur_s)
    bass = make_bus(dur_s)
    synths = make_bus(dur_s)
    warn_bus = make_bus(dur_s)
    fx = make_bus(dur_s)
    kicks: list[float] = []

    # 1. Continuous seamless brooding dark A-minor Reese pad (NEVER hard-cut!)
    add_warm_reese_pad(bass, 0.0, hit_s + 0.18, 55.00, amp=0.24, cutoff_start=230.0, cutoff_end=480.0, atk_s=0.10, rel_s=0.24)
    # Sleek atmospheric Am9 dark pad bed gliding through the whole build
    add_velvet_pad(synths, 0.0, warn_s + 0.45, [110.00, 164.81, 220.00, 261.63, 329.63], amp=0.18, cutoff_start=520.0, cutoff_end=840.0, attack_s=0.12, release_s=0.35)
    add_velvet_pad(synths, rebound_s - 0.12, hit_s - rebound_s + 0.22, [110.00, 164.81, 220.00, 246.94, 261.63], amp=0.22, cutoff_start=640.0, cutoff_end=1180.0, attack_s=0.18, release_s=0.25)

    # 2. Sleek continuous legato dark bassline (warm gliding groove, zero machine-gun 16ths!)
    bass_part1 = [
        (0.0, 2.0 * beat, 55.00, 0.32),       # A1
        (2.0 * beat, 3.5 * beat, 65.41, 0.30), # C2
        (3.5 * beat, 4.0 * beat, 61.74, 0.29), # B1
        (4.0 * beat, 6.0 * beat, 55.00, 0.32), # A1
        (6.0 * beat, 7.15 * beat, 58.27, 0.30),# Bb1 dark Phrygian lean into Dot-com low!
    ]
    add_legato_bass_line(bass, bass_part1, cutoff_start=340.0, cutoff_end=540.0, saw_mix=0.28, glide_s=0.065, atk_s=0.028, rel_s=0.16)

    bass_part2 = [
        (rebound_s, rebound_s + 1.5 * beat, 55.00, 0.34),
        (rebound_s + 1.5 * beat, rebound_s + 2.0 * beat, 65.41, 0.32),
        (rebound_s + 2.0 * beat, hit_s - 0.14, 58.27, 0.35),
    ]
    add_legato_bass_line(bass, bass_part2, cutoff_start=440.0, cutoff_end=780.0, saw_mix=0.32, glide_s=0.060, atk_s=0.030, rel_s=0.14)

    # 3. Hypnotic silky dark analog motif (overlapping warm legato notes bathed in tape echo)
    motif = [
        (0.00, 0.42, 329.63, 0.17, -0.22),  # E4 (instant dark hook!)
        (0.42, 0.42, 261.63, 0.16, 0.22),   # C4
        (0.84, 0.62, 246.94, 0.16, -0.18),  # B3
        (1.47, 0.62, 220.00, 0.16, 0.18),   # A3
        (2.10, 0.42, 349.23, 0.17, -0.22),  # F4
        (2.52, 0.55, 329.63, 0.16, 0.22),   # E4
        # Smooth glide across 3.230s cue, then sleek darker return at rebound
        (3.78, 0.42, 329.63, 0.18, -0.22),
        (4.20, 0.38, 261.63, 0.17, 0.22),
        (4.52, 0.42, 246.94, 0.18, 0.0),
    ]
    for tm, dm, mf, am, pm in motif:
        add_silky_lead_note(synths, tm, dm, mf, amp=am, cutoff_hz=1180.0, atk_s=0.024, rel_s=0.22, pan=pm)

    # 4. Sleek liquid minimal drums (warm deep kick, brushed off-beat hats, soft velvet clap)
    # Drums smoothly step back from 3.10s..3.76s so the 3.230s Dot-com cue floats cleanly on the dark pad!
    for b_idx in range(12):
        tb = b_idx * beat
        t_off = tb + eighth
        if tb >= hit_s - 0.15:
            break
        if 3.05 <= tb < rebound_s - 0.02:
            continue
        after_warn = tb >= rebound_s - 0.02

        add_soft_kick(drums, tb, amp=0.60 if after_warn else 0.54, start_hz=128.0, end_hz=45.0, decay=10.5, warmth=0.26)
        kicks.append(tb)

        if b_idx % 2 == 1:
            add_velvet_clap(drums, tb, rng, amp=0.28 if after_warn else 0.21, decay=13.5, tone_hz=200.0)
        if t_off < hit_s - 0.16 and not (3.05 <= t_off < rebound_s - 0.02):
            add_brushed_hat(drums, t_off, rng, amp=0.095 if after_warn else 0.075, decay=24.0, pan=0.16)
            add_velvet_shaker(drums, tb + eighth * 0.5, rng, amp=0.055 if after_warn else 0.042, pan=-0.20)

    # 5. EXACT 3.230s DOT-COM TROUGH (12.8%) SMOOTH WARNING CUE
    # Smooth mini harmonic tension swell into 3.230s + rich two-octave glassy warm chime + velvety Bb1 sub dip!
    add_harmonic_swell(fx, warn_s, 0.42, [220.00, 329.63, 466.16], amp=0.11, f_start=320.0, f_end=1100.0, saw_mix=0.20)
    add_smooth_warning_chime(warn_bus, warn_s, base_hz=659.25, amp=0.23)  # warm E5 glassy chime
    add_smooth_warning_chime(warn_bus, warn_s, base_hz=329.63, amp=0.14)  # warm E4 body beneath it
    add_warm_sub_bloom(bass, warn_s, dur_s=0.65, start_hz=88.0, end_hz=58.27, amp=0.44, decay=2.4, atk_s=0.022)
    add_warm_rim(drums, warn_s, rng, amp=0.20, pan=0.0)

    # 6. Smooth dark harmonic swell into 5.040s (ZERO white-noise blast!)
    add_harmonic_swell(fx, hit_s, 1.10, [164.81, 220.00, 261.63, 329.63], amp=0.22, f_start=320.0, f_end=1350.0)

    # 7. SLEEK, DEEP DARK LANDING @ 5.040s (13.1% cash low!)
    # Pure A1 (55.00 Hz) phase-aligned sub root matching the A-minor Reese pad (zero muddy fifth rumble!)
    add_soft_kick(drums, hit_s, amp=0.66, start_hz=134.0, end_hz=48.0, decay=9.5, warmth=0.28)
    kicks.append(hit_s)
    add_warm_sub_bloom(bass, hit_s, dur_s=dur_s - hit_s, start_hz=110.0, end_hz=55.00, amp=0.66, decay=0.78, atk_s=0.024)
    add_warm_reese_pad(bass, hit_s, dur_s - hit_s, 55.00, amp=0.28, cutoff_start=520.0, cutoff_end=260.0, atk_s=0.055, rel_s=0.45)
    add_silk_cymbal_bloom(fx, hit_s, rng, amp=0.085, decay=1.4)
    # Lush dark Am(add9) velvet chord + warm A4 callback chime (one octave warmer/deeper!)
    add_velvet_pad(
        synths,
        hit_s,
        dur_s - hit_s,
        [110.00, 164.81, 220.00, 246.94, 261.63, 329.63],
        amp=0.30,
        cutoff_start=1250.0,
        cutoff_end=720.0,
        attack_s=0.050,
        release_s=0.45,
    )
    add_smooth_warning_chime(warn_bus, hit_s, base_hz=440.00, amp=0.17)  # warm A4 callback!

    # 8. Silky dark spatial polish: warm tape echo + gentle breathing sidechain + velvet cavern reverb
    synths = warm_tape_delay(synths, delay_s=eighth * 1.5, feedback=0.32, wet=0.24, lp_hz=2300.0)
    warn_bus = warm_tape_delay(warn_bus, delay_s=0.210, feedback=0.34, wet=0.28, hp_hz=350.0, lp_hz=2800.0)
    warn_bus = velvet_reverb(warn_bus, wet=0.34, rt60=1.80, hp_hz=260.0, lp_hz=3600.0, seed=405)

    synths = apply_sidechain(synths, kicks, depth=0.22, release_s=0.23)
    bass = apply_sidechain(bass, kicks, depth=0.20, release_s=0.22)
    synths = velvet_reverb(synths, wet=0.30, rt60=1.75, hp_hz=220.0, lp_hz=3400.0, seed=404)
    drums = velvet_reverb(drums, wet=0.14, rt60=0.90, hp_hz=320.0, lp_hz=3200.0, seed=406)

    master_and_save(OUT_DIR / "04-household-cash.wav", drums + bass + synths + warn_bus + fx, drive=1.04, silk_lp_hz=8600.0)


def track_08_piano_electronic_hybrid() -> None:
    """08-wealth-cohorts.wav (11.0s): Ultra-Smooth Felt Piano + Warm Bass Hybrid locked to 2.255s zoom bars!
    - Bar 1 (0.000s): Bottom 50% — Intimate Cm9 felt piano hook + warm velvet pad
    - Bar 2 (2.255s): Bottom 90% — Expansion: Abmaj9 + smooth legato bass & soft pulse
    - Bar 3 (4.510s): Bottom 99% — Rising harmonic swell: Fm9 -> G7sus4 + warm legato groove
    - Bar 4 (6.765s): Top 1% = 47%! — Lush warm deep bass bloom + wide cinematic Cm9 felt piano
    - Bar 5 (9.020s): Warm Abmaj9 resolution ring-out
    """
    rng = np.random.default_rng(808)
    dur_s = 11.0
    bar = (dur_s * 0.82) / 4.0  # 2.255s EXACTLY!
    b1, b2, b3, b4 = bar, bar * 2.0, bar * 3.0, bar * 4.0  # 2.255, 4.510, 6.765, 9.020
    beat = bar / 4.0       # 0.56375s (106.4302 BPM — 100% locked to every zoom beat!)
    eighth = beat / 2.0
    sixteenth = beat / 4.0

    drums = make_bus(dur_s)
    bass = make_bus(dur_s)
    piano = make_bus(dur_s)
    pads = make_bus(dur_s)
    fx = make_bus(dur_s)
    kicks: list[float] = []

    # ---- BAR 1 (0.000s .. 2.255s): Bottom 50% — Emotional Felt Piano Hook on Beat 1 ----
    add_felt_piano_chord(piano, 0.0, [130.81, 196.00, 233.08, 293.66, 311.13], rng, amp=0.44, decay=0.72, warmth=0.84, roll_s=0.022)
    add_velvet_pad(pads, 0.0, b1 + 0.25, [130.81, 196.00, 311.13], amp=0.16, cutoff_start=580.0, cutoff_end=820.0, attack_s=0.16, release_s=0.35)

    bar1_mel = [
        (0.0, 587.33, 0.22),          # D5 (instant warm emotional hook!)
        (1.5 * beat, 622.25, 0.20),   # Eb5
        (2.0 * beat, 587.33, 0.19),   # D5
        (2.5 * beat, 523.25, 0.19),   # C5
        (3.0 * beat, 392.00, 0.21),   # G4
        (3.5 * beat, 466.16, 0.19),   # Bb4
    ]
    for tm, fm, am in bar1_mel:
        add_felt_piano_note(piano, tm, fm, rng, amp=am, decay=0.95, warmth=0.86, pan=0.10)

    # Gentle pulse + smooth harmonic swell into Bar 2 zoom (2.255s)
    add_warm_rim(drums, 2.0 * beat, rng, amp=0.16, pan=0.14)
    add_velvet_shaker(drums, 2.5 * beat, rng, amp=0.06, pan=-0.18)
    add_velvet_shaker(drums, 3.5 * beat, rng, amp=0.075, pan=0.18)
    add_harmonic_swell(fx, b1, 0.72, [196.00, 233.08, 311.13], amp=0.13, f_start=340.0, f_end=980.0)

    # ---- BAR 2 (2.255s .. 4.510s): Bottom 90% — Warm Legato Groove Enters (pure consonant Abmaj9) ----
    add_felt_piano_chord(piano, b1, [103.83, 155.56, 207.65, 261.63, 311.13, 392.00], rng, amp=0.40, decay=0.68, warmth=0.84, roll_s=0.024)
    add_velvet_pad(pads, b1, bar + 0.25, [103.83, 155.56, 207.65, 261.63, 311.13], amp=0.20, cutoff_start=680.0, cutoff_end=1020.0, attack_s=0.16, release_s=0.35)

    bar2_mel = [
        (b1 + 0.0 * beat, 622.25, 0.19),
        (b1 + 1.0 * beat, 587.33, 0.17),
        (b1 + 2.0 * beat, 523.25, 0.18),
        (b1 + 3.0 * beat, 622.25, 0.19),
    ]
    for tm, fm, am in bar2_mel:
        add_felt_piano_note(piano, tm, fm, rng, amp=am, decay=0.90, warmth=0.85, pan=-0.10)

    for s in range(16):
        ts = b1 + s * sixteenth
        if s in (0, 8):
            add_soft_kick(drums, ts, amp=0.46, start_hz=120.0, end_hz=48.0, decay=11.0, warmth=0.20)
            kicks.append(ts)
        if s in (4, 12):
            add_warm_rim(drums, ts, rng, amp=0.16, pan=-0.12)
        if s % 4 == 2:
            add_velvet_shaker(drums, ts, rng, amp=0.068, pan=0.18)

    # ---- BAR 3 (4.510s .. 6.765s): Bottom 99% — Smooth Cinematic Build (Fm9 -> G9sus4) ----
    add_felt_piano_chord(piano, b2, [87.31, 174.61, 207.65, 261.63, 311.13, 392.00], rng, amp=0.40, decay=0.72, warmth=0.86, roll_s=0.022)
    add_felt_piano_chord(piano, b2 + 2 * beat, [98.00, 196.00, 261.63, 293.66, 349.23, 392.00], rng, amp=0.42, decay=0.75, warmth=0.88, roll_s=0.020)
    add_velvet_pad(pads, b2, bar + 0.18, [174.61, 261.63, 311.13, 392.00], amp=0.26, cutoff_start=820.0, cutoff_end=1380.0, attack_s=0.14, release_s=0.28)

    bar3_mel = [
        (b2 + 0.0 * beat, 523.25, 0.19),
        (b2 + 1.0 * beat, 622.25, 0.20),
        (b2 + 2.0 * beat, 698.46, 0.21),
        (b2 + 3.0 * beat, 783.99, 0.22),
    ]
    for tm, fm, am in bar3_mel:
        add_felt_piano_note(piano, tm, fm, rng, amp=am, decay=0.92, warmth=0.88, pan=0.0)

    # Smooth continuous legato bass gliding across Bars 2 & 3 right into the 135ms breath before 6.765s!
    hybrid_bass = [
        (b1, b1 + 2.0 * beat, 51.91, 0.36),        # Ab1
        (b1 + 2.0 * beat, b2, 58.27, 0.34),        # Bb1 glide
        (b2, b2 + 2.0 * beat, 43.65, 0.40),        # F1
        (b2 + 2.0 * beat, b3 - 0.14, 49.00, 0.42), # G1 lift into Top 1% reveal!
    ]
    add_legato_bass_line(bass, hybrid_bass, cutoff_start=320.0, cutoff_end=640.0, saw_mix=0.16, glide_s=0.075, atk_s=0.032, rel_s=0.14)

    for s in range(16):
        ts = b2 + s * sixteenth
        if ts >= b3 - 0.145:
            break
        if s in (0, 4, 8, 12):
            add_soft_kick(drums, ts, amp=0.50, start_hz=124.0, end_hz=46.0, decay=10.5, warmth=0.22)
            kicks.append(ts)
        if s in (4, 12):
            add_velvet_clap(drums, ts, rng, amp=0.20, decay=14.0, tone_hz=185.0)
        if s % 2 == 0:
            add_velvet_shaker(drums, ts, rng, amp=0.065, pan=(-0.18 if s % 4 == 0 else 0.18))

    # Smooth rising harmonic crescendo into 6.765s (ZERO white-noise hiss!)
    add_harmonic_swell(fx, b3, 1.20, [196.00, 293.66, 392.00, 523.25], amp=0.22, f_start=340.0, f_end=1420.0)

    # ---- BAR 4 (6.765s .. 9.020s): TOP 1% = 47% REVEAL — LUSH WARM BASS + CINEMATIC FELT PIANO ----
    add_soft_kick(drums, b3, amp=0.60, start_hz=130.0, end_hz=45.0, decay=9.5, warmth=0.26)
    kicks.append(b3)
    add_warm_sub_bloom(bass, b3, dur_s=bar + 0.15, start_hz=96.0, end_hz=65.41, amp=0.62, decay=0.68, atk_s=0.024)
    add_silk_cymbal_bloom(fx, b3, rng, amp=0.085, decay=1.45)

    add_felt_piano_chord(piano, b3, [65.41, 130.81, 196.00, 233.08, 293.66, 311.13, 523.25], rng, amp=0.46, decay=0.56, warmth=0.86, roll_s=0.022)
    add_velvet_pad(pads, b3, bar + 0.25, [130.81, 196.00, 233.08, 293.66, 311.13, 523.25], amp=0.32, cutoff_start=1420.0, cutoff_end=1080.0, attack_s=0.065, release_s=0.38)

    # Smooth half-time velvet pulse
    add_soft_kick(drums, b3 + 2.0 * beat, amp=0.46, start_hz=122.0, end_hz=46.0, decay=10.5, warmth=0.22)
    kicks.append(b3 + 2.0 * beat)
    add_warm_rim(drums, b3 + 2.0 * beat, rng, amp=0.18, pan=0.10)
    for s in range(16):
        ts = b3 + s * sixteenth
        if s % 4 == 2:
            add_velvet_shaker(drums, ts, rng, amp=0.065, pan=(-0.18 if s % 8 == 2 else 0.18))

    drop_mel = [
        (b3 + 0.0 * beat, 783.99, 0.20),  # G5 warm peak
        (b3 + 1.5 * beat, 622.25, 0.18),  # Eb5
        (b3 + 2.5 * beat, 587.33, 0.18),  # D5
        (b3 + 3.5 * beat, 523.25, 0.17),  # C5
    ]
    for tm, fm, am in drop_mel:
        add_felt_piano_note(piano, tm, fm, rng, amp=am, decay=0.82, warmth=0.84, pan=0.12)

    # ---- BAR 5 (9.020s .. 11.000s): Warm Cinematic Abmaj9 Resolution Ring-Out ----
    add_warm_sub_bloom(bass, b4, dur_s=dur_s - b4, start_hz=84.0, end_hz=51.91, amp=0.52, decay=0.90, atk_s=0.028)
    add_felt_piano_chord(piano, b4, [103.83, 155.56, 207.65, 261.63, 311.13, 392.00, 523.25], rng, amp=0.38, decay=0.55, warmth=0.82, roll_s=0.026)
    add_velvet_pad(pads, b4, dur_s - b4, [103.83, 155.56, 207.65, 261.63, 311.13, 392.00], amp=0.26, cutoff_start=1150.0, cutoff_end=760.0, attack_s=0.085, release_s=0.50)
    add_felt_piano_note(piano, b4 + beat, 622.25, rng, amp=0.16, decay=0.72, warmth=0.82, pan=-0.10)

    # Silky studio polish: gentle felt warmth filter + lush velvet hall + ultra-gentle sidechain (<= 0.18!)
    piano = biquad_filter(piano, 3400.0, "lowpass", 1)
    piano = warm_tape_delay(piano, delay_s=eighth * 1.5, feedback=0.26, wet=0.16, lp_hz=2400.0)
    piano = velvet_reverb(piano, wet=0.32, rt60=1.90, hp_hz=200.0, lp_hz=3600.0, seed=808)

    pads = apply_sidechain(pads, kicks, depth=0.16, release_s=0.26)
    pads = velvet_reverb(pads, wet=0.32, rt60=1.95, hp_hz=220.0, lp_hz=3400.0, seed=809)
    bass = apply_sidechain(bass, kicks, depth=0.16, release_s=0.24)
    drums = velvet_reverb(drums, wet=0.15, rt60=0.95, hp_hz=300.0, lp_hz=3200.0, seed=810)

    master_and_save(OUT_DIR / "08-wealth-cohorts.wav", drums + bass + piano + pads + fx, drive=1.03, silk_lp_hz=8600.0)


if __name__ == "__main__":
    track_01_synthwave()
    track_03_nujazz()
    track_04_electronic()
    track_08_piano_electronic_hybrid()
