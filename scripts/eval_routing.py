"""Measure routing accuracy against the configured real model.

    python -m scripts.eval_routing

Add every prompt that misroutes to tests/routing_cases.json, then rerun after prompt changes.
"""

import json
import sys
from pathlib import Path

from langchain_core.messages import HumanMessage

from app.config import load_settings
from app.graph import build_graph
from app.llm import build_llm_factory
from app.sandbox import DockerSandbox

CASES = Path(__file__).resolve().parent.parent / "tests" / "routing_cases.json"


def main() -> int:
    settings = load_settings()
    graph = build_graph(
        llm_factory=build_llm_factory(settings),
        sandbox=DockerSandbox(),
        max_fix_attempts=1,
    )
    cases = json.loads(CASES.read_text())
    wrong = 0
    for index, case in enumerate(cases):
        got = "?"
        # Stop right after the supervisor so no specialist work is done.
        for chunk in graph.stream(
            {"messages": [HumanMessage(content=case["prompt"])], "verify": False},
            {"configurable": {"thread_id": f"eval-{index}"}},
            stream_mode="updates",
        ):
            if "supervisor" in chunk:
                got = chunk["supervisor"].get("route", "?")
                break
        ok = got == case["route"] or got in case.get("or", [])
        wrong += not ok
        print(f"{'OK  ' if ok else 'FAIL'} {got:8} (want {case['route']:8}) {case['prompt'][:70]}")
    total = len(cases)
    print(f"\n{total - wrong}/{total} correct")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
