"""Serve local HTML explainers and generated trace reports on http://127.0.0.1:8765.

Run: `make explain` or `uv run python -m agent_loop_101.explain_server`

If another program already uses port 8765, the server moves to the next free port and prints the
address it chose. Always open the address this program prints.
"""

from __future__ import annotations

import argparse
import errno
import html
import re
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

from agent_loop_101.html_style import ARTIFACT_CSS

ROOT = Path(__file__).resolve().parents[2]
EXPLAINERS_DIR = ROOT / "docs" / "explainers"
REPORTS_DIR = ROOT / "_local" / "reports"

DEFAULT_PORT = 8765
PORT_TRIES = 10  # the default port, then the nine after it
# Written into the library page so a second `make explain` can tell "this repo is already being
# served here" apart from "some other program owns this port".
_LIBRARY_MARKER = f'<meta name="agent-loop-101-root" content="{html.escape(str(ROOT))}">'


def _meta(path: Path) -> tuple[int, str, str]:
    text = path.read_text(encoding="utf-8", errors="replace")[:4000]
    title_m = re.search(r"<title>(.*?)</title>", text, re.IGNORECASE | re.DOTALL)
    desc_m = re.search(
        r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']',
        text,
        re.IGNORECASE,
    )
    order_m = re.search(
        r'<meta\s+name=["\']reading-order["\']\s+content=["\'](\d+)["\']',
        text,
        re.IGNORECASE,
    )
    title = title_m.group(1).strip() if title_m else path.stem
    desc = desc_m.group(1).strip() if desc_m else ""
    order = int(order_m.group(1)) if order_m else 999
    return order, html.unescape(title), html.unescape(desc)


def render_index(explainers_dir: Path = EXPLAINERS_DIR, reports_dir: Path = REPORTS_DIR) -> str:
    explainers = sorted(
        (p for p in explainers_dir.glob("*.html") if explainers_dir.exists()),
        key=lambda p: (_meta(p)[0], p.name),
    )
    reports = sorted(
        (p for p in reports_dir.glob("*.html") if reports_dir.exists()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )

    def _cards(files: list[Path], prefix: str, empty: str) -> str:
        if not files:
            return f'<p class="empty card muted">{html.escape(empty)}</p>'
        out: list[str] = []
        for p in files:
            _, title, desc = _meta(p)
            href = f"{prefix}/{quote(p.name)}"
            out.append(
                f'<li><a class="card index-link" href="{html.escape(href)}">'
                f"<strong>{html.escape(title)}</strong>"
                f"<span>{html.escape(desc or p.name)}</span>"
                '<span class="link-arrow" aria-hidden="true">→</span></a></li>'
            )
        return '<ul class="index-grid">' + "".join(out) + "</ul>"

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Agent Loop 101 Library</title>
{_LIBRARY_MARKER}
<style id="artifact-style">
{ARTIFACT_CSS}</style>
<style>
.library-section h2 {{ margin-bottom: .875rem; }}
.index-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 25rem), 1fr));
  gap: .75rem;
  list-style: none;
  padding: 0;
  margin: 0;
}}
.index-link {{
  display: grid;
  height: 100%;
  grid-template-columns: minmax(0, 1fr) auto;
  align-content: start;
  gap: .25rem .75rem;
  color: var(--ink);
  text-decoration: none;
}}
.index-link:hover {{ border-color: var(--accent); background: var(--selection); }}
.index-link strong {{ font-size: 1.0625rem; overflow-wrap: anywhere; }}
.index-link span {{ color: var(--muted); font-size: .875rem; overflow-wrap: anywhere; }}
.index-link .link-arrow {{ grid-area: 1 / 2 / span 2; align-self: center; color: var(--accent); font-size: 1.25rem; }}
.library-links {{ display: flex; gap: .5rem 1.25rem; flex-wrap: wrap; margin-top: .75rem; font-weight: 700; }}
</style>
</head>
<body>
<header class="topbar">
  <div class="shell"><span class="brand-mark" aria-hidden="true">↻</span> Agent Loop 101</div>
