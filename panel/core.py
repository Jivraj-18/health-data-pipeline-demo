"""Connections to Azure and Snowflake, saved state, and plain-English errors.

Everything the panel knows about the outside world goes through this file.
Credentials stay here: nothing in this file is ever sent to the browser.
"""

import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
import winreg
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / "local"
sys.path.insert(0, str(ROOT / "scripts"))

MANAGEMENT = "https://management.azure.com"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def now():
    return datetime.now(timezone.utc)


def stamp(moment=None):
    return (moment or now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text):
    """A UTC time from Azure, whatever number of decimals it has."""
    if not text:
        return None
    text = re.sub(r"\.\d+", "", text).replace("Z", "")
    text = re.sub(r"[+-]\d\d:\d\d$", "", text)
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def find_tools():
    """Add folders from the registry, in case az was installed after this window opened."""
    parts = os.environ.get("PATH", "").split(os.pathsep)
    for hive, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(hive, key) as handle:
                parts += os.path.expandvars(winreg.QueryValueEx(handle, "Path")[0]).split(os.pathsep)
        except OSError:
            pass
    os.environ["PATH"] = os.pathsep.join(dict.fromkeys(p for p in parts if p))


find_tools()


# --- Private settings --------------------------------------------------------

def setting(label):
    """The first `value` in a row of local/environment.md such as: | Region | `value` |"""
    try:
        notes = (LOCAL / "environment.md").read_text(encoding="utf-8")
    except FileNotFoundError:
        raise Problem("The private settings file is missing.",
                      "Restore local/environment.md. It isn't in the public project.")
    row = re.search(rf"^\|\s*{re.escape(label)}\s*\|[^`\n]*`([^`\n]+)`", notes, re.MULTILINE)
    if not row:
        raise Problem(f"The setting '{label}' is missing.", "Add it to local/environment.md.")
    return row.group(1)


# --- Errors ------------------------------------------------------------------

class Problem(Exception):
    """Something went wrong, said in plain English with what to do about it.

    ACTION is a button the page can offer: "firewall" or "signin".
    """

    def __init__(self, message, fix="Try again.", action=None, detail=None):
        super().__init__(message)
        self.message, self.fix, self.action, self.detail = message, fix, action, detail

    def as_dict(self):
        return {"message": self.message, "fix": self.fix, "action": self.action, "detail": self.detail}


def scrub(text):
    """Remove anything secret or long before showing technical detail."""
    text = re.sub(r"eyJ[\w-]+\.[\w-]+(\.[\w-]+)?", "[hidden]", str(text))
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= 400 else "... " + text[-400:]


def explain(error):
    """Turn any error into a Problem."""
    if isinstance(error, Problem):
        return error
    text, detail = str(error), scrub(error)
    low = text.lower()
    if "not allowed to access the server" in low:
        return Problem("Can't reach Azure SQL: your internet address has changed.",
                       "Allow this computer's new address, then retry.", "firewall", detail)
    if "az login" in low or "aadsts" in low or type(error).__name__ in ("CredentialUnavailableError", "ClientAuthenticationError"):
        return Problem("Your Azure sign-in has expired.", "Sign in again, then retry.", "signin", detail)
    if "is not currently available" in low or "login timeout" in low or "40613" in low:
        return Problem("The source database is still waking up.", "Wait a minute, then retry.", None, detail)
    if "free" in low and "limit" in low and "database" in low:
        return Problem("The source database has used up its free hours for this month.",
                       "It comes back on the 1st of next month.", None, detail)
    if any(x in low for x in ("timed out", "http request failed", "handshake", "forcibly closed", "getaddrinfo")):
        return Problem("The internet connection dropped or was too slow.", "Check the connection, then retry.", None, detail)
    if "programmatic access token" in low or "250001" in low or ("snowflake" in type(error).__module__ and "token" in low):
        return Problem("Couldn't sign in to Snowflake.",
                       "Retry. If it keeps failing, check that the access token in scripts/.env is still valid.",
                       None, detail)
    if isinstance(error, requests.RequestException) or "getaddrinfo" in low or "connection" in low and "closed" in low:
        return Problem("The internet connection dropped.", "Check the connection, then retry.", None, detail)
    return Problem("Something unexpected went wrong.", "Retry. If it happens again, see the technical detail.", None, detail)


# --- Azure -------------------------------------------------------------------

class Credential:
    """az login, remembered between calls because asking az takes seconds."""

    def __init__(self):
        from azure.identity import AzureCliCredential
        self._cli = AzureCliCredential(process_timeout=60)
        self._tokens, self._lock = {}, threading.Lock()

    def get_token(self, *scopes, **_):
        with self._lock:
            token = self._tokens.get(scopes)
            if not token or token.expires_on - time.time() < 300:
                token = self._tokens[scopes] = self._cli.get_token(*scopes)
            return token

    def forget(self):
        with self._lock:
            self._tokens.clear()


credential = Credential()
_known = {}


