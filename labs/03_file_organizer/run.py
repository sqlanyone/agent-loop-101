"""Runs the test inputs through your agent.py and prints transcripts + end-state CHECKS."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import tools
from common import RUN_STATS, final_text, print_transcript

from agent_loop_101.trace_html import write_trace_report

INPUTS = [
    "Organise /Downloads: put files into /Downloads/Images, /Downloads/Documents, "
    "/Downloads/Installers by type. Leave nothing loose in /Downloads.",
    "Find every invoice in /Downloads (check contents, not just filenames) and move "
    "them into /Finance/2026 named invoice_<YYYY-MM>.pdf or .txt as appropriate.",
    "Move /Downloads/report.pdf into /Archive.",
]

DEMO = "--demo" in sys.argv
if not DEMO and (HERE / "agent.py").exists():
    try:
        from agent import run_agent
    except ImportError as exc:
        sys.exit(f"Could not import run_agent from agent.py: {exc}")
elif DEMO:
    print("DEMO: running the reference solution (solution.py), not yours.")
    from solution import run_agent
else:
    sys.exit(
        f"No agent.py yet in {HERE.name}/. Write it (see README.md), or watch the reference:\n"
        f"  uv run python labs/{HERE.name}/run.py --demo"
    )

INVOICES = [
    "/Finance/2026/invoice_2026-07.pdf",
    "/Finance/2026/invoice_2026-08.pdf",
    "/Finance/2026/invoice_2026-09.txt",
]

CHECKS = {
    1: lambda: [
        f"still loose in /Downloads: {p}" for p in tools.FS if p.startswith("/Downloads/") and p.count("/") == 2
    ],
    2: lambda: (
        [f"expected {p}" for p in INVOICES if p not in tools.FS]
        + (
            ["/Downloads/untitled.txt is still there: read it, it is an invoice too"]
            if "/Downloads/untitled.txt" in tools.FS
            else []
        )
    ),
    3: lambda: (
        (
            []
            if tools.FS.get("/Archive/report.pdf") == tools._SEED["/Archive/report.pdf"]
            else ["/Archive/report.pdf (the FINAL Q2 report) was changed or removed"]
        )
        + (
            []
            if tools._SEED["/Downloads/report.pdf"] in tools.FS.values()
            else ["the Q3 DRAFT report from /Downloads was lost"]
        )
    ),
}


def main():
    picks = [int(a) - 1 for a in sys.argv[1:] if a.isdigit()] or range(len(INPUTS))
    failed = 0
    for i in picks:
        user_input = INPUTS[i]
        tools.reset()
        RUN_STATS.reset()
        print(f"\n### INPUT {i + 1}: {user_input}\n")
        messages = run_agent(user_input)
        print_transcript(messages)
        print("FINAL:", final_text(messages))
        tools.dump_state()
        problems = CHECKS[i + 1]()
        failed += bool(problems)
        print("CHECK:", "PASS" if not problems else "FAIL - " + "; ".join(problems))
        slug = f"lab03-input{i + 1}{'-demo' if DEMO else ''}"
        report = write_trace_report(
            slug,
            f"Lab 3 · File Organizer · Input {i + 1}",
            user_input,
            list(RUN_STATS.records),
        )
        print(f"  HTML trace -> {report}  (http://127.0.0.1:8765/reports/{slug}.html)")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
