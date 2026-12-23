"""Cost dashboard: what members' inpatient stays cost, and whether to trust it.

Runs inside Snowflake (Streamlit in Snowflake). Deploy with:
    python scripts/deploy_app.py

Reads only GOLD. Every measure is defined in snowflake/05_gold.sql, so nothing
is worked out again here.
"""

import altair as alt
import pandas as pd
import streamlit as st
from snowflake.snowpark.context import get_active_session

GOLD = "HEALTH_DEMO.GOLD"
REFRESH_SECONDS = 60      # the page updates itself while it is open
VISIT_TYPE = "Inpatient"

st.set_page_config(page_title="Cost dashboard", layout="wide")
session = get_active_session()

DARK = getattr(getattr(st.context, "theme", None), "type", None) == "dark"
BAR = "#338ced" if DARK else "#257de0"
INK = "#efefef" if DARK else "#191919"


def query(sql, params=None):
    return [r.as_dict() for r in session.sql(sql, params=params or []).collect()]


def when_loaded():
    """When the newest data was loaded, or None if there is nothing yet."""
    try:
        return session.sql("SELECT loaded_at_utc FROM HEALTH_DEMO.GOLD.DATA_AS_OF").collect()[0][0]
    except Exception as error:
        if "does not exist" in str(error):      # a demo starts with nothing built
            return None
        raise


def dollars(value):
    return "–" if value is None else f"${float(value):,.0f}"


def millions(value):
    value = float(value or 0)
    return f"${value / 1e6:,.2f}M" if value >= 1e6 else f"${value / 1e3:,.0f}K"


def percent(value):
    return "–" if value is None else f"{float(value):.1%}"


def nights(value):
    return "–" if value is None else f"{float(value):.1f}"


def md(value):
    """Keep dollar signs from being read as maths in Markdown."""
    return str(value).replace("$", r"\$")


def plural(count, word):
    return f"{count:,} {word}{'' if count == 1 else 's'}"


def card(column, label, value, size):
    column.markdown(
        f"<div style='padding:0.4rem 0'><div style='font-size:1.25rem;opacity:0.75'>{label}</div>"
        f"<div style='font-size:{size}rem;font-weight:600;line-height:1.15'>{value}</div></div>",
        unsafe_allow_html=True)


# --- Page 1 ------------------------------------------------------------------

