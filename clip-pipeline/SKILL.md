---
name: clip-pipeline
description: >-
  Execution mechanics for turning raw footage or data into edited video clips.
  Use when ingesting footage, building cut sheets, or rendering clips and animations
  from editorial decisions made with video-taste.
---

# Clip Pipeline

**Core rule:** Agents decide and specify; deterministic code renders.

## Stages
1. **Ingest.** Gather raw inputs (video/OBS tracks, timestamped transcript, or structured source data) into a working folder.
2. **Select.** Apply `video-taste` to transcripts/data first, inspect visuals only on candidate windows, and write a cut sheet (`plan.json`).
3. **Review.** Human checks any `review_required: true` items and approves the cut sheet before rendering.
4. **Render.** Code (`ffmpeg`, Python, or animation renderer) turns `plan.json` into MP4s, plus optional SRT/EDL exports for NLE polish.

## Cut-sheet fields (`plan.json`)
- **All:** `id`, `start`, `end`, `verdict` (`keep`/`fix`/`reject`), `rules`, `point`, `hook_line`, `post_process`, `review_required`.
- **Devlog:** `state_change`, `state_file_update`, `callback`.
- **React:** `block_id`, `speaker_confidence`.
- **News / data:** `exact_quote`, `context_line`, `claims` (`text`, `status`, `source`).

## React streams
- Split the stream into source blocks first: `id`, `start`, `end`, `title`, `creator`, `url`.
- Label speech as creator or source with confidence (separate OBS audio tracks work best).
- Track source seconds used per source and generate the on-screen credit list.

## Post-processing requests
Reframe, captions, punch-ins, silence trim, loudness normalization, context/source cards, data charts, and frame-locked audio (see [audio.md](./audio.md)). Agents request these in `post_process`; code applies them.
