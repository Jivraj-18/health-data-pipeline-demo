"""Fill both source databases with made-up history.

    pip install "Faker==40.83.0" "azure-identity==1.27.1" "mssql-python==1.20.0"
    az login
    python scripts/generate_history.py --reset

Everything is invented. The same settings always produce the same data.
The server name is read from local/environment.md, which is never published.
"""

import argparse
import csv
import random
import re
from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from faker import Faker

# =============================================================================
# SETTINGS: change these, then rerun with --reset
# =============================================================================
SEED = 20261221
END_DATE = date(2026, 12, 21)    # last day of data; fixed so reruns are identical
DAYS_OF_HISTORY = 90

# People
EXACT_MATCHES = 900              # in both systems, same name, birth date and ZIP
NICKNAME_MATCHES = 40            # in both, but the insurer has a nickname
MOVED_MATCHES = 30               # in both, but the ZIP codes differ
TWIN_PAIRS = 5                   # both twins are in both systems
HOSPITAL_ONLY = 1000
INSURER_ONLY = 500

# Activity
VISITS = 5000
STILL_ADMITTED = 12              # recent inpatients with no discharge date
OUTSIDE_CLAIMS = 300             # claims from hospitals Orvendale doesn't own
DENIED_SHARE = 0.15
PENDING_SHARE = 0.10             # the rest are Paid
PENDING_RECENT_SHARE = 0.85      # how much of Pending falls in the last 2 weeks
PAID_RATIO = (0.50, 0.85)        # paid amount as a share of billed

# Planted errors: 15 in total
ERR_DUPLICATE_CLAIMS = 5         # the same claim entered twice
ERR_BLANK_MEMBER = 3             # claims with no member_id
ERR_UNKNOWN_MEMBER = 3           # claims for a member_id that doesn't exist
ERR_NEGATIVE_BILLED = 2          # claims with a negative billed amount
ERR_DISCHARGE_BEFORE_ADMIT = 2   # visits that end before they begin

# id, NPI (real ones start with 1 or 2), name, city, beds, share of visits
HOSPITALS = [
    ("H01", "9000000001", "Quenlow General Hospital", "Alderwick", 420, 35),
    ("H02", "9000000002", "Vostrel Medical Center", "Stonemere", 310, 25),
    ("H03", "9000000003", "Tamrith Community Hospital", "Fernhollow", 140, 15),
    ("H04", "9000000004", "Pellowick Children's Hospital", "Alderwick", 160, 0),
    ("H05", "9000000005", "Brindlemoor Hospital", "Quillport", 180, 25),
    ("H06", "9000000006", "Zelkwood Rehabilitation Center", "Larkhaven", 80, 0),
]
OUTSIDE_NPIS = ["9000000101", "9000000102", "9000000103"]

# id, name, monthly premium, share of members
PLANS = [
    ("PL-01", "Essential", "320.00", 45),
    ("PL-02", "Standard", "450.00", 35),
    ("PL-03", "Premier", "640.00", 20),
]

# reason: how common, ages, gender (None = any), visit type shares
# (inpatient, emergency, outpatient), nights in hospital, inpatient bill
# (base, per night), same-day bill range
REASONS = {
    "Pneumonia":        (6.5, (1, 99), None, (65, 25, 10), (2, 7), (8000, 4500), (600, 2800)),
    "Heart failure":    (20, (50, 99), None, (60, 20, 20), (3, 8), (10000, 5000), (700, 3500)),
    "Childbirth":       (24, (18, 44), "F", (100, 0, 0), (1, 4), (9000, 3000), None),
    "Hip replacement":  (14, (55, 95), None, (85, 0, 15), (1, 4), (32000, 5000), (22000, 32000)),
    "Chest pain":       (21, (18, 99), None, (10, 65, 25), (1, 2), (7000, 4000), (900, 4500)),
    "Asthma":           (13, (2, 70), None, (15, 40, 45), (1, 3), (5000, 3000), (250, 1800)),
    "Fracture":         (15, (3, 99), None, (20, 45, 35), (1, 5), (12000, 4000), (500, 3500)),
    "Appendicitis":     (5, (5, 70), None, (100, 0, 0), (1, 3), (18000, 4000), None),
    "Sepsis":           (2, (1, 99), None, (100, 0, 0), (5, 14), (20000, 6500), None),
    "COPD flare-up":    (14, (45, 99), None, (45, 35, 20), (2, 6), (7500, 4000), (500, 2500)),
}
ONCE_ONLY = {"Childbirth", "Hip replacement", "Appendicitis"}
REHAB_REASONS = {"Hip replacement", "Fracture"}

