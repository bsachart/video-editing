# Audio and Music Guide

Keep audio copyright-safe (`H6`), scroll-stopping on Reddit/TikTok feeds, and secondary to the picture (`SH6`: every video must work muted).

## 1. Choose the source

1. **Procedural synthesis (`scripts/generate_audio.py`):** Best for 5–15 s chart animations. Zero copyright risk, exact frame-locked drops, and instant iteration across styles.
2. **Licensed stock or AI audio (Epidemic Sound, Artlist, Lyria, Suno):** Best for 30 s+ explainers, devlogs, or multi-chart stories. Verify commercial rights before posting (`H6`, set `review_required: true` until checked).
3. **Platform library (TikTok / Reels):** Export muted (`"audioFile": null`) and attach an in-app Commercial Music Library track to avoid muting.

## 2. Modern genre presets for short data videos

Rotate styles so your feed feels energetic and recognizable without sounding repetitive:

- **Synthwave / Outrun (`01-foreign-share`, ~118 BPM):** Driving filtered sawtooth bassline + crisp snare + rising arp filter sweep -> big impact hit on the final number. Best for bold upward macro trends.
- **Nu-Jazz / Lo-Fi Groove (`03-household-equities-nw`, ~96 BPM):** Warm Rhodes 9th chords + swung boom-bap drums + walking bass. Energetic, modern finance feel (CNBC Make It / Vox energy).
- **Minimal Dark Electronic (`04-household-cash`, ~124 BPM):** Tight kick + off-beat hi-hats + pulsing dark bass + short 150 ms pre-drop breath before landing on the warning/low number. Best for risk or warning charts.
- **Piano + Electronic Hybrid (`08-wealth-cohorts-zoom`, ~106 BPM):** Starts sparse with solo piano, layers in hi-hats, drums, and synth bass on each zoom step, then lands on a heavy sub-bass drop. Best for multi-stage reveals.

## 3. Technical rules

- **Format:** 48 kHz, 16-bit stereo WAV in `renderers/remotion/public/audio/`, embedded via Remotion `<Audio />`.
- **Sync:** Lock the main drop/chord to the exact visual landing frame (`drawEnd = 72%` on `LineChart`, beat transitions on `StackedAreaZoom`). A 120–160 ms silence breath right before the drop increases punch.
- **Dynamics:** Clean fade-in (`0.04 s`) and fade-out (`0.40 s`) so looping videos never click. Soft-clip and normalize near `-1.5 dBFS` so bass and snare punch through phone speakers.
