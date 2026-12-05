"""Fast offline tests covering the catalog, dual-provider client config, lab worlds, and HTML tools.

Run: `make test` or `uv run pytest`
"""

from __future__ import annotations

import errno
import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import anthropic
import pytest

from agent_loop_101 import catalog
from agent_loop_101.client import (
    DEFAULT_MODELS,
    FIREWORKS_BASE_URL,
    MissingAPIKeyError,
    TokenUsage,
    create_message,
    estimate_cost_usd,
    load_config,
    token_usage,
    usage_cost_usd,
)
from agent_loop_101.explain_server import _LIBRARY_MARKER, _with_library_link, render_index, serve
from agent_loop_101.html_style import ARTIFACT_CSS, STYLE_CLOSE, STYLE_OPEN
from agent_loop_101.judge import judge_answer
from agent_loop_101.trace_html import TurnRecord, render_trace_html, report_link, write_trace_report

ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- Dual-provider config ----------------------------------------------------


def test_config_auto_selects_fireworks():
    cfg = load_config({"FIREWORKS_API_KEY": "fw-test-key"})
    assert cfg.provider == "fireworks"
    assert cfg.base_url == FIREWORKS_BASE_URL
    assert cfg.main_model == DEFAULT_MODELS["fireworks"][0]
    assert cfg.scout_model == DEFAULT_MODELS["fireworks"][1]


def test_config_auto_selects_anthropic():
    cfg = load_config({"ANTHROPIC_API_KEY": "sk-ant-test"})
    assert cfg.provider == "anthropic"
    assert cfg.base_url is None
    assert cfg.main_model == DEFAULT_MODELS["anthropic"][0]
    assert cfg.scout_model == DEFAULT_MODELS["anthropic"][1]


def test_config_explicit_provider_and_overrides():
    cfg = load_config(
        {
            "FIREWORKS_API_KEY": "fw-key",
            "ANTHROPIC_API_KEY": "ant-key",
            "LLM_PROVIDER": "fireworks",
            "MAIN_MODEL": "accounts/fireworks/models/deepseek-v3p2",
            "SCOUT_MODEL": "accounts/fireworks/models/deepseek-v4p1-flash",
        }
    )
    assert cfg.provider == "fireworks"
    assert cfg.main_model == "accounts/fireworks/models/deepseek-v3p2"
    assert cfg.scout_model == "accounts/fireworks/models/deepseek-v4p1-flash"


def test_config_errors_without_any_key():
    with pytest.raises(MissingAPIKeyError, match="FIREWORKS_API_KEY"):
        load_config({})


def test_config_errors_when_both_keys_without_explicit_provider():
    with pytest.raises(RuntimeError, match="LLM_PROVIDER") as exc_info:
        load_config({"FIREWORKS_API_KEY": "fw-key", "ANTHROPIC_API_KEY": "ant-key"})
    assert not isinstance(exc_info.value, MissingAPIKeyError)


def test_create_message_guards_provider_specific_kwargs():
    captured: list[dict[str, Any]] = []

    class _FakeMessages:
        def create(self, **kwargs: Any) -> Any:
            captured.append(kwargs)
            return SimpleNamespace(content=[], stop_reason="end_turn")

    fake_client: Any = SimpleNamespace(messages=_FakeMessages())
    fw_cfg = load_config({"FIREWORKS_API_KEY": "fw-key"})
    anth_cfg = load_config({"ANTHROPIC_API_KEY": "ant-key"})

    create_message(fake_client, fw_cfg, messages=[{"role": "user", "content": "hi"}], cache=True, show_thinking=True)
    create_message(fake_client, anth_cfg, messages=[{"role": "user", "content": "hi"}], cache=True, show_thinking=True)

    assert "output_config" not in captured[0]
    assert "thinking" not in captured[0]
    assert "cache_control" not in captured[0]
    assert captured[1]["output_config"] == {"effort": "low"}
    assert captured[1]["thinking"] == {"type": "adaptive", "display": "summarized"}
    assert captured[1]["cache_control"] == {"type": "ephemeral"}


