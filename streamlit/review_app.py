"""Match review: a person approves or rejects suggested patient-member matches.

Runs inside Snowflake (Streamlit in Snowflake). Deploy with:
    python scripts/deploy_app.py

Decisions are saved in REVIEW.MATCH_DECISIONS. They reach the data only when
silver is rebuilt.
"""

import re

import streamlit as st
from snowflake.snowpark.context import get_active_session

DECISIONS = "HEALTH_DEMO.REVIEW.MATCH_DECISIONS"
SILVER = "HEALTH_DEMO.SILVER"

st.set_page_config(page_title="Match review", layout="wide")
session = get_active_session()


def query(sql, params=None):
    return session.sql(sql, params=params or []).collect()


def when_loaded():
    """When the newest data was loaded, or None if there is nothing yet."""
    try:
        return session.sql("SELECT loaded_at_utc FROM HEALTH_DEMO.GOLD.DATA_AS_OF").collect()[0][0]
    except Exception as error:
        if "does not exist" in str(error):      # a demo starts with nothing built
            return None
        raise


# --- Data --------------------------------------------------------------------

def load_suggestions():
    """Every suggestion, with the latest decision, whether or not silver has it yet."""
    rows = [r.as_dict() for r in query(f"""
        WITH latest AS (
          SELECT patient_id, member_id, UPPER(decision) AS decision FROM {DECISIONS}
          QUALIFY ROW_NUMBER() OVER (PARTITION BY patient_id, member_id ORDER BY decided_at DESC) = 1
        )
        SELECT s.*, COALESCE(LOWER(d.decision), 'pending') AS now_status
        FROM {SILVER}.MATCH_SUGGESTIONS s
        LEFT JOIN latest d ON d.patient_id = s.patient_id AND d.member_id = s.member_id
        ORDER BY s.reason_type, s.patient_last_name, s.patient_id""")]
    # Once someone is approved, their other possible matches are settled too
    patients = {r["PATIENT_ID"] for r in rows if r["NOW_STATUS"] == "approved"}
    members = {r["MEMBER_ID"] for r in rows if r["NOW_STATUS"] == "approved"}
    for r in rows:
        if r["NOW_STATUS"] == "pending" and (r["PATIENT_ID"] in patients or r["MEMBER_ID"] in members):
            r["NOW_STATUS"] = "settled"
    return rows


def load_totals():
    r = query(f"""
        SELECT (SELECT COUNT(*) FROM {SILVER}.PERSON_MATCH) AS people,
               (SELECT COUNT(*) FROM {SILVER}.PERSON_MATCH WHERE match_type = 'exact') AS exact,
               (SELECT COUNT(*) FROM {SILVER}.CLAIM_VISITS WHERE status = 'matched') AS claims,
               (SELECT COALESCE(SUM(c.billed_amount), 0) FROM {SILVER}.CLAIM_VISITS v
                JOIN {SILVER}.CLAIMS c ON c.claim_id = v.claim_id WHERE v.status = 'matched') AS billed""")[0]
    return {"people": r["PEOPLE"], "exact": r["EXACT"], "claims": r["CLAIMS"], "billed": float(r["BILLED"])}


# --- Actions -----------------------------------------------------------------

def decide(pairs, decision):
    # CURRENT_USER() can be empty inside an app, so fall back to the app's viewer
    viewer = getattr(st.user, "user_name", None) or "UNKNOWN"
    values = ", ".join("(?, ?)" for _ in pairs)
    query(f"""INSERT INTO {DECISIONS} (patient_id, member_id, decision, decided_by, decided_at)
              SELECT column1, column2, ?, COALESCE(CURRENT_USER(), ?), CURRENT_TIMESTAMP()
              FROM VALUES {values}""",
          [decision, viewer] + [value for pair in pairs for value in pair])
    st.session_state.pop("rebuild", None)


def undo_all():
    query(f"DELETE FROM {DECISIONS}")
    st.session_state["confirm_undo"] = False
    st.session_state.pop("rebuild", None)


def ask_undo(value):
    st.session_state["confirm_undo"] = value


# --- Page --------------------------------------------------------------------

st.title("Match review")
st.write("Is this hospital patient the same person as this insurance member? "
         "The computer suggests, and you decide. All data is made up.")

loaded = when_loaded()
if loaded:
    st.markdown(f"**Data as of {loaded:%B} {loaded.day}, {loaded:%H:%M} UTC**")
else:
    st.info("No data yet. Suggestions appear here once the data has been loaded and cleaned.")
    st.stop()

suggestions = load_suggestions()
totals = load_totals()
pending = [r for r in suggestions if r["NOW_STATUS"] == "pending"]
count = {s: sum(r["NOW_STATUS"] == s for r in suggestions) for s in ("approved", "rejected")}

for column, label, value in zip(
        st.columns(4),
        ("Exact matches", "Pending suggestions", "Approved", "Rejected"),
        (totals["exact"], len(pending), count["approved"], count["rejected"])):
    column.metric(label, f"{value:,}")

