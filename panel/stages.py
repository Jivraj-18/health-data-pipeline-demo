"""What each stage reads from the real systems, and what each button does.

READ functions never change anything. ACTION functions take a Job and report
progress through it.
"""

import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from core import (ROOT, Problem, adf, explain, factory_path, generator_state, group_path, landing_files, now,
                  parse_time, run_script, runs_since, setting, snowflake, snowflake_token_expiry, sql, stamp, store,
                  trigger_state, _known, credential)

TABLES = [("hospital", "hospitals"), ("hospital", "patients"), ("hospital", "visits"),
          ("insurance", "plans"), ("insurance", "members"), ("insurance", "claims")]
PIPES = ["PIPE_HOSPITALS", "PIPE_PATIENTS", "PIPE_VISITS", "PIPE_PLANS", "PIPE_MEMBERS", "PIPE_CLAIMS", "PIPE_COUNTS"]
BRONZE = "HEALTH_DEMO.BRONZE"
SILVER = "HEALTH_DEMO.SILVER"
GOLD = "HEALTH_DEMO.GOLD"


def bronze(system, table):
    return f"{BRONZE}.{system.upper()}_{table.upper()}"


def seed_counts():
    """How many rows the original made-up data has, counted from the seed files."""
    if "seed" not in _known:
        counts = {}
        for system, table in TABLES:
            with open(ROOT / "seed" / system / f"{table}.csv", encoding="utf-8") as file:
                counts[f"{system}.{table}"] = sum(1 for _ in file) - 1
        _known["seed"] = counts
    return _known["seed"]


# --- READ --------------------------------------------------------------------

def read_sources():
    """Stage 1: row counts, sample rows, and whether live activity has changed anything."""
    def one(system, person, key):
        tables = [t for s, t in TABLES if s == system]
        counts = " UNION ALL ".join(f"SELECT '{t}' AS name, COUNT(*) AS n, MAX(updated_at) AS latest "
                                    f"FROM {system}.{t}" for t in tables)
        first = "Katherine" if system == "hospital" else "Kathy"
        sample = (f"SELECT TOP 4 {key} AS code, first_name, last_name, birth_date, zip_code FROM {system}.{person} "
                  f"ORDER BY CASE WHEN last_name = 'Jones' AND first_name = '{first}' AND zip_code = '00001' "
                  f"THEN 0 ELSE 1 END, {key}")
        rows, people = sql(f"{system}_db", [counts, sample])
        return {"system": system, "tables": [{"table": r["name"], "rows": r["n"]} for r in rows],
                "latest": max(r["latest"] for r in rows),
                "sample": [{**p, "birth_date": str(p["birth_date"])} for p in people]}

    with ThreadPoolExecutor(2) as pool:
        both = list(pool.map(lambda a: one(*a), [("hospital", "patients", "patient_id"),
                                                 ("insurance", "members", "member_id")]))
    counts = {f"{b['system']}.{t['table']}": t["rows"] for b in both for t in b["tables"]}
    latest = max(b.pop("latest") for b in both)
    return {"databases": both, "original": counts == seed_counts() and latest < datetime(2026, 12, 22)}


def read_copy():
    """Stage 2: the latest full copy started since the demo was prepared."""
    prepared = parse_time(store.get("prepared_at"))
    if not prepared:
        return {"run": None}
    runs = [r for r in runs_since(prepared, ["pl_full_copy"]) if parse_time(r["runStart"]) >= prepared]
    return {"run": describe_run(runs[0]) if runs else None}


def describe_run(run):
    window = {"lastUpdatedAfter": stamp(parse_time(run["runStart"]) - timedelta(hours=1)),
              "lastUpdatedBefore": "2099-01-01T00:00:00Z"}
    steps = adf("POST", f"pipelineruns/{run['runId']}/queryActivityruns", window)["value"]
    tables = []
    for system, table in TABLES:
        name = f"{system}.{table}"
        mine = {s["activityName"]: s for s in steps if (s.get("userProperties") or {}).get("table") == name}
        rows, count = mine.get("Copy all rows"), mine.get("Copy row count")
        status = "Waiting"
        if rows:
            status = rows["status"]
            if status == "Succeeded":
                status = "Saving the count" if not count or count["status"] in ("Queued", "InProgress") else count["status"]
        tables.append({"table": name, "status": {"InProgress": "Copying", "Queued": "Queued",
                                                 "Succeeded": "Done"}.get(status, status),
                       "rows": ((rows or {}).get("output") or {}).get("rowsCopied"),
                       "seconds": round((rows.get("durationInMs") or 0) / 1000) if rows else None})
    return {"id": run["runId"], "status": run["status"], "start": stamp(parse_time(run["runStart"])),
            "seconds": round((run.get("durationInMs") or 0) / 1000), "message": run.get("message") or "", "tables": tables}


