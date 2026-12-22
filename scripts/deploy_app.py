"""Deploy the review app to Snowflake.

    python scripts/deploy_app.py

Safe to rerun: it replaces the app's code and keeps its address.
"""

from run_snowflake import ROOT, connect

APP = "HEALTH_DEMO.REVIEW.REVIEW_APP"
STAGE = "HEALTH_DEMO.REVIEW.APP_FILES"


def main():
    connection = connect()
    try:
        cursor = connection.cursor()
        cursor.execute(f"CREATE STAGE IF NOT EXISTS {STAGE}")
        for name in ("review_app.py", "environment.yml"):
            path = (ROOT / "streamlit" / name).as_posix()
            cursor.execute(f"PUT 'file://{path}' @{STAGE} AUTO_COMPRESS = FALSE OVERWRITE = TRUE")
            print(f"Uploaded {name}")
        cursor.execute(f"""CREATE STREAMLIT IF NOT EXISTS {APP}
                           ROOT_LOCATION = '@{STAGE}' MAIN_FILE = 'review_app.py'
                           QUERY_WAREHOUSE = MDF_WH TITLE = 'Match review'""")
        print("Deployed. Open it in Snowflake: Projects > Streamlit > Match review")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