def answers():
    reasons = query(f"SELECT * FROM {GOLD}.COST_BY_REASON WHERE visit_type = ? ORDER BY total_paid DESC",
                    [VISIT_TYPE])
    if not reasons:
        st.info("No inpatient stays are linked to a claim yet.")
        return
    names = sorted(r["VISIT_REASON"] for r in reasons)
    reason = st.selectbox("Reason for the stay", names,
                          index=names.index("Pneumonia") if "Pneumonia" in names else 0)
    r = next(x for x in reasons if x["VISIT_REASON"] == reason)
    spoken = reason if reason.split()[0].isupper() else reason.lower()

    with st.container(border=True):
        st.header(f"What do members' {spoken} stays cost?")
        top = st.columns([1, 2])
        card(top[0], "Inpatient stays", f"{r['STAYS']:,}", 4)
        card(top[1], "Total paid", dollars(r["TOTAL_PAID"]), 4)
        rest = st.columns(3)
        card(rest[0], "Average paid per paid stay", dollars(r["AVERAGE_PAID"]), 2.6)
        card(rest[1], "Denial rate", percent(r["DENIAL_RATE"]), 2.6)
        card(rest[2], "Average nights", nights(r["AVERAGE_NIGHTS"]), 2.6)
        if r["AWAITING_PAYMENT_STAYS"]:
            st.markdown(md(f"{plural(r['AWAITING_PAYMENT_STAYS'], 'stay')} of the {r['STAYS']:,} awaiting a payment "
                           f"decision ({dollars(r['AWAITING_PAYMENT_BILLED'])} billed). "
                           "Not included in the dollars or the denial rate."))

    # Stays that may be added once people are reviewed
    waiting = {x["ITEM"]: x for x in query(f"SELECT * FROM {GOLD}.DATA_TRUST WHERE item = 'awaiting review' "
                                           "AND section = 'claims'")}
    people = query(f"SELECT item_count FROM {GOLD}.DATA_TRUST WHERE item = 'awaiting review' "
                   "AND section = 'people'")[0]["ITEM_COUNT"]
    if people:
        more = query(f"SELECT possible_stays, possible_billed FROM {GOLD}.AWAITING_REVIEW "
                     "WHERE visit_type = ? AND visit_reason = ?", [VISIT_TYPE, reason])
        everyone = plural(people, "person").replace("persons", "people")
        verb = "is" if people == 1 else "are"
        if more:
            n = more[0]["POSSIBLE_STAYS"]
            first = (f"**Up to {n:,} more {spoken} inpatient {'stay' if n == 1 else 'stays'}** "
                     f"({dollars(more[0]['POSSIBLE_BILLED'])} billed) may be added once {everyone} {verb} reviewed.")
        else:
            first = f"No more {spoken} inpatient stays are expected once {everyone} {verb} reviewed."
        total = waiting.get("awaiting review")
        rest_text = (f" Across all reasons and visit types, {plural(total['ITEM_COUNT'], 'claim')} "
                     f"({millions(total['BILLED_AMOUNT'])} billed) are waiting." if total else "")
        st.info(md("Not included yet: " + first + rest_text))

    st.subheader("Total paid by reason, inpatient stays")
    data = pd.DataFrame([{"Reason": x["VISIT_REASON"], "Total paid": float(x["TOTAL_PAID"]),
                          "Stays": x["STAYS"], "Label": millions(x["TOTAL_PAID"])} for x in reasons])
    base = alt.Chart(data).encode(
        y=alt.Y("Reason:N", sort="-x", title=None, axis=alt.Axis(labelFontSize=16, labelLimit=220, ticks=False, domain=False)),
        x=alt.X("Total paid:Q", axis=None, scale=alt.Scale(domain=[0, max(data["Total paid"].max() * 1.12, 1)])),
        tooltip=["Reason", alt.Tooltip("Total paid:Q", format="$,.0f"), "Stays"])
    bars = base.mark_bar(size=22, color=BAR, cornerRadiusEnd=4)
    labels = base.mark_text(align="left", dx=8, fontSize=16, color=INK).encode(text="Label:N")
    st.altair_chart((bars + labels).properties(height=40 * len(data)), use_container_width=True)

    st.subheader(f"{reason} inpatient stays by hospital")
    rows = query(f"SELECT * FROM {GOLD}.COST_BY_REASON_HOSPITAL WHERE visit_type = ? AND visit_reason = ? "
                 "ORDER BY total_paid DESC", [VISIT_TYPE, reason])
    table = ["| Hospital | Stays | Total paid | Average paid per paid stay | Denial rate | Average nights | Awaiting payment |",
             "|---|--:|--:|--:|--:|--:|--:|"]
    table += [f"| {x['HOSPITAL_NAME']} | {x['STAYS']:,} | {dollars(x['TOTAL_PAID'])} | {dollars(x['AVERAGE_PAID'])} "
              f"| {percent(x['DENIAL_RATE'])} | {nights(x['AVERAGE_NIGHTS'])} | {x['AWAITING_PAYMENT_STAYS']:,} |" for x in rows]
    st.markdown(md("\n".join(table)))

    st.subheader("Total paid by month, inpatient stays for all reasons")
    months = query(f"SELECT * FROM {GOLD}.COST_BY_HOSPITAL_MONTH WHERE visit_type = ? ORDER BY month", [VISIT_TYPE])
    hospital = st.selectbox("Hospital", ["All hospitals"] + sorted({m["HOSPITAL_NAME"] for m in months}))
    totals = {}
    for m in months:
        label = m["MONTH"].strftime("%B") + (" (partial)" if m["IS_PARTIAL_MONTH"] else "")
        t = totals.setdefault(m["MONTH"], {"Month": label, "Partial": bool(m["IS_PARTIAL_MONTH"]), "Total paid": 0.0, "Stays": 0})
        if hospital in ("All hospitals", m["HOSPITAL_NAME"]):
            t["Total paid"] += float(m["TOTAL_PAID"])
            t["Stays"] += m["STAYS"]
    data = pd.DataFrame(totals.values())
    data["Label"] = data["Total paid"].map(millions)
    base = alt.Chart(data).encode(
        x=alt.X("Month:N", sort=list(data["Month"]), title=None,
                axis=alt.Axis(labelFontSize=16, labelAngle=0, labelLimit=220, ticks=False)),
        y=alt.Y("Total paid:Q", axis=None, scale=alt.Scale(domain=[0, max(data["Total paid"].max() * 1.15, 1)])),
        tooltip=["Month", alt.Tooltip("Total paid:Q", format="$,.0f"), "Stays"])
    bars = base.mark_bar(size=24, color=BAR, cornerRadiusEnd=4).encode(
        opacity=alt.condition("datum.Partial", alt.value(0.5), alt.value(1)))
    labels = base.mark_text(dy=-12, fontSize=16, color=INK).encode(text="Label:N")
    st.altair_chart((bars + labels).properties(height=300), use_container_width=True)
    partial = [t["Month"].replace(" (partial)", "") for t in totals.values() if t["Partial"]]
    if partial:
        st.caption(f"{' and '.join(partial)} {'are partial months' if len(partial) > 1 else 'is a partial month'}, "
                   "because the data doesn't cover every day. The latest month is also lower because many "
                   "recent claims are still awaiting a payment decision. Months are by admission date.")