def read_files():
    """Stage 3: what is in the landing container."""
    files = sorted(landing_files(), key=lambda f: (f["name"].startswith("_counts"), f["name"]))
    return {"files": files, "bytes": sum(f["bytes"] for f in files)}


def automation():
    """Whether the pipes and the silver task are running or paused."""
    columns = ", ".join(f"SYSTEM$PIPE_STATUS('{BRONZE}.{p}') AS p{i}" for i, p in enumerate(PIPES))
    pipes = [json.loads(v) for v in snowflake.query(f"SELECT {columns}")[0].values()]
    task = snowflake.query(f"SHOW TASKS LIKE 'REBUILD_WHEN_NEW' IN SCHEMA {SILVER}")
    return {"pipes_running": sum(p.get("executionState") == "RUNNING" for p in pipes),
            "pipes_paused": sum(p.get("executionState") == "PAUSED" for p in pipes),
            "pending": sum(p.get("pendingFileCount") or 0 for p in pipes)
            + max(p.get("numOutstandingMessagesOnChannel") or 0 for p in pipes),
            "task_on": bool(task) and task[0]["state"] == "started"}


def repeated_files():
    """Bronze files loaded more than once. Each load of a file has its own time."""
    union = " UNION ALL ".join(f"SELECT '{s}.{t}' AS t, _source_file AS f, _loaded_at AS l FROM {bronze(s, t)}"
                               for s, t in TABLES)
    rows = snowflake.query(f"SELECT t, f FROM ({union}) GROUP BY t, f HAVING COUNT(DISTINCT l) > 1")
    return [r["f"] for r in rows]


def read_snowflake():
    """Stages 4, 5 and 6, plus the state of the automation."""
    with snowflake._lock:
        full = {r["table_name"]: r for r in snowflake.query(
            f"SELECT table_name, row_count, _source_file FROM {BRONZE}.SOURCE_ROW_COUNTS "
            "QUALIFY ROW_NUMBER() OVER (PARTITION BY table_name ORDER BY counted_at DESC) = 1")}
        union = " UNION ALL ".join(f"SELECT '{s}.{t}' AS t, _source_file AS f, COUNT(*) AS n FROM {bronze(s, t)} "
                                   "GROUP BY 2" for s, t in TABLES)
        files = snowflake.query(union)
        load = []
        for system, table in TABLES:
            name = f"{system}.{table}"
            source = full.get(name)
            file = source["_source_file"].replace("_counts/", "") if source else None
            load.append({"table": name, "source": source["row_count"] if source else None,
                         "loaded": sum(f["n"] for f in files if f["t"] == name and f["f"] == file),
                         "total": sum(f["n"] for f in files if f["t"] == name)})
        loaded = [f["f"] for f in files] + [r["_source_file"] for r in full.values()]

        silver = snowflake.query(f"""SELECT
            (SELECT COUNT(*) FROM {SILVER}.CLAIMS) AS claims,
            (SELECT COUNT(*) FROM {SILVER}.VISITS) AS visits,
            (SELECT COALESCE(BOOLAND_AGG(balanced), FALSE) FROM {SILVER}.BALANCE_CHECK) AS balanced,
            (SELECT COUNT_IF(match_type = 'exact') FROM {SILVER}.PERSON_MATCH) AS exact,
            (SELECT COUNT_IF(match_type = 'reviewed') FROM {SILVER}.PERSON_MATCH) AS reviewed,
            (SELECT COUNT_IF(status = 'pending') FROM {SILVER}.MATCH_SUGGESTIONS) AS pending,
            (SELECT COUNT_IF(status = 'matched') FROM {SILVER}.CLAIM_VISITS) AS linked,
            (SELECT COUNT_IF(status = 'person pending review') FROM {SILVER}.CLAIM_VISITS) AS waiting,
            (SELECT COUNT(*) FROM HEALTH_DEMO.REVIEW.MATCH_DECISIONS) AS decisions""")[0]
        silver = {k: v or 0 for k, v in silver.items()}
        silver["rejected"] = snowflake.query(
            f"SELECT table_name, reason, COUNT(*) AS n FROM {SILVER}.REJECTED_ROWS GROUP BY 1, 2 ORDER BY 1, 2")

        headline = snowflake.query(
            f"SELECT stays, total_paid, average_paid, denial_rate, average_nights, awaiting_payment_stays "
            f"FROM {GOLD}.COST_BY_REASON WHERE visit_type = 'Inpatient' AND visit_reason = 'Pneumonia'")
        more = snowflake.query(f"SELECT possible_stays FROM {GOLD}.AWAITING_REVIEW "
                               "WHERE visit_type = 'Inpatient' AND visit_reason = 'Pneumonia'")
        as_of = snowflake.query(f"SELECT loaded_at_utc FROM {GOLD}.DATA_AS_OF")[0]["loaded_at_utc"]
        gold = {"headline": {k: float(v) if v is not None else None for k, v in headline[0].items()} if headline else None,
                "may_be_added": more[0]["possible_stays"] if more else 0,
                "as_of": stamp(as_of.replace(tzinfo=timezone.utc)) if as_of else None}
        return {"load": load, "loaded_files": loaded, "silver": silver, "gold": gold, "automation": automation()}


