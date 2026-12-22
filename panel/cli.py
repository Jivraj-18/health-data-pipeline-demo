"""Prepare the demo from a terminal, exactly as the panel does.

    python panel/cli.py prepare [--keep-live-data]
    python panel/cli.py check
"""

import sys

import stages
from core import explain
from server import Job


class PrintingJob(Job):
    def step(self, text):
        print(f"  {text}", flush=True)
        return super().step(text)


def main():
    actions = {"prepare": lambda job: stages.prepare(job, "--keep-live-data" not in sys.argv),
               "check": stages.readiness_job}
    if len(sys.argv) < 2 or sys.argv[1] not in actions:
        raise SystemExit("Usage: python panel/cli.py prepare|check")
    try:
        print(actions[sys.argv[1]](PrintingJob(sys.argv[1], sys.argv[1])))
    except Exception as error:
        problem = explain(error)
        raise SystemExit(f"{problem.message} {problem.fix}\n{problem.detail or ''}")
    for item in stages.store.get("checklist")["items"]:
        print(f"  [{'ok' if item['ok'] else 'NO'}] {item['text']}" + (f": {item['fix']}" if item["fix"] else ""))


if __name__ == "__main__":
    main()