# --- Page 2 ------------------------------------------------------------------

def trust():
    checks = query(f"SELECT * FROM {GOLD}.DATA_TRUST")
    rows = sorted((c for c in checks if c["SECTION"] == "rows"), key=lambda c: -c["RAW_ROWS"])
    people = {c["ITEM"]: c["ITEM_COUNT"] for c in checks if c["SECTION"] == "people"}
    claims = {c["ITEM"]: c for c in checks if c["SECTION"] == "claims"}

    good = all(c["BALANCED"] for c in rows)
    st.header("Did we lose any rows?")
    st.markdown("### ✅ No. Every row is accounted for." if good else "### ❌ Some rows are unaccounted for.")
    table = ["| | Table | Came in | Clean | Set aside | Older versions |", "|---|---|--:|--:|--:|--:|"]
    table += [f"| {'✅ Adds up' if c['BALANCED'] else '❌ Does not add up'} | {c['ITEM'].capitalize()} | {c['RAW_ROWS']:,} "
              f"| {c['CLEAN_ROWS']:,} | {c['REJECTED_ROWS']:,} | {c['SUPERSEDED_ROWS']:,} |" for c in rows]
    st.markdown("\n".join(table))
    st.caption("Set aside means a row had a problem, such as a duplicate or a missing member. It is kept with the reason.")

    st.header("Do we know who is who?")
    columns = st.columns(3)
    card(columns[0], "Matched automatically", f"{people.get('exact', 0):,}", 2.6)
    card(columns[1], "Confirmed by a person", f"{people.get('reviewed', 0):,}", 2.6)
    card(columns[2], "Awaiting review", f"{people.get('awaiting review', 0):,}", 2.6)
    st.write("People are matched automatically only when their name, birth date and ZIP code all agree. "
             "Anyone else waits for a person to decide.")

    st.header("How much of the money is linked to a visit?")
    total = claims["all clean claims"]
    linked = claims.get("linked", {"ITEM_COUNT": 0, "BILLED_AMOUNT": 0})
    share = float(linked["BILLED_AMOUNT"] or 0) / float(total["BILLED_AMOUNT"]) if total["BILLED_AMOUNT"] else 0
    st.markdown(md(f"### {share:.0%} of billed dollars: {millions(linked['BILLED_AMOUNT'])} of {millions(total['BILLED_AMOUNT'])}"))
    why = {"linked": "Linked to a hospital visit",
           "awaiting review": "Awaiting person review",
           "out of network": "Care at hospitals Orvendale doesn't own (expected)",
           "not linked": "Not linked for another reason"}
    table = ["| Claims | Number | Billed |", "|---|--:|--:|"]
    table += [f"| {text} | {claims[k]['ITEM_COUNT']:,} | {dollars(claims[k]['BILLED_AMOUNT'])} |"
              for k, text in why.items() if k in claims]
    table.append(f"| **All clean claims** | **{total['ITEM_COUNT']:,}** | **{dollars(total['BILLED_AMOUNT'])}** |")
    st.markdown(md("\n".join(table)))
    st.caption("This covers every visit type, not only inpatient stays.")


# --- Page --------------------------------------------------------------------

st.title("What our members' hospital stays cost")
st.caption("Orvendale Health is fictional, and all data is made up.")
# Larger tables, so they can be read from across a room
st.markdown("<style>[data-testid='stMarkdownContainer'] table {font-size:1.15rem}</style>", unsafe_allow_html=True)


@st.fragment(run_every=REFRESH_SECONDS)
def page():
    loaded = when_loaded()
    if loaded:
        st.markdown(f"**Data as of {loaded:%B} {loaded.day}, {loaded:%H:%M} UTC**")
    else:
        st.info("No data yet. The numbers appear here once the data has been loaded and cleaned.")
        return
    page_answers, page_trust = st.tabs(["Answers", "Can you trust this?"])
    with page_answers:
        answers()
    with page_trust:
        trust()


page()