def read_live():
    generator, trigger = generator_state(), trigger_state()
    return {"generator": generator, "trigger": trigger, "on": generator["on"] or trigger["on"]}


READERS = {"sources": read_sources, "copy": read_copy, "files": read_files, "snowflake": read_snowflake,
           "live": read_live}


class Facts:
    """The latest reading of each system, and any error from trying."""

    def __init__(self):
        self._facts, self._lock = {}, threading.Lock()

    def refresh(self, *names):
        names = names or tuple(READERS)

        def read(name):
            for attempt in (1, 2):
                try:
                    return self.put(name, {"ok": True, "data": READERS[name](), "time": stamp()})
                except Exception as error:
                    problem, old = explain(error), self.get(name)
                    if attempt == 1 and "internet connection" in problem.message:
                        time.sleep(3)
                        continue
                    return self.put(name, {"ok": False, "error": problem.as_dict(),
                                           "data": old["data"] if old else None, "time": stamp()})

        with ThreadPoolExecutor(len(names)) as pool:
            list(pool.map(read, names))

    def put(self, name, fact):
        with self._lock:
            self._facts[name] = fact

    def get(self, name):
        with self._lock:
            return self._facts.get(name)

    def data(self, name):
        fact = self.get(name)
        return fact["data"] if fact else None

    def everything(self):
        with self._lock:
            return dict(self._facts)


facts = Facts()


# --- Where the demo is up to -------------------------------------------------

def progress():
    """The real state of each stage, worked out from what was read."""
    copy, files, snow = facts.data("copy"), facts.data("files"), facts.data("snowflake")
    run = (copy or {}).get("run")
    copied = bool(run and run["status"] == "Succeeded")
    names = {f["name"] for f in (files or {}).get("files", [])}
    loaded = set((snow or {}).get("loaded_files", []))
    waiting = sorted(names - loaded)
    live = facts.data("live") or {}
    live_active = bool(live and (live["on"] or live["generator"]["enabled"] or live["trigger"]["started"]))
    # In live mode files keep arriving, which doesn't undo a finished stage
    in_bronze = bool(snow and all(t["total"] for t in snow["load"]))
    all_loaded = bool(copied and names and snow and (not waiting or (live_active and in_bronze)))
    built = bool(all_loaded and snow["silver"]["claims"])
    return {"live_active": live_active, "prepared": bool(store.get("prepared_at")), "copying": bool(run and run["status"] in ("InProgress", "Queued")),
            "copied": copied, "waiting_files": waiting, "loaded": all_loaded, "built": built}