def test_create_message_sends_an_output_schema_on_both_providers():
    captured: list[dict[str, Any]] = []

    class _FakeMessages:
        def create(self, **kwargs: Any) -> Any:
            captured.append(kwargs)
            return SimpleNamespace(content=[], stop_reason="end_turn")

    fake_client: Any = SimpleNamespace(messages=_FakeMessages())
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}
    for env in ({"FIREWORKS_API_KEY": "fw-key"}, {"ANTHROPIC_API_KEY": "ant-key"}):
        create_message(
            fake_client, load_config(env), messages=[{"role": "user", "content": "hi"}], output_schema=schema
        )

    wanted = {"type": "json_schema", "schema": schema}
    assert captured[0]["output_config"] == {"format": wanted}
    assert captured[1]["output_config"] == {"effort": "low", "format": wanted}


def test_judge_answer_uses_output_schema_and_handles_edge_cases():
    cfg = load_config({"FIREWORKS_API_KEY": "fw-key"})
    assert judge_answer(SimpleNamespace(), cfg, question="q", answer="   ", expectation="e").passed is False  # type: ignore[arg-type]

    captured: list[dict[str, Any]] = []

    def _client_returning(blocks: list[Any], stop_reason: str = "end_turn") -> Any:
        def _create(**kwargs: Any) -> Any:
            captured.append(kwargs)
            return SimpleNamespace(content=blocks, stop_reason=stop_reason)

        return SimpleNamespace(messages=SimpleNamespace(create=_create))

    bool_true = _client_returning([SimpleNamespace(type="text", text='{"passed": true, "reason": "ok"}')])
    verdict = judge_answer(bool_true, cfg, question="q", answer="a", expectation="e")
    assert verdict.passed is True and verdict.reason == "ok"
    assert "tools" not in captured[-1]
    assert captured[-1]["output_config"]["format"]["type"] == "json_schema"

    bool_false = _client_returning([SimpleNamespace(type="text", text='{"passed": false, "reason": "wrong"}')])
    verdict = judge_answer(bool_false, cfg, question="q", answer="a", expectation="e")
    assert verdict.passed is False and verdict.reason == "wrong"

    str_false = _client_returning([SimpleNamespace(type="text", text='{"passed": "false", "reason": "wrong"}')])
    assert judge_answer(str_false, cfg, question="q", answer="a", expectation="e").passed is False

    cut_off = _client_returning([SimpleNamespace(type="text", text='{"passed": true')], stop_reason="max_tokens")
    assert judge_answer(cut_off, cfg, question="q", answer="a", expectation="e").passed is False

    bad_json = _client_returning([SimpleNamespace(type="text", text="looks good")])
    assert judge_answer(bad_json, cfg, question="q", answer="a", expectation="e").passed is False

    empty_reply = _client_returning([])
    assert judge_answer(empty_reply, cfg, question="q", answer="a", expectation="e").passed is False


def test_estimate_cost_usd_positive():
    cost = estimate_cost_usd("claude-sonnet-5-5", 2000, 500, cache_read_tokens=1000)
    assert cost > 0


def test_token_usage_counts_every_input_field():
    # Shape seen live on Anthropic with caching on: almost nothing is "uncached".
    usage = anthropic.types.Usage(
        input_tokens=8, output_tokens=120, cache_read_input_tokens=2170, cache_creation_input_tokens=1404
    )
    used = token_usage(usage)
    assert used == TokenUsage(uncached=8, cache_read=2170, cache_write=1404, output=120)
    assert used.context == 8 + 2170 + 1404

    # Fields the provider leaves out (None) count as zero.
    assert token_usage(anthropic.types.Usage(input_tokens=50, output_tokens=5)).context == 50


def test_cost_includes_cache_writes_and_cache_read_prices():
    base = usage_cost_usd("claude-sonnet-5-5", TokenUsage(uncached=0, cache_read=0, cache_write=0, output=0))
    write = usage_cost_usd("claude-sonnet-5-5", TokenUsage(uncached=0, cache_read=0, cache_write=1_000_000, output=0))
    read = usage_cost_usd("claude-sonnet-5-5", TokenUsage(uncached=0, cache_read=1_000_000, cache_write=0, output=0))
    assert base == 0
    assert write == pytest.approx(2.00 * 1.25)  # writes cost ~1.25x the $2.00/M input price
    assert read == pytest.approx(0.10)  # Sonnet 5.5 cache reads: $0.10/M

    kimi = usage_cost_usd(
        "accounts/fireworks/models/kimi-k3p1-pro", TokenUsage(uncached=1_000_000, cache_read=0, cache_write=0, output=0)
    )
    ds_cache = usage_cost_usd(
        "accounts/fireworks/models/deepseek-v4p1-flash",
        TokenUsage(uncached=0, cache_read=1_000_000, cache_write=0, output=0),
    )
    assert kimi == pytest.approx(2.00)
    assert ds_cache == pytest.approx(0.006)


