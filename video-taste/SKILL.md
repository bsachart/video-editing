---
name: video-taste
description: >-
  Editorial judgment for choosing, ranking, trimming, and rejecting video moments.
  Use when picking clips from a livestream, coding session, reaction, or news footage,
  planning a short, long video, data animation, or devlog episode, or reviewing an edit.
---

# Video Taste

A style guide, not a scoring formula.

## Load
1. This file, always.
2. One shape: [shape/short.md](./shape/short.md) or [shape/long.md](./shape/long.md).
3. Every genre that applies: [genre/devlog.md](./genre/devlog.md), [genre/react.md](./genre/react.md), [genre/news.md](./genre/news.md). None is fine.

Example: a short news reaction loads `short` + `react` + `news`.

**Precedence when rules conflict:** safety > genre > shape > core.
- When two genres conflict, `news` outranks `react`.
- Rules marked `(long only)` do not apply to `short`.

## Safety (always apply)

No style rule overrides these.

**Hard blocks (never publish as-is):**
- **H1 Secrets.** No API keys, tokens, passwords, private URLs, customer data, or private messages on screen or in audio. Blur, mute, or cut.
- **H3 Meaning.** Never trim, reorder, caption, or title so someone appears to say or mean something they did not.
- **H5 Fabrication.** No staged reactions or faked progress presented as real. No generated footage of real people or events passed off as real.

**Review gates (can be `keep` or `fix`, must set `review_required: true`):**
- **H2 Privacy.** No chat usernames or personal details without consent. Do not target private individuals.
- **H4 Claims.** Do not present an unverified claim or allegation as fact.
- **H6 Rights.** Reuse of others' video, music, or images needs a human check. Commentary does not guarantee permission.

When unsure, set `review_required: true`.

## Core (in priority order)
- **P1 Feeling.** A moment that makes people laugh, wince, or lean in beats a tidier one. People share feelings.
- **P2 Stands alone.** A newcomer can follow it, with at most one line of added context.
- **P3 One idea.** State the point in one sentence. If you need "and also", split it.
- **P4 Start on the hook, end on the payoff.** Setup is cost. An unfinished thought feels broken.
- **P5 Clear.** The viewer can repeat the takeaway.
- **P6 Rhythm.** Cut dead air; keep pauses that carry meaning.

## Reject or fix
- **R1** Setup without payoff.
- **R2** Repeats a stronger pick.
- **R3** Filler to reach a length.
- **R4** Unusable audio or picture with no fix (reject).

## Verdict
- **Single candidate:** give `keep / fix / reject`, `review_required` (`true`/`false`), the point in one sentence, the rule IDs behind the verdict, and the smallest fix (when `fix`).
- **Ranking or multi-clip plan (`long` / compilation):** list kept picks in order with each segment's role (hook, setup, beat, payoff) and estimated total runtime.

Cite rule IDs so a bad pick can be traced to a rule and the rule edited.

## Channel taste
<!-- Add personal voice, pacing preferences, and pet peeves here as you publish. -->
