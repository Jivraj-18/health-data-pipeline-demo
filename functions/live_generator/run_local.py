"""Run one generator tick from your own computer, signed in with az login.

    python functions/live_generator/run_local.py [--rows 4] [--bad-rows]

It changes the real source databases, exactly as the Azure Function does.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from azure.identity import AzureCliCredential

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))      # for generate_history

from live import run_tick                      # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Run one generator tick.")
    parser.add_argument("--rows", type=int, default=4)
    parser.add_argument("--bad-rows", action="store_true")
    args = parser.parse_args()
    notes = (ROOT / "local" / "environment.md").read_text(encoding="utf-8")
    server = re.search(r"[\w-]+\.database\.windows\.net", notes).group()
    print(json.dumps(run_tick(server, AzureCliCredential(process_timeout=60), args.rows, args.bad_rows)))


if __name__ == "__main__":
    main()