# --- Gotham College catalog --------------------------------------------------


def test_catalog_gpa_policy():
    res = catalog.calculate_gpa(
        [
            {"course": "CSC 111", "credits": 4, "grade": "A+"},
            {"course": "MTH 231", "credits": 3, "grade": "F"},
            {"course": "MTH 231", "credits": 3, "grade": "B"},
            {"course": "ENG 110", "credits": 3, "grade": "W"},
        ]
    )
    assert res["gpa"] == 3.57
    assert res["credits_counted"] == 7.0


def test_catalog_prereqs_and_conflicts():
    elig = catalog.check_prerequisites("CSC 311", ["CSC 111", "MTH 231"])
    assert elig["eligible"] is False
    assert elig["missing"] == ["CSC 211"]

    clash = catalog.find_schedule_conflicts(["CSC 212-01", "MTH 241-01"])
    assert clash["ok"] is False
    ok = catalog.find_schedule_conflicts(["CSC 211-02", "CSC 212-02", "MTH 241-01"])
    assert ok["ok"] is True


def test_catalog_unknown_course_and_syllabus_length():
    with pytest.raises(KeyError, match="search_courses"):
        catalog.get_course("CSC 999")
    for code in ("CSC 341", "CSC 344", "CSC 348"):
        assert code in catalog.COURSES
    syl = catalog.get_syllabus("CSC 348")
    assert "Docker" in syl and len(syl) > 3000


# --- Simulated lab worlds (Labs 1-4) -----------------------------------------


def test_lab1_ticket_tools():
    t = _load_module("lab1_tools", ROOT / "labs/01_ticket_triage/tools.py")
    t.reset()
    assert len(t.list_tickets(status="open")) == 5
    with pytest.raises(KeyError):
        t.get_ticket("T-999")
    with pytest.raises(ValueError):
        t.update_ticket("T-101", priority="P9")
    updated = t.update_ticket("T-103", priority="P0", team="auth")
    assert updated["priority"] == "P0" and updated["team"] == "auth"


def test_lab2_prospect_tools():
    t = _load_module("lab2_tools", ROOT / "labs/02_prospect_research/tools.py")
    t.reset()
    fintech = t.search_contacts(industry="fintech", stage="prospect", min_days_since_contact=60)
    assert len(fintech) == 3
    with pytest.raises(t.RateLimited):
        t.enrich_company("acme.example")
    # Second call succeeds (transient error)
    assert t.enrich_company("acme.example")["employees"] == 1200
    with pytest.raises(t.EnrichmentError):
        t.enrich_company("globex.example")
    with pytest.raises(ValueError):
        t.send_email("nobody@unknown.example", "hi", "body")


def test_lab3_filesystem_tools():
    t = _load_module("lab3_tools", ROOT / "labs/03_file_organizer/tools.py")
    t.reset()
    with pytest.raises(ValueError, match="binary"):
        t.read_file("/Downloads/IMG_2041.jpg")
    assert "INVOICE" in t.read_file("/Downloads/untitled.txt")
    with pytest.raises(FileExistsError):
        t.move_file("/Downloads/report.pdf", "/Archive/report.pdf")


def test_lab3_solution_move_file_normalizes_folder_without_trailing_slash(monkeypatch: pytest.MonkeyPatch):
    tools_mod = _load_module("lab3_tools_sol", ROOT / "labs/03_file_organizer/tools.py")
    tools_mod.reset()
    fake_common = ModuleType("common")
    fake_common.call_model = lambda *a, **k: None  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "tools", tools_mod)
    monkeypatch.setitem(sys.modules, "common", fake_common)
    sol = _load_module("lab3_sol", ROOT / "labs/03_file_organizer/solution.py")
    sol._move_file("/Downloads/IMG_2041.jpg", "/Downloads/Images")
    assert "/Downloads/Images/IMG_2041.jpg" in tools_mod.FS
    assert "/Downloads/Images" not in tools_mod.FS


