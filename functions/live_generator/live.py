"""One tick of live activity: a few realistic changes in both source databases.

Used by function_app.py in Azure and by run_local.py on your own computer.
Hospitals, reasons, prices and nicknames come from generate_history.py, so live
data looks like the history.

Every insert and update sets updated_at = SYSUTCDATETIME(), because that is how
the pipeline finds changes.
"""

import random
from datetime import datetime, timedelta, timezone

import mssql_python

import generate_history as history

# Live data should differ every time, unlike the history
history.rng = random.Random()
history.fake.seed_instance(None)
rng = history.rng

NEW_PERSON_CHANCE = 0.15         # per tick
NICKNAME_CHANCE = 0.30           # of new people, how many become a review suggestion
DISCHARGE_CHANCE = 0.60          # per tick, for one admitted patient
LATE_ENTRY_CHANCE = 0.50         # inpatient stays recorded only when the patient leaves
DENIED_CHANCE = 0.17             # of the claims decided

NICKNAMES = {**history.NICKNAMES["F"], **history.NICKNAMES["M"]}
NPI = {h[0]: h[1] for h in history.HOSPITALS}
DAY = timedelta(days=1)


def connect(server, database, credential):
    # A sleeping database refuses the first connection while it wakes up
    retry = mssql_python.RetryPolicy(max_attempts=10, base_delay=5)
    return mssql_python.connect(f"Server={server};Database={database};Encrypt=yes;",
                                token_provider=credential, timeout=60, retry_policy=retry)


def next_id(cursor, table, column, prefix, width):
    """The next free code. Locks, so that two runs can't take the same one."""
    cursor.execute(f"SELECT MAX(CAST(SUBSTRING({column}, 2, 12) AS INT)) FROM {table} "
                   f"WITH (TABLOCKX, HOLDLOCK) WHERE {column} LIKE '{prefix}[0-9]%'")
    number = (cursor.fetchone()[0] or 0) + 1
    while True:
        yield f"{prefix}{number:0{width}d}"
        number += 1


def age_on(day, birth):
    return (day - birth).days // 365


# --- Hospital side -----------------------------------------------------------

def add_person(hospital, insurance, today):
    """Someone new to both systems. Returns (patient_id, birth, gender, is_nickname)."""
    nickname = rng.random() < NICKNAME_CHANCE
    gender = rng.choice("FM")
    if nickname:
        first = rng.choice(sorted(history.NICKNAMES[gender]))
        member_first = NICKNAMES[first]
    else:
        first = member_first = (history.fake.first_name_female() if gender == "F"
                                else history.fake.first_name_male())
    last = history.fake.last_name()
    birth = today - timedelta(days=rng.randint(20 * 365, 85 * 365))
    zip_code = f"{rng.randint(1, 99):05d}"

    patient_id = next(next_id(hospital, "hospital.patients", "patient_id", "P", 6))
    hospital.execute(
        "INSERT INTO hospital.patients (patient_id, first_name, last_name, birth_date, gender, zip_code, "
        "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, SYSUTCDATETIME(), SYSUTCDATETIME())",
        (patient_id, first, last, birth, gender, zip_code))
    member_id = next(next_id(insurance, "insurance.members", "member_id", "M", 6))
    plan = history.pick([p[0] for p in history.PLANS], [p[3] for p in history.PLANS])
    insurance.execute(
        "INSERT INTO insurance.members (member_id, first_name, last_name, birth_date, gender, zip_code, "
        "plan_id, coverage_start, coverage_end, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, SYSUTCDATETIME(), SYSUTCDATETIME())",
        (member_id, member_first, last, birth, gender, zip_code, plan, today.replace(day=1)))
    return (patient_id, birth, gender), nickname


