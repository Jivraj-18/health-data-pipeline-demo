"""Azure Function that adds live activity on a timer.

App settings, none of which need a redeploy:
    GENERATOR_ENABLED   true or false
    GENERATOR_SCHEDULE  when to run; "0 * * * * *" is every minute
    ROWS_PER_TICK       new visits each time
    BAD_ROWS            true adds one bad claim each time
    SQL_SERVER          the server to use
"""

import json
import logging
import os

import azure.functions as func
from azure.identity import ManagedIdentityCredential

app = func.FunctionApp()


def is_on(name):
    return os.environ.get(name, "false").strip().lower() == "true"


@app.timer_trigger(schedule="%GENERATOR_SCHEDULE%", arg_name="timer", run_on_startup=False)
def live_generator(timer: func.TimerRequest) -> None:
    if not is_on("GENERATOR_ENABLED"):
        logging.info("Generator tick: off, nothing changed")
        return

    from live import run_tick    # loaded only when needed, so "off" stays cheap
    summary = run_tick(os.environ["SQL_SERVER"], ManagedIdentityCredential(),
                       os.environ.get("ROWS_PER_TICK", "4"), is_on("BAD_ROWS"))
    logging.info("Generator tick: %s", json.dumps(summary))