def test_lab4_solution_refund_guard_blocks_partial_over_limit_and_non_duplicates(monkeypatch: pytest.MonkeyPatch):
    tools_mod = _load_module("lab4_tools_sol", ROOT / "labs/04_optimize_the_loop/tools.py")
    tools_mod.reset()
    fake_common = ModuleType("common")
    fake_common.call_model = lambda *a, **k: None  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "tools", tools_mod)
    monkeypatch.setitem(sys.modules, "common", fake_common)
    sol = _load_module("lab4_sol", ROOT / "labs/04_optimize_the_loop/solution.py")

    # ORD-1006 is a $480 duplicate: even a $199 partial refund must be blocked by order total.
    with pytest.raises(ValueError, match="BLOCKED"):
        sol.issue_refund_checked("ORD-1006", 199.0)
    # ORD-1003 is $145 but NOT a duplicate: must be blocked.
    with pytest.raises(ValueError, match="duplicate"):
        sol.issue_refund_checked("ORD-1003", 145.0)
    # ORD-1004 is a $145 duplicate: allowed.
    sol.issue_refund_checked("ORD-1004", 145.0)
    assert tools_mod.ORDERS["ORD-1004"]["refunded_usd"] == 145.0


def test_lab4_optimize_tools_and_solution_wrappers():
    t = _load_module("lab4_tools", ROOT / "labs/04_optimize_the_loop/tools.py")
    t.reset()
    ids = t.list_order_ids()
    assert len(ids) == 18
    raw = t.get_order_raw("ORD-1002")
    assert len(raw["warehouse_events"]) == 8  # bloated on purpose

    # Verify flagging and refund validation
    t.flag_priority("ORD-1002")
    assert t.ORDERS["ORD-1002"]["priority_shipping"] is True
    with pytest.raises(ValueError):
        t.flag_priority("ORD-1001")  # delivered, not delayed
    t.issue_refund("ORD-1004", 145.0)
    assert t.ORDERS["ORD-1004"]["refunded_usd"] == 145.0
    with pytest.raises(ValueError):
        t.issue_refund("ORD-1004", 145.0)  # already refunded


# --- HTML explainers & trace reports -----------------------------------------


def test_trace_html_and_explain_index(tmp_path: Path):
    turns = [
        TurnRecord(1, "advisor", "claude-sonnet-5-5", "tool_use", 1200, 120, 0, 1.1, ["find_orders"]),
        TurnRecord(2, "advisor", "claude-sonnet-5-5", "end_turn", 1450, 90, 950, 0.8, []),
    ]
    page = render_trace_html("Test Run", "Subtitle", turns, notes=["All good"])
    assert "Test Run" in page and "find_orders" in page and 'role="img"' in page

    out = write_trace_report("unit-test", "Test Run", "Subtitle", turns, root=tmp_path)
    assert out.is_file()

    index = render_index(ROOT / "docs/explainers", tmp_path / "_local/reports")
    assert "The Raw Agent Loop" in index
    assert "Optimizing Context and Turns" in index
    assert "Structured Output" in index
    assert "Test Run" in index


def test_trace_chart_shows_full_context_and_cache_reads():
    turn = TurnRecord(1, "advisor", "claude-sonnet-5-5", "end_turn", 155, 144, 893, cache_write_tokens=100)
    page = render_trace_html("Cached run", "One model call", [turn])
    bars = dict(re.findall(r'<rect class="(chart-bar|chart-cache)"[^>]*width="([\d.]+)%"', page))
    assert float(bars["chart-bar"]) > float(bars["chart-cache"])
    assert ">1,148</text>" in page
    assert ">893</text>" in page
    assert "No model calls recorded." in render_trace_html("Empty run", "", [])


def test_trace_html_singular_and_plural_error_badge():
    one = render_trace_html("One", "", [TurnRecord(1, "agent", "claude-sonnet-5-5", "tool_use", 100, 10, errors=1)])
    two = render_trace_html("Two", "", [TurnRecord(1, "agent", "claude-sonnet-5-5", "tool_use", 100, 10, errors=2)])
    assert ">1 tool error<" in one
    assert ">2 tool errors<" in two


def test_explain_server_injects_library_back_link():
    raw = (
        '<header class="topbar"><div class="shell">'
        '<span class="brand-mark" aria-hidden="true">↻</span> Agent Loop 101'
        "</div></header>"
    )
    served = _with_library_link(raw).decode("utf-8")
    assert 'href="/"' in served and "All explainers" in served