NICKNAMES = {
    "F": {"Katherine": "Kathy", "Elizabeth": "Liz", "Margaret": "Peggy", "Jennifer": "Jen",
          "Patricia": "Pat", "Deborah": "Debbie", "Rebecca": "Becky", "Susan": "Sue",
          "Christine": "Chris", "Victoria": "Vicky"},
    "M": {"William": "Bill", "Robert": "Bob", "Richard": "Rick", "James": "Jim",
          "Michael": "Mike", "Thomas": "Tom", "Joseph": "Joe", "Charles": "Chuck",
          "Anthony": "Tony", "Edward": "Ted"},
}

# The example told on the docs site, included as one of the nickname matches
STORY = {
    "first": "Katherine", "nickname": "Kathy", "last": "Jones", "gender": "F",
    "birth": date(1980, 4, 12), "zip": "00001", "plan": "PL-02",
    "hospital": "H01", "reason": "Pneumonia",
    "admit": date(2026, 11, 8), "discharge": date(2026, 11, 10),
    "billed": Decimal("18400.00"), "paid": Decimal("14200.00"),
}
# =============================================================================

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / "local"
START_DATE = END_DATE - timedelta(days=DAYS_OF_HISTORY - 1)
LAST_MOMENT = datetime.combine(END_DATE, time(23, 59, 59))
DAY = timedelta(days=1)

rng = random.Random(SEED)
fake = Faker("en_US")
fake.seed_instance(SEED)


def moment(day, first_hour=0, last_hour=23):
    """A random time on the given day."""
    return datetime.combine(day, time(rng.randint(first_hour, last_hour),
                                      rng.randrange(60), rng.randrange(60)))


def day_between(first, last):
    return first + timedelta(days=rng.randint(0, (last - first).days))


def pick(options, weights):
    return rng.choices(options, weights=weights)[0]


def money(low, high):
    return Decimal(rng.randint(int(low * 100), int(high * 100))) / 100


# --- People ------------------------------------------------------------------