def statuses(job_kind):
    """Status and button for each stage. Buttons only work in order."""
    p = progress()
    sources = facts.data("sources")

    def stage(number, done, ready=False, kind=None, again=False):
        running = kind is not None and job_kind == kind
        return {"stage": number, "status": "running" if running else "done" if done else "waiting",
                "enabled": bool(ready and not job_kind and (again or not done))}

    # Copy and Load are for step mode. Load would pause the loaders live mode needs.
    steps_allowed = not p["live_active"]
    copy = stage(2, p["copied"], p["prepared"] and not p["copying"] and steps_allowed, "copy")
    if p["copying"]:
        copy["status"] = "running"
    return [stage(1, bool(sources)), copy, stage(3, p["copied"] and bool(facts.data("files")["files"] if facts.data("files") else 0)),
            stage(4, p["loaded"], p["copied"] and steps_allowed, "load"),
            stage(5, p["built"], p["loaded"], "build", again=True),
            stage(6, p["built"])]


# --- ACTIONS -----------------------------------------------------------------

def each_pipe(change):
    """Do the same to every pipe, in one trip to Snowflake."""
    lines = " ".join(f"ALTER PIPE {BRONZE}.{pipe} {change};" for pipe in PIPES)
    snowflake.query(f"EXECUTE IMMEDIATE $$ BEGIN {lines} END; $$")


def set_pipes(paused):
    each_pipe(f"SET PIPE_EXECUTION_PAUSED = {str(paused).upper()}")


def loaded_files():
    """The name of every file in bronze."""
    names = [bronze(s, t) for s, t in TABLES] + [f"{BRONZE}.SOURCE_ROW_COUNTS"]
    return {r["f"] for r in snowflake.query(" UNION ".join(f"SELECT _source_file AS f FROM {n}" for n in names))}


def set_task(on):
    snowflake.query(f"ALTER TASK {SILVER}.REBUILD_WHEN_NEW {'RESUME' if on else 'SUSPEND'}")


def drain_pipes(timeout=240):
    """With the pipes running, wait until no file is waiting, twice in a row."""
    quiet, start = 0, time.time()
    while quiet < 2:
        if time.time() - start > timeout:
            raise Problem("Snowflake still has files waiting to load.", "Retry in a minute.")
        quiet = quiet + 1 if automation()["pending"] == 0 else 0
        time.sleep(4)


def copy(job):
    with job.step("Starting the Data Factory pipeline"):
        # Starting twice would copy twice, so look for a run already going
        if not (read_copy()["run"] or {}).get("status") in ("InProgress", "Queued"):
            adf("POST", "pipelines/pl_full_copy/createRun", {})
    with job.step("Copying six tables") as step:
        while True:
            time.sleep(4)
            try:
                fact = read_copy()
            except Exception as error:           # a dropped connection doesn't stop Data Factory
                step.note = explain(error).message + " Still trying."
                if step.age() > 900:
                    raise
                continue
            facts.put("copy", {"ok": True, "data": fact, "time": stamp()})
            run = fact["run"]
            if not run or run["status"] in ("InProgress", "Queued"):
                step.note = f"{sum(t['status'] == 'Done' for t in run['tables'])} of 6 done" if run else ""
                if step.age() > 900:
                    raise Problem("The copy is taking longer than 15 minutes.", "Look at the run in the portal.")
                continue
            if run["status"] != "Succeeded":
                raise explain(RuntimeError(run["message"]))
            step.note = "6 of 6 done"
            break
    with job.step("Listing the new files"):
        facts.refresh("files")
    rows = sum(t["rows"] or 0 for t in run["tables"])
    return f"Copied {rows:,} rows from 6 tables in {run['seconds']} seconds"


