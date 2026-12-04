"""Generate a self-contained offline HTML trace report for an agent run.

Writes to `_local/reports/<slug>.html` (untracked). Zero external requests, light/dark tokens,
and SVG bar charts so learners can visually inspect turn count, token growth, tool calls, and cost.
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from itertools import groupby
from pathlib import Path

from agent_loop_101.client import TokenUsage, estimate_cost_usd
from agent_loop_101.html_style import ARTIFACT_CSS


def _empty_str_list() -> list[str]:
    return []


@dataclass
class TurnRecord:
    """One model call. `input_tokens` is the UNCACHED input (`usage.input_tokens`)."""

    turn: int
    agent: str
    model: str
    stop_reason: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    latency_s: float = 0.0
    tools_called: list[str] = field(default_factory=_empty_str_list)
    errors: int = 0
    cache_write_tokens: int = 0

    @classmethod
    def from_usage(
        cls,
        turn: int,
        agent: str,
        model: str,
        stop_reason: str,
        usage: TokenUsage,
        *,
        latency_s: float = 0.0,
        tools_called: list[str] | None = None,
    ) -> TurnRecord:
        """Build a record from `token_usage(response.usage)`."""
        return cls(
            turn=turn,
            agent=agent,
            model=model,
            stop_reason=stop_reason,
            input_tokens=usage.uncached,
            output_tokens=usage.output,
            cache_read_tokens=usage.cache_read,
            latency_s=latency_s,
            tools_called=list(tools_called or []),
            cache_write_tokens=usage.cache_write,
        )

    @property
    def context_tokens(self) -> int:
        """Every input token the model read: uncached + cache reads + cache writes."""
        return self.input_tokens + self.cache_read_tokens + self.cache_write_tokens

    @property
    def cost_usd(self) -> float:
        return estimate_cost_usd(
            self.model, self.input_tokens, self.output_tokens, self.cache_read_tokens, self.cache_write_tokens
        )


def _token_chart(turns: list[TurnRecord]) -> str:
    if not turns:
        return '<p class="muted">No model calls to chart.</p>'

    has_cache = any(turn.cache_read_tokens for turn in turns)
    peak = max(turn.context_tokens for turn in turns)
    target_step = max(1, (peak + 3) // 4)
    magnitude = 10 ** (len(str(target_step)) - 1)
    step = next(magnitude * size for size in (1, 2, 5, 10) if magnitude * size >= target_step)
    axis_max = max(2, (peak + step - 1) // step) * step
    left, plot_width = 16, 59
    row_height = 55 if has_cache else 34
    bottom = row_height * len(turns) + 12
    parts: list[str] = []
    for index, value in enumerate(range(0, axis_max + 1, step)):
        x = left + plot_width * value / axis_max
        tick_class = "chart-tick minor" if index % 2 and value != axis_max else "chart-tick"
        parts.append(
            f'<line class="chart-grid" x1="{x:g}%" x2="{x:g}%" y1="12" y2="{bottom}"/>'
            f'<text class="{tick_class}" x="{x:g}%" y="{bottom + 20}" text-anchor="middle">{value:,}</text>'
        )

    for index, turn in enumerate(turns):
        y = 16 + index * row_height
        label_y = y + (21 if has_cache else 14)
        parts.append(f'<text class="chart-label" x="4%" y="{label_y}">#{turn.turn}</text>')
        counts = (
            ((turn.context_tokens, "chart-bar", y), (turn.cache_read_tokens, "chart-cache", y + 20))
            if has_cache
            else ((turn.context_tokens, "chart-bar", y),)
        )
        for count, css_class, bar_y in counts:
            width = count / axis_max * plot_width
            if count:
                parts.append(
                    f'<rect class="{css_class}" x="{left}%" y="{bar_y}" width="{width:.2f}%" height="15" rx="3"/>'
                )
            parts.append(f'<text class="chart-value" x="96%" y="{bar_y + 12}">{count:,}</text>')

    legend = '<div class="legend"><span><i class="swatch" aria-hidden="true"></i> All input tokens</span>'
    if has_cache:
        legend += '<span><i class="swatch cache" aria-hidden="true"></i> Part read from the cache</span>'
    return f"""
<svg class="plot" height="{bottom + 32}" role="img"
     aria-label="Token counts per model call. Exact values are also in the trace table.">
  {"".join(parts)}