# Decisions that silver hasn't picked up yet
waiting = sum(r["STATUS"] != r["NOW_STATUS"] for r in suggestions if r["NOW_STATUS"] != "settled")
if waiting:
    st.info(f"{waiting} change{'s' if waiting != 1 else ''} not in the data yet. "
            "Click **Rebuild silver** to apply.")

if st.button("Rebuild silver", type="primary"):
    with st.spinner("Rebuilding silver, about 15 seconds"):
        result = query(f"CALL {SILVER}.BUILD()")[0][0]
    balanced = re.search(r'"balanced"\s*:\s*true', str(result)) is not None
    st.session_state["rebuild"] = {"before": totals, "after": load_totals(), "balanced": balanced}
    st.rerun()

if "rebuild" in st.session_state:
    before, after = st.session_state["rebuild"]["before"], st.session_state["rebuild"]["after"]
    if not st.session_state["rebuild"]["balanced"]:
        st.error("Some rows are unaccounted for. See SILVER.BALANCE_CHECK.")
    with st.container(border=True):
        st.subheader("Silver rebuilt")
        for column, label, key, sign in zip(
                st.columns(3),
                ("Matched people", "Claims linked to visits", "Billed amount linked"),
                ("people", "claims", "billed"), ("", "", "$")):
            change = after[key] - before[key]
            prefix = "-" if change < 0 else "+"
            column.metric(label, f"{sign}{after[key]:,.0f}",
                          f"{prefix}{sign}{abs(change):,.0f}" if change else None)
            column.caption(f"Before: {sign}{before[key]:,.0f}")

st.divider()


def text(value):
    """Plain text, safe to show inside Markdown."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|~:$<>])", r"\\\1", str(value if value is not None else "blank"))


def person(first, last, birth, zip_code, code, mark_first, mark_zip):
    def mark(value, on):
        return f":orange-background[**{text(value)}**]" if on else text(value)
    return (f"{mark(first, mark_first)} {text(last)}  \n"
            f"Born {text(birth)}, ZIP {mark(zip_code, mark_zip)}  \n:gray[{text(code)}]")


if not pending:
    st.success("Nothing left to review.")
else:
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    reasons = sorted({r["REASON_TYPE"] for r in pending})
    choice = left.radio("Show", ["All"] + reasons, horizontal=True,
                        format_func=lambda x: x if x == "All" else x[0].upper() + x[1:])
    shown = [r for r in pending if choice in ("All", r["REASON_TYPE"])]
    clear = [r for r in shown if r["REASON_TYPE"] != "ambiguous"]
    right.button(f"Approve all shown ({len(clear)})", disabled=not clear, on_click=decide,
                 args=([(r["PATIENT_ID"], r["MEMBER_ID"]) for r in clear], "APPROVED"))
    if len(clear) < len(shown):
        st.caption("Ambiguous people are left out of Approve all. Decide those one at a time.")

    widths = [3, 3, 3, 1.2, 1.2]
    for column, heading in zip(st.columns(widths), ("Why it needs review", "Hospital patient", "Insurance member")):
        column.markdown(f"**{heading}**")
    with st.container(height=560):
        for r in shown:
            pair = (r["PATIENT_ID"], r["MEMBER_ID"])
            first_differs = r["PATIENT_FIRST_NAME"].strip().upper() != r["MEMBER_FIRST_NAME"].strip().upper()
            zip_differs = r["PATIENT_ZIP"] != r["MEMBER_ZIP"]
            why, patient, member, approve, reject = st.columns(widths, vertical_alignment="center")
            why.markdown(f":orange-background[{text(r['REASON'])}]")
            patient.markdown(person(r["PATIENT_FIRST_NAME"], r["PATIENT_LAST_NAME"], r["PATIENT_BIRTH_DATE"],
                                    r["PATIENT_ZIP"], pair[0], first_differs, zip_differs))
            member.markdown(person(r["MEMBER_FIRST_NAME"], r["MEMBER_LAST_NAME"], r["MEMBER_BIRTH_DATE"],
                                   r["MEMBER_ZIP"], pair[1], first_differs, zip_differs))
            approve.button("Approve", key=f"a-{pair}", on_click=decide, args=([pair], "APPROVED"))
            reject.button("Reject", key=f"r-{pair}", on_click=decide, args=([pair], "REJECTED"))

st.divider()
if st.session_state.get("confirm_undo"):
    st.warning("This deletes every approval and rejection. It can't be undone.")
    yes, no, _ = st.columns([1.5, 1, 5])
    yes.button("Delete all decisions", type="primary", on_click=undo_all)
    no.button("Cancel", on_click=ask_undo, args=(False,))
else:
    st.button("Undo all decisions", on_click=ask_undo, args=(True,),
              help="For rehearsals. You'll be asked to confirm.")