def make_people():
    """One dict per real person, noting which systems know them."""
    used = {(STORY["last"], STORY["birth"])}

    def person(kind, nickname=False):
        gender = rng.choice("FM")
        while True:
            last = fake.last_name()
            low, high = (25, 85) if nickname else (1, 92)
            birth = END_DATE - timedelta(days=rng.randint(low * 365 + 100, high * 365))
            if (last, birth) not in used:      # nobody matches by accident
                break
        used.add((last, birth))
        if nickname:
            first = rng.choice(sorted(NICKNAMES[gender]))
        else:
            first = fake.first_name_female() if gender == "F" else fake.first_name_male()
        zip_code = f"{rng.randint(1, 99):05d}"
        return {"kind": kind, "gender": gender, "first": first, "last": last,
                "birth": birth, "zip": zip_code, "member_first": first,
                "member_zip": zip_code, "story": False}

    people = [person("exact") for _ in range(EXACT_MATCHES)]

    story = person("nickname", nickname=True)
    story.update(gender=STORY["gender"], first=STORY["first"], last=STORY["last"],
                 birth=STORY["birth"], zip=STORY["zip"], member_first=STORY["nickname"],
                 member_zip=STORY["zip"], story=True)
    people.append(story)
    for _ in range(NICKNAME_MATCHES - 1):
        p = person("nickname", nickname=True)
        p["member_first"] = NICKNAMES[p["gender"]][p["first"]]
        people.append(p)

    for _ in range(MOVED_MATCHES):
        p = person("zip_differs")
        while p["member_zip"] == p["zip"]:
            p["member_zip"] = f"{rng.randint(1, 99):05d}"
        people.append(p)

    for _ in range(TWIN_PAIRS):
        one = person("twin")
        two = dict(one, gender=rng.choice("FM"))
        while two["first"] == one["first"]:
            two["first"] = (fake.first_name_female() if two["gender"] == "F"
                            else fake.first_name_male())
        two["member_first"] = two["first"]
        people += [one, two]

    people += [person("hospital_only") for _ in range(HOSPITAL_ONLY)]
    people += [person("insurer_only") for _ in range(INSURER_ONLY)]

    # Hand out each system's codes in its own random order
    for field, prefix, missing in (("patient_id", "P", "insurer_only"),
                                   ("member_id", "M", "hospital_only")):
        group = [p for p in people if p["kind"] != missing]
        rng.shuffle(group)
        for number, p in enumerate(group, 1):
            p[field] = f"{prefix}{number:06d}"
    for p in people:
        p["busy"] = []        # days already taken, so stays never overlap
        p["had"] = set()      # reasons that can only happen once
        if p["kind"] != "hospital_only":
            p["plan"] = STORY["plan"] if p["story"] else pick(
                [x[0] for x in PLANS], [x[3] for x in PLANS])
            # Coverage always starts before the history does, on the 1st of a month
            p["cover_start"] = date(rng.randint(2023, 2025), rng.randint(1, 12), 1)
            # Some insurer-only members have left; matched people are always covered
            left = p["kind"] == "insurer_only" and rng.random() < 0.10
            p["cover_end"] = date(2026, rng.randint(2, 9), 1) - DAY if left else None
    return people


# --- Visits ------------------------------------------------------------------

def is_free(p, first, last):
    return all(last < a or first > b for a, b in p["busy"])


def pick_reason(age, gender, had):
    """A reason that suits this person. HAD holds once-only reasons already used."""
    options = [r for r, (_, (low, high), only, *_rest) in REASONS.items()
               if low <= age <= high and only in (None, gender) and r not in had]
    return pick(options, [REASONS[r][0] for r in options])


def pick_hospital(age, reason, kind):
    if age < 18 and rng.random() < 0.75:
        return "H04"
    if reason in REHAB_REASONS and kind != "Emergency" and rng.random() < 0.20:
        return "H06"
    return pick([h[0] for h in HOSPITALS], [h[5] for h in HOSPITALS])


def make_visit(p, admitted_now=False):
    """One believable visit for this person, or None if no free dates were found."""
    age = (END_DATE - p["birth"]).days // 365
    reason = pick_reason(age, p["gender"], p["had"])
    _, _, _, type_shares, nights, _, _ = REASONS[reason]
    kind = "Inpatient" if admitted_now else pick(
        ["Inpatient", "Emergency", "Outpatient"], type_shares)

    if kind == "Inpatient":
        stay = rng.randint(*nights)
    elif kind == "Emergency":
        stay = 1 if rng.random() < 0.10 else 0      # a few stay past midnight
    else:
        stay = 0

    for _ in range(20):
        if admitted_now:
            admit, discharge = END_DATE - timedelta(days=rng.randint(0, 2)), None
        else:
            admit = day_between(START_DATE, END_DATE - timedelta(days=stay))
            discharge = admit + timedelta(days=stay)
        if is_free(p, admit - DAY, (discharge or END_DATE) + DAY):
            break
    else:
        return None

    return add_visit(p, pick_hospital(age, reason, kind), kind, reason, admit, discharge)


