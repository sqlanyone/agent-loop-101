"""Shared inline styles for the offline HTML artifacts.

After editing ARTIFACT_CSS, run `uv run python -m agent_loop_101.html_style` to
refresh the copies embedded in the standalone explainers.
"""

from pathlib import Path

ARTIFACT_CSS = """\
:root {
  color-scheme: light;
  --canvas: #fafaf8;
  --surface: #fff;
  --ink: #17212f;
  --muted: #475569;
  --line: #cbd5e1;
  --rule: #e2e8f0;
  --well: #f3f4f3;
  --accent: #1d4ed8;
  --selection: #eaf0ff;
  --control: #64748b;
  --chart: #64748b;
  --success: #17653a;
  --danger: #9f2536;
  --danger-soft: #fbeaec;
  --radius: .625rem;
  --inset: clamp(1rem, 2.6vw, 1.75rem);
  --sans: Manrope, system-ui, -apple-system, "Segoe UI", sans-serif;
  --mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --canvas: #111827;
    --surface: #1f2937;
    --ink: #e6edf3;
    --muted: #aab7c8;
    --line: #475569;
    --rule: #354154;
    --well: #263140;
    --accent: #93c5fd;
    --selection: #253957;
    --control: #94a3b8;
    --chart: #94a3b8;
    --success: #8fd9a8;
    --danger: #ffadb6;
    --danger-soft: #3b2129;
  }
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--canvas);
  color: var(--ink);
  font: 1rem/1.6 var(--sans);
}
.shell {
  width: min(100%, 72rem);
  margin-inline: auto;
  padding-inline: clamp(1rem, 4vw, 2.5rem);
}
.topbar { background: var(--surface); border-bottom: 1px solid var(--line); }
.topbar .shell {
  display: flex;
  align-items: center;
  gap: .625rem;
  min-height: 3.5rem;
  font-size: .9375rem;
  font-weight: 750;
  letter-spacing: -.02em;
}
.brand-mark {
  width: 1.75rem;
  height: 1.75rem;
  display: inline-grid;
  place-items: center;
  border-radius: .4rem;
  background: var(--ink);
  color: var(--canvas);
  font: 700 .875rem/1 var(--mono);
}
main.shell {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: clamp(1rem, 2.5vw, 1.5rem);
  padding-block: clamp(1.5rem, 4vw, 3rem) 3rem;
}
.page-heading { padding-bottom: .25rem; }
h1, h2, h3 { margin: 0; line-height: 1.2; overflow-wrap: anywhere; }
h1 { font-size: clamp(2rem, 1.25rem + 3vw, 3rem); font-weight: 800; letter-spacing: -.05em; }
h2 { font-size: clamp(1.125rem, 1rem + .5vw, 1.375rem); font-weight: 750; letter-spacing: -.025em; }
h3 { font-size: 1rem; font-weight: 700; }
p { margin: 0; }
.lede { max-width: 70ch; margin-top: .625rem; color: var(--muted); }
.eyebrow {
  margin-bottom: .375rem;
  color: var(--muted);
  font-size: .75rem;
  font-weight: 750;
  letter-spacing: .075em;
  text-transform: uppercase;
}
.card {
  min-width: 0;
  padding: var(--inset);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
}
.muted { color: var(--muted); }
a { color: var(--accent); text-underline-offset: .2em; }
a:hover { text-decoration-thickness: .125em; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
button {
  min-height: 2.75rem;
  padding: .5rem .875rem;
  border: 1px solid var(--control);
  border-radius: .5rem;
  background: var(--surface);
  color: var(--ink);
  font: 700 .875rem/1.3 var(--sans);
  cursor: pointer;
}
button:hover { background: var(--well); }
button.primary, button[aria-pressed="true"], button[aria-selected="true"] {
  border-color: var(--accent);
  background: var(--selection);
  color: var(--accent);
}
code, kbd { font-family: var(--mono); font-size: .875em; overflow-wrap: anywhere; }
kbd { padding: .125em .35em; border: 1px solid var(--line); border-radius: .25rem; background: var(--well); }
.metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 9.25rem), 1fr));
  gap: .625rem;
  margin: 0;
}
.metric {
  min-width: 0;
  padding: .75rem .875rem;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
}
.metric dt { color: var(--muted); font-size: .8125rem; font-weight: 650; }
.metric dd {
  margin: .125rem 0 0;
  font-size: 1.125rem;
  font-weight: 750;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}
.scroll-region {
  min-width: 0;
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius);
}
.scroll-region:focus-visible { outline-offset: 2px; }
svg.diagram { display: block; width: 100%; height: auto; }
.chart { margin: 0; }
.chart figcaption { margin-bottom: .875rem; }
.chart figcaption p { margin-top: .375rem; color: var(--muted); font-size: .875rem; }
.plot { display: block; width: 100%; border: 1px solid var(--line); border-radius: var(--radius); }
.chart-label { fill: var(--ink); font: 650 14px var(--sans); }
.chart-value { fill: var(--ink); font: 650 13px var(--sans); font-variant-numeric: tabular-nums; text-anchor: end; }
.chart-tick { fill: var(--muted); font: 13px var(--sans); font-variant-numeric: tabular-nums; }
.chart-label-short { display: none; }
.chart-grid { stroke: var(--line); }
.chart-bar { fill: var(--chart); }
.chart-cache { fill: var(--success); }
.legend { display: flex; gap: .5rem 1rem; flex-wrap: wrap; margin-top: .75rem; font-size: .875rem; }
.legend span { display: inline-flex; align-items: center; gap: .375rem; }
.swatch { width: .75rem; height: .75rem; border-radius: .2rem; background: var(--chart); }
.swatch.cache { background: var(--success); }
.guide-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 23rem), 1fr));
  gap: .875rem 1.5rem;
  padding: 0;
  margin: 1rem 0 0;
  list-style: none;
}
.guide-grid li { padding-top: .75rem; border-top: 1px solid var(--rule); color: var(--muted); }
.guide-grid strong { display: block; margin-bottom: .25rem; color: var(--ink); }
.page-footer {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  flex-wrap: wrap;
  gap: .625rem 1.5rem;
  border-top: 1px solid var(--line);
  padding-top: 1rem;
}
.page-footer p { color: var(--muted); font-size: .875rem; }
.page-footer a { font-weight: 700; }
@media (max-width: 48rem) {
  .chart-label-long { display: none; }
  .chart-label-short { display: inline; }
  .chart-label, .chart-value, .chart-tick { font-size: 12px; }
  .chart-tick.minor { display: none; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { scroll-behavior: auto !important; animation: none !important; transition: none !important; }
}
"""

STYLE_OPEN = '<style id="artifact-style">\n'
STYLE_CLOSE = "</style>"


def sync_explainer_styles() -> None:
    """Inline the shared stylesheet so each standalone HTML page can be opened as a file."""
    docs_dir = Path(__file__).resolve().parents[2] / "docs"
    pages = [docs_dir / "index.html", *sorted((docs_dir / "explainers").glob("*.html"))]
    for page in pages:
        if not page.is_file():
            continue
        source = page.read_text(encoding="utf-8")
        before, marker, remainder = source.partition(STYLE_OPEN)
        _, closing, after = remainder.partition(STYLE_CLOSE)
        if marker and closing:
            updated = before + marker + ARTIFACT_CSS + closing + after
            if updated != source:
                page.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    sync_explainer_styles()