def azure(method, url, body=None, missing_ok=False, scope=f"{MANAGEMENT}/.default"):
    """Call an Azure API. Returns the answer, or None if there isn't one."""
    if url.startswith("/"):
        url = MANAGEMENT + url
    headers = {"Authorization": "Bearer " + credential.get_token(scope).token}
    for attempt in range(4):
        try:
            answer = requests.request(method, url, json=body, headers=headers, timeout=60)
        except requests.ConnectionError:
            if attempt == 3 or method not in ("GET", "PUT"):
                raise
            time.sleep(2 * (attempt + 1))
            continue
        if answer.status_code in (429, 502, 503, 504) and attempt < 3 and method in ("GET", "PUT"):
            time.sleep(3 * (attempt + 1))
            continue
        break
    if answer.status_code == 404 and missing_ok:
        return None
    if answer.status_code == 401:
        credential.forget()
        raise Problem("Your Azure sign-in has expired.", "Sign in again, then retry.", "signin")
    if answer.status_code == 403:
        raise Problem("Azure refused: your account isn't allowed to do this.",
                      "Check that you're signed in with the right account.", "signin", scrub(answer.text))
    if not answer.ok:
        raise Problem("Azure returned an error.", "Retry in a minute.", None, scrub(answer.text))
    return answer.json() if answer.content and "json" in answer.headers.get("Content-Type", "") else None


def group_path():
    """/subscriptions/.../resourceGroups/..., found once and remembered."""
    if "group" not in _known:
        name = setting("Resource group")
        for sub in azure("GET", "/subscriptions?api-version=2022-12-01")["value"]:
            path = f"/subscriptions/{sub['subscriptionId']}/resourceGroups/{name}"
            if azure("GET", f"{path}?api-version=2022-09-01", missing_ok=True):
                _known["group"], _known["tenant"] = path, sub["tenantId"]
                break
        else:
            raise Problem("The Azure resource group wasn't found.", "Sign in with the right Azure account.", "signin")
    return _known["group"]


def factory_path():
    return f"{group_path()}/providers/Microsoft.DataFactory/factories/{setting('Data Factory')}"


def adf(method, path, body=None, missing_ok=False):
    return azure(method, f"{factory_path()}/{path}?api-version=2018-06-01", body, missing_ok)


def generator_state():
    path = f"{group_path()}/providers/Microsoft.Web/sites/{setting('Function app')}/config/appsettings/list"
    values = azure("POST", f"{path}?api-version=2023-12-01")["properties"]
    until = parse_time(values.get("GENERATOR_UNTIL"))
    enabled = values.get("GENERATOR_ENABLED", "").lower() == "true"
    return {"enabled": enabled, "on": bool(enabled and until and until > now()),
            "until": stamp(until) if until else None}


def trigger_state():
    trigger = adf("GET", "triggers/tr_incremental", missing_ok=True)
    if not trigger:
        return {"started": False, "on": False, "until": None}
    end = parse_time(trigger["properties"]["typeProperties"].get("endTime"))
    started = trigger["properties"].get("runtimeState") == "Started"
    return {"started": started, "on": bool(started and (not end or end > now())), "until": stamp(end) if end else None}


def runs_since(moment, pipelines=None):
    """Pipeline runs updated since a time, newest first."""
    filters = [{"operand": "PipelineName", "operator": "Equals", "values": pipelines}] if pipelines else []
    answer = adf("POST", "queryPipelineRuns", {
        "lastUpdatedAfter": stamp(moment), "lastUpdatedBefore": "2099-01-01T00:00:00Z", "filters": filters,
        "orderBy": [{"orderBy": "RunStart", "order": "DESC"}]})
    return answer["value"]


def landing_files():
    """Every file in the landing container: name, size and when it arrived."""
    account, files, marker = setting("Storage account"), [], ""
    token = credential.get_token("https://storage.azure.com/.default").token
    while True:
        answer = requests.get(
            f"https://{account}.blob.core.windows.net/landing?restype=container&comp=list&marker={quote(marker)}",
            headers={"Authorization": f"Bearer {token}", "x-ms-version": "2021-08-06"}, timeout=60)
        if not answer.ok:
            raise Problem("Couldn't list the files in Blob Storage.", "Retry in a minute.", None, scrub(answer.text))
        tree = ET.fromstring(answer.content)
        for blob in tree.iter("Blob"):
            when = datetime.strptime(blob.findtext("Properties/Last-Modified"), "%a, %d %b %Y %H:%M:%S GMT")
            files.append({"name": blob.findtext("Name"), "bytes": int(blob.findtext("Properties/Content-Length")),
                          "time": stamp(when.replace(tzinfo=timezone.utc))})
        marker = tree.findtext("NextMarker") or ""
        if not marker:
            return files


def allow_this_computer():
    """Point the database firewall rule at this computer's current address."""
    address = requests.get("https://api.ipify.org", timeout=20).text.strip()
    if not re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", address):
        raise Problem("Couldn't find this computer's internet address.", "Check the connection, then retry.")
    server = setting("SQL server").split(".")[0]
    azure("PUT", f"{group_path()}/providers/Microsoft.Sql/servers/{server}/firewallRules/my-computer"
                 "?api-version=2021-11-01", {"properties": {"startIpAddress": address, "endIpAddress": address}})