def test_explain_server_reports_blocked_localhost_with_offline_fallback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    def _raise_denied(*_args: Any, **_kwargs: Any) -> Any:
        raise PermissionError(errno.EPERM, "Operation not permitted")

    monkeypatch.setattr("agent_loop_101.explain_server.HTTPServer", _raise_denied)
    assert serve() == 1
    out = capsys.readouterr().out
    assert "already" not in out
    assert "standalone offline HTML" in out and "index.html" in out


def test_explain_server_does_not_start_twice_for_the_same_repo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    def _raise_in_use(*_args: Any, **_kwargs: Any) -> Any:
        raise OSError(errno.EADDRINUSE, "Address already in use")

    monkeypatch.setattr("agent_loop_101.explain_server.HTTPServer", _raise_in_use)
    monkeypatch.setattr("agent_loop_101.explain_server._serves_this_library", lambda _host, _port: True)
    assert serve() == 0
    assert "already running at http://127.0.0.1:8765" in capsys.readouterr().out


def test_explain_server_moves_to_the_next_port_when_another_program_holds_it(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    class _FakeServer:
        def serve_forever(self) -> None:
            raise KeyboardInterrupt

    asked: list[int] = []

    def _first_port_taken(address: tuple[str, int], _handler: Any) -> Any:
        asked.append(address[1])
        if address[1] == 8765:
            raise OSError(errno.EADDRINUSE, "Address already in use")
        return _FakeServer()

    monkeypatch.setattr("agent_loop_101.explain_server.HTTPServer", _first_port_taken)
    monkeypatch.setattr("agent_loop_101.explain_server._serves_this_library", lambda _host, _port: False)
    assert serve() == 0
    out = capsys.readouterr().out
    assert asked == [8765, 8766]
    assert "Port 8765 is already in use by another program" in out
    assert "Serving explainers at http://127.0.0.1:8766" in out


def test_explain_server_gives_up_after_its_port_range(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    def _raise_in_use(*_args: Any, **_kwargs: Any) -> Any:
        raise OSError(errno.EADDRINUSE, "Address already in use")

    monkeypatch.setattr("agent_loop_101.explain_server.HTTPServer", _raise_in_use)
    monkeypatch.setattr("agent_loop_101.explain_server._serves_this_library", lambda _host, _port: False)
    assert serve(tries=3) == 1
    out = capsys.readouterr().out
    assert "No free port from 8765 to 8767" in out and "standalone offline HTML" in out


def test_report_link_opens_from_disk_without_a_server(tmp_path: Path):
    turns = [TurnRecord(1, "advisor", "claude-sonnet-5-5", "end_turn", 100, 10)]
    out = write_trace_report("link-test", "Link", "", turns, root=tmp_path)
    link = report_link(out)
    assert link.startswith("file://") and "link-test.html" in link
    assert "8765" not in link


def test_library_page_carries_the_marker_that_identifies_this_repo(tmp_path: Path):
    assert _LIBRARY_MARKER in render_index(ROOT / "docs/explainers", tmp_path)


@pytest.mark.release  # fails on purpose once a learner starts an exercise; run by `make check-release`
def test_exercise_stubs_match_working_copies():
    for stub in (ROOT / "exercises/.stubs").glob("ex*.py"):
        working = ROOT / "exercises" / stub.name
        assert working.read_text(encoding="utf-8") == stub.read_text(encoding="utf-8")


def test_html_explainers_are_offline_and_accessible():
    explainers = list((ROOT / "docs/explainers").glob("*.html"))
    assert len(explainers) >= 3
    for page in explainers:
        text = page.read_text(encoding="utf-8")
        assert "http://" not in text and "https://" not in text, f"external URL in {page.name}"
        assert 'role="img"' in text, f"missing SVG aria role in {page.name}"
        assert "<title>" in text and 'name="description"' in text
        assert STYLE_OPEN + ARTIFACT_CSS + STYLE_CLOSE in text, f"inline styles out of date in {page.name}"

    index_page = ROOT / "docs/index.html"
    assert index_page.is_file()
    index_text = index_page.read_text(encoding="utf-8")
    assert "http://" not in index_text and "https://" not in index_text
    assert "<title>" in index_text and 'name="description"' in index_text
    assert STYLE_OPEN + ARTIFACT_CSS + STYLE_CLOSE in index_text
    assert "./explainers/01-the-agent-loop.html" in index_text
    assert "./explainers/02-context-and-turns.html" in index_text
    assert "./explainers/03-structured-output.html" in index_text