def add_visits(hospital, today, count, newcomers):
    """New visits for people with nothing else in the last few days."""
    hospital.execute(
        "SELECT TOP (?) p.patient_id, p.birth_date, p.gender FROM hospital.patients p "
        "WHERE NOT EXISTS (SELECT 1 FROM hospital.visits v WHERE v.patient_id = p.patient_id "
        "AND (v.discharge_date IS NULL OR v.discharge_date >= ? OR v.admit_date >= ?)) "
        "ORDER BY NEWID()", (max(count - len(newcomers), 0), today - 7 * DAY, today - 7 * DAY))
    people = newcomers + [tuple(row) for row in hospital.fetchall()]
    ids = next_id(hospital, "hospital.visits", "visit_id", "V", 8)
    added = 0
    for patient_id, birth, gender in people:
        hospital.execute("SELECT DISTINCT visit_reason FROM hospital.visits WHERE patient_id = ?", (patient_id,))
        had = {row[0] for row in hospital.fetchall()} & history.ONCE_ONLY
        age = age_on(today, birth)
        reason = history.pick_reason(age, gender, had)
        _, _, _, shares, usual_nights, _, _ = history.REASONS[reason]
        kind = history.pick(["Inpatient", "Emergency", "Outpatient"], shares)
        admit, discharge = today, today
        if kind == "Inpatient":
            if rng.random() < LATE_ENTRY_CHANCE:
                admit = today - timedelta(days=min(rng.randint(*usual_nights), 5))
            else:
                discharge = None
        hospital.execute(
            "INSERT INTO hospital.visits (visit_id, patient_id, hospital_id, admit_date, discharge_date, "
            "visit_type, visit_reason, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, SYSUTCDATETIME(), SYSUTCDATETIME())",
            (next(ids), patient_id, history.pick_hospital(age, reason, kind), admit, discharge, kind, reason))
        added += 1
    return added


def discharge_one(hospital, today):
    """Send home someone admitted before today, longest stay first."""
    if rng.random() >= DISCHARGE_CHANCE:
        return 0
    hospital.execute(
        "UPDATE hospital.visits SET discharge_date = ?, updated_at = SYSUTCDATETIME() WHERE visit_id = "
        "(SELECT TOP 1 visit_id FROM hospital.visits WHERE discharge_date IS NULL AND admit_date < ? "
        "ORDER BY admit_date, visit_id)", (today, today))
    return hospital.rowcount


# --- Insurance side ----------------------------------------------------------

def find_member(insurance, first, last, birth, day):
    """The insurer's code for this patient, or None if they aren't insured."""
    insurance.execute(
        "SELECT member_id, first_name FROM insurance.members WHERE last_name = ? AND birth_date = ? "
        "AND coverage_start <= ? AND (coverage_end IS NULL OR coverage_end >= ?)", (last, birth, day, day))
    found = {name: member_id for member_id, name in insurance.fetchall()}
    return found.get(first) or found.get(NICKNAMES.get(first))


def insert_claim(insurance, claim_id, member_id, npi, service, billed):
    insurance.execute(
        "INSERT INTO insurance.claims (claim_id, member_id, provider_npi, service_date, billed_amount, "
        "paid_amount, claim_status, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, NULL, 'Pending', SYSUTCDATETIME(), SYSUTCDATETIME())",
        (claim_id, member_id, npi, service, billed))


def add_claims(hospital, insurance, today, limit, ids):
    """Claims for insured people who went home recently and don't have one yet."""
    hospital.execute(
        "SELECT TOP 60 p.first_name, p.last_name, p.birth_date, v.hospital_id, v.admit_date, v.discharge_date, "
        "v.visit_type, v.visit_reason FROM hospital.visits v JOIN hospital.patients p ON p.patient_id = v.patient_id "
        "WHERE v.discharge_date >= ? AND v.discharge_date >= v.admit_date ORDER BY v.updated_at DESC", (today - DAY,))
    added = []
    for first, last, birth, hospital_id, admit, discharge, kind, reason in hospital.fetchall():
        if len(added) >= limit:
            break
        member_id = find_member(insurance, first, last, birth, admit)
        if not member_id:
            continue
        insurance.execute("SELECT COUNT(*) FROM insurance.claims WHERE member_id = ? AND provider_npi = ? "
                          "AND service_date = ?", (member_id, NPI[hospital_id], admit))
        if insurance.fetchone()[0]:
            continue
        claim = (next(ids), member_id, NPI[hospital_id], admit,
                 history.bill(reason, kind, (discharge - admit).days))
        insert_claim(insurance, *claim)
        added.append(claim)
    return added