def add_visit(p, hospital, kind, reason, admit, discharge):
    p["busy"].append((admit, discharge or END_DATE))
    if reason in ONCE_ONLY:
        p["had"].add(reason)
    created = moment(admit, 0, 17)
    if discharge is None:
        updated = created
    elif discharge == admit:
        updated = created + timedelta(minutes=rng.randint(45, 330))
    else:
        updated = moment(discharge, 9, 18)
    return {"person": p, "hospital": hospital, "kind": kind, "reason": reason,
            "admit": admit, "discharge": discharge, "created": created,
            "updated": updated, "story": False}


def make_visits(people):
    patients = [p for p in people if p["kind"] != "insurer_only"]
    visits = []

    story = next(p for p in patients if p["story"])
    v = add_visit(story, STORY["hospital"], "Inpatient", STORY["reason"],
                  STORY["admit"], STORY["discharge"])
    v["story"] = True
    visits.append(v)

    others = [p for p in patients if not p["story"]]
    for p in rng.sample(others, STILL_ADMITTED):
        visits.append(make_visit(p, admitted_now=True))
    visits += [make_visit(p) for p in others if not p["busy"]]    # everyone visits once

    weights = [rng.paretovariate(1.8) for _ in others]            # some come back often
    while len(visits) < VISITS:
        p = pick(others, weights)
        if len(p["busy"]) < 10:
            v = make_visit(p)
            if v:
                visits.append(v)

    visits.sort(key=lambda v: (v["created"], v["person"]["patient_id"]))
    for number, v in enumerate(visits, 1):
        v["visit_id"] = f"V{number:08d}"
    return visits


# --- Claims ------------------------------------------------------------------

def bill(reason, kind, nights):
    _, _, _, _, usual_nights, (base, per_night), same_day = REASONS[reason]
    if kind == "Inpatient":
        nights = max(nights, usual_nights[0])
        return money(0.85 * (base + per_night * nights), 1.15 * (base + per_night * nights))
    return money(*same_day)


def make_claims(people, visits):
    npi = {h[0]: h[1] for h in HOSPITALS}
    claims = []

    def add(p, claim_npi, service, billed, ready, open_stay=False, story=False):
        created = min(moment(ready, 8, 17) + timedelta(days=rng.randint(1, 4)), LAST_MOMENT)
        claims.append({"member": p["member_id"], "npi": claim_npi, "service": service,
                       "billed": billed, "paid": None, "status": None, "created": created,
                       "open": open_stay, "story": story})

    for v in visits:
        p = v["person"]
        if "member_id" not in p:
            continue
        end = v["discharge"] or END_DATE
        billed = STORY["billed"] if v["story"] else bill(
            v["reason"], v["kind"], (end - v["admit"]).days)
        add(p, npi[v["hospital"]], v["admit"], billed, end,
            open_stay=v["discharge"] is None, story=v["story"])

    covered = [p for p in people if "member_id" in p and p["cover_end"] is None]
    weights = [5 if p["kind"] == "insurer_only" else 1 for p in covered]
    outside = 0
    while outside < OUTSIDE_CLAIMS:
        p = pick(covered, weights)
        day = day_between(START_DATE, END_DATE)
        if not is_free(p, day - DAY, day + DAY):
            continue
        p["busy"].append((day, day))
        big = rng.random() < 0.3
        add(p, rng.choice(OUTSIDE_NPIS), day, money(9000, 38000) if big else money(250, 4500), day)
        outside += 1

    # Statuses, using exact shares rather than chance
    total = len(claims)
    pending = round(total * PENDING_SHARE)
    recent_from = END_DATE - timedelta(days=13)
    chosen = [c for c in claims if c["open"]]        # still in hospital, so not settled
    recent = [c for c in claims if c["service"] >= recent_from and not c["open"] and not c["story"]]
    older = [c for c in claims if c["service"] < recent_from and not c["story"]]
    recent_wanted = round(pending * PENDING_RECENT_SHARE) - len(chosen)
    chosen += rng.sample(recent, recent_wanted)
    chosen += rng.sample(older, pending - len(chosen))
    for c in chosen:
        c["status"] = "Pending"
    rest = [c for c in claims if c["status"] is None and not c["story"]]
    for c in rng.sample(rest, round(total * DENIED_SHARE)):
        c["status"] = "Denied"

    for c in claims:
        c["status"] = c["status"] or "Paid"
        if c["story"]:
            c["paid"] = STORY["paid"]
        elif c["status"] == "Paid":
            share = Decimal(str(round(rng.uniform(*PAID_RATIO), 4)))
            c["paid"] = (c["billed"] * share).quantize(Decimal("0.01"))
        c["updated"] = c["created"] if c["status"] == "Pending" else min(
            c["created"] + timedelta(days=rng.randint(3, 20), hours=rng.randint(0, 5)), LAST_MOMENT)

    claims.sort(key=lambda c: (c["created"], c["member"]))
    for number, c in enumerate(claims, 1):
        c["claim_id"] = f"C{number:08d}"
    return claims


