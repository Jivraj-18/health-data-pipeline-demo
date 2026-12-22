"""Rebuild everything from code. Used only from the Admin page.

Kept: the storage account, the SQL server, the generator's Function app, both
Snowflake integrations and their one-time Azure approvals. Azure can hold a
deleted storage account's name for weeks, and a new name would need new
approvals, so the account is emptied instead.

Finished steps are remembered in local/panel_state.json, so a rebuild that
stops can be started again and carries on from there. Every step can safely
run twice.
"""

import re
import time
import uuid

import stages
from core import (ROOT, Problem, azure, credential, factory_path, group_path, run_script, setting, snowflake, stamp,
                  store)

SQL_API = "2023-08-01-preview"


def storage_path():
    return f"{group_path()}/providers/Microsoft.Storage/storageAccounts/{setting('Storage account')}"


def server_path():
    return f"{group_path()}/providers/Microsoft.Sql/servers/{setting('SQL server').split('.')[0]}"


def topic_path():
    return f"{group_path()}/providers/Microsoft.EventGrid/systemTopics/{setting('Event Grid topic')}"


def wait_for(step, check, minutes, what):
    """Repeat CHECK until it's true."""
    while not check():
        if step.age() > minutes * 60:
            raise Problem(f"{what} took longer than {minutes} minutes.", "Start the rebuild again. It carries on from here.")
        time.sleep(10)


def gone(path, api):
    return azure("GET", f"{path}?api-version={api}", missing_ok=True) is None


def role_id(name):
    """The code Azure uses for a built-in role."""
    found = azure("GET", f"{group_path()}/providers/Microsoft.Authorization/roleDefinitions?api-version=2022-04-01"
                         f"&$filter=roleName eq '{name}'")["value"]
    return found[0]["name"]


def assign(scope, principal, role, kind="ServicePrincipal"):
    """Give a role unless it's already there."""
    found = azure("GET", f"{scope}/providers/Microsoft.Authorization/roleAssignments?api-version=2022-04-01"
                         f"&$filter=principalId eq '{principal}'")["value"]
    if any(r["properties"]["roleDefinitionId"].endswith(role) and r["properties"]["scope"].lower() == scope.lower()
           for r in found):
        return
    subscription = group_path().split("/resourceGroups/")[0]
    azure("PUT", f"{scope}/providers/Microsoft.Authorization/roleAssignments/{uuid.uuid4()}?api-version=2022-04-01",
          {"properties": {"principalId": principal, "principalType": kind,
                          "roleDefinitionId": f"{subscription}/providers/Microsoft.Authorization/roleDefinitions/{role}"}})


# --- Steps -------------------------------------------------------------------

def remember(job):
    """Note who may read the files and the queue, before those are deleted."""
    stages.stop_live(job)
    with job.step("Noting the approvals to keep"):
        saved = []
        for child in ("blobServices/default/containers/landing", "queueServices/default/queues/landing-events"):
            scope = f"{storage_path()}/{child}"
            for r in azure("GET", f"{scope}/providers/Microsoft.Authorization/roleAssignments?api-version=2022-04-01"
                                  "&$filter=atScope()")["value"]:
                p = r["properties"]
                if p["scope"].lower() == scope.lower() and p["principalType"] == "ServicePrincipal":
                    saved.append({"child": child, "principal": p["principalId"],
                                  "role": p["roleDefinitionId"].rsplit("/", 1)[1]})
        if len(saved) < 2:
            raise Problem("Snowflake's two approvals weren't found on the storage account.",
                          "Nothing was deleted. Check the storage account's access settings first.")
        store.set(rebuild_access=saved)


def drop_snowflake(job):
    with job.step("Deleting the Snowflake tables, views, pipes and apps"):
        for schema in ("GOLD", "SILVER", "REVIEW", "BRONZE"):
            snowflake.query(f"DROP SCHEMA IF EXISTS HEALTH_DEMO.{schema} CASCADE")


def delete_factory(job):
    with job.step("Deleting the Data Factory") as step:
        azure("DELETE", f"{factory_path()}?api-version=2018-06-01", missing_ok=True)
        wait_for(step, lambda: gone(factory_path(), "2018-06-01"), 10, "Deleting the Data Factory")


def empty_storage(job):
    with job.step("Emptying the storage account") as step:
        azure("DELETE", f"{topic_path()}?api-version=2022-06-15", missing_ok=True)
        wait_for(step, lambda: gone(topic_path(), "2022-06-15"), 10, "Deleting the file notifications")
        azure("DELETE", f"{storage_path()}/queueServices/default/queues/landing-events?api-version=2023-05-01", missing_ok=True)
        azure("DELETE", f"{storage_path()}/blobServices/default/containers/landing?api-version=2023-05-01", missing_ok=True)


