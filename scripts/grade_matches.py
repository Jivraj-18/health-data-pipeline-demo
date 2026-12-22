"""Grade silver's person matching against the true matches.

    python scripts/grade_matches.py

The answer key is local/answer_key.csv, written by generate_history.py. It is
used only here, to score the result; the matching itself never sees it.
"""

import csv

from run_snowflake import ROOT, connect


def main():
    with open(ROOT / "local" / "answer_key.csv", encoding="utf-8") as f:
        truth = {(row["patient_id"], row["member_id"]) for row in csv.DictReader(f)}

    connection = connect()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT patient_id, member_id, match_type FROM HEALTH_DEMO.SILVER.PERSON_MATCH")
        matches = cursor.fetchall()
        cursor.execute("SELECT patient_id, member_id, status FROM HEALTH_DEMO.SILVER.MATCH_SUGGESTIONS")
        suggestions = cursor.fetchall()
    finally:
        connection.close()

    print(f"True matches in the answer key: {len(truth)}")
    for kind in ("exact", "reviewed"):
        pairs = {(p, m) for p, m, k in matches if k == kind}
        print(f"{kind:9} matches: {len(pairs & truth)} correct, {len(pairs - truth)} wrong")
    for status in ("pending", "rejected"):
        pairs = {(p, m) for p, m, s in suggestions if s == status}
        print(f"{status:9} suggestions: {len(pairs)}, of which {len(pairs & truth)} are true matches")
    found = {(p, m) for p, m, _ in matches} | {(p, m) for p, m, _ in suggestions}
    print(f"Missed (neither matched nor suggested): {len(truth - found)}")


if __name__ == "__main__":
    main()