def load(job):
    """Load waiting files using only the pipes, so nothing can load twice."""
    with job.step("Turning on Snowflake's loaders"):
        set_pipes(paused=False)
    try:
        with job.step("Loading the waiting files") as step:
            # A pipe that was paused can take 40 seconds to look at its queue.
            # REFRESH makes it look now. It skips files it has already loaded.
            wanted = {f["name"] for f in landing_files()}
            step.note = f"0 of {len(wanted)} files"
            each_pipe("REFRESH")
            while left := wanted - loaded_files():
                step.note = f"{len(wanted) - len(left)} of {len(wanted)} files"
                if step.age() > 300:
                    raise Problem("Some files haven't loaded after 5 minutes.", "Retry. Files already loaded are skipped.")
                time.sleep(2)
            step.note = f"{len(wanted)} of {len(wanted)} files"
    finally:
        set_pipes(paused=True)
    with job.step("Checking the counts"):
        fact = read_snowflake()
        facts.put("snowflake", {"ok": True, "data": fact, "time": stamp()})
        wrong = [t["table"] for t in fact["load"] if t["source"] != t["loaded"]]
        if wrong:
            raise Problem(f"The row counts don't match for {', '.join(wrong)}.", "Run Prepare demo and start again.")
        if repeated_files():
            raise Problem("A file was loaded twice.", "Run Prepare demo and start again.")
    return f"Loaded {sum(t['loaded'] for t in fact['load']):,} rows. Every count matches."


def build(job):
    with job.step("Cleaning rows, matching people and linking claims"):
        snowflake.query(f"CALL {SILVER}.BUILD()")
    with job.step("Reading the results"):
        fact = read_snowflake()
        facts.put("snowflake", {"ok": True, "data": fact, "time": stamp()})
    if not fact["silver"]["balanced"]:
        raise Problem("Some rows are unaccounted for.", "See SILVER.BALANCE_CHECK in Snowflake.")
    s = fact["silver"]
    return (f"{s['exact'] + s['reviewed']:,} people matched, {s['pending']} to review, "
            f"{s['linked']:,} claims linked")


def stop_live(job):
    """Turn off the generator and trigger, and wait for what they started."""
    live = read_live()
    was_on = live["generator"]["on"]
    with job.step("Turning off the live generator"):
        if live["generator"]["enabled"]:
            run_script(["generator.ps1", "off"])
    with job.step("Turning off the copy trigger"):
        if live["trigger"]["started"]:
            run_script(["trigger.ps1", "off"])
    with job.step("Waiting for running copies to finish") as step:
        if was_on:
            time.sleep(65)                       # the generator's last round
        while any(r["status"] in ("InProgress", "Queued") for r in runs_since(now() - timedelta(hours=6))):
            if step.age() > 900:
                raise Problem("A copy is still running after 15 minutes.", "Look at it in the portal, then retry.")
            time.sleep(6)


def prepare(job, restore=True):
    stop_live(job)
    with job.step("Letting Snowflake finish loading, then pausing it"):
        files = landing_files()
        set_task(on=False)
        if files:
            if max(parse_time(f["time"]) for f in files) > now() - timedelta(minutes=2):
                time.sleep(20)                   # Azure may not have announced the newest file yet
            set_pipes(paused=False)
            drain_pipes()
        set_pipes(paused=True)
    with job.step("Deleting the copied files"):
        if files:
            run = adf("POST", "pipelines/pl_delete_later_files/createRun", {"after": "2000-01-01T00:00:00Z"})["runId"]
            while (state := adf("GET", f"pipelineruns/{run}")["status"]) in ("Queued", "InProgress"):
                time.sleep(4)
            if state != "Succeeded" or landing_files():
                raise Problem("The copied files weren't all deleted.", "Retry.")
    with job.step("Emptying Snowflake and clearing review decisions"):
        snowflake.run_file("empty.sql")
    if restore:
        with job.step("Restoring the original source data"):
            run_script(["generate_history.py", "--reset"])
    store.set(prepared_at=stamp())
    with job.step("Reading every system"):
        facts.refresh()
    with job.step("Checking readiness"):
        result = check_readiness(use_fresh_facts=True)
        store.set(checklist=result)
    bad = [c for c in result["items"] if not c["ok"]]
    if bad:
        return f"Prepared, but {len(bad)} thing{'s need' if len(bad) > 1 else ' needs'} attention"
    return "Ready for demo"


def restore_source(job):
    stop_live(job)
    with job.step("Restoring the original source data"):
        run_script(["generate_history.py", "--reset"])
    with job.step("Reading the source databases"):
        facts.refresh("sources", "live")
    return "The source databases are back to the original data"


