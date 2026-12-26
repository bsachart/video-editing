# video-editing

AI-assisted video editing skills and chart rendering experiments.

## Structure

- [video-taste/SKILL.md](./video-taste/SKILL.md): editorial judgment for picking, trimming, ranking, and rejecting clips.
- [clip-pipeline/SKILL.md](./clip-pipeline/SKILL.md): execution contract for ingest, cut sheets, human review, and rendering.
- `renderers/`: reusable Remotion chart templates that read `props.json`.
- `projects/`: individual chart and video projects, each with its own spec and gitignored `output/` renders.

Keep `video-taste/` and `clip-pipeline/` free of project-specific numbers, copy, or code.