</header>
<main class="shell">
  <header class="page-heading">
    <h1>Explainers and run reports</h1>
    <p class="lede">Step through the agent loop, then inspect the calls, tokens, and tools from your own runs.</p>
    <nav class="library-links" aria-label="On this page">
      <a href="#explainers">Explainers</a>
      <a href="#reports">Run reports</a>
    </nav>
  </header>
  <section class="library-section" aria-labelledby="explainers">
    <h2 id="explainers">Interactive explainers</h2>
    {_cards(explainers, "/explainers", "No explainers found.")}
  </section>
  <section class="library-section" aria-labelledby="reports">
    <h2 id="reports">Local run reports</h2>
    {_cards(reports, "/reports", "Run a lesson or lab to see its trace here.")}
  </section>
</main>
</body>
</html>
"""


_TOPBAR_BRAND = '<span class="brand-mark" aria-hidden="true">↻</span> Agent Loop 101'
_LIBRARY_BACK_LINK = (
    '<a href="/" style="margin-left:auto;font-size:.875rem;font-weight:700;text-decoration:none">'
    "← All explainers &amp; reports</a>"
)


def _with_library_link(page_html: str) -> bytes:
    """Add a one-click return link inside the topbar when serving over HTTP (keeps file:// clean)."""
    if _TOPBAR_BRAND in page_html and 'href="/"' not in page_html:
        page_html = page_html.replace(_TOPBAR_BRAND, _TOPBAR_BRAND + _LIBRARY_BACK_LINK, 1)
    return page_html.encode("utf-8")


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = unquote(self.path.split("?", 1)[0])
        if path in ("/", "/index.html"):
            body = render_index().encode("utf-8")
            self._send(200, "text/html; charset=utf-8", body)
            return

        target: Path | None = None
        if path.startswith("/explainers/"):
            target = (EXPLAINERS_DIR / path.removeprefix("/explainers/")).resolve()
            allowed = EXPLAINERS_DIR.resolve()
        elif path.startswith("/reports/"):
            target = (REPORTS_DIR / path.removeprefix("/reports/")).resolve()
            allowed = REPORTS_DIR.resolve()
        else:
            allowed = ROOT

        if target is None or target.suffix != ".html" or not target.is_file() or not target.is_relative_to(allowed):
            self._send(404, "text/plain; charset=utf-8", b"Not found")
            return

        body = _with_library_link(target.read_text(encoding="utf-8", errors="replace"))
        self._send(200, "text/html; charset=utf-8", body)

    def _send(self, code: int, content_type: str, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


def _serves_this_library(host: str, port: int) -> bool:
    """True when the program on `port` is this repo's own library page."""
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/", timeout=1) as response:
            return _LIBRARY_MARKER in response.read(4000).decode("utf-8", errors="replace")
    except (OSError, ValueError):
        return False


def _print_offline_fallback() -> None:
    print(
        "Open the standalone offline HTML files directly instead:\n"
        f"  Explainers: {EXPLAINERS_DIR} (or {ROOT / 'docs' / 'index.html'})\n"
        f"  Reports:    {REPORTS_DIR}"
    )


def serve(host: str = "127.0.0.1", port: int = DEFAULT_PORT, tries: int = PORT_TRIES) -> int:
    server: HTTPServer | None = None
    chosen = port
    for chosen in range(port, port + tries):
        try:
            server = HTTPServer((host, chosen), _Handler)
            break
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                print(f"Could not bind http://{host}:{chosen} ({type(exc).__name__}: {exc}).")
                _print_offline_fallback()
                return 1
            if _serves_this_library(host, chosen):
                print(f"The library is already running at http://{host}:{chosen}")
                return 0
            print(f"Port {chosen} is already in use by another program.")
    if server is None:
        print(f"No free port from {port} to {port + tries - 1}. Pass `--port <N>` to choose one.")
        _print_offline_fallback()
        return 1
    print(f"Serving explainers at http://{host}:{chosen}  (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


def _main() -> None:
    parser = argparse.ArgumentParser(description="Serve local HTML explainers and run reports.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    sys.exit(serve(host=args.host, port=args.port))


if __name__ == "__main__":
    _main()
