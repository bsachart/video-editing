#!/usr/bin/env python3
"""Generate studio-grade, copyright-free, frame-locked audio tracks for short-form
finance chart animations (48 kHz, 16-bit stereo WAV):
  1. 01-foreign-share.wav         (7.0s)  Synthwave / Outrun pulse -> drop @ 5.04s
  2. 03-household-equities-nw.wav (7.0s)  Nu-Jazz / Lo-Fi Hip-Hop groove -> drop @ 5.04s
  3. 04-household-cash.wav        (7.0s)  Dark Minimal Electronic -> Dot-com cue @ 1.856s, drop @ 5.04s
  4. 08-wealth-cohorts.wav        (11.0s) Modern Felt Piano + 808 Hybrid -> 4 zoom bars, drop @ 6.765s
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
# Core Stereo Buffer & DSP Utilities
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


def biquad_filter(x: np.ndarray, cutoff_hz: float | tuple[float, float], btype: str = "lowpass", order: int = 2) -> np.ndarray:
    nyq = 0.5 * SR
    if isinstance(cutoff_hz, tuple):
        wn = (max(20.0, cutoff_hz[0]) / nyq, min(nyq * 0.96, cutoff_hz[1]) / nyq)
    else:
        wn = max(20.0, min(nyq * 0.96, cutoff_hz)) / nyq
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfilt(sos, x, axis=-1)


def apply_sidechain(bus: np.ndarray, kick_times: list[float], depth: float = 0.60, release_s: float = 0.14) -> np.ndarray:
    """Smooth rhythmic ducking envelope synced to kick hits."""
    n = bus.shape[1]
    env = np.ones(n, dtype=np.float64)
    atk_n = max(1, int(0.005 * SR))
    rel_n = max(1, int(release_s * SR))
    t_rel = np.linspace(0.0, 1.0, rel_n, dtype=np.float64)
    # Smooth exponential-like recovery
    rec = 1.0 - depth * np.exp(-3.8 * t_rel)
    atk = np.linspace(1.0, 1.0 - depth, atk_n, dtype=np.float64)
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


def stereo_reverb(
    bus: np.ndarray,
    wet: float = 0.22,
    rt60: float = 1.3,
    damping_hz: float = 5200.0,
    hp_hz: float = 220.0,
    predelay_s: float = 0.014,
) -> np.ndarray:
    """Clean, fast Schroeder/Freeverb-style algorithmic stereo reverb."""
    n = bus.shape[1]
    # High-pass input so lows stay tight and never muddy the room
    src = biquad_filter(bus, hp_hz, btype="highpass", order=2)
    pd = int(predelay_s * SR)
    if pd > 0 and pd < n:
        padded = np.zeros_like(src)
        padded[:, pd:] = src[:, : n - pd]
        src = padded

    # 4 parallel stereo-offset feedback comb filters
    comb_ms_l = [29.7, 37.1, 41.1, 43.7]
    comb_ms_r = [30.4, 37.9, 42.0, 44.6]
    wet_out = np.zeros_like(src)

    for ch, delays_ms in enumerate([comb_ms_l, comb_ms_r]):
        x = src[ch]
        acc = np.zeros(n, dtype=np.float64)
        for d_ms in delays_ms:
            d = int(round(d_ms * 0.001 * SR))
            g = 10.0 ** (-3.0 * (d / SR) / max(0.25, rt60))
            g = min(0.92, g)
            b = np.zeros(d + 1, dtype=np.float64)
            b[d] = 1.0
            a = np.zeros(d + 1, dtype=np.float64)
            a[0] = 1.0
            a[d] = -g
            acc += signal.lfilter(b, a, x)
        acc *= 0.25
        # 2 series allpass diffusers for smooth, non-metallic tail
        for ap_ms, ap_g in [(5.1, 0.62), (1.9, 0.58)]:
            d = int(round((ap_ms + 0.25 * ch) * 0.001 * SR))
            b = np.zeros(d + 1, dtype=np.float64)
            a = np.zeros(d + 1, dtype=np.float64)
            b[0] = -ap_g
            b[d] = 1.0
            a[0] = 1.0
            a[d] = -ap_g
            acc = signal.lfilter(b, a, acc)
        wet_out[ch] = acc

    wet_out = biquad_filter(wet_out, damping_hz, btype="lowpass", order=2)
    return bus + wet * wet_out


def ping_pong_delay(
    bus: np.ndarray,
    delay_s: float,
    feedback: float = 0.36,
    wet: float = 0.26,
    hp_hz: float = 380.0,
    lp_hz: float = 4200.0,
) -> np.ndarray:
    """Warm tape-filtered stereo ping-pong delay."""
    n = bus.shape[1]
    d = max(1, int(round(delay_s * SR)))
    src = biquad_filter(bus, (hp_hz, lp_hz), btype="bandpass", order=2)
    mono_in = 0.5 * (src[0] + src[1])
    out = np.zeros_like(bus)
    cur = mono_in.copy()
    gain = 1.0
    # 6 stereo taps bouncing L -> R -> L -> R...
    for tap in range(1, 7):
        offset = tap * d
        if offset >= n:
            break
        gain *= feedback if tap > 1 else 1.0
        ch = (tap - 1) % 2
        other = 1 - ch
        seg = cur[: n - offset] * gain
        out[ch, offset:] += seg * 0.85
        out[other, offset:] += seg * 0.20
        cur = biquad_filter(cur, lp_hz * 0.85, btype="lowpass", order=1)
    return bus + wet * out


def mute_window(
    bus: np.ndarray,
    start_s: float,
    end_s: float,
    fade_s: float = 0.055,
    floor: float = 0.28,
) -> None:
    """Smoothly dip a bus over [start_s, end_s] using cosine ramps (no abrupt scissor cuts)."""
    n = bus.shape[1]
    i0 = max(0, int(round(start_s * SR)))
    i1 = min(n, int(round(end_s * SR)))
    if i1 <= i0:
        return
    eff_fade = max(fade_s, 0.045)
    f = min(int(eff_fade * SR), (i1 - i0) // 2)
    env = np.full(i1 - i0, floor, dtype=np.float64)
    if f > 0:
        t = np.linspace(0.0, math.pi, f)
        ramp_down = floor + (1.0 - floor) * 0.5 * (1.0 + np.cos(t))
        ramp_up = floor + (1.0 - floor) * 0.5 * (1.0 - np.cos(t))
        env[:f] = ramp_down
        env[-f:] = ramp_up
    bus[:, i0:i1] *= env[None, :]


def master_and_save(
    path: Path,
    bus: np.ndarray,
    fade_in_s: float = 0.035,
    fade_out_s: float = 0.55,
    drive: float = 1.12,
    air_boost: float = 0.05,
    stereo_width: float = 1.12,
) -> None:
    """Smooth studio mastering chain: sub-HPF, silky top rolloff, mono bass, gentle tape glue, cosine fades."""
    # 1. Remove sub-sonic rumble (< 28 Hz) and tame harsh fizz (> 10.5 kHz)
    x = biquad_filter(bus, 28.0, btype="highpass", order=2)
    x = biquad_filter(x, 10500.0, btype="lowpass", order=1)

    # 2. Keep bass < 130 Hz tight & mono, gently widen upper spectrum
    lows = biquad_filter(x, 130.0, btype="lowpass", order=2)
    highs = x - lows
    low_mono = 0.5 * (lows[0] + lows[1])
    mid = 0.5 * (highs[0] + highs[1])
    side = 0.5 * (highs[0] - highs[1]) * stereo_width
    x = np.vstack([low_mono + mid + side, low_mono + mid - side])

    # 3. Gentle warm presence (never shrill)
    eff_air = min(air_boost, 0.05)
    if eff_air > 0.0:
        air = biquad_filter(x, 4200.0, btype="highpass", order=1)
        x = x + eff_air * air

    # 4. Gentle analog soft-clipping (keeps dynamics smooth and open)
    eff_drive = min(drive, 1.12)
    peak = max(float(np.max(np.abs(x))), 1e-9)
    x = x * (0.92 / peak)
    x = np.tanh(x * eff_drive) / math.tanh(eff_drive) * 0.90

    # 5. Smooth cosine fade-in & fade-out
    n = x.shape[1]
    fi = min(n, int(round(fade_in_s * SR)))
    fo = min(n, int(round(fade_out_s * SR)))
    if fi > 0:
        t_fi = np.linspace(0.0, 0.5 * math.pi, fi)
        x[:, :fi] *= np.sin(t_fi)[None, :]
    if fo > 0:
        t_fo = np.linspace(0.0, 0.5 * math.pi, fo)
        x[:, n - fo :] *= np.cos(t_fo)[None, :]

    # 6. Write 16-bit stereo WAV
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
# Studio Drum & Percussion Synthesizers
# ---------------------------------------------------------------------------

def add_kick(
    bus: np.ndarray,
    start_s: float,
    amp: float = 0.72,
    start_hz: float = 175.0,
    end_hz: float = 46.0,
    decay: float = 11.5,
    punch: float = 0.35,
    rng: np.random.Generator | None = None,
) -> None:
    """Punchy modern layered kick: sub sweep + saturated mid knock + beater click."""
    dur = 0.42
    t = np.arange(int(dur * SR), dtype=np.float64) / SR
    freq = end_hz + (start_hz - end_hz) * np.exp(-t * 52.0)
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    sub = np.sin(phase) * np.exp(-t * decay)
    # Warm mid-knock (reads clearly on phone speakers!)
    knock = np.tanh(2.2 * np.sin(phase * 1.0) * np.exp(-t * (decay * 1.9))) * punch
    # Crisp transient click
    click = np.sin(2.0 * math.pi * 1850.0 * t) * np.exp(-t * 320.0) * 0.24
    if rng is not None:
        noise = rng.uniform(-1.0, 1.0, len(t))
        click += biquad_filter(noise, (1200.0, 5200.0), "bandpass", 2) * np.exp(-t * 240.0) * 0.20
    atk = 1.0 - np.exp(-t * 900.0)
    sig = (sub + knock + click) * atk * amp
    add_mono_to_bus(bus, sig, start_s, pan=0.0)


def add_snare_clap(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.46,
    decay: float = 14.0,
    tone_hz: float = 195.0,
    clap_mix: float = 0.55,
    pan: float = 0.0,
) -> None:
    """Layered crisp snare + multi-tap stereo handclap."""
    dur = 0.38
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Tonal drum body with slight pitch drop
    body_f = tone_hz * (1.0 + 0.45 * np.exp(-t * 60.0))
    body_ph = 2.0 * math.pi * np.cumsum(body_f) / SR
    body = np.sin(body_ph) * np.exp(-t * 24.0) * 0.55

    # Snare wire crack
    w_l = rng.uniform(-1.0, 1.0, n)
    w_r = rng.uniform(-1.0, 1.0, n)
    wire_l = biquad_filter(w_l, (1300.0, 9000.0), "bandpass", 2) * np.exp(-t * decay)
    wire_r = biquad_filter(w_r, (1300.0, 9000.0), "bandpass", 2) * np.exp(-t * decay)

    # Multi-tap stereo clap bursts (0, 8, 16, 23 ms)
    clap_l = np.zeros(n, dtype=np.float64)
    clap_r = np.zeros(n, dtype=np.float64)
    for idx, ms in enumerate([0.0, 8.5, 16.0, 22.5]):
        off = int(ms * 0.001 * SR)
        m = n - off
        if m <= 0:
            continue
        tt = np.arange(m, dtype=np.float64) / SR
        d_rate = 120.0 if idx < 3 else decay * 0.95
        env = np.exp(-tt * d_rate)
        nl = biquad_filter(rng.uniform(-1.0, 1.0, m), (950.0, 5800.0), "bandpass", 2) * env
        nr = biquad_filter(rng.uniform(-1.0, 1.0, m), (950.0, 5800.0), "bandpass", 2) * env
        wt = 0.45 if idx < 3 else 0.85
        clap_l[off:] += nl * wt
        clap_r[off:] += nr * wt

    lg, rg = pan_gains(pan)
    sig_l = (body + 0.65 * wire_l + clap_mix * clap_l) * amp * lg * 1.35
    sig_r = (body + 0.65 * wire_r + clap_mix * clap_r) * amp * rg * 1.35
    add_stereo_to_bus(bus, np.vstack([sig_l, sig_r]), start_s)


def add_rimshot(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.34,
    pan: float = -0.15,
) -> None:
    """Woody Nu-Jazz / Lo-Fi sidestick rimshot."""
    dur = 0.14
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    wood = (
        0.55 * np.sin(2.0 * math.pi * 820.0 * t) * np.exp(-t * 75.0)
        + 0.42 * np.sin(2.0 * math.pi * 1680.0 * t) * np.exp(-t * 95.0)
        + 0.25 * np.sin(2.0 * math.pi * 410.0 * t) * np.exp(-t * 58.0)
    )
    snap = biquad_filter(rng.uniform(-1.0, 1.0, n), (1800.0, 7500.0), "bandpass", 2) * np.exp(-t * 140.0) * 0.45
    sig = np.tanh((wood + snap) * 1.6) * amp
    add_mono_to_bus(bus, sig, start_s, pan=pan)


def add_hihat(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.18,
    decay: float = 55.0,
    pan: float = 0.18,
    open_hat: bool = False,
) -> None:
    """Crisp metallic 808/909-style hi-hat (inharmonic ring + filtered sizzle)."""
    dur = 0.42 if open_hat else 0.14
    d = min(decay, 11.5) if open_hat else decay
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Classic 6-oscillator metallic cluster
    metal = np.zeros(n, dtype=np.float64)
    for f in (304.0, 421.0, 543.0, 681.0, 813.0, 1022.0):
        metal += np.sign(np.sin(2.0 * math.pi * f * t))
    metal *= 1.0 / 6.0
    noise = rng.uniform(-1.0, 1.0, n)
    raw = 0.55 * metal + 0.65 * noise
    hp = biquad_filter(raw, (6800.0, 14500.0), "bandpass", 2)
    atk = 1.0 - np.exp(-t * 1400.0)
    sig = hp * atk * np.exp(-t * d) * amp
    add_mono_to_bus(bus, sig, start_s, pan=pan)


def add_shaker(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.11,
    pan: float = -0.22,
) -> None:
    """Natural 16th-note percussive shaker with soft brush rise."""
    dur = 0.095
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.uniform(-1.0, 1.0, n)
    bp = biquad_filter(noise, (4200.0, 11500.0), "bandpass", 2)
    # Soft swell peak at ~14ms then crisp decay
    env = (t / 0.014) * np.exp(1.0 - t / 0.014)
    env = np.clip(env, 0.0, 1.0) ** 1.3
    add_mono_to_bus(bus, bp * env * amp, start_s, pan=pan)


def add_tom_fill(
    bus: np.ndarray,
    start_s: float,
    start_hz: float = 190.0,
    end_hz: float = 95.0,
    amp: float = 0.36,
    pan: float = 0.0,
) -> None:
    """Punchy retro Synthwave electronic tom hit."""
    dur = 0.28
    t = np.arange(int(dur * SR), dtype=np.float64) / SR
    freq = end_hz + (start_hz - end_hz) * np.exp(-t * 24.0)
    ph = 2.0 * math.pi * np.cumsum(freq) / SR
    sig = np.tanh(1.5 * np.sin(ph)) * np.exp(-t * 12.0) * (1.0 - np.exp(-t * 700.0)) * amp
    add_mono_to_bus(bus, sig, start_s, pan=pan)


def add_crash(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    amp: float = 0.22,
    decay: float = 1.65,
) -> None:
    """Wide stereo shimmering crash cymbal for drop impacts."""
    dur = 2.2
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    metal_l = np.zeros(n, dtype=np.float64)
    metal_r = np.zeros(n, dtype=np.float64)
    for f in (311.0, 467.0, 619.0, 829.0, 1103.0, 1487.0):
        metal_l += np.sin(2.0 * math.pi * f * t)
        metal_r += np.sin(2.0 * math.pi * (f * 1.007) * t)
    nl = rng.uniform(-1.0, 1.0, n) + 0.22 * metal_l
    nr = rng.uniform(-1.0, 1.0, n) + 0.22 * metal_r
    c_l = biquad_filter(nl, (4200.0, 15500.0), "bandpass", 2)
    c_r = biquad_filter(nr, (4200.0, 15500.0), "bandpass", 2)
    env = (1.0 - np.exp(-t * 180.0)) * np.exp(-t * decay)
    add_stereo_to_bus(bus, np.vstack([c_l, c_r]) * env[None, :] * amp, start_s)


def add_riser(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    rng: np.random.Generator,
    amp: float = 0.22,
    f_start: float = 350.0,
    f_end: float = 7500.0,
) -> None:
    """Butter-smooth continuous spectral-morph stereo noise riser (zero chunk artifacts)."""
    n = int(dur_s * SR)
    if n <= 32:
        return
    t = np.arange(n, dtype=np.float64) / SR
    prog = t / dur_s
    # Exponential crescendo with clean cut right at end
    env = (prog ** 2.4) * np.minimum(1.0, (dur_s - t) / 0.012)
    raw = rng.uniform(-1.0, 1.0, (2, n))

    # 5 smoothly overlapping log-spaced bandpass bands morphed continuously across prog in [0, 1]
    centers = np.linspace(0.0, 1.0, 5)
    out = np.zeros((2, n), dtype=np.float64)
    w_sum = np.zeros(n, dtype=np.float64)
    for c in centers:
        fc = f_start * ((f_end / max(80.0, f_start)) ** c)
        lo = max(120.0, fc * 0.55)
        hi = min(SR * 0.45, fc * 1.55)
        band = biquad_filter(raw, (lo, hi), "bandpass", 2)
        wt = np.exp(-((prog - c) / 0.28) ** 2)
        out += band * wt[None, :]
        w_sum += wt
    out /= np.maximum(w_sum[None, :], 1e-6)
    out *= env[None, :] * amp
    add_stereo_to_bus(bus, out, start_s)


def add_808_drop(
    bus: np.ndarray,
    start_s: float,
    dur_s: float = 2.4,
    start_hz: float = 120.0,
    end_hz: float = 46.0,
    amp: float = 0.80,
    decay: float = 1.15,
    grit: float = 2.2,
) -> None:
    """Modern phone-audible 808 sub drop: deep clean fundamental + warm saturated upper harmonics."""
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float64) / SR
    atk = 1.0 - np.exp(-t * 280.0)
    rel = np.minimum(1.0, (dur_s - t) / 0.06)
    freq = end_hz + (start_hz - end_hz) * np.exp(-t * 28.0)
    ph = 2.0 * math.pi * np.cumsum(freq) / SR
    sub = np.sin(ph)
    # Warm saturated overtone layer so tiny phone speakers clearly hear the drop
    overtone = np.tanh((sub + 0.42 * np.sin(2.0 * ph) + 0.22 * np.sin(3.0 * ph)) * grit)
    overtone = biquad_filter(overtone, 380.0, "lowpass", 2)
    sig = (0.68 * sub + 0.52 * overtone) * atk * rel * np.exp(-t * decay) * amp
    add_mono_to_bus(bus, sig, start_s, pan=0.0)


# ---------------------------------------------------------------------------
# Rich Melodic & Harmonic Synthesizers
# ---------------------------------------------------------------------------

def bandlimited_saw(freq: float, t: np.ndarray, max_harm: int = 14) -> np.ndarray:
    """Clean band-limited additive sawtooth waveform."""
    sig = np.zeros_like(t)
    nyq = 0.45 * SR
    for h in range(1, max_harm + 1):
        fh = freq * h
        if fh >= nyq:
            break
        sign = 1.0 if (h % 2 == 1) else -1.0
        sig += (sign / h) * np.sin(2.0 * math.pi * fh * t)
    return sig * 0.62


def add_analog_bass(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    freq: float,
    amp: float = 0.34,
    cutoff_hz: float = 950.0,
    env_decay: float = 4.2,
    sub_mix: float = 0.45,
) -> None:
    """Fat Juno/Moog-style analog synth bass with phone-audible grit + tight sub."""
    n = int(dur_s * SR)
    if n <= 4:
        return
    t = np.arange(n, dtype=np.float64) / SR
    atk = 1.0 - np.exp(-t * 320.0)
    rel = np.minimum(1.0, (dur_s - t) / 0.018)
    env = atk * rel * np.exp(-t * env_decay)

    saw1 = bandlimited_saw(freq, t, max_harm=12)
    saw2 = bandlimited_saw(freq * 1.0045, t, max_harm=12)
    sub = np.sin(2.0 * math.pi * freq * t)
    # Bright transient pluck layered with filtered body
    body = biquad_filter(0.5 * (saw1 + saw2), cutoff_hz, "lowpass", 2)
    bite = biquad_filter(saw1, min(4200.0, cutoff_hz * 2.4), "lowpass", 2) * np.exp(-t * 22.0) * 0.55
    sig = np.tanh((body + bite + sub_mix * sub) * 1.35) * env * amp
    add_mono_to_bus(bus, sig, start_s, pan=0.0)


def add_supersaw_chord(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    freqs: list[float],
    amp: float = 0.34,
    cutoff_hz: float = 2800.0,
    attack_s: float = 0.025,
    decay: float = 0.55,
) -> None:
    """Lush wide 5-voice detuned supersaw synthwave brass/pad chord."""
    n = int(dur_s * SR)
    if n <= 8:
        return
    t = np.arange(n, dtype=np.float64) / SR
    atk = 1.0 - np.exp(-t / max(0.004, attack_s))
    rel = np.minimum(1.0, (dur_s - t) / 0.10)
    env = atk * rel * np.exp(-t * decay)

    detunes = [-0.0085, -0.0038, 0.0, 0.0038, 0.0085]
    pans = [-0.75, -0.38, 0.0, 0.38, 0.75]
    out = np.zeros((2, n), dtype=np.float64)
    scale = amp / max(1, len(freqs)) / len(detunes) * 2.2
    for f in freqs:
        for dt, p in zip(detunes, pans):
            s = bandlimited_saw(f * (1.0 + dt), t, max_harm=10)
            lg, rg = pan_gains(p)
            out[0] += s * lg * scale
            out[1] += s * rg * scale

    out = biquad_filter(out, cutoff_hz, "lowpass", 2)
    # Warm gentle saturation
    out = np.tanh(out * 1.25) * env[None, :]
    add_stereo_to_bus(bus, out, start_s)


def add_synth_lead_pluck(
    bus: np.ndarray,
    start_s: float,
    freq: float,
    amp: float = 0.22,
    decay: float = 5.2,
    cutoff_hz: float = 3400.0,
    pan: float = 0.0,
) -> None:
    """Warm detuned analog synth pluck (replaces thin sine-beeps!)."""
    dur = min(1.0, 4.5 / max(1.0, decay))
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    atk = 1.0 - np.exp(-t * 450.0)
    s1 = bandlimited_saw(freq, t, max_harm=9)
    s2 = bandlimited_saw(freq * 1.0055, t, max_harm=9)
    # Warm fundamental + filtered saw sheen
    body = biquad_filter(0.5 * (s1 + s2), cutoff_hz, "lowpass", 2)
    bright = biquad_filter(s1, min(7000.0, cutoff_hz * 1.8), "lowpass", 2) * np.exp(-t * (decay * 2.4)) * 0.45
    sig = (0.45 * np.sin(2.0 * math.pi * freq * t) + 0.65 * body + bright) * atk * np.exp(-t * decay) * amp
    add_mono_to_bus(bus, sig, start_s, pan=pan)


def add_warm_rhodes(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    freqs: list[float],
    amp: float = 0.34,
    roll_s: float = 0.016,
    trem_hz: float = 4.0,
) -> None:
    """Lush stereo Rhodes electric piano chord with FM bell tine, warm bark, & gentle autopan."""
    n_total = int((dur_s + roll_s * len(freqs) + 0.05) * SR)
    out = np.zeros((2, n_total), dtype=np.float64)
    per = amp / max(1, len(freqs)) * 1.35

    for idx, f in enumerate(freqs):
        off = int(idx * roll_s * SR)
        m = n_total - off
        if m <= 8:
            continue
        t = np.arange(m, dtype=np.float64) / SR
        atk = 1.0 - np.exp(-t * 170.0)
        rel = np.minimum(1.0, ((m / SR) - t) / 0.08)
        env = atk * rel * np.exp(-t * 1.05)

        # Classic Rhodes FM tine: quick bell ping into warm fundamental
        mod_idx = 0.78 * np.exp(-t * 18.0)
        fm = np.sin(2.0 * math.pi * f * t + mod_idx * np.sin(2.0 * math.pi * (f * 3.0) * t))
        warm_2nd = 0.24 * np.sin(2.0 * math.pi * (f * 2.0) * t) * np.exp(-t * 3.2)
        tine_sparkle = 0.09 * np.sin(2.0 * math.pi * (f * 7.0) * t) * np.exp(-t * 30.0)
        note = np.tanh((fm + warm_2nd + tine_sparkle) * 1.15) * env * per

        base_pan = -0.42 + 0.84 * (idx / max(1, len(freqs) - 1))
        # Subtle vintage stereo tremolo / autopan
        pan_l = np.sqrt(0.5 * (1.0 - np.clip(base_pan + 0.14 * np.sin(2.0 * math.pi * trem_hz * t), -0.9, 0.9)))
        pan_r = np.sqrt(0.5 * (1.0 + np.clip(base_pan + 0.14 * np.sin(2.0 * math.pi * trem_hz * t), -0.9, 0.9)))
        out[0, off:] += note * pan_l
        out[1, off:] += note * pan_r

    out = biquad_filter(out, 4600.0, "lowpass", 2)
    add_stereo_to_bus(bus, out, start_s)


def add_electric_bass(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    freq: float,
    amp: float = 0.36,
    slide_to_hz: float | None = None,
) -> None:
    """Warm fingered electric bass for Nu-Jazz / Lo-Fi (reads cleanly on phone speakers)."""
    n = int(dur_s * SR)
    if n <= 8:
        return
    t = np.arange(n, dtype=np.float64) / SR
    if slide_to_hz is not None:
        prog = np.clip((t - dur_s * 0.55) / max(0.05, dur_s * 0.40), 0.0, 1.0)
        f_arr = freq + (slide_to_hz - freq) * (prog * prog)
        ph = 2.0 * math.pi * np.cumsum(f_arr) / SR
    else:
        ph = 2.0 * math.pi * freq * t

    atk = 1.0 - np.exp(-t * 190.0)
    rel = np.minimum(1.0, (dur_s - t) / 0.025)
    env = atk * rel * np.exp(-t * 1.9)
    # Fingered tone: strong 1st & 2nd harmonics + warm 3rd pluck
    sig = (
        0.75 * np.sin(ph)
        + 0.44 * np.sin(2.0 * ph) * np.exp(-t * 2.2)
        + 0.22 * np.sin(3.0 * ph) * np.exp(-t * 5.0)
        + 0.10 * np.sin(4.0 * ph) * np.exp(-t * 11.0)
    )
    sig = biquad_filter(np.tanh(sig * 1.25), 900.0, "lowpass", 2) * env * amp
    add_mono_to_bus(bus, sig, start_s, pan=0.0)


def add_modern_piano_note(
    bus: np.ndarray,
    start_s: float,
    freq: float,
    rng: np.random.Generator,
    amp: float = 0.22,
    decay: float = 1.15,
    brightness: float = 1.0,
    pan: float = 0.0,
) -> None:
    """Rich felt/grand hybrid piano note with string inharmonicity, stereo unison & felt hammer thump."""
    dur = min(4.2, 4.8 / max(0.4, decay))
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    atk = 1.0 - np.exp(-t * 260.0)

    # Slight piano string inharmonicity + stereo 2-string chorus
    b_inh = 0.00018
    sig_l = np.zeros(n, dtype=np.float64)
    sig_r = np.zeros(n, dtype=np.float64)
    weights = [1.0, 0.48 * brightness, 0.24 * brightness, 0.12 * brightness, 0.06 * brightness, 0.03 * brightness]
    for h_idx, w in enumerate(weights, start=1):
        fh = freq * h_idx * math.sqrt(1.0 + b_inh * h_idx * h_idx)
        if fh >= SR * 0.45:
            break
        env_h = np.exp(-t * (decay * (1.0 + 0.52 * (h_idx - 1))))
        sig_l += w * np.sin(2.0 * math.pi * fh * t) * env_h
        sig_r += w * np.sin(2.0 * math.pi * (fh * 1.0014 + 0.18) * t) * env_h

    # Subtle felt hammer strike thump
    hammer = biquad_filter(rng.uniform(-1.0, 1.0, n), (240.0, 1600.0), "bandpass", 2) * np.exp(-t * 95.0) * 0.16
    sig_l = (sig_l + hammer) * atk * amp
    sig_r = (sig_r + hammer) * atk * amp

    lg, rg = pan_gains(pan)
    add_stereo_to_bus(bus, np.vstack([sig_l * lg * 1.25, sig_r * rg * 1.25]), start_s)


def add_modern_piano_chord(
    bus: np.ndarray,
    start_s: float,
    freqs: list[float],
    rng: np.random.Generator,
    amp: float = 0.34,
    decay: float = 0.95,
    brightness: float = 0.95,
    roll_s: float = 0.014,
) -> None:
    per = amp / max(1, len(freqs)) * 1.35
    for idx, f in enumerate(freqs):
        pan = -0.35 + 0.70 * (idx / max(1, len(freqs) - 1))
        add_modern_piano_note(
            bus,
            start_s + idx * roll_s,
            f,
            rng,
            amp=per,
            decay=decay,
            brightness=brightness,
            pan=pan,
        )


def add_reese_bass(
    bus: np.ndarray,
    start_s: float,
    dur_s: float,
    freq: float,
    amp: float = 0.36,
    cutoff_hz: float = 420.0,
) -> None:
    """Dark wide detuned dual-saw Reese bass for minimal dark electronic."""
    n = int(dur_s * SR)
    if n <= 8:
        return
    t = np.arange(n, dtype=np.float64) / SR
    atk = 1.0 - np.exp(-t * 140.0)
    rel = np.minimum(1.0, (dur_s - t) / 0.08)
    env = atk * rel

    s_l = bandlimited_saw(freq * 0.993, t, max_harm=10) + 0.6 * bandlimited_saw(freq * 2.004, t, max_harm=8)
    s_r = bandlimited_saw(freq * 1.007, t, max_harm=10) + 0.6 * bandlimited_saw(freq * 1.996, t, max_harm=8)
    sub = np.sin(2.0 * math.pi * freq * t) * 0.75
    out = np.vstack([s_l, s_r])
    out = biquad_filter(out, cutoff_hz, "lowpass", 2)
    out[0] = np.tanh((out[0] * 0.75 + sub) * 1.4) * env * amp
    out[1] = np.tanh((out[1] * 0.75 + sub) * 1.4) * env * amp
    add_stereo_to_bus(bus, out, start_s)


def add_sonar_warning_ping(
    bus: np.ndarray,
    start_s: float,
    rng: np.random.Generator,
    base_hz: float = 659.25,
    amp: float = 0.44,
) -> None:
    """Haunting dark metallic sonar / radar warning ping for Dot-com trough cue."""
    dur = 1.15
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    atk = 1.0 - np.exp(-t * 600.0)
    # Subtle sinister pitch droop on onset
    f_arr = base_hz * (1.0 + 0.015 * np.exp(-t * 28.0))
    ph = 2.0 * math.pi * np.cumsum(f_arr) / SR

    # Primary sonar sine + haunting minor-second / metallic bell partials
    p1 = np.sin(ph) * np.exp(-t * 3.1)
    p2 = 0.42 * np.sin(ph * 2.003) * np.exp(-t * 5.8)
    # Tension partial (minor-9th / metallic ring) for unmistakable "warning!" psychology
    p3 = 0.26 * np.sin(2.0 * math.pi * (base_hz * 1.4142) * t) * np.exp(-t * 8.5)
    p4 = 0.18 * np.sin(2.0 * math.pi * (base_hz * 3.17) * t) * np.exp(-t * 14.0)
    click = biquad_filter(rng.uniform(-1.0, 1.0, n), (2400.0, 7200.0), "bandpass", 2) * np.exp(-t * 190.0) * 0.35

    sig_l = (p1 + p2 + p3 + p4 + click) * atk * amp
    sig_r = (np.sin(ph * 1.0018) * np.exp(-t * 3.1) + p2 * 0.95 - p3 * 0.85 + p4 + click) * atk * amp
    add_stereo_to_bus(bus, np.vstack([sig_l, sig_r]), start_s)


def add_vinyl_air(bus: np.ndarray, rng: np.random.Generator, amp: float = 0.008) -> None:
    """Ultra-subtle warm lo-fi room air & delicate crackle texture (never harsh)."""
    n = bus.shape[1]
    noise = biquad_filter(rng.uniform(-1.0, 1.0, (2, n)), (500.0, 5200.0), "bandpass", 1) * amp
    # A few tiny dusty vinyl micro-pops
    pops = rng.integers(0, n, size=int(n / SR * 5))
    for p in pops:
        val = rng.uniform(0.018, 0.042) * rng.choice([-1.0, 1.0])
        ch = int(rng.integers(0, 2))
        noise[ch, p] += val
    bus += noise


# ---------------------------------------------------------------------------
# 4 Upgraded Genre Soundtracks
# ---------------------------------------------------------------------------

def track_01_synthwave() -> None:
    """01-foreign-share.wav (7.0s): Driving 119.05 BPM Synthwave / Outrun pulse -> drop @ 5.04s."""
    rng = np.random.default_rng(101)
    dur_s = 7.0
    hit_s = 5.04
    # Exact grid lock: 10 beats = 5.040s (2 full bars + 2-beat hyped build)
    beat = hit_s / 10.0  # 0.504s (119.0476 BPM)
    sixteenth = beat / 4.0

    drums = make_bus(dur_s)
    bass = make_bus(dur_s)
    synths = make_bus(dur_s)
    fx = make_bus(dur_s)
    kicks: list[float] = []

    # Chord progression: Dm -> Bb -> C -> A7 (build) -> soaring Dm9 drop @ 5.04s
    # Bass roots per 2-beat block: D2, D2, Bb1, C2, A1 (2 beats build)
    bass_blocks = [73.42, 73.42, 58.27, 65.41, 55.00]
    chord_blocks = [
        (0.0, 4 * beat, [146.83, 220.00, 293.66, 349.23, 440.00]),           # Dm
        (4 * beat, 2 * beat, [116.54, 174.61, 233.08, 293.66, 349.23]),      # Bb
        (6 * beat, 2 * beat, [130.81, 196.00, 261.63, 329.63, 392.00]),      # C
        (8 * beat, 2 * beat - 0.14, [110.00, 164.81, 220.00, 277.18, 329.63]),  # A
    ]
    for st, d, freqs in chord_blocks:
        prog = st / hit_s
        add_supersaw_chord(synths, st, d, freqs, amp=0.23 + 0.06 * prog, cutoff_hz=1450.0 + 1700.0 * prog, attack_s=0.015, decay=0.85)

    # Immediate beat-1 Synthwave lead hook (memorable Dm pentatonic motif right from 0.0s!)
    lead_seq = [
        (0 * sixteenth, 587.33),  # D5 (instant hook!)
        (3 * sixteenth, 523.25),  # C5
        (6 * sixteenth, 440.00),  # A4
        (8 * sixteenth, 523.25),  # C5
        (12 * sixteenth, 587.33), # D5
        (16 * sixteenth, 698.46), # F5
        (19 * sixteenth, 659.25), # E5
        (22 * sixteenth, 587.33), # D5
        (24 * sixteenth, 523.25), # C5
        (28 * sixteenth, 659.25), # E5
        (32 * sixteenth, 698.46), # F5
        (35 * sixteenth, 783.99), # G5
    ]
    for t_note, f_note in lead_seq:
        if t_note < hit_s - 0.16:
            pan = -0.25 if int(round(t_note / sixteenth)) % 2 == 0 else 0.25
            add_synth_lead_pluck(synths, t_note, f_note, amp=0.22, decay=4.0, cutoff_hz=3800.0, pan=pan)

    # 16th-note rolling analog bass + tight retro drums up to 140ms pre-drop breath (4.90s)
    arp_notes = [293.66, 349.23, 440.00, 587.33]
    step = 0
    while True:
        t = step * sixteenth
        if t >= hit_s - 0.145:
            break
        prog = t / hit_s
        blk = min(len(bass_blocks) - 1, step // 8)
        f_bass = bass_blocks[blk]
        # Classic Synthwave octave bounce on 16ths
        f_step = f_bass * (2.0 if step % 4 == 2 else 1.0)
        cutoff = 420.0 + 2300.0 * (prog * prog)
        add_analog_bass(bass, t, sixteenth * 0.92, f_step, amp=0.33, cutoff_hz=cutoff, env_decay=4.6)

        # Shimmering stereo 16th arp in background
        if step % 2 == 0:
            af = arp_notes[(step // 2) % len(arp_notes)]
            pan = -0.45 if (step // 2) % 2 == 0 else 0.45
            add_synth_lead_pluck(synths, t, af, amp=0.10 + 0.05 * prog, decay=6.5, cutoff_hz=1800.0 + 1800.0 * prog, pan=pan)

        # Four-on-the-floor kick
        if step % 4 == 0:
            add_kick(drums, t, amp=0.72, start_hz=180.0, end_hz=48.0, decay=11.0, punch=0.40, rng=rng)
            kicks.append(t)
        # Big stereo snare+clap on beats 2 & 4
        if step % 8 == 4:
            add_snare_clap(drums, t, rng, amp=0.48, decay=11.5, tone_hz=195.0, clap_mix=0.65)
        # Crisp off-beat metallic hi-hats + subtle 16th shimmer
        if step % 4 == 2:
            add_hihat(drums, t, rng, amp=0.18, decay=36.0, pan=0.22)
        elif step % 2 == 1:
            add_hihat(drums, t, rng, amp=0.08, decay=72.0, pan=-0.22)

        step += 1

    # Retro tom fill & crisp riser leading into the 140ms pre-drop breath (4.90s -> 5.04s)
    add_riser(fx, hit_s - 1.15, 1.01, rng, amp=0.24, f_start=400.0, f_end=8200.0)
    add_tom_fill(drums, hit_s - 0.504, start_hz=230.0, end_hz=125.0, amp=0.34, pan=-0.35)
    add_tom_fill(drums, hit_s - 0.378, start_hz=185.0, end_hz=100.0, amp=0.36, pan=0.0)
    add_tom_fill(drums, hit_s - 0.252, start_hz=145.0, end_hz=78.0, amp=0.40, pan=0.35)

    # Clean 140ms pre-drop breath right before 5.04s!
    mute_window(bass, hit_s - 0.140, hit_s - 0.004, fade_s=0.010)
    mute_window(synths, hit_s - 0.135, hit_s - 0.004, fade_s=0.010)

    # HUGE Synthwave impact at 5.04s (lands on 18.1%)
    add_kick(drums, hit_s, amp=0.76, start_hz=185.0, end_hz=46.0, decay=10.0, punch=0.42, rng=rng)
    kicks.append(hit_s)
    add_808_drop(bass, hit_s, dur_s=dur_s - hit_s, start_hz=110.0, end_hz=48.99, amp=0.76, decay=1.05, grit=2.3)
    add_snare_clap(drums, hit_s, rng, amp=0.36, decay=8.5, tone_hz=185.0, clap_mix=0.75)
    add_crash(fx, hit_s, rng, amp=0.25, decay=1.45)
    # Soaring Dm9 supersaw brass chord + triumphant high D5/A5 sparkle
    add_supersaw_chord(synths, hit_s, dur_s - hit_s, [146.83, 220.00, 293.66, 329.63, 440.00, 587.33], amp=0.40, cutoff_hz=3600.0, attack_s=0.012, decay=0.45)
    add_synth_lead_pluck(synths, hit_s, 880.00, amp=0.22, decay=2.1, cutoff_hz=4800.0, pan=0.0)
    # One rhythmic after-beat pulse at +2 beats so the 2s hold feels alive
    add_kick(drums, hit_s + 2 * beat, amp=0.44, start_hz=150.0, end_hz=48.0, decay=12.0, punch=0.30, rng=rng)
    add_synth_lead_pluck(synths, hit_s + beat, 659.25, amp=0.14, decay=3.2, cutoff_hz=3200.0, pan=-0.3)
    add_synth_lead_pluck(synths, hit_s + 1.5 * beat, 587.33, amp=0.14, decay=3.2, cutoff_hz=3200.0, pan=0.3)

    # Production polish: sidechain pumping + tempo-synced stereo ping-pong delay + lush synthwave reverb
    synths = ping_pong_delay(synths, delay_s=sixteenth * 3.0, feedback=0.34, wet=0.26)
    synths = apply_sidechain(synths, kicks, depth=0.52, release_s=0.15)
    bass = apply_sidechain(bass, kicks, depth=0.42, release_s=0.10)
    synths = stereo_reverb(synths, wet=0.28, rt60=1.55, damping_hz=5800.0, hp_hz=260.0)
    drums = stereo_reverb(drums, wet=0.14, rt60=0.72, damping_hz=5000.0, hp_hz=380.0)

    master_and_save(OUT_DIR / "01-foreign-share.wav", drums + bass + synths + fx, drive=1.50, air_boost=0.16)


def track_03_nujazz() -> None:
    """03-household-equities-nw.wav (7.0s): Energetic 95.24 BPM Nu-Jazz / Lo-Fi Hip-Hop -> drop @ 5.04s."""
    rng = np.random.default_rng(303)
    dur_s = 7.0
    hit_s = 5.04
    # Exact grid lock: 2 full bars (8 beats) = 5.040s!
    beat = hit_s / 8.0  # 0.630s (95.2381 BPM)

    drums = make_bus(dur_s)
    bass = make_bus(dur_s)
    keys = make_bus(dur_s)
    fx = make_bus(dur_s)
    kicks: list[float] = []

    # Subtle warm lo-fi room air
    add_vinyl_air(fx, rng, amp=0.006)

    # Lush Nu-Jazz chords: Gmaj9 -> Em9 -> Am9 -> D13 (with syncopated bounce comps!)
    chords = [
        (0 * beat, 2 * beat, [196.00, 246.94, 293.66, 369.99, 440.00], 98.00, 110.00),     # Gmaj9
        (2 * beat, 2 * beat, [164.81, 196.00, 246.94, 293.66, 369.99], 82.41, 98.00),      # Em9
        (4 * beat, 2 * beat, [220.00, 261.63, 329.63, 392.00, 493.88], 110.00, 123.47),    # Am9
        (6 * beat, 2 * beat - 0.14, [146.83, 246.94, 293.66, 369.99, 440.00], 73.42, 82.41),  # D13
    ]
    for st, dur, freqs, bf1, bf2 in chords:
        # Downbeat chord + warm swung off-beat chop for real Kaytranada/jazz-hop pocket
        add_warm_rhodes(keys, st, dur * 0.62, freqs, amp=0.34, roll_s=0.015, trem_hz=3.8)
        comp_t = st + beat * 1.32
        if comp_t < hit_s - 0.25:
            add_warm_rhodes(keys, comp_t, beat * 0.52, [f * 1.0 for f in freqs[1:]], amp=0.22, roll_s=0.010, trem_hz=4.2)

        # Warm bouncy fingered electric bassline
        add_electric_bass(bass, st, beat * 0.92, bf1, amp=0.38)
        b_sync = st + beat * 0.78
        if b_sync + 0.25 < hit_s - 0.15:
            add_electric_bass(bass, b_sync, beat * 0.55, bf2, amp=0.30)
        b_pass = st + beat * 1.48
        if b_pass < hit_s - 0.22:
            add_electric_bass(bass, b_pass, beat * 0.48, bf1 * 1.122, amp=0.28, slide_to_hz=bf1 * 1.25)

    # Playful soulful Rhodes top-line hook (immediately catchy from 0.0s!)
    melody = [
        (0.00, 587.33, 0.20),          # D5 hook on beat 1!
        (0.36, 659.25, 0.17),          # E5
        (0.63, 739.99, 0.19),          # F#5
        (1.62, 587.33, 0.18),          # D5
        (1.98, 493.88, 0.16),          # B4
        (2.52, 659.25, 0.20),          # E5
        (3.15, 783.99, 0.20),          # G5
        (3.52, 739.99, 0.18),          # F#5
        (3.78, 659.25, 0.19),          # E5
        (4.41, 587.33, 0.18),          # D5
    ]
    for tm, fm, am in melody:
        add_warm_rhodes(keys, tm, 0.55, [fm], amp=am, roll_s=0.0, trem_hz=4.5)

    # Swung J-Dilla / Nu-Jazz drum groove (58% swing on off-beat 8ths, 16th ghost kicks & shakers)
    swing = 0.58
    for b_idx in range(8):
        tb = b_idx * beat
        t_and = tb + beat * swing
        t_e = tb + beat * 0.28
        t_a = tb + beat * 0.80

        # Kick pattern: 1, & of 2 (syncopated bounce!), 3, ghost before 4
        if b_idx in (0, 2, 4, 6):
            add_kick(drums, tb, amp=0.68, start_hz=145.0, end_hz=50.0, decay=12.5, punch=0.34, rng=rng)
            kicks.append(tb)
        if b_idx in (1, 5):
            add_kick(drums, t_and, amp=0.52, start_hz=135.0, end_hz=50.0, decay=13.5, punch=0.28, rng=rng)
            kicks.append(t_and)
        if b_idx in (3, 7) and t_e < hit_s - 0.25:
            add_kick(drums, t_e, amp=0.38, start_hz=130.0, end_hz=52.0, decay=15.0, punch=0.24, rng=rng)

        # Backbeat: crisp layered woody rimshot + soft stereo clap/snare on beats 2 & 4
        if b_idx % 2 == 1 and tb < hit_s - 0.16:
            add_rimshot(drums, tb, rng, amp=0.36, pan=-0.12)
            add_snare_clap(drums, tb, rng, amp=0.34, decay=17.0, tone_hz=215.0, clap_mix=0.55, pan=0.08)

        # Swung metallic hats + lush shaker pocket
        if tb < hit_s - 0.16:
            add_hihat(drums, tb, rng, amp=0.14, decay=52.0, pan=-0.18)
            add_shaker(drums, tb + 0.012, rng, amp=0.10, pan=0.24)
        if t_and < hit_s - 0.16:
            is_open = (b_idx in (1, 5))
            add_hihat(drums, t_and, rng, amp=0.13 if is_open else 0.10, decay=14.0 if is_open else 64.0, pan=0.20, open_hat=is_open)
        if t_a < hit_s - 0.16:
            add_shaker(drums, t_a, rng, amp=0.075, pan=-0.26)

    # Subtle rising brush breath into clean 140ms pre-drop pocket (4.90s -> 5.04s)
    add_riser(fx, hit_s - 0.72, 0.58, rng, amp=0.13, f_start=700.0, f_end=6200.0)
    mute_window(bass, hit_s - 0.140, hit_s - 0.004, fade_s=0.010)
    mute_window(keys, hit_s - 0.135, hit_s - 0.004, fade_s=0.010)
    # Tiny tasteful rim pickup right at 4.92s? Keep breath super clean!

    # Warm, joyful Nu-Jazz landing drop at 5.04s (lands on 38.2%)
    add_kick(drums, hit_s, amp=0.72, start_hz=150.0, end_hz=49.0, decay=11.0, punch=0.36, rng=rng)
    kicks.append(hit_s)
    add_808_drop(bass, hit_s, dur_s=dur_s - hit_s, start_hz=110.0, end_hz=49.00, amp=0.68, decay=1.20, grit=1.85)
    add_crash(fx, hit_s, rng, amp=0.20, decay=1.7)
    add_rimshot(drums, hit_s, rng, amp=0.28, pan=0.15)
    # Lush rolled Gmaj13 chord + sparkling jazz top-line resolution
    add_warm_rhodes(keys, hit_s, dur_s - hit_s, [196.00, 246.94, 329.63, 369.99, 440.00, 587.33], amp=0.42, roll_s=0.022, trem_hz=3.6)
    add_warm_rhodes(keys, hit_s + 0.42, 1.35, [739.99, 880.00], amp=0.18, roll_s=0.06, trem_hz=4.0)
    # Gentle pocket nod at +1 beat & +2 beats so the groove glides smoothly to 7.0s
    add_shaker(drums, hit_s + beat * 0.58, rng, amp=0.09, pan=-0.22)
    add_rimshot(drums, hit_s + beat, rng, amp=0.22, pan=0.18)
    add_hihat(drums, hit_s + beat * 1.58, rng, amp=0.11, decay=16.0, pan=-0.18, open_hat=True)

    # Glue & polish: gentle groove sidechain + warm jazz room reverb + subtle tape echo on keys
    keys = ping_pong_delay(keys, delay_s=beat * 0.75, feedback=0.26, wet=0.18, lp_hz=3400.0)
    keys = apply_sidechain(keys, kicks, depth=0.36, release_s=0.14)
    bass = apply_sidechain(bass, kicks, depth=0.38, release_s=0.10)
    keys = stereo_reverb(keys, wet=0.26, rt60=1.35, damping_hz=4600.0, hp_hz=240.0)
    drums = stereo_reverb(drums, wet=0.12, rt60=0.60, damping_hz=4200.0, hp_hz=400.0)

    master_and_save(OUT_DIR / "03-household-equities-nw.wav", drums + bass * 1.12 + keys + fx, drive=1.44, air_boost=0.12)


def track_04_electronic() -> None:
    """04-household-cash.wav (7.0s): Dark Minimal Electronic (142.86 BPM) with:
    - Exact 1.856s Dot-com trough (12.8%) warning cue (brief drum cutout + dark sonar ping + bass stab)
    - Rebound build -> 150ms pre-drop breath -> heavy dark sub drop @ 5.04s (13.1%).
    """
    rng = np.random.default_rng(404)
    dur_s = 7.0
    hit_s = 5.04
    warn_s = 3.230  # exact linear draw timestamp for 1999-Q4 Dot-com low (12.8%)
    rebound_s = 3.780  # exact Beat 9 downbeat (9 * 0.420s)
    # Exact grid lock: 12 beats (3 bars of 4/4) = 5.040s!
    beat = hit_s / 12.0  # 0.420s (142.8571 BPM — crisp modern Berlin minimal techno!)
    sixteenth = beat / 4.0  # 0.105s

    drums = make_bus(dur_s)
    bass = make_bus(dur_s)
    synths = make_bus(dur_s)
    warn_bus = make_bus(dur_s)
    fx = make_bus(dur_s)
    kicks: list[float] = []

    # Brooding dark Am/Phrygian bass pad underneath
    add_reese_bass(bass, 0.0, warn_s - 0.15, 55.00, amp=0.22, cutoff_hz=260.0)
    add_reese_bass(bass, rebound_s, hit_s - rebound_s - 0.15, 55.00, amp=0.26, cutoff_hz=400.0)

    # Dark moody descending minor motif (filtered analog plucks, NOT dry bleeps!)
    # A minor / Phrygian tension: E4 -> C4 -> B3 -> A3 -> F4 -> E4 -> C4 -> Bb3
    motif_steps = [
        (0, 329.63), (3, 261.63), (6, 246.94), (10, 220.00), (12, 329.63), (15, 293.66),
        (18, 349.23), (21, 329.63), (24, 261.63), (27, 246.94),
        # (gap around 3.230s Dot-com warning!)
        (36, 329.63), (38, 261.63), (40, 246.94), (42, 233.08), (44, 220.00),
    ]
    for st_idx, mf in motif_steps:
        tm = st_idx * sixteenth
        prog = tm / hit_s
        pan = -0.34 if st_idx % 2 == 0 else 0.34
        add_synth_lead_pluck(synths, tm, mf, amp=0.19, decay=5.8, cutoff_hz=1250.0 + 1650.0 * prog, pan=pan)

    # Driving minimal techno drums + pulsing dark 16th sub bass
    # Mute drums briefly around Dot-com trough (3.08s .. 3.76s) so the 3.230s warning cue slices through!
    step = 0
    while True:
        t = step * sixteenth
        if t >= hit_s - 0.155:
            break
        if 3.08 <= t < rebound_s - 0.02:
            step += 1
            continue

        prog = t / hit_s
        after_warn = (t >= rebound_s - 0.02)

        # Tight punchy minimal techno kick on every beat
        if step % 4 == 0:
            add_kick(drums, t, amp=0.74 if after_warn else 0.66, start_hz=165.0, end_hz=45.0, decay=11.5, punch=0.40, rng=rng)
            kicks.append(t)

        # Crisp off-beat 909 hats + extra 16th tension after the Dot-com cue
        if step % 4 == 2:
            add_hihat(drums, t, rng, amp=0.19 if after_warn else 0.15, decay=28.0, pan=0.16)
        elif step % 2 == 1 and after_warn:
            add_hihat(drums, t, rng, amp=0.09, decay=74.0, pan=-0.20)
            add_shaker(drums, t, rng, amp=0.085, pan=0.25)

        # Industrial stereo clap/snare on beats 2 & 4 (stronger after warning rebound)
        if step % 8 == 4:
            add_snare_clap(drums, t, rng, amp=0.42 if after_warn else 0.30, decay=15.0, tone_hz=225.0, clap_mix=0.80)

        # Rolling dark techno bassline (off-beat push)
        if step % 4 in (2, 3):
            b_freq = 55.0 if step % 8 != 7 else 58.27  # menacing Phrygian Bb1 inflection!
            add_analog_bass(bass, t, sixteenth * 0.88, b_freq, amp=0.30, cutoff_hz=340.0 + 950.0 * prog, env_decay=6.5, sub_mix=0.55)

        step += 1

    # --- EXACT 3.230 s DOT-COM TROUGH (12.8%) FORESHADOWING WARNING CUE ---
    # Brief breath right before 3.230s so the warning hit leaps out of phone speakers
    mute_window(bass, 3.08, warn_s - 0.005, fade_s=0.015)
    mute_window(synths, 3.10, warn_s - 0.005, fade_s=0.015)
    # Haunting metallic sonar warning ping + tight dark bass stab + sharp rim click at exact 3.230s!
    add_sonar_warning_ping(warn_bus, warn_s, rng, base_hz=659.25, amp=0.22)  # soft E5 sonar ping
    add_808_drop(bass, warn_s, dur_s=0.52, start_hz=125.0, end_hz=58.27, amp=0.58, decay=3.6, grit=2.6)  # tense Bb1 stab!
    add_rimshot(drums, warn_s, rng, amp=0.30, pan=0.0)
    # Subtle low riser pulling the groove back in at 3.78s
    add_riser(fx, warn_s + 0.18, 0.36, rng, amp=0.14, f_start=320.0, f_end=3400.0)

    # --- PRE-DROP TENSION & 150ms BREATH BEFORE 5.04s ---
    add_riser(fx, hit_s - 1.20, 1.05, rng, amp=0.26, f_start=280.0, f_end=7800.0)
    mute_window(bass, hit_s - 0.150, hit_s - 0.004, fade_s=0.010)
    mute_window(synths, hit_s - 0.145, hit_s - 0.004, fade_s=0.010)

    # --- HEAVY DARK DROP AT 5.04s (13.1% cash low!) ---
    add_kick(drums, hit_s, amp=0.78, start_hz=175.0, end_hz=42.0, decay=9.5, punch=0.45, rng=rng)
    kicks.append(hit_s)
    add_808_drop(bass, hit_s, dur_s=dur_s - hit_s, start_hz=120.0, end_hz=41.20, amp=0.84, decay=0.95, grit=2.5)
    add_reese_bass(bass, hit_s, dur_s - hit_s, 55.00, amp=0.40, cutoff_hz=640.0)
    add_crash(fx, hit_s, rng, amp=0.22, decay=1.4)
    # Menacing dark Am(add9) chord + haunting callback sonar ping (an octave lower/darker!)
    add_supersaw_chord(synths, hit_s, dur_s - hit_s, [110.00, 164.81, 220.00, 246.94, 261.63, 329.63], amp=0.30, cutoff_hz=1650.0, attack_s=0.018, decay=0.52)
    add_sonar_warning_ping(warn_bus, hit_s, rng, base_hz=440.00, amp=0.16)  # soft A4 callback!

    # Spatial production: ping-pong echo on dark plucks & warning sonar, tight techno sidechain & dark cavern verb
    synths = ping_pong_delay(synths, delay_s=sixteenth * 3.0, feedback=0.36, wet=0.28, lp_hz=3600.0)
    warn_bus = ping_pong_delay(warn_bus, delay_s=0.210, feedback=0.42, wet=0.36, hp_hz=420.0, lp_hz=5500.0)
    warn_bus = stereo_reverb(warn_bus, wet=0.35, rt60=1.65, damping_hz=5200.0, hp_hz=350.0)

    synths = apply_sidechain(synths, kicks, depth=0.55, release_s=0.13)
    bass = apply_sidechain(bass, kicks, depth=0.45, release_s=0.09)
    synths = stereo_reverb(synths, wet=0.26, rt60=1.45, damping_hz=4600.0, hp_hz=260.0)
    drums = stereo_reverb(drums, wet=0.14, rt60=0.70, damping_hz=4400.0, hp_hz=420.0)

    master_and_save(OUT_DIR / "04-household-cash.wav", drums + bass + synths + warn_bus + fx, drive=1.45, air_boost=0.13)


def track_08_piano_electronic_hybrid() -> None:
    """08-wealth-cohorts.wav (11.0s): Modern Felt Piano + 808 Hybrid locked to exact 2.255s zoom bars!
    - Bar 1 (0.000s): Bottom 50% — Intimate cinematic Cm9 felt piano hook + subtle pulse
    - Bar 2 (2.255s): Bottom 90% — Expansion: Abmaj9 + crisp kick, hats, & warm bass pulse
    - Bar 3 (4.510s): Bottom 99% — High-energy build: Fm9 -> Gsus4 + rolling hats, snare, bass & riser
    - Breath (6.625s–6.765s): 140ms dramatic pre-drop silence
    - Bar 4 (6.765s–11.0s): Top 1% = 47%! — Massive saturated 808 drop + wide cinematic Cm9/Abmaj7 hybrid groove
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

    # ---- BAR 1 (0.000s .. 2.255s): Bottom 50% — Emotional Hook on Beat 1 ----
    add_modern_piano_chord(piano, 0.0, [130.81, 196.00, 233.08, 293.66, 311.13], rng, amp=0.46, decay=0.95, brightness=0.92, roll_s=0.016)
    add_supersaw_chord(pads, 0.0, b1, [130.81, 196.00, 311.13], amp=0.14, cutoff_hz=950.0, attack_s=0.14, decay=0.42)
    # Expressive, non-repetitive piano melody in C minor
    bar1_mel = [
        (0.0, 587.33, 0.25),          # D5 (instant emotional hook!)
        (1.5 * beat, 622.25, 0.23),   # Eb5
        (2.0 * beat, 587.33, 0.22),   # D5
        (2.5 * beat, 523.25, 0.22),   # C5
        (3.0 * beat, 392.00, 0.24),   # G4
        (3.5 * beat, 466.16, 0.22),   # Bb4
    ]
    for tm, fm, am in bar1_mel:
        add_modern_piano_note(piano, tm, fm, rng, amp=am, decay=1.35, brightness=0.95, pan=0.12)
    # Delicate rim/snap pulse on beat 3 & soft riser into Bar 2 zoom
    add_rimshot(drums, 2.0 * beat, rng, amp=0.22, pan=0.18)
    add_shaker(drums, 2.5 * beat, rng, amp=0.08, pan=-0.20)
    add_shaker(drums, 3.5 * beat, rng, amp=0.10, pan=0.20)
    add_riser(fx, b1 - 0.65, 0.62, rng, amp=0.13, f_start=450.0, f_end=4200.0)

    # ---- BAR 2 (2.255s .. 4.510s): Bottom 90% — Groove Enters (Abmaj9) ----
    add_808_drop(bass, b1, dur_s=1.1, start_hz=105.0, end_hz=51.91, amp=0.48, decay=2.1, grit=1.6)  # Ab1 zoom impact
    add_modern_piano_chord(piano, b1, [103.83, 155.56, 207.65, 246.94, 311.13, 392.00], rng, amp=0.40, decay=0.90, brightness=1.0, roll_s=0.014)
    add_supersaw_chord(pads, b1, bar, [103.83, 155.56, 207.65, 311.13], amp=0.16, cutoff_hz=1350.0, attack_s=0.08, decay=0.40)

    bar2_mel = [
        (b1 + 0.0 * beat, 622.25, 0.22),  # Eb5
        (b1 + 1.0 * beat, 587.33, 0.20),  # D5
        (b1 + 1.5 * beat, 523.25, 0.20),  # C5
        (b1 + 2.0 * beat, 587.33, 0.22),  # D5
        (b1 + 2.5 * beat, 622.25, 0.21),  # Eb5
        (b1 + 3.0 * beat, 783.99, 0.24),  # G5 (lifting energy!)
        (b1 + 3.5 * beat, 698.46, 0.21),  # F5
    ]
    for tm, fm, am in bar2_mel:
        add_modern_piano_note(piano, tm, fm, rng, amp=am, decay=1.25, brightness=1.05, pan=-0.12)

    for s in range(16):
        ts = b1 + s * sixteenth
        if s in (0, 6, 8):
            add_kick(drums, ts, amp=0.58, start_hz=155.0, end_hz=48.0, decay=12.0, punch=0.34, rng=rng)
            kicks.append(ts)
        if s in (4, 12):
            add_rimshot(drums, ts, rng, amp=0.30, pan=-0.10)
            add_snare_clap(drums, ts, rng, amp=0.30, decay=16.0, tone_hz=200.0, clap_mix=0.55)
        if s % 2 == 0:
            add_hihat(drums, ts, rng, amp=0.13, decay=52.0, pan=0.18)
        elif s in (7, 15):
            add_hihat(drums, ts, rng, amp=0.10, decay=68.0, pan=-0.18)
        if s in (0, 4, 8, 12):
            add_analog_bass(bass, ts, beat * 0.85, 51.91 if s < 12 else 58.27, amp=0.28, cutoff_hz=550.0, env_decay=3.4)
    add_riser(fx, b2 - 0.72, 0.68, rng, amp=0.17, f_start=450.0, f_end=5800.0)

    # ---- BAR 3 (4.510s .. 6.765s): Bottom 99% — Driving High-Tension Build (Fm9 -> G7sus4) ----
    add_808_drop(bass, b2, dur_s=1.0, start_hz=110.0, end_hz=43.65, amp=0.56, decay=1.9, grit=1.9)  # F1 zoom impact
    add_modern_piano_chord(piano, b2, [87.31, 174.61, 207.65, 261.63, 311.13, 392.00], rng, amp=0.42, decay=1.0, brightness=1.10, roll_s=0.010)
    add_modern_piano_chord(piano, b2 + 2 * beat, [98.00, 196.00, 261.63, 293.66, 392.00, 493.88], rng, amp=0.44, decay=1.05, brightness=1.15, roll_s=0.008)
    add_supersaw_chord(pads, b2, bar - 0.145, [174.61, 261.63, 311.13, 392.00], amp=0.25, cutoff_hz=2300.0, attack_s=0.04, decay=0.30)

    # Climbing high piano octaves driving urgency toward the Top 1% reveal
    bar3_mel = [
        (b2 + 0.0 * beat, 783.99, 0.22),  # G5
        (b2 + 0.5 * beat, 698.46, 0.20),  # F5
        (b2 + 1.0 * beat, 622.25, 0.21),  # Eb5
        (b2 + 1.5 * beat, 698.46, 0.22),  # F5
        (b2 + 2.0 * beat, 783.99, 0.24),  # G5
        (b2 + 2.5 * beat, 880.00, 0.23),  # A5/Ab5 -> let's stay Cm: 830.61 (Ab5)
        (b2 + 3.0 * beat, 932.33, 0.25),  # Bb5
        (b2 + 3.5 * beat, 987.77, 0.26),  # B5 leading tone into C6!
    ]
    bar3_mel[5] = (b2 + 2.5 * beat, 830.61, 0.23)  # Ab5
    for tm, fm, am in bar3_mel:
        if tm < b3 - 0.145:
            add_modern_piano_note(piano, tm, fm, rng, amp=am, decay=1.4, brightness=1.15, pan=0.0)

    # Full energetic beat + escalating snare/hat build up to 140ms pre-drop breath (6.625s)
    for s in range(16):
        ts = b2 + s * sixteenth
        if ts >= b3 - 0.145:
            break
        prog = s / 16.0
        # Escalating kick (beats -> 8ths on beat 4)
        if s in (0, 4, 8, 10, 12, 14):
            add_kick(drums, ts, amp=0.68, start_hz=165.0, end_hz=46.0, decay=11.0, punch=0.40, rng=rng)
            kicks.append(ts)
        # Snare/clap build
        if s in (4, 12, 14):
            add_snare_clap(drums, ts, rng, amp=0.44 if s != 14 else 0.36, decay=13.0, tone_hz=200.0, clap_mix=0.72)
        # Crisp rolling 16th hats + shakers
        add_hihat(drums, ts, rng, amp=0.14 if s % 2 == 0 else 0.09, decay=42.0 if s % 2 == 0 else 72.0, pan=(-0.22 if s % 2 == 0 else 0.22))
        if s % 2 == 1:
            add_shaker(drums, ts, rng, amp=0.09, pan=0.26)
        # Driving pulsing synth bass climbing F1 -> G1
        bf = 43.65 if s < 8 else 49.00
        add_analog_bass(bass, ts, sixteenth * 0.90, bf * (2.0 if s % 2 == 1 else 1.0), amp=0.31, cutoff_hz=650.0 + 1850.0 * prog, env_decay=5.2)

    # Big cinematic riser + clean 140ms pre-drop breath (6.625s -> 6.765s)
    add_riser(fx, b3 - 1.35, 1.21, rng, amp=0.28, f_start=320.0, f_end=8600.0)
    mute_window(bass, b3 - 0.140, b3 - 0.004, fade_s=0.010)
    mute_window(pads, b3 - 0.135, b3 - 0.004, fade_s=0.010)
    mute_window(piano, b3 - 0.120, b3 - 0.004, fade_s=0.010)

    # ---- BAR 4 & 5 (6.765s .. 11.0s): TOP 1% REVEAL — MASSIVE 808 + CINEMATIC PIANO DROP! ----
    add_kick(drums, b3, amp=0.80, start_hz=185.0, end_hz=43.0, decay=9.5, punch=0.45, rng=rng)
    kicks.append(b3)
    add_808_drop(bass, b3, dur_s=2.25, start_hz=120.0, end_hz=32.70 * 1.5, amp=0.84, decay=0.82, grit=2.4)  # Deep C/G power sub (~49Hz -> let's use C1/C2 blend!)
    # Add true C2 (65.41Hz) + C1 (32.7Hz) harmonic weight for massive phone-audible impact
    add_808_drop(bass, b3, dur_s=2.20, start_hz=130.81, end_hz=65.41, amp=0.52, decay=1.05, grit=2.1)
    add_crash(fx, b3, rng, amp=0.28, decay=1.25)
    add_snare_clap(drums, b3, rng, amp=0.32, decay=8.0, tone_hz=190.0, clap_mix=0.75)

    # Huge wide Cm9 piano + supersaw cinematic drop chord
    add_modern_piano_chord(piano, b3, [65.41, 130.81, 196.00, 233.08, 293.66, 311.13, 523.25], rng, amp=0.48, decay=0.68, brightness=1.12, roll_s=0.010)
    add_supersaw_chord(pads, b3, bar, [130.81, 196.00, 233.08, 293.66, 311.13, 523.25], amp=0.38, cutoff_hz=3500.0, attack_s=0.014, decay=0.36)

    # Half-time modern future-bass / trap groove during Bar 4 hold so the 4.2s reveal stays mesmerizing!
    add_kick(drums, b3 + 1.5 * beat, amp=0.66, start_hz=165.0, end_hz=46.0, decay=11.0, punch=0.38, rng=rng)
    kicks.append(b3 + 1.5 * beat)
    add_snare_clap(drums, b3 + 2.0 * beat, rng, amp=0.52, decay=10.5, tone_hz=192.0, clap_mix=0.82)
    add_kick(drums, b3 + 3.0 * beat, amp=0.62, start_hz=160.0, end_hz=46.0, decay=11.5, punch=0.36, rng=rng)
    kicks.append(b3 + 3.0 * beat)
    add_808_drop(bass, b3 + 3.0 * beat, dur_s=1.0, start_hz=98.0, end_hz=58.27, amp=0.58, decay=1.55, grit=2.0)  # Bb1 bass lift!
    for s in range(16):
        ts = b3 + s * sixteenth
        if s % 2 == 0 or s in (11, 13, 15):  # crisp modern trap hi-hat roll at end of bar!
            add_hihat(drums, ts, rng, amp=0.14 if s % 2 == 0 else 0.11, decay=46.0, pan=(-0.20 if s % 2 == 0 else 0.24))

    # Sparkling emotive high piano top-line during Bar 4 & Bar 5 resolution (9.020s -> 11.0s)
    drop_mel = [
        (b3 + 0.0 * beat, 1046.50, 0.24),  # C6 apex!
        (b3 + 1.0 * beat, 932.33, 0.20),   # Bb5
        (b3 + 1.5 * beat, 783.99, 0.21),   # G5
        (b3 + 2.5 * beat, 622.25, 0.20),   # Eb5
        (b3 + 3.0 * beat, 587.33, 0.20),   # D5
    ]
    for tm, fm, am in drop_mel:
        add_modern_piano_note(piano, tm, fm, rng, amp=am, decay=1.05, brightness=1.10, pan=0.14)

    # Bar 5 (9.020s .. 11.0s): Warm cinematic Abmaj9 -> Eb resolution ring-out
    add_kick(drums, b4, amp=0.60, start_hz=155.0, end_hz=48.0, decay=11.0, punch=0.34, rng=rng)
    kicks.append(b4)
    add_808_drop(bass, b4, dur_s=dur_s - b4, start_hz=104.0, end_hz=51.91, amp=0.66, decay=1.15, grit=1.9)  # Warm Ab1 sub
    add_modern_piano_chord(piano, b4, [103.83, 155.56, 207.65, 293.66, 311.13, 523.25], rng, amp=0.40, decay=0.65, brightness=0.95, roll_s=0.018)
    add_supersaw_chord(pads, b4, dur_s - b4, [103.83, 155.56, 207.65, 311.13, 392.00], amp=0.30, cutoff_hz=2600.0, attack_s=0.03, decay=0.45)
    add_modern_piano_note(piano, b4 + beat, 783.99, rng, amp=0.20, decay=0.85, brightness=0.95, pan=-0.15)

    # Studio spatial polish: wide cinematic piano reverb + subtle ping-pong sparkle + pumping pads
    piano = ping_pong_delay(piano, delay_s=eighth * 1.5, feedback=0.28, wet=0.18, lp_hz=4000.0)
    piano = stereo_reverb(piano, wet=0.30, rt60=1.75, damping_hz=5400.0, hp_hz=220.0)
    pads = apply_sidechain(pads, kicks, depth=0.58, release_s=0.17)
    pads = stereo_reverb(pads, wet=0.32, rt60=1.85, damping_hz=5200.0, hp_hz=260.0)
    bass = apply_sidechain(bass, kicks, depth=0.40, release_s=0.10)
    drums = stereo_reverb(drums, wet=0.15, rt60=0.80, damping_hz=4800.0, hp_hz=380.0)

    master_and_save(OUT_DIR / "08-wealth-cohorts.wav", drums + bass + piano + pads + fx, drive=1.58, air_boost=0.14)


if __name__ == "__main__":
    track_01_synthwave()
    track_03_nujazz()
    track_04_electronic()
    track_08_piano_electronic_hybrid()
