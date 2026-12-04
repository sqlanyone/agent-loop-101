"""Dual-provider Messages API client: Fireworks AI (open-weight models) or Anthropic (Claude).

Both providers speak the same Messages API shape through the official `anthropic` SDK:
  - Fireworks AI: base_url="https://api.fireworks.ai/inference" + FIREWORKS_API_KEY
  - Anthropic:    default base_url                              + ANTHROPIC_API_KEY

Owning the agent loop means `client.py` isolates the few provider-specific options and your loop
code stays unchanged across providers.
Run `uv run python -m agent_loop_101.doctor` (or `make doctor`) to check your setup.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

import anthropic
from dotenv import load_dotenv

ProviderName = Literal["fireworks", "anthropic"]

FIREWORKS_BASE_URL = "https://api.fireworks.ai/inference"

DEFAULT_MODELS: dict[ProviderName, tuple[str, str]] = {
    # (main_model, scout_model)
    "fireworks": (
        "accounts/fireworks/models/kimi-k3p1-pro",
        "accounts/fireworks/models/deepseek-v4p1-flash",
    ),
    "anthropic": (
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    ),
}

# Reference prices in USD per 1M tokens as of Dec 2026: (input, output).
# Used for educational cost comparisons in lessons and reports; check your provider dashboard for billing.
# Note: Anthropic Haiku 5.5 prices below are for prompts <= 100k tokens ($0.50 / $2.50 above 100k).
ESTIMATED_PRICES_PER_M: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "accounts/fireworks/models/kimi-k3p1-pro": (2.00, 10.00),
    "accounts/fireworks/models/deepseek-v4p1-flash": (0.30, 1.20),
    "accounts/fireworks/models/deepseek-v3p2": (0.56, 1.68),
    "accounts/fireworks/models/qwen3p8-max": (2.00, 6.00),
}

# Reference cache-read prices in USD per 1M tokens (Dec 2026). Other models fall back to 10% of input price.
CACHE_READ_PRICES_PER_M: dict[str, float] = {
    "claude-opus-5-5": 0.20,
    "claude-sonnet-5-5": 0.10,
    "claude-haiku-5-5": 0.01,
    "accounts/fireworks/models/kimi-k3p1-pro": 0.20,
    "accounts/fireworks/models/deepseek-v4p1-flash": 0.006,
    "accounts/fireworks/models/qwen3p8-max": 0.25,
}
CACHE_WRITE_MULTIPLIER = 1.25  # Anthropic 5-min TTL cache writes cost 1.25x input (Fireworks has no write fee)


@dataclass(frozen=True)
class TokenUsage:
    """The token counts of one model call.

    The API reports input in THREE separate fields. `usage.input_tokens` is only the part that
    was NOT read from or written to the prompt cache. To know how much the model really read,
    add all three: that sum is `context`.
    """

    uncached: int  # usage.input_tokens
    cache_read: int  # usage.cache_read_input_tokens
    cache_write: int  # usage.cache_creation_input_tokens
    output: int  # usage.output_tokens

    @property
    def context(self) -> int:
        """Every input token the model read on this call (the real context size)."""
        return self.uncached + self.cache_read + self.cache_write


def token_usage(usage: anthropic.types.Usage) -> TokenUsage:
    """Read the token counts from `response.usage`. Works for both providers."""
    return TokenUsage(
        uncached=usage.input_tokens,
        cache_read=usage.cache_read_input_tokens or 0,
        cache_write=usage.cache_creation_input_tokens or 0,
        output=usage.output_tokens,
    )


class MissingAPIKeyError(RuntimeError):
    """Raised when neither FIREWORKS_API_KEY nor ANTHROPIC_API_KEY is configured."""


@dataclass(frozen=True)
class ProviderConfig:
    provider: ProviderName
    api_key: str
    main_model: str
    scout_model: str
    base_url: str | None
    effort: str


def _find_env_file() -> Path | None:
    here = Path(__file__).resolve()
    for parent in (Path.cwd(), *here.parents):
        candidate = parent / ".env"
        if candidate.is_file():
            return candidate
    return None


def load_config(env: dict[str, str] | None = None) -> ProviderConfig:
    """Resolve provider, API key, and default models from environment / .env."""
    if env is None:
        env_file = _find_env_file()
        if env_file is not None:
            load_dotenv(env_file)
        source: dict[str, str] = dict(os.environ)
    else:
        source = env

    fw_key = source.get("FIREWORKS_API_KEY", "").strip()
    anth_key = source.get("ANTHROPIC_API_KEY", "").strip()
    explicit = source.get("LLM_PROVIDER", "").strip().lower()

    provider: ProviderName
    if explicit == "fireworks":
        provider = "fireworks"
    elif explicit == "anthropic":
        provider = "anthropic"
    elif explicit:
        raise ValueError(f"LLM_PROVIDER must be 'fireworks' or 'anthropic', got {explicit!r}")
    elif fw_key and anth_key:
        raise RuntimeError(
            "Both FIREWORKS_API_KEY and ANTHROPIC_API_KEY are set (check .env and your shell environment).\n"
            "Set LLM_PROVIDER=fireworks or LLM_PROVIDER=anthropic in .env so the right provider is billed."
        )
    elif fw_key:
        provider = "fireworks"
    elif anth_key:
        provider = "anthropic"
    else:
        raise MissingAPIKeyError(
            "No API key found. Copy .env.example to .env and set either:\n"
            "  FIREWORKS_API_KEY=...  (open-weight models on fireworks.ai)\n"
            "  ANTHROPIC_API_KEY=...  (Claude models on console.anthropic.com)"
        )

    api_key = fw_key if provider == "fireworks" else anth_key
    if not api_key:
        var = "FIREWORKS_API_KEY" if provider == "fireworks" else "ANTHROPIC_API_KEY"
        raise RuntimeError(f"LLM_PROVIDER={provider!r} is set, but {var} is empty in .env")

    default_main, default_scout = DEFAULT_MODELS[provider]
    main_model = source.get("MAIN_MODEL", "").strip() or default_main
    scout_model = source.get("SCOUT_MODEL", "").strip() or default_scout
    base_url = FIREWORKS_BASE_URL if provider == "fireworks" else None
    effort = source.get("ANTHROPIC_EFFORT", "").strip() or "low"

    return ProviderConfig(
        provider=provider,
        api_key=api_key,
        main_model=main_model,
        scout_model=scout_model,
        base_url=base_url,
        effort=effort,
    )


def make_client(config: ProviderConfig | None = None) -> tuple[anthropic.Anthropic, ProviderConfig]:
    """Build an Anthropic SDK client configured for Fireworks or Anthropic."""
    cfg = config or load_config()
    kwargs: dict[str, Any] = {"api_key": cfg.api_key, "max_retries": 5}
    if cfg.base_url:
        kwargs["base_url"] = cfg.base_url
    return anthropic.Anthropic(**kwargs), cfg


def create_message(
    client: anthropic.Anthropic,
    config: ProviderConfig,
    *,
    messages: list[dict[str, Any]],
    model: str | None = None,
    system: str | None = None,
    tools: list[dict[str, Any]] | None = None,
    max_tokens: int = 4096,
    effort: str | None = None,
    cache: bool = False,
    show_thinking: bool = False,
    output_schema: dict[str, Any] | None = None,
) -> anthropic.types.Message:
    """Send one Messages API request, guarding provider-specific options cleanly.

    Anthropic supports an effort level, `thinking`, and top-level `cache_control`.
    Fireworks speaks the same core Messages API (`model`, `system`, `tools`, `messages`)
    and caches repeated prefixes automatically on its servers.

    `output_schema` is a JSON schema for the reply (structured output, lesson 08). Both providers
    take it as `output_config.format` and return a text block that holds JSON in that shape.

    Both providers report cached input apart from `usage.input_tokens`. Use `token_usage()` to
    read all the counts.
    """
    kwargs: dict[str, Any] = {
        "model": model or config.main_model,
        "max_tokens": max_tokens,
        "messages": messages,
    }
    if system:
        kwargs["system"] = system
    if tools:
        kwargs["tools"] = tools

    output_config: dict[str, Any] = {}
    if config.provider == "anthropic":
        output_config["effort"] = effort or config.effort
        if show_thinking:
            kwargs["thinking"] = {"type": "adaptive", "display": "summarized"}
        if cache:
            kwargs["cache_control"] = {"type": "ephemeral"}
    if output_schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": output_schema}
    if output_config:
        kwargs["output_config"] = output_config

    return cast(anthropic.types.Message, client.messages.create(**kwargs))


def estimate_cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
) -> float:
    """Rough cost estimate in USD for educational comparisons.

    `input_tokens` is the UNCACHED input (`usage.input_tokens`). Pass the cache counts separately:
    they have their own prices.
    """
    p_in, p_out = ESTIMATED_PRICES_PER_M.get(model, (1.00, 4.00))
    p_cache_read = CACHE_READ_PRICES_PER_M.get(model, p_in * 0.10)
    return (
        input_tokens * p_in
        + cache_write_tokens * p_in * CACHE_WRITE_MULTIPLIER
        + cache_read_tokens * p_cache_read
        + output_tokens * p_out
    ) / 1_000_000


def usage_cost_usd(model: str, usage: TokenUsage) -> float:
    """Rough cost estimate in USD for one call's `TokenUsage`."""
    return estimate_cost_usd(model, usage.uncached, usage.output, usage.cache_read, usage.cache_write)


