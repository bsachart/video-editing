# Audio and Music Guide

Keep audio simple, copyright-safe (`H6`), and secondary to the picture (`SH6`: every video must work muted).

## 1. Choose the source

1. **Procedural synthesis (`scripts/generate_audio.py`):** Best for 5–15 s chart animations. Zero copyright risk, exact frame-locked hits, and pitch or ticks can follow the real data.
2. **Licensed stock or AI audio (Artlist, Epidemic Sound, Lyria, Suno):** Better for 30 s+ explainers, devlogs, or story videos that need fuller instrumentation. Verify commercial rights before posting (`H6`, set `review_required: true` until checked).
3. **Platform library (TikTok / Reels):** Export muted (`"audioFile": null`) and attach a track from the app's Commercial Music Library to avoid muting.

## 2. Match music style to chart type

- **Steady secular trend (`01-foreign-share`):** Minimalist drone + soft decade/5-year ticks synced to X-axis markers + one soft bass hit when the line lands.
- **Volatile rise to a new high (`03-household-equities-nw`):** Gentle pentatonic data sonification (pitch tracks the line up and down) + resolving chord at the endpoint.
- **Rise then fall to a low (`04-household-cash`):** Bright chord at the historical peak, descending gently to a low, quiet resolution at the trough.
- **Multi-step scale reveal (`08-wealth-cohorts-zoom`):** Repeating neo-classical felt-piano arpeggio that drops an octave and adds sub-bass weight at each zoom step.

## 3. Technical rules

- **Format:** 48 kHz, 16-bit stereo WAV in `renderers/remotion/public/audio/`, embedded via Remotion `<Audio />`.
- **Sync:** Lock the main hit to the exact animation landing frame (for `LineChart`, `drawEnd = 72%` of duration; for `StackedAreaZoom`, each beat start).
- **Dynamics:** Soft attack (>=10 ms), clean fade-in (`0.08 s`) and fade-out (`0.45 s`) so loops never click. Peak normalize around `-1.5 dBFS` with gentle soft clipping so bass reads on phone speakers without distorting.
- **Restraint:** At most 2–5 subtle ticks or pulses per 7 s clip. Never compete with the data.
