"""The demo control panel's backend: a small web server for this computer only.

    .venv\\Scripts\\python panel\\server.py

or double-click "Start demo panel.cmd". The endpoints are described in API.md.
"""

import json
import socket
import sys
import threading
import time
import traceback
import webbrowser
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import core
import rebuild
import stages
from core import Problem, explain, stamp, store

PORT = 8765
HERE = Path(__file__).resolve().parent
PAGES = {"/": ("index.html", "text/html"), "/admin": ("admin.html", "text/html"),
         "/panel.css": ("panel.css", "text/css"), "/panel.js": ("panel.js", "text/javascript"),
         "/index.js": ("index.js", "text/javascript"), "/admin.js": ("admin.js", "text/javascript")}


# --- One job at a time -------------------------------------------------------

class Step:
    def __init__(self, text):
        self.text, self.status, self.note, self.began, self.seconds = text, "running", "", time.time(), None

    def age(self):
        return time.time() - self.began


class Job:
    def __init__(self, kind, title):
        self.kind, self.title, self.status = kind, title, "running"
        self.began, self.steps, self.result, self.error, self.seconds = time.time(), [], None, None, None

    @contextmanager
    def step(self, text):
        step = Step(text)
        self.steps.append(step)
        try:
            yield step
            step.status = "done"
        except BaseException:
            step.status = "failed"
            raise
        finally:
            step.seconds = round(step.age())

    def as_dict(self):
        return {"kind": self.kind, "title": self.title, "status": self.status, "result": self.result, "error": self.error,
                "seconds": self.seconds if self.seconds is not None else round(time.time() - self.began),
                "steps": [{"text": s.text, "status": s.status, "note": s.note,
                           "seconds": s.seconds if s.seconds is not None else round(s.age())} for s in list(self.steps)]}


class Jobs:
    def __init__(self):
        self.current, self._lock = None, threading.Lock()

    def running(self):
        return self.current.kind if self.current and self.current.status == "running" else None

    def start(self, kind, title, action, *args):
        with self._lock:
            if self.running():
                raise Problem(f"'{self.current.title}' is still running.", "Wait for it to finish.")
            job = self.current = Job(kind, title)
        threading.Thread(target=self._run, args=(job, action, args), daemon=True).start()
        return job

    def _run(self, job, action, args):
        try:
            job.result = action(job, *args)
            job.seconds, job.status = round(time.time() - job.began), "done"
            store.log(job.title, job.result, job.seconds)
        except Exception as error:
            traceback.print_exc()
            problem = explain(error)
            job.error, job.seconds, job.status = problem.as_dict(), round(time.time() - job.began), "failed"
            store.log(job.title, problem.message, job.seconds, ok=False)
            refresh_in_background([])             # show what is really there now


jobs = Jobs()
refreshing = threading.Lock()


def refresh_in_background(names):
    def work():
        if refreshing.acquire(blocking=False):
            try:
                stages.facts.refresh(*names)
            finally:
                refreshing.release()
    threading.Thread(target=work, daemon=True).start()


# --- Endpoints ---------------------------------------------------------------

def get_state(_):
    kind = jobs.running()
    return {"now": stamp(), "prepared_at": store.get("prepared_at"), "job": jobs.current.as_dict() if jobs.current else None,
            "refreshing": refreshing.locked(), "facts": stages.facts.everything(), "stages": stages.statuses(kind),
            "progress": stages.progress(), "checklist": store.get("checklist"), "log": store.get("log", [])[:40]}


def get_links(_):
    return stages.links()


def get_code(path):
    parts = stages.code(int(path.rsplit("/", 1)[1]))
    if parts is None:
        raise Problem("There's no such stage.")
    return {"parts": parts}


def get_rebuild(_):
    return rebuild.plan()


def post_refresh(body):
    names = [n for n in body.get("only", []) if n in stages.READERS]
    refresh_in_background(names)
    return {"ok": True}


def in_order(number, title, action, kind):
    def handler(_):
        if not stages.statuses(jobs.running())[number - 1]["enabled"]:
            raise Problem(f"'{title}' isn't available yet.", "Finish the stage before it, or run Prepare demo.")
        return jobs.start(kind, title, action).as_dict()
    return handler


def post_pipeline(_):
    if not stages.statuses(jobs.running())[1]["can_build"]:
        raise Problem("The pipeline can't be built now.", "Run Prepare demo first, or carry on if it's already built.")
    return jobs.start("pipeline", "Build the pipeline", stages.build_pipeline).as_dict()


def post_prepare(body):
    return jobs.start("prepare", "Prepare demo", stages.prepare, bool(body.get("restore", True))).as_dict()


