"""Deploy both Streamlit apps to Snowflake.

    python scripts/deploy_app.py

Safe to rerun: it replaces the apps' code and keeps their addresses.
"""

from run_snowflake import ROOT, connect

# The apps have their own database, so they survive when a demo starts from nothing
HOME = "HEALTH_APPS.PUBLIC"
STAGE = f"{HOME}.APP_FILES"
APPS = [
    # name in Snowflake, file in streamlit/, title
    (f"{HOME}.REVIEW_APP", "review_app.py", "Match review"),
    (f"{HOME}.DASHBOARD", "dashboard_app.py", "Cost dashboard"),
]


def main():
    connection = connect()
    try:
        cursor = connection.cursor()
        cursor.execute("CREATE DATABASE IF NOT EXISTS HEALTH_APPS")
        cursor.execute(f"CREATE STAGE IF NOT EXISTS {STAGE}")
        for name in ["environment.yml"] + [file for _, file, _ in APPS]:
            path = (ROOT / "streamlit" / name).as_posix()
            cursor.execute(f"PUT 'file://{path}' @{STAGE} AUTO_COMPRESS = FALSE OVERWRITE = TRUE")
            print(f"Uploaded {name}")
        for app, file, title in APPS:
            cursor.execute(f"""CREATE STREAMLIT IF NOT EXISTS {app}
                               ROOT_LOCATION = '@{STAGE}' MAIN_FILE = '{file}'
                               QUERY_WAREHOUSE = MDF_WH TITLE = '{title}'""")
            print(f"Deployed. Open it in Snowflake: Projects > Streamlit > {title}")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
