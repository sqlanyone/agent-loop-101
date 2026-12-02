# Lab 3: File-organiser agent over a simulated filesystem

## The world you are working in, in plain words

> The filesystem is simulated as an in-memory Python dict mapping POSIX paths (like
> `/Downloads/report.pdf`) to text contents — your real files are never touched. Images and
> installers are **binary** (reading them raises `ValueError`), and `move_file` never overwrites an
> existing destination (raises `FileExistsError`).

## Your task

Build `agent.py` exposing `run_agent(user_input: str) -> list`:
- `tools.list_files(directory="/", recursive=False)`
- `tools.read_file(path, max_chars=2000)`
- `tools.move_file(src, dst)` (`dst` must be a full file path; never overwrites)

Key engineering patterns to practice here:
1. **Batched tool calls:** Handle multiple `tool_use` blocks in one assistant reply and return all `tool_result`s in one user message.
2. **Stuck-loop detector:** If the model repeats a tool call `(name, canonical_args)` that already failed, block it and give the model one turn to stop and report.
3. **Fixing model slips in code:** If the model passes a directory as `dst`, normalize it in your wrapper instead of burning an extra turn.

## Run it

```bash
uv run python labs/03_file_organizer/run.py
uv run python labs/03_file_organizer/run.py 2
uv run python labs/03_file_organizer/run.py --demo
```