def delete_databases(job):
    with job.step("Deleting both source databases") as step:
        for name in ("hospital_db", "insurance_db"):
            azure("DELETE", f"{server_path()}/databases/{name}?api-version={SQL_API}", missing_ok=True)
        wait_for(step, lambda: all(gone(f"{server_path()}/databases/{n}", SQL_API) for n in ("hospital_db", "insurance_db")),
                 15, "Deleting the databases")


def create_storage(job):
    with job.step("Recreating the landing area and file notifications") as step:
        def make(path):
            try:
                azure("PUT", f"{storage_path()}/{path}?api-version=2023-05-01", {"properties": {}})
                return True
            except Problem as problem:            # a deleted name is held for a short time
                if "BeingDeleted" in (problem.detail or ""):
                    return False
                raise
        for path in ("blobServices/default/containers/landing", "queueServices/default/queues/landing-events"):
            wait_for(step, lambda p=path: make(p), 10, "Recreating the landing area")
        location = azure("GET", f"{storage_path()}?api-version=2023-05-01")["location"]
        azure("PUT", f"{topic_path()}?api-version=2022-06-15", {
            "location": location, "identity": {"type": "SystemAssigned"}, "tags": {"project": "health-pipeline-demo"},
            "properties": {"source": storage_path(), "topicType": "Microsoft.Storage.StorageAccounts"}})

        def topic():
            return azure("GET", f"{topic_path()}?api-version=2022-06-15")
        wait_for(step, lambda: topic()["properties"]["provisioningState"] == "Succeeded", 10, "Creating the notifications")
        assign(storage_path(), topic()["identity"]["principalId"], role_id("Storage Queue Data Message Sender"))
        for item in store.get("rebuild_access"):
            assign(f"{storage_path()}/{item['child']}", item["principal"], item["role"])


def subscribe_files(job):
    with job.step("Announcing new files to Snowflake's queue") as step:
        path = f"{topic_path()}/eventSubscriptions/landing-files"
        body = {"properties": {
            "deliveryWithResourceIdentity": {
                "identity": {"type": "SystemAssigned"},
                "destination": {"endpointType": "StorageQueue",
                                "properties": {"resourceId": storage_path(), "queueName": "landing-events"}}},
            "filter": {"includedEventTypes": ["Microsoft.Storage.BlobCreated"], "subjectEndsWith": ".parquet",
                       "subjectBeginsWith": "/blobServices/default/containers/landing/"},
            "eventDeliverySchema": "EventGridSchema"}}

        def ready():
            found = azure("GET", f"{path}?api-version=2022-06-15", missing_ok=True)
            state = found and found["properties"]["provisioningState"]
            if state == "Succeeded":
                return True
            if state not in ("Creating", "Updating"):
                try:
                    azure("PUT", f"{path}?api-version=2022-06-15", body)
                except Problem as problem:        # the new permission may not work yet
                    step.note = f"Waiting for Azure permissions ({problem.message})"
            return False
        wait_for(step, ready, 30, "Azure permissions")


def create_databases(job):
    with job.step("Recreating both source databases") as step:
        location = azure("GET", f"{server_path()}?api-version={SQL_API}")["location"]

        def ready(name):
            path = f"{server_path()}/databases/{name}?api-version={SQL_API}"
            found = azure("GET", path, missing_ok=True)
            if not found:
                azure("PUT", path, {"location": location, "sku": {"name": "GP_S_Gen5", "tier": "GeneralPurpose", "family": "Gen5", "capacity": 1},
                                    "properties": {"useFreeLimit": True, "freeLimitExhaustionBehavior": "AutoPause", "autoPauseDelay": 60,
                                                   "minCapacity": 0.5, "requestedBackupStorageRedundancy": "Local"}})
                return False
            return found["properties"]["status"] == "Online"
        for name in ("hospital_db", "insurance_db"):
            wait_for(step, lambda n=name: ready(n), 20, "Creating the databases")


def execute(database, statements):
    """Run statements on a source database, all or nothing."""
    import mssql_python
    connection = mssql_python.connect(f"Server={setting('SQL server')};Database={database};Encrypt=yes;",
                                      token_provider=credential, timeout=60,
                                      retry_policy=mssql_python.RetryPolicy(max_attempts=10, base_delay=5))
    try:
        cursor = connection.cursor()
        for statement in statements:
            cursor.execute(statement)
        connection.commit()
    finally:
        connection.close()


def fill_databases(job):
    with job.step("Creating the tables and loading the seed files"):
        for system in ("hospital", "insurance"):
            text = (ROOT / "sources" / system / "schema.sql").read_text(encoding="utf-8")
            from core import sql
            if not sql(f"{system}_db", [f"SELECT COUNT(*) AS n FROM sys.schemas WHERE name = '{system}'"])[0][0]["n"]:
                execute(f"{system}_db", [part for part in re.split(r"(?m)^GO\s*$", text) if part.strip()])
        run_script(["seed.py", "load"])