def decide_claims(hospital, insurance, count):
    """Pay or deny some waiting claims, but not for people still in hospital."""
    hospital.execute("SELECT DISTINCT h.npi, v.admit_date FROM hospital.visits v "
                     "JOIN hospital.hospitals h ON h.hospital_id = v.hospital_id WHERE v.discharge_date IS NULL")
    still_in = {(npi, admit) for npi, admit in hospital.fetchall()}
    insurance.execute(
        "SELECT TOP 60 claim_id, provider_npi, service_date, billed_amount FROM insurance.claims "
        "WHERE claim_status = 'Pending' AND billed_amount > 0 AND member_id IS NOT NULL "
        "AND created_at < DATEADD(minute, -2, SYSUTCDATETIME()) ORDER BY NEWID()")
    waiting = [row for row in insurance.fetchall() if (row[1], row[2]) not in still_in]
    paid = denied = 0
    for claim_id, _, _, billed in waiting[:count]:
        if rng.random() < DENIED_CHANCE:
            status, amount, denied = "Denied", None, denied + 1
        else:
            share = history.Decimal(str(round(rng.uniform(*history.PAID_RATIO), 4)))
            status, amount, paid = "Paid", (billed * share).quantize(history.Decimal("0.01")), paid + 1
        insurance.execute("UPDATE insurance.claims SET claim_status = ?, paid_amount = ?, "
                          "updated_at = SYSUTCDATETIME() WHERE claim_id = ?", (status, amount, claim_id))
    return paid, denied


def add_bad_claim(insurance, today, ids, recent):
    """One claim with something wrong, for showing how the pipeline catches it."""
    npi, billed = NPI["H01"], history.money(500, 4000)
    insurance.execute("SELECT TOP 1 member_id FROM insurance.members WHERE coverage_end IS NULL ORDER BY NEWID()")
    member_id = insurance.fetchone()[0]
    kind = rng.choice(["duplicate", "no member", "unknown member", "negative amount"])
    if kind == "duplicate":
        # Both copies arrive together, like a claim that was entered twice
        claim = recent[0] if recent else (next(ids), member_id, npi, today, billed)
        if not recent:
            insert_claim(insurance, *claim)
        insert_claim(insurance, *claim)
    elif kind == "no member":
        insert_claim(insurance, next(ids), None, npi, today, billed)
    elif kind == "unknown member":
        insert_claim(insurance, next(ids), "M999999", npi, today, billed)
    else:
        insert_claim(insurance, next(ids), member_id, npi, today, -billed)
    return kind


# --- One tick ----------------------------------------------------------------

def run_tick(server, credential, rows_per_tick=4, bad_rows=False):
    """Make one round of changes. Returns a summary for the log."""
    today = datetime.now(timezone.utc).date()
    rows = max(1, min(int(rows_per_tick), 50))
    hospital_db = connect(server, "hospital_db", credential)
    try:
        insurance_db = connect(server, "insurance_db", credential)
        try:
            hospital, insurance = hospital_db.cursor(), insurance_db.cursor()
            newcomers, suggestion = [], False
            if rng.random() < NEW_PERSON_CHANCE:
                person, suggestion = add_person(hospital, insurance, today)
                newcomers.append(person)
            summary = {
                "new_people": len(newcomers),
                "needing_review": int(suggestion),
                "new_visits": add_visits(hospital, today, rows, newcomers),
                "discharges": discharge_one(hospital, today),
            }
            ids = next_id(insurance, "insurance.claims", "claim_id", "C", 8)
            claims = add_claims(hospital, insurance, today, rows, ids)
            paid, denied = decide_claims(hospital, insurance, max(1, rows // 2))
            summary.update(new_claims=len(claims), paid=paid, denied=denied)
            if bad_rows:
                summary["bad_claim"] = add_bad_claim(insurance, today, ids, claims)
            # If the second save fails, the next tick adds the missing claims
            hospital_db.commit()
            insurance_db.commit()
            return summary
        except Exception:
            insurance_db.rollback()
            hospital_db.rollback()
            raise
        finally:
            insurance_db.close()
    finally:
        hospital_db.close()
