"""CLI entry point for `make doctor` (`uv run python -m agent_loop_101.doctor`).

Kept separate from `agent_loop_101.client` (which `__init__.py` imports) so running
`python -m agent_loop_101.doctor` never emits a Python `RuntimeWarning`.
"""

from __future__ import annotations

import sys

from agent_loop_101.client import doctor

if __name__ == "__main__":
    sys.exit(doctor())