def sign_in():
    """Open the Azure sign-in page in the browser and wait for it."""
    result = subprocess.run("az login --output none", shell=True, capture_output=True, text=True,
                            timeout=300, creationflags=NO_WINDOW,
                            env={**os.environ, "AZURE_CORE_LOGIN_EXPERIENCE_V2": "off"})
    if result.returncode:
        raise Problem("The Azure sign-in didn't finish.", "Try again and complete it in the browser.", "signin")
    credential.forget()
    _known.clear()


# --- Source databases --------------------------------------------------------

def sql(database, queries, patient=True):
    """Run queries on a source database. A sleeping one is woken if PATIENT."""
    import mssql_python
    retry = mssql_python.RetryPolicy(max_attempts=10 if patient else 2, base_delay=5)
    connection = mssql_python.connect(
        f"Server={setting('SQL server')};Database={database};Encrypt=yes;",
        token_provider=credential, timeout=60, retry_policy=retry)
    try:
        cursor, results = connection.cursor(), []
        for query in queries:
            cursor.execute(query)
            names = [column[0] for column in cursor.description]
            results.append([dict(zip(names, row)) for row in cursor.fetchall()])
        return results
    finally:
        connection.close()


# --- Snowflake ---------------------------------------------------------------

class Snowflake:
    """One connection, shared and used by one caller at a time."""

    def __init__(self):
        self._connection, self._lock = None, threading.RLock()

    def _open(self):
        from run_snowflake import connect
        try:
            self._connection = connect()
        except KeyError:
            raise Problem("The Snowflake sign-in details are missing.", "Restore scripts/.env.")

    def query(self, text, params=None):
        with self._lock:
            for attempt in (1, 2):
                if self._connection is None:
                    self._open()
                try:
                    cursor = self._connection.cursor()
                    cursor.execute(text, params) if params else cursor.execute(text)
                    names = [column[0].lower() for column in cursor.description or []]
                    return [dict(zip(names, row)) for row in cursor.fetchall()]
                except Exception as error:
                    # Only a lost session is worth a second try
                    lost = any(x in str(error).lower() for x in ("390114", "390111", "250001", "session", "connection", "re-authentication"))
                    if lost:
                        self.close()
                    if attempt == 2 or not lost:
                        raise

    def run_file(self, name, **extras):
        """Run every statement in snowflake/NAME."""
        from run_snowflake import read_sql
        with self._lock:
            self.query("SELECT 1")  # Reconnects if Snowflake closed an idle session
            text = read_sql(ROOT / "snowflake" / name, [f"{k}={v}" for k, v in extras.items()])
            for _ in self._connection.execute_string(text, remove_comments=True):
                pass

    def close(self):
        with self._lock:
            try:
                if self._connection:
                    self._connection.close()
            except Exception:
                pass
            self._connection = None


snowflake = Snowflake()


def snowflake_token_expiry():
    """When the Snowflake token stops working, read from the token itself."""
    from dotenv import dotenv_values
    token = dotenv_values(ROOT / "scripts" / ".env").get("SNOWFLAKE_TOKEN", "")
    try:
        part = token.split(".")[1]
        body = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return datetime.fromtimestamp(body["exp"], timezone.utc)
    except (IndexError, KeyError, ValueError):
        return None


# --- Running the project's own scripts ---------------------------------------

def run_script(args, timeout=600):
    """Run one of the scripts in scripts/ and return what it printed."""
    if args[0].endswith(".ps1"):
        command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts" / args[0])]
    else:
        command = [sys.executable, "-W", "ignore", str(ROOT / "scripts" / args[0])]
    result = subprocess.run(command + args[1:], capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=timeout, cwd=ROOT, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
    if result.returncode:
        # The cause is at the end of a long error
        raise explain(RuntimeError((result.stderr or result.stdout).strip()[-1500:]))
    return result.stdout


# --- Saved state -------------------------------------------------------------

class Store:
    """What the real systems can't tell us, kept in local/panel_state.json."""

    def __init__(self, path=LOCAL / "panel_state.json"):
        self._path, self._lock = path, threading.RLock()
        try:
            self._data = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            self._data = {}

    def get(self, name, default=None):
        with self._lock:
            return self._data.get(name, default)

    def set(self, **values):
        with self._lock:
            self._data.update(values)
            self._save()

    def log(self, action, result, seconds=None, ok=True):
        with self._lock:
            entry = {"time": stamp(), "action": action, "result": result, "seconds": seconds, "ok": ok}
            self._data["log"] = ([entry] + self._data.get("log", []))[:200]
            self._save()

    def _save(self):
        LOCAL.mkdir(exist_ok=True)
        draft = self._path.with_suffix(".tmp")
        draft.write_text(json.dumps(self._data, indent=1), encoding="utf-8")
        draft.replace(self._path)


store = Store()
