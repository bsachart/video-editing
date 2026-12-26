# video-editing

Simple AI-assisted video editing skills and pipeline experiments.

## Structure

- [video-taste/SKILL.md](./video-taste/SKILL.md) — Generic editorial judgment for picking, trimming, ranking, and rejecting clips.
- [clip-pipeline/SKILL.md](./clip-pipeline/SKILL.md) — Generic execution contract: ingest, cut-sheet schema, human review, and deterministic rendering.
- `renderers/` — Reusable rendering code (e.g. Remotion templates that read `plan.json`).
- `projects/` — Individual video projects, each with its own `plan.json` and gitignored `out/` renders.

Keep `video-taste/` and `clip-pipeline/` free of project-specific numbers, copy, or code.
