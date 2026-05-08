from __future__ import annotations

import sys

from .agent import run_agent
from .config import collect_session_config
from .tools import build_tool_registry


def main() -> int:
    tool_registry = build_tool_registry()

    try:
        config = collect_session_config(sorted(tool_registry))
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    print("\nSession configuration")
    print(f"  model: {config.model}")
    print(f"  base_url: {config.base_url}")
    print(f"  enabled_tools: {', '.join(config.enabled_tool_names)}")

    try:
        result = run_agent(config, tool_registry)
    except Exception as exc:  # pragma: no cover - CLI surface
        print(f"\nAgent execution failed: {exc}", file=sys.stderr)
        return 1

    print("\nTool activity")
    if result.tool_invocations:
        for invocation in result.tool_invocations:
            print(f"  tool: {invocation.name}")
            print(f"  args: {invocation.args}")
            print(f"  result: {invocation.result}")
    else:
        print("  No tools were used.")

    print("\nFinal answer")
    print(result.final_response)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