def live_on(job, minutes=30):
    with job.step("Turning on automatic loading and rebuilding"):
        set_pipes(paused=False)
        set_task(on=True)
    with job.step("Turning on the copy trigger"):
        run_script(["trigger.ps1", "on", "-Minutes", str(minutes)])
    with job.step("Turning on the live generator"):
        run_script(["generator.ps1", "on", "-Minutes", str(minutes)])
    facts.refresh("live", "snowflake")
    return f"Live mode is on. It stops by itself after {minutes} minutes."


def live_off(job):
    stop_live(job)
    with job.step("Loading the last changes, then pausing"):
        time.sleep(20)
        drain_pipes()
        # One last build, so the final changes show even with the task paused
        set_task(on=False)
        set_pipes(paused=True)
        snowflake.query(f"CALL {SILVER}.REFRESH()")
    facts.refresh()
    return "Live mode is off"


def readiness_job(job):
    with job.step("Checking every system"):
        result = check_readiness()
        store.set(checklist=result)
    bad = sum(not c["ok"] for c in result["items"])
    return "Ready for demo" if not bad else f"{bad} of {len(result['items'])} checks need attention"


def check_readiness(use_fresh_facts=False):
    """The checklist. Reads only."""
    if not use_fresh_facts:
        facts.refresh()
    items = []

    def add(text, ok, fix="", action=None):
        items.append({"text": text, "ok": bool(ok), "fix": "" if ok else fix, "action": None if ok else action})

    def failed(text, fact, default_fix="Retry."):
        error = (fact or {}).get("error") or {}
        add(text, False, f"{error.get('message', 'It could not be checked.')} {error.get('fix', default_fix)}", error.get("action"))

    try:
        credential.get_token("https://management.azure.com/.default")
        add("Azure sign-in works", True)
    except Exception as error:
        problem = explain(error)
        add("Azure sign-in works", False, f"{problem.message} {problem.fix}", problem.action)

    source = facts.get("sources")
    blocked = not source["ok"] and source["error"]["action"] == "firewall"
    add("This computer can reach the databases", not blocked,
        "Your internet address has changed. Allow the new one.", "firewall")

    expiry = snowflake_token_expiry()
    snow = facts.get("snowflake")
    days = (expiry - now()).days if expiry else None
    if days is not None and days < 0:
        add("Snowflake sign-in works", False, "The access token has expired. Create a new one in Snowflake and put it in scripts/.env.")
    elif not snow["ok"]:
        failed("Snowflake sign-in works", snow)
    else:
        add(f"Snowflake sign-in works ({days} days left)" if days is not None else "Snowflake sign-in works", True)

    if source["ok"]:
        add("Both databases are awake with the original data", source["data"]["original"],
            "Live changes are still in the source. Run Prepare demo with Restore ticked.")
    else:
        failed("Both databases are awake with the original data", source)

    live = facts.get("live")
    if live["ok"]:
        off = not live["data"]["on"] and not live["data"]["generator"]["enabled"] and not live["data"]["trigger"]["started"]
        add("Live generator and copy trigger are off", off, "Turn live mode off, or run Prepare demo.")
    else:
        failed("Live generator and copy trigger are off", live)

    files = facts.get("files")
    if files["ok"]:
        add("Blob Storage landing area is empty", not files["data"]["files"],
            f"It has {len(files['data']['files'])} files. Run Prepare demo.")
    else:
        failed("Blob Storage landing area is empty", files)

    if snow["ok"]:
        data = snow["data"]
        auto = data["automation"]
        add("Automatic loading and rebuilding are paused", auto["pipes_paused"] == len(PIPES) and not auto["task_on"],
            "Run Prepare demo.")
        rows = sum(t["total"] for t in data["load"]) + len(data["loaded_files"])
        add("Bronze tables are empty", rows == 0, "Run Prepare demo.")
        s = data["silver"]
        add("Silver tables and review decisions are empty",
            not any((s["claims"], s["visits"], s["exact"], s["reviewed"], s["pending"], s["decisions"], s["rejected"])),
            "Run Prepare demo.")
        add("Dashboard shows \"No data yet\"", data["gold"]["as_of"] is None and data["gold"]["headline"] is None,
            "Run Prepare demo.")
    else:
        for text in ("Automatic loading and rebuilding are paused", "Bronze tables are empty",
                     "Silver tables and review decisions are empty", "Dashboard shows \"No data yet\""):
            failed(text, snow)
    return {"time": stamp(), "ready": all(i["ok"] for i in items), "items": items}