# --- Planted errors ----------------------------------------------------------

def plant_errors(visits, claims):
    # Bad dates go on patients who aren't members, so no claim depends on them
    candidates = [v for v in visits if v["kind"] == "Inpatient" and v["discharge"]
                  and "member_id" not in v["person"] and v["admit"] > START_DATE + 7 * DAY]
    for v in rng.sample(candidates, ERR_DISCHARGE_BEFORE_ADMIT):
        v["discharge"] = v["admit"] - timedelta(days=rng.randint(1, 5))

    # Each bad claim has exactly one thing wrong with it
    paid = [c for c in claims if c["status"] == "Paid" and not c["story"]]
    bad = rng.sample(paid, ERR_DUPLICATE_CLAIMS + ERR_BLANK_MEMBER
                     + ERR_UNKNOWN_MEMBER + ERR_NEGATIVE_BILLED)
    duplicates = [bad.pop() for _ in range(ERR_DUPLICATE_CLAIMS)]
    for _ in range(ERR_BLANK_MEMBER):
        bad.pop()["member"] = None
    for number in range(ERR_UNKNOWN_MEMBER):
        bad.pop()["member"] = f"M99990{number + 1}"
    for c in bad:
        c["billed"] = -c["billed"]
    claims += [dict(c) for c in duplicates]


# --- Rows for each table -----------------------------------------------------

def make_rows(people, visits, claims):
    setup = datetime(2023, 1, 3, 9, 0, 0)
    first_visit = {}
    for v in visits:
        first_visit.setdefault(v["person"]["patient_id"], v["created"])

    patients, members = [], []
    for p in people:
        if "patient_id" in p:
            first = first_visit[p["patient_id"]]
            if rng.random() < 0.5:      # registered on arrival
                created = first - timedelta(minutes=rng.randint(5, 40))
            else:                       # already known to the hospital
                created = moment(day_between(max(p["birth"], date(2023, 1, 9)),
                                             first.date() - DAY), 8, 17)
            updated = created
            if p["kind"] == "zip_differs":      # the hospital has the new address
                updated = max(created, first)
            patients.append((p["patient_id"], p["first"], p["last"], p["birth"], p["gender"],
                             p["zip"], created, updated))
        if "member_id" in p:
            created = moment(p["cover_start"] - timedelta(days=rng.randint(3, 30)), 8, 17)
            updated = moment(p["cover_end"], 8, 17) if p["cover_end"] else created
            members.append((p["member_id"], p["member_first"], p["last"], p["birth"], p["gender"],
                            p["member_zip"], p["plan"], p["cover_start"], p["cover_end"],
                            created, updated))
    return {
        "hospital.hospitals": [(*h[:5], setup, setup) for h in HOSPITALS],
        "hospital.patients": sorted(patients),
        "hospital.visits": [(v["visit_id"], v["person"]["patient_id"], v["hospital"], v["admit"],
                             v["discharge"], v["kind"], v["reason"], v["created"], v["updated"])
                            for v in visits],
        "insurance.plans": [(i, name, Decimal(premium), setup, setup)
                            for i, name, premium, _ in PLANS],
        "insurance.members": sorted(members, key=lambda m: m[0]),
        "insurance.claims": [(c["claim_id"], c["member"], c["npi"], c["service"], c["billed"],
                              c["paid"], c["status"], c["created"], c["updated"])
                             for c in claims],
    }