</svg>
{legend}</div>"""


def render_trace_html(
    title: str,
    subtitle: str,
    turns: list[TurnRecord],
    *,
    notes: list[str] | None = None,
) -> str:
    """Build a self-contained HTML page visualizing turns, tokens, tools, and cost."""
    total_in = sum(t.context_tokens for t in turns)
    total_out = sum(t.output_tokens for t in turns)
    total_cached = sum(t.cache_read_tokens for t in turns)
    total_tools = sum(len(t.tools_called) for t in turns)
    total_cost = sum(t.cost_usd for t in turns)

    rows_html: list[str] = []
    for t in turns:
        tools: list[str] = []
        for name, calls in groupby(t.tools_called):
            count = sum(1 for _ in calls)
            tools.append(f"{name} ×{count}" if count > 1 else name)
        tools_text = ", ".join(tools) if tools else "—"
        label = "tool error" if t.errors == 1 else "tool errors"
        err_badge = f' <span class="error-count">{t.errors} {label}</span>' if t.errors else ""
        model = html.escape(t.model).replace("/", "/<wbr>")
        rows_html.append(
            "<tr>"
            f"<td>{t.turn}</td>"
            f"<td><code>{html.escape(t.agent)}</code></td>"
            f'<td class="model"><code>{model}</code></td>'
            f"<td><code>{html.escape(t.stop_reason)}</code></td>"
            f'<td class="num">{t.context_tokens:,}</td>'
            f'<td class="num">{t.input_tokens:,}</td>'
            f'<td class="num">{t.cache_read_tokens:,}</td>'
            f'<td class="num">{t.cache_write_tokens:,}</td>'
            f'<td class="num">{t.output_tokens:,}</td>'
            f"<td>{html.escape(tools_text)}{err_badge}</td>"
            f'<td class="num">{t.latency_s:.1f}s</td>'
            "</tr>"
        )

    notes_html = ""
    if notes:
        items = "".join(f"<li>{html.escape(n)}</li>" for n in notes)
        notes_html = f'<section class="card"><h2>Notes</h2><ul>{items}</ul></section>'

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(subtitle)}">
<style id="artifact-style">
{ARTIFACT_CSS}</style>
<style>
.report-table {{ margin-top: .875rem; }}
table {{ width: 100%; min-width: 58rem; border-collapse: collapse; font-size: .875rem; }}
th, td {{ text-align: left; vertical-align: top; padding: .625rem .75rem; border-bottom: 1px solid var(--rule); }}
th {{ color: var(--muted); background: var(--well); font-size: .8125rem; white-space: nowrap; }}
tr:last-child td {{ border-bottom: 0; }}
.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
td {{ overflow-wrap: anywhere; }}
.model {{ min-width: 11rem; }}
.table-hint {{ display: none; margin-top: .375rem; font-size: .875rem; }}
@media (max-width: 68rem) {{ .table-hint {{ display: block; }} }}
.error-count {{
  display: inline-block; background: var(--danger-soft); color: var(--danger);
  padding: .125rem .375rem; border-radius: .25rem; font-size: .75rem; font-weight: 700;
}}
</style>
</head>
<body>
<header class="topbar">
  <div class="shell"><span class="brand-mark" aria-hidden="true">↻</span> Agent Loop 101</div>
</header>
<main class="shell">
  <header class="page-heading">
    <p class="eyebrow">Run report</p>
    <h1>{html.escape(title)}</h1>
    <p class="lede">{html.escape(subtitle)}</p>
  </header>

  <dl class="metrics" aria-label="Run totals">
    <div class="metric"><dt>Model calls</dt><dd>{len(turns)}</dd></div>
    <div class="metric"><dt>Tool calls</dt><dd>{total_tools}</dd></div>
    <div class="metric"><dt>All input tokens</dt><dd>{total_in:,}</dd></div>
    <div class="metric"><dt>Read from cache</dt><dd>{total_cached:,}</dd></div>
    <div class="metric"><dt>Output tokens</dt><dd>{total_out:,}</dd></div>
    <div class="metric"><dt>Estimated cost</dt><dd>${total_cost:.4f}</dd></div>
  </dl>

  <section class="card" aria-labelledby="trace-chart-title">
    <figure class="chart">
      <figcaption>
        <h2 id="trace-chart-title">Input tokens per call</h2>
        <p>All input = uncached input + cache reads + cache writes. The provider reports these
        three counts in separate fields, so a report must add them up.</p>
      </figcaption>
      {_token_chart(turns)}
    </figure>
  </section>

  <section class="card" aria-labelledby="trace-table-title">
    <h2 id="trace-table-title">Call-by-call trace</h2>
    <p class="table-hint muted">Scroll the table to see all columns.</p>
    <div class="scroll-region report-table" role="region" aria-label="Model call table" tabindex="0">
      <table aria-labelledby="trace-table-title">
        <thead>
          <tr>
            <th scope="col">Call</th><th scope="col">Agent</th>
            <th scope="col">Model</th><th scope="col">Stop reason</th>
            <th scope="col" class="num">All input</th><th scope="col" class="num">Uncached</th>
            <th scope="col" class="num">Cache reads</th><th scope="col" class="num">Cache writes</th>
            <th scope="col" class="num">Output</th><th scope="col">Tools</th><th scope="col" class="num">Time</th>
          </tr>
        </thead>
        <tbody>
          {"".join(rows_html) or '<tr><td colspan="11">No model calls recorded.</td></tr>'}
        </tbody>
      </table>
    </div>
  </section>
  {notes_html}
</main>
</body>
</html>
"""


def write_trace_report(
    slug: str,
    title: str,
    subtitle: str,
    turns: list[TurnRecord],
    *,
    notes: list[str] | None = None,
    root: Path | None = None,
) -> Path:
    """Write an HTML trace report under `_local/reports/<slug>.html` and return its path."""
    base = root or Path(__file__).resolve().parents[2]
    out_dir = base / "_local" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{slug}.html"
    out_path.write_text(
        render_trace_html(title, subtitle, turns, notes=notes),
        encoding="utf-8",
    )
    return out_path


def report_link(report: Path) -> str:
    """A link to a saved report that works with or without the local server.

    A `file://` link opens the report straight from disk. The `make explain` library page lists the
    same report, on whichever port that server chose.
    """
    return f"{report.resolve().as_uri()}  (also listed on the `make explain` library page)"