def create_factory(job):
    with job.step("Recreating the Data Factory"):
        location = azure("GET", f"{storage_path()}?api-version=2023-05-01")["location"]
        made = azure("PUT", f"{factory_path()}?api-version=2018-06-01", {
            "location": location, "identity": {"type": "SystemAssigned"}, "tags": {"project": "health-pipeline-demo"}, "properties": {}})
        run_script(["deploy_adf.ps1"])
        assign(storage_path(), made["identity"]["principalId"], role_id("Storage Blob Data Contributor"))


def add_users(job):
    with job.step("Letting the Data Factory and generator into the databases") as step:
        reader, writer = setting("Data Factory"), setting("Function app")

        def add():
            try:
                for database in ("hospital_db", "insurance_db"):
                    execute(database, [f"IF USER_ID('{u}') IS NULL CREATE USER [{u}] FROM EXTERNAL PROVIDER" for u in (reader, writer)]
                            + [f"ALTER ROLE db_datareader ADD MEMBER [{u}]" for u in (reader, writer)]
                            + [f"ALTER ROLE db_datawriter ADD MEMBER [{writer}]"])
                return True
            except Exception as error:            # a new identity takes a while to be known
                if "could not be found" not in str(error).lower() and "33134" not in str(error):
                    raise
                step.note = "Waiting for Azure to recognize the new Data Factory"
                return False
        wait_for(step, add, 20, "Adding the database users")


def create_snowflake(job):
    with job.step("Recreating the Snowflake tables, views and pipes"):
        snowflake.run_file("01_connection.sql")
        text = (ROOT / "snowflake" / "02_load_bronze.sql").read_text(encoding="utf-8")
        for statement in re.findall(r"^CREATE TABLE IF NOT EXISTS .*?;", text, re.DOTALL | re.MULTILINE):
            snowflake.query(statement.replace("NOT EXISTS ", "NOT EXISTS HEALTH_DEMO.BRONZE.", 1).rstrip(";"))
        snowflake.run_file("03_review.sql")
        snowflake.run_file("04_silver.sql")
        snowflake.query("CALL HEALTH_DEMO.SILVER.BUILD()")      # makes the silver tables that gold reads
        snowflake.run_file("05_gold.sql")
        snowflake.run_file("07_autoload.sql")
        stages.set_task(on=False)
        stages.set_pipes(paused=True)
    with job.step("Deploying the review app and dashboard"):
        run_script(["deploy_app.py"])


def try_everything(job):
    """A full copy and load. New permissions can take a while to work."""
    store.set(prepared_at=stamp())
    deadline = time.time() + 30 * 60
    while True:
        try:
            stages.copy(job)
            stages.load(job)
            return
        except Exception:
            if time.time() > deadline:
                raise
            with job.step("Waiting 2 minutes for Azure permissions, then trying again"):
                time.sleep(120)
                store.set(prepared_at=stamp())


def finish(job):
    stages.prepare(job, restore=False)


STEPS = [
    ("remember", "Turn everything off and note the approvals to keep", remember),
    ("drop_snowflake", "Delete the Snowflake objects", drop_snowflake),
    ("delete_factory", "Delete the Data Factory", delete_factory),
    ("empty_storage", "Empty the storage account", empty_storage),
    ("delete_databases", "Delete both source databases", delete_databases),
    ("create_storage", "Recreate the landing area", create_storage),
    ("subscribe_files", "Recreate the file notifications", subscribe_files),
    ("create_databases", "Recreate both source databases", create_databases),
    ("fill_databases", "Create the tables and load the seed files", fill_databases),
    ("create_factory", "Recreate the Data Factory", create_factory),
    ("add_users", "Add the database users", add_users),
    ("create_snowflake", "Recreate the Snowflake objects and apps", create_snowflake),
    ("try_everything", "Test a full copy and load", try_everything),
    ("finish", "Prepare the demo", finish),
]


def plan():
    done = store.get("rebuild_done", [])
    return {"steps": [{"key": key, "text": text, "done": key in done} for key, text, _ in STEPS],
            "unfinished": 0 < len(done) < len(STEPS),
            "kept": ["The storage account, the SQL server and the generator app",
                     "Snowflake's two connections to Azure, and your approvals of them"]}


def run(job, restart=False):
    done = store.get("rebuild_done", [])
    if restart or len(done) == len(STEPS):
        done = []
        store.set(rebuild_done=done)
    for key, text, action in STEPS:
        if key in done:
            continue
        try:
            action(job)
        except Exception as error:
            from core import explain
            problem = explain(error)
            raise Problem(f"The rebuild stopped at '{text}'. {problem.message}",
                          f"{problem.fix} Then start the rebuild again. It carries on from this step.",
                          problem.action, problem.detail)
        done = done + [key]
        store.set(rebuild_done=done)
    return "Everything was rebuilt from code"
