---
name: explainer
description: Create a self-contained offline HTML explainer in docs/explainers/ (or _local/reports/) with inline SVG diagrams, interactive step players, light/dark tokens, and zero external requests.
---

# HTML Explainer Skill

Create one self-contained `.html` file when a concept has spatial structure, a multi-step sequence,
or a before/after cost comparison that terminal text flattens. Inspired by
[`ThariqS/html-effectiveness`](https://github.com/ThariqS/html-effectiveness).

## Technical Rules

1. **One file, zero external requests:** No CDN, no external fonts, no remote images, no JS libraries.
   Must work offline, from `file://`, and through `make explain` (`http://127.0.0.1:8765`).
2. **Accessible & responsive:**
   - Light and dark mode via `:root` tokens and `@media (prefers-color-scheme: dark)`.
   - Every interactive control is a `<button>` with `:focus-visible` styling.
   - Respect `@media (prefers-reduced-motion: reduce)`.
   - Every inline `<svg>` has `role="img"` and a descriptive `aria-label`.
3. **Metadata for `make explain`:**
   - `<title>` (2–5 words)
   - `<meta name="description" content="...">` (one plain sentence)
   - `<meta name="reading-order" content="N">` for pages in `docs/explainers/`
4. **Diagram choice:**
   - Architecture / components → inline SVG boxes and arrows (max 9 boxes, verb-labeled arrows)
   - Multi-step sequence → interactive step player (Previous / Next / Play / Reset + arrow keys)
   - Strategy comparison → accessible tabs + inline SVG bar chart
5. **Writing style:** Plain English, active voice, one idea per sentence, no filler or hype.
