# Production Patterns, Trade-offs & Sources

The patterns in this repository are common building blocks for tool-using agents — not a universal
blueprint. Every pattern carries real trade-offs, and many tasks are better solved with a fixed
workflow (plain code + one or two model calls) than an agent loop.

Below is how each idea in this repo connects to production engineering, when **not** to use it, and
primary sources worth reading next.

---

## 1. Tools as a narrow, filtered boundary

Models cannot read internal databases, tickets, CRMs, or order tables directly. Each integration
becomes a tool, and the model sees **only** what your tool returns — which is why filtering and
pruning payloads in Python (Lab 4) has an outsized effect on accuracy and context size.

- **Trade-off:** Coarse, pre-filtered tools cut turns and tokens, but narrow what the model can
  explore on unexpected queries. Start with a few well-named tools and widen them only when real
  transcripts show the model getting stuck.
- **Primary sources:**
  - Anthropic Engineering — [Writing effective tools for agents — with agents](https://www.anthropic.com/engineering/writing-tools-for-agents) (Sep 2025)
  - Claude Platform Docs — [Tool use overview](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview)

## 2. Prompt steers; code guarantees

Reading data is low-risk; writing (sending emails, issuing refunds, escalating incidents) is not.
Prompt instructions reduce mistakes, but they are never a hard security boundary — especially when
tool outputs contain untrusted text.

- Lab 1 caps P0 escalations in `execute_tool` so prompt injection in ticket `T-105` cannot abuse
  `update_ticket`.
- Lab 2 intercepts `send_email` in the loop with a human approval gate before execution.
- Lab 4 enforces the `$200` auto-refund ceiling in Python regardless of what the model requests.
- **Trade-off:** Approval gates add latency and human toil, and hard caps can block legitimate
  edge cases. Reserve strict gates for irreversible or high-impact writes.
- **Primary sources:**
  - OWASP — [Top 10 for LLM Applications (2026)](https://genai.owasp.org/llm-top-10/) (`LLM01` Prompt Injection, `LLM03` Excessive Agency, `LLM06` Unbounded Consumption)
  - OWASP — [Top 10 for Agentic Applications (2026)](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/) (`ASI01` Agent Goal Hijack, `ASI02` Tool Misuse)
  - Simon Willison — [The lethal trifecta for AI agents](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/) (Jun 2025)

## 3. Managing context size, turns, and caching

Because the Messages API is stateless, every turn resends the prior conversation — so **cumulative
input tokens across an $N$-turn run grow roughly quadratically with $N$**. Prompt caching cuts the
dollar cost of repeated prefixes, but cached tokens still fill the context window the model reads.

Four levers explored in this repo:
1. **Coarse-grained, filtered tools** (Lab 4) instead of chatty `list` + `get_one` loops.
2. **Payload pruning** (Lab 4) — strip logs, hashes, and unused fields before returning tool output.
3. **Sub-agent isolation** (Lesson 05, `ex04`) — push heavy reading onto a separate conversation so
   raw documents never enter the main transcript.
4. **Static prefixes, compaction & durable notes** (Lessons 04–06, Lab 3) — keep system prompts and
   tool definitions stable so prompt caches hit, and store must-not-lose facts in structured notes
   rather than prose summaries alone.

- **Trade-off:** Sub-agents add latency and risk dropping nuance across the handoff boundary (see
  Cognition's counterpoint below); aggressive pruning or compaction can hide context a later turn
  actually needed.
- **Primary sources:**
  - Anthropic Engineering — [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) (Sep 2025) and [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) (Jun 2025)
  - Manus — [Context Engineering for AI Agents: Lessons from Building Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus) (Jul 2025)
  - Cognition — [Don't Build Multi-Agents](https://cognition.ai/blog/dont-build-multi-agents) (Jun 2025)
  - Birgitta Böckeler (martinfowler.com) — [Context Engineering for Coding Agents](https://martinfowler.com/articles/exploring-gen-ai/context-engineering-coding-agents.html) (Feb 2026)
  - Claude Platform Docs — [Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) · Fireworks Docs — [Prompt caching](https://docs.fireworks.ai/guides/prompt-caching)

## 4. Evaluating changes with code + judges

"It worked once on my laptop" is one sample of a stochastic system. Repeatable evals
([`lessons/07_eval_it.py`](../lessons/07_eval_it.py)) separate what code can check deterministically
(**tool trajectories and final state**) from what needs meaning-based grading (**an LLM judge**),
while tracking **turns and cost per completed task**.

- **Trade-off:** LLM judges have their own biases and error rates — treat them as a fast signal,
  spot-check failures yourself, and calibrate against human-reviewed examples before trusting high
  stakes.
- **Primary sources:**
  - Anthropic Engineering — [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) (Jan 2026)
  - Hamel Husain — [Using LLM-as-a-Judge For Evaluation](https://hamel.dev/blog/posts/llm-judge/)
  - Eugene Yan — [Evaluating the Effectiveness of LLM-Evaluators](https://eugeneyan.com/writing/llm-evaluators/)
  - OpenAI — [Evaluation Best Practices](https://platform.openai.com/docs/guides/evaluation-best-practices)

## 5. Structured output when code reads the answer

Most model output in production is read by a program, not a person: a row for a database, a queue
name for a router, a pass or fail for a check. [`lessons/08_structured_output.py`](../lessons/08_structured_output.py)
sends a JSON schema with the request, so the reply arrives in a fixed shape, and then checks the
values in code. A tool call is the same idea: the model fills in a schema you wrote.

- The schema guarantees the **shape**. It does not guarantee the values are **true**: in Lesson 08 a
  required `grade` field makes the model write a grade that the email never states. Allow `null`
  where the input may not contain the answer.
- A reply cut off by `max_tokens`, or declined, is not complete JSON. Check `stop_reason` before
  parsing.
- **Trade-off:** A schema removes parsing code and "reply in JSON only" prompts, but it can hide
  mistakes behind a valid shape, and each provider supports a different subset of JSON Schema.
  Some reject number limits such as `minimum`; others enforce them, which forces a legal value in
  the same way a required field does. Keep value rules in code, where a wrong value can be
  rejected, and keep prose for replies that a person reads.
- **Primary sources:**
  - Claude Platform Docs — [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
  - Fireworks Docs — [Structured outputs](https://docs.fireworks.ai/structured-responses/structured-response-formatting)
  - OpenAI — [Structured outputs guide](https://platform.openai.com/docs/guides/structured-outputs)
  - JSON Schema — [Understanding JSON Schema](https://json-schema.org/understanding-json-schema/)

## 6. Raw loops vs. frameworks, SDKs, and MCP

Many production apps wrap this loop in an agent SDK, a workflow/graph framework, or connect tools
over the [Model Context Protocol (MCP)](https://modelcontextprotocol.io/). Those layers add real
capabilities (transport, auth, retries, state persistence) — and their own failure modes — on top
of the loop. Knowing how the raw loop behaves means you can read the underlying transcript, spot
protocol or context bugs quickly, and decide when a simpler fixed workflow beats an agent.

- **Primary sources:**
  - Anthropic — [Building effective agents](https://www.anthropic.com/research/building-effective-agents) (Dec 2024) and [Building agents with the Claude Agent SDK](https://www.anthropic.com/engineering/building-agents-with-the-claude-agent-sdk) (Sep 2025)
  - OpenAI — [A practical guide to building agents](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf) (Apr 2025)
  - Chip Huyen — [Agents](https://huyenchip.com/2025/01/07/agents.html) (Jan 2025)
  - Fireworks AI — [Anthropic Messages API compatibility](https://docs.fireworks.ai/tools-sdks/anthropic-compatibility)