# --- Show the code -----------------------------------------------------------

def code(stage):
    """The real code behind a stage, read from the project's files each time."""
    def part(title, name, pattern=None):
        text = (ROOT / name).read_text(encoding="utf-8")
        if pattern:
            found = re.search(pattern, text, re.DOTALL | re.MULTILINE)
            if not found:
                return {"title": title, "file": name, "line": 1, "text": text}
            return {"title": title, "file": name, "line": text[:found.start()].count("\n") + 1, "text": found.group().strip()}
        return {"title": title, "file": name, "line": 1, "text": text.strip()}

    parts = {
        1: [part("Hospital tables", "sources/hospital/schema.sql"), part("Insurance tables", "sources/insurance/schema.sql")],
        2: [part("The Data Factory pipeline", "adf/pipeline/pl_full_copy.json")],
        3: [part("Where each file goes", "adf/dataset/ds_parquet.json")],
        4: [part("Loading one table", "snowflake/07_autoload.sql", r"^CREATE PIPE IF NOT EXISTS \S+PIPE_VISITS.*?;$"),
            part("The address Snowflake reads from", "snowflake/01_connection.sql", r"^-- Where the files are.*?;$")],
        5: [part("Cleaning claims", "snowflake/04_silver.sql", r"^CREATE OR REPLACE VIEW \S+CHECKED_CLAIMS.*?;$"),
            part("Finding possible matches", "snowflake/04_silver.sql", r"^  -- Everyone who could be.*?;$"),
            part("Confirming matches", "snowflake/04_silver.sql", r"^  -- Confirmed matches.*?;$")],
        6: [part("Cost by reason", "snowflake/05_gold.sql", r"^CREATE OR REPLACE VIEW \S+COST_BY_REASON AS.*?;$")],
    }
    return parts.get(stage)


# --- Links -------------------------------------------------------------------

def links():
    """Addresses in the Azure portal and Snowflake. Not secret, but not published."""
    from urllib.parse import quote
    import os
    from dotenv import load_dotenv
    load_dotenv(ROOT / "scripts" / ".env")
    group, portal = group_path(), f"https://portal.azure.com/#@{_known['tenant']}/resource"
    server = f"{group}/providers/Microsoft.Sql/servers/{setting('SQL server').split('.')[0]}"
    storage = f"{group}/providers/Microsoft.Storage/storageAccounts/{setting('Storage account')}"
    factory = quote(factory_path(), safe="")
    snow = "https://app.snowflake.com/" + os.environ.get("SNOWFLAKE_ACCOUNT", "").replace("-", "/", 1)
    run = ((facts.data("copy") or {}).get("run") or {}).get("id")
    return {
        "hospital_db": f"{portal}{server}/databases/hospital_db/queryEditor",
        "insurance_db": f"{portal}{server}/databases/insurance_db/queryEditor",
        "monitor": f"https://adf.azure.com/en/monitoring/pipelineruns?factory={factory}",
        "run": f"https://adf.azure.com/en/monitoring/pipelineruns/{run}?factory={factory}" if run else None,
        "files": f"https://portal.azure.com/#view/Microsoft_Azure_Storage/ContainerMenuBlade/~/overview/storageAccountId/"
                 f"{quote(storage, safe='')}/path/landing",
        "bronze": f"{snow}/#/data/databases/HEALTH_DEMO/schemas/BRONZE",
        "silver": f"{snow}/#/data/databases/HEALTH_DEMO/schemas/SILVER",
        "review_app": f"{snow}/#/streamlit-apps/HEALTH_DEMO.REVIEW.REVIEW_APP",
        "dashboard": f"{snow}/#/streamlit-apps/HEALTH_DEMO.GOLD.DASHBOARD",
    }