def generate():
    """Build everything in memory. Returns the rows per table and the answer key."""
    people = make_people()
    visits = make_visits(people)
    claims = make_claims(people, visits)
    plant_errors(visits, claims)
    rows = make_rows(people, visits, claims)
    answers = sorted((p["patient_id"], p["member_id"], p["kind"]) for p in people
                     if "patient_id" in p and "member_id" in p)
    return rows, answers


# --- Database ----------------------------------------------------------------

COLUMNS = {
    "hospital.hospitals": "hospital_id, npi, hospital_name, city, beds, created_at, updated_at",
    "hospital.patients": "patient_id, first_name, last_name, birth_date, gender, zip_code, "
                         "created_at, updated_at",
    "hospital.visits": "visit_id, patient_id, hospital_id, admit_date, discharge_date, "
                       "visit_type, visit_reason, created_at, updated_at",
    "insurance.plans": "plan_id, plan_name, monthly_premium, created_at, updated_at",
    "insurance.members": "member_id, first_name, last_name, birth_date, gender, zip_code, "
                         "plan_id, coverage_start, coverage_end, created_at, updated_at",
    "insurance.claims": "claim_id, member_id, provider_npi, service_date, billed_amount, "
                        "paid_amount, claim_status, created_at, updated_at",
}
# Parents before children; emptied in the opposite order
DATABASES = {
    "hospital_db": ["hospital.hospitals", "hospital.patients", "hospital.visits"],
    "insurance_db": ["insurance.plans", "insurance.members", "insurance.claims"],
}


def connect(database):
    import mssql_python
    from azure.identity import AzureCliCredential

    notes = (LOCAL / "environment.md").read_text(encoding="utf-8")
    server = re.search(r"[\w-]+\.database\.windows\.net", notes)
    if not server:
        raise SystemExit("No server name found in local/environment.md")
    # A sleeping database refuses the first connection while it wakes up
    retry = mssql_python.RetryPolicy(max_attempts=10, base_delay=5)
    return mssql_python.connect(
        f"Server={server.group()};Database={database};Encrypt=yes;",
        token_provider=AzureCliCredential(process_timeout=60), timeout=60, retry_policy=retry)


def load(rows, reset):
    connections = {}
    try:
        for database, tables in DATABASES.items():
            print(f"Connecting to {database} (may take a minute if it is asleep)")
            connections[database] = connect(database)
            if not reset:
                cursor = connections[database].cursor()
                for table in tables:
                    if cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]:
                        raise SystemExit(f"{table} already has data. Use --reset to replace it.")
        for database, tables in DATABASES.items():
            # One transaction: if anything fails, this database is left as it was
            connection = connections[database]
            cursor = connection.cursor()
            try:
                if reset:
                    for table in reversed(tables):
                        cursor.execute(f"DELETE FROM {table}")
                for table in tables:
                    marks = ", ".join("?" * len(rows[table][0]))
                    cursor.executemany(
                        f"INSERT INTO {table} ({COLUMNS[table]}) VALUES ({marks})", rows[table])
                    print(f"  {table}: {len(rows[table]):,} rows")
                connection.commit()
            except Exception:
                connection.rollback()
                raise
    finally:
        for connection in connections.values():
            connection.close()


def main():
    parser = argparse.ArgumentParser(description="Fill both source databases with made-up data.")
    parser.add_argument("--reset", action="store_true", help="empty all six tables first")
    args = parser.parse_args()

    rows, answers = generate()
    load(rows, args.reset)

    LOCAL.mkdir(exist_ok=True)
    with open(LOCAL / "answer_key.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["patient_id", "member_id", "match_type"])
        writer.writerows(answers)
    print(f"Answer key: {len(answers):,} true matches {dict(Counter(a[2] for a in answers))}")


if __name__ == "__main__":
    main()
