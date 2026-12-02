"""Reference solution: file-organizer agent with stuck-loop detector and path normalization."""

import json
import posixpath
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import tools
from common import call_model

TOOLS = [
    {
        "name": "list_files",
        "description": (
            "List entries under a directory. Use recursive=true to list every file under the tree "
            "in one call. Paths are absolute, e.g. '/Downloads'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "directory": {"type": "string"},
                "recursive": {"type": "boolean"},
            },
            "required": ["directory"],
        },
    },
    {
        "name": "read_file",
        "description": (
            "Return the text content of ONE file. Only for text-like files (.txt, .md, .pdf). "
            "Images (.jpg) and installers (.dmg) are binary and will error — classify by extension."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "move_file",
        "description": (
            "Move or rename one file. `dst` should be the full destination file path. "
            "Parent folders are created automatically. Never overwrites. You may batch several moves."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "src": {"type": "string"},
                "dst": {"type": "string"},
            },
            "required": ["src", "dst"],
        },
    },
]


def _move_file(src, dst):
    clean_dst = dst.rstrip("/")
    looks_like_dir = (
        dst.endswith("/")
        or any(p.startswith(clean_dst + "/") for p in tools.FS)
        or "." not in posixpath.basename(clean_dst)
    )
    if looks_like_dir:
        dst = posixpath.join(clean_dst, posixpath.basename(src))
    return tools.move_file(src, dst)


TOOL_FUNCS = {
    "list_files": tools.list_files,
    "read_file": tools.read_file,
    "move_file": _move_file,
}

CALL_COUNTS = {}


def execute_tool(name, args):
    CALL_COUNTS[name] = CALL_COUNTS.get(name, 0) + 1
    func = TOOL_FUNCS.get(name)
    if func is None:
        return f"Unknown tool: {name}", True
    try:
        return json.dumps(func(**args)), False
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}", True


SYSTEM = """You are a careful file-organizing assistant operating on a simulated filesystem.

Approach:
- Start with one list_files call. Plan all moves, then batch move_file calls in one turn.
- Classify by extension; only read text files when contents matter, never binaries (.jpg, .dmg).
- Moves never overwrite. If a destination already exists, do NOT retry the same move; report the conflict.
- Never delete anything or move files outside the request."""

MAX_TURNS = 15


def run_agent(user_input):
    CALL_COUNTS.clear()
    messages = agent_loop([{"role": "user", "content": user_input}])
    print(f"  Tool calls this run: {CALL_COUNTS}")
    return messages


def agent_loop(messages):
    failed_calls = set()
    stuck = False

    for _turn in range(1, MAX_TURNS + 1):
        response = call_model(messages, tools=TOOLS, system=SYSTEM)
        if response.stop_reason not in ("tool_use", "end_turn"):
            print(f"stopped: {response.stop_reason}")
            return messages
        if stuck and response.stop_reason == "tool_use":
            print("stopped: stuck (the model repeated a call that had already failed)")
            return messages
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason == "end_turn":
            return messages

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            key = (block.name, json.dumps(block.input, sort_keys=True))
            if key in failed_calls:
                stuck = True
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "is_error": True,
                        "content": (
                            "You already made this exact call and it failed. Blocked by harness. "
                            "Stop and report to the user."
                        ),
                    }
                )
                continue
            content, is_error = execute_tool(block.name, block.input)
            result = {"type": "tool_result", "tool_use_id": block.id, "content": content}
            if is_error:
                result["is_error"] = True
                failed_calls.add(key)
            tool_results.append(result)

        messages.append({"role": "user", "content": tool_results})

    print("stopped: MAX_TURNS reached")
    return messages