def _check_call(client: anthropic.Anthropic, cfg: ProviderConfig, model: str, label: str) -> bool:
    """Make one tiny live call. Pass only if the model finished (end_turn) and wrote text."""
    try:
        reply = create_message(
            client,
            cfg,
            model=model,
            messages=[{"role": "user", "content": "Reply with the single word: ready"}],
            # Reasoning models think before they answer, so give them room to finish.
            max_tokens=1024,
        )
    except Exception as exc:
        print(f"✗ {label}: live API call failed: {type(exc).__name__}: {exc}")
        return False

    text = "".join(b.text for b in reply.content if b.type == "text").strip()
    used = token_usage(reply.usage)
    summary = f"stop_reason={reply.stop_reason} · {used.context} in / {used.output} out · reply={text!r}"
    if reply.stop_reason != "end_turn" or not text:
        print(f"✗ {label}: {summary}")
        print("    The model did not finish with a text reply. Check the model name in .env.")
        return False
    print(f"✓ {label}: {summary}")
    return True


def doctor() -> int:
    """Check .env, provider configuration, and run one tiny live call on each configured model."""
    print("agent-loop-101 doctor")
    print("-" * 50)
    try:
        client, cfg = make_client()
    except Exception as exc:
        print(f"✗ Config: {exc}")
        return 1

    print(f"✓ Provider:    {cfg.provider}")
    print(f"✓ Main model:  {cfg.main_model}")
    print(f"✓ Scout model: {cfg.scout_model}")
    if cfg.base_url:
        print(f"✓ Endpoint:    {cfg.base_url}")

    main_ok = _check_call(client, cfg, cfg.main_model, "Main model call ")
    scout_ok = _check_call(client, cfg, cfg.scout_model, "Scout model call")
    if not (main_ok and scout_ok):
        print("\nSome checks failed. Fix the lines marked ✗, then run `make doctor` again.")
        return 1
    print("\nAll checks passed. Start with: uv run python lessons/01_one_call.py")
    return 0


if __name__ == "__main__":
    sys.exit(doctor())