def post_check(_):
    return jobs.start("check", "Check readiness", stages.readiness_job).as_dict()


def post_live(body):
    if not body.get("on"):
        return jobs.start("live", "Turn live mode off", stages.live_off).as_dict()
    if not stages.progress()["built"]:
        raise Problem("Live mode comes after the six stages.", "Finish stage 5 first.")
    minutes = body.get("minutes", 30)
    if not isinstance(minutes, int) or not 5 <= minutes <= 120:
        raise Problem("Choose between 5 and 120 minutes.")
    return jobs.start("live", "Turn live mode on", stages.live_on, minutes).as_dict()


def post_fix(body):
    fixes = {"firewall": ("Allow this computer", lambda job: _fix(job, "Updating the database firewall", core.allow_this_computer)),
             "signin": ("Sign in to Azure", lambda job: _fix(job, "Waiting for the sign-in in your browser", core.sign_in))}
    if body.get("action") not in fixes:
        raise Problem("There's no such fix.")
    title, action = fixes[body["action"]]
    return jobs.start("fix", title, action).as_dict()


def _fix(job, text, action):
    with job.step(text):
        action()
    with job.step("Reading every system"):
        stages.facts.refresh()
    return "Done"


def post_restore(_):
    return jobs.start("restore", "Restore original source data", stages.restore_source).as_dict()


def post_rebuild(body):
    if body.get("confirm") != "rebuild":
        raise Problem("Type 'rebuild' to confirm.", "Nothing was changed.")
    return jobs.start("rebuild", "Rebuild everything from code", rebuild.run, bool(body.get("restart"))).as_dict()


GET = {"/api/state": get_state, "/api/links": get_links, "/api/rebuild": get_rebuild}
POST = {"/api/refresh": post_refresh, "/api/prepare": post_prepare, "/api/check": post_check, "/api/pipeline": post_pipeline,
        "/api/copy": in_order(2, "Copy with Data Factory", stages.copy, "copy"),
        "/api/load": in_order(4, "Load into Snowflake", stages.load, "load"),
        "/api/build": in_order(5, "Clean and match", stages.build, "build"),
        "/api/live": post_live, "/api/fix": post_fix, "/api/restore": post_restore, "/api/rebuild": post_rebuild}


# --- Web server --------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "DemoPanel"
    sys_version = ""

    def allowed(self):
        """Only pages from this panel may call it, not other sites open in the browser."""
        hosts = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (not origin or urlsplit(origin).netloc in hosts)

    def do_GET(self):
        path = urlsplit(self.path).path
        if not self.allowed():
            return self.answer(403, {"error": Problem("Not allowed.").as_dict()})
        if path in PAGES:
            name, kind = PAGES[path]
            return self.send(200, (HERE / name).read_bytes(), f"{kind}; charset=utf-8")
        if path.startswith("/api/code/") and path.rsplit("/", 1)[1].isdigit():
            return self.call(get_code, path)
        if path in GET:
            return self.call(GET[path], None)
        self.answer(404, {"error": Problem("Not found.").as_dict()})

    def do_POST(self):
        # Browsers don't let other sites add this header without permission
        if not self.allowed() or self.headers.get("X-Demo-Panel") != "1":
            return self.answer(403, {"error": Problem("Not allowed.").as_dict()})
        path = urlsplit(self.path).path
        if path not in POST:
            return self.answer(404, {"error": Problem("Not found.").as_dict()})
        try:
            size = min(int(self.headers.get("Content-Length") or 0), 10_000)
            body = json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            return self.answer(400, {"error": Problem("The request wasn't understood.").as_dict()})
        self.call(POST[path], body)

    def call(self, action, argument):
        try:
            self.answer(200, action(argument))
        except Problem as problem:
            self.answer(409, {"error": problem.as_dict()})
        except Exception as error:
            traceback.print_exc()
            self.answer(500, {"error": explain(error).as_dict()})

    def answer(self, status, data):
        self.send(status, json.dumps(data, default=str).encode(), "application/json; charset=utf-8")

    def send(self, status, body, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            pass                                  # the page was closed

    def log_message(self, *_):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False                   # so a second copy can't start


def main():
    address = f"http://localhost:{PORT}"
    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        print("The panel is already running. Opening it.")
        webbrowser.open(address)
        return
    refresh_in_background([])
    print(f"Demo panel: {address}\nKeep this window open during the demo. Close it to stop the panel.")
    if "--no-browser" not in sys.argv:
        webbrowser.open(address)
    server.serve_forever()


if __name__ == "__main__":
    main()
