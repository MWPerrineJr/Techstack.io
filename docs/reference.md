# Reference material

> Moved from the `sessions.md` appendix on 2026-12-02. Dropped from the
> appendix: policy copies (use `docs/expense_policy.md` and
> `config/policy.yaml`, which is newer), and the `.env` template, `.gitignore`
> and employees copies (the real files exist). The reference dataset
> (328 claims) differs from the generated one (330 claims); see `sessions.md`.
> `validate.py` below is the PEP 8 refactor exercise.

### Large data files (not embedded)
`expense_reports.csv`, `expense_reports.xlsx`, `expense_reports.json` and `ground_truth_labels.csv` are too large to paste here. Save them from the chat downloads into `data/raw/`. If they're lost, rerun the reference generator below; it reproduces them exactly (seed 42):
```bash
uv run python scripts/generate_reference_data.py
uv run python scripts/validate.py
```

## Answer key — try notebook 01 before reading this
This is the reference code that produced the dataset. Build your own generator in `01_generate_data.ipynb` first, then compare.

### Reference data generator
Save as: `scripts/generate_reference_data.py`

````python
"""Reference generator for Techstack.io synthetic expense data.

Produces the answer-key dataset Michael's notebook 01 will be checked against.
Seeded for reproducibility. Reads limits from config/policy.yaml.
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
SEED = 42
OUT_OF_POLICY_RATE = 0.25
BORDERLINE_RATE = 0.05
WINDOW_START, WINDOW_END = date(2026, 5, 1), date(2026, 10, 31)
TODAY = date(2026, 11, 12)

rng = random.Random(SEED)
policy = yaml.safe_load((ROOT / "config/policy.yaml").read_text())
CAT = policy["categories"]
HIGH_COST = set(policy["city_tiers"]["high_cost"])

# ---------------------------------------------------------------- employees
EMPLOYEES = [
    # id,   name,            title,                       dept,          home city,           manager
    (
        "E001",
        "Priya Raman",
        "Director of Engineering",
        "Engineering",
        "Austin, TX",
        "E010",
    ),
    (
        "E002",
        "Kevin Ortiz",
        "Senior Software Engineer",
        "Engineering",
        "Austin, TX",
        "E001",
    ),
    (
        "E003",
        "Lena Brooks",
        "ML Engineer",
        "Engineering",
        "Denver, CO",
        "E001",
    ),
    ("E004", "Dana Whitfield", "VP of Sales", "Sales", "Chicago, IL", "E010"),
    (
        "E005",
        "Jamal Carter",
        "Account Executive",
        "Sales",
        "Dallas, TX",
        "E004",
    ),
    (
        "E006",
        "Sofia Nguyen",
        "Account Executive",
        "Sales",
        "San Francisco, CA",
        "E004",
    ),
    (
        "E007",
        "Ethan Kim",
        "Marketing Manager",
        "Marketing",
        "New York, NY",
        "E010",
    ),
    (
        "E008",
        "Rachel Adler",
        "Content Strategist",
        "Marketing",
        "Seattle, WA",
        "E007",
    ),
    (
        "E009",
        "Tom Becker",
        "Operations Manager",
        "Operations",
        "San Antonio, TX",
        "E010",
    ),
    (
        "E010",
        "Marcus Hale",
        "Chief Financial Officer",
        "Finance",
        "San Antonio, TX",
        "BOARD",
    ),
]
TRAVEL_PROB = {
    "Sales": 0.7,
    "Marketing": 0.5,
    "Engineering": 0.3,
    "Operations": 0.4,
    "Finance": 0.3,
}

CITIES = [
    "New York, NY",
    "San Francisco, CA",
    "Boston, MA",
    "Seattle, WA",
    "Washington, DC",
    "Los Angeles, CA",
    "Austin, TX",
    "Dallas, TX",
    "Chicago, IL",
    "Denver, CO",
    "Atlanta, GA",
    "Phoenix, AZ",
    "Nashville, TN",
    "San Antonio, TX",
]
CLIENTS = [
    "Acme Corp",
    "Globex",
    "Initech",
    "Umbrella Health",
    "Stark Logistics",
    "Wayne Financial",
    "Hooli",
    "Vandelay Industries",
    "Soylent Foods",
    "Cyberdyne Systems",
]
CLIENT_PEOPLE = [
    "Alex Morgan",
    "Jordan Lee",
    "Taylor Reed",
    "Casey Patel",
    "Riley Chen",
    "Morgan Diaz",
    "Avery Shah",
    "Quinn Foster",
    "Drew Kowalski",
    "Jamie Ito",
]
CONFERENCES = [
    "AWS re:Invent",
    "SaaStr Annual",
    "Data + AI Summit",
    "Dreamforce",
    "Content Marketing World",
    "PyData Global",
    "Gartner Data & Analytics Summit",
]
MERCHANTS = {
    "Airfare": [
        "Delta Air Lines",
        "United Airlines",
        "American Airlines",
        "Southwest Airlines",
        "Alaska Airlines",
    ],
    "Lodging": [
        "Marriott",
        "Hilton",
        "Hyatt",
        "Courtyard by Marriott",
        "Hampton Inn",
        "Westin",
    ],
    "Meals": [
        "Starbucks",
        "Panera Bread",
        "Chipotle",
        "Hotel Restaurant",
        "Sweetgreen",
        "Local Diner",
    ],
    "Client Meals": [
        "Capital Grille",
        "Ruth's Chris Steak House",
        "Fogo de Chao",
        "Eddie V's",
        "Nobu",
        "The Mercer Kitchen",
    ],
    "Ground Transport": [
        "Uber",
        "Lyft",
        "Yellow Cab",
        "Enterprise Rent-A-Car",
        "Hertz",
        "Airport Parking",
    ],
    "Conference": ["Conference Registration"],  # replaced by event name
    "Software": policy["categories"]["Software"]["approved_vendors"],
    "Home Office": ["Amazon", "Best Buy", "IKEA", "Staples", "Apple Store"],
    "Office Supplies": ["Staples", "Office Depot", "Amazon", "Target"],
}
HOME_OFFICE_ITEMS = [
    "External monitor",
    "Ergonomic chair",
    "Standing desk converter",
    "Docking station",
    "Webcam and headset",
    "Keyboard and mouse",
]
SUPPLY_ITEMS = [
    "Notebooks and pens",
    "Printer ink",
    "Whiteboard markers",
    "Shipping supplies",
    "Desk organizers",
]


def money(x: float) -> float:
    return round(x, 2)


def rand_date(start: date, end: date) -> date:
    return start + timedelta(days=rng.randint(0, (end - start).days))


def tier(city: str) -> str:
    return "high_cost" if city in HIGH_COST else "standard"


def mileage_rate(d: date) -> float:
    for r in CAT["Mileage"]["rates"]:
        if date.fromisoformat(r["from"]) <= d <= date.fromisoformat(r["to"]):
            return r["rate"]
    raise ValueError(d)


def blank(category: str, d: date, city: str) -> dict:
    return dict(
        expense_date=d,
        category=category,
        merchant="",
        description="",
        business_purpose="",
        amount=0.0,
        city=city,
        nights=None,
        attendees=None,
        attendee_names="",
        fare_class="",
        flight_hours=None,
        rental_class="",
        miles=None,
        preapproved=False,
        receipt_attached=True,
    )


# ------------------------------------------------- clean (in-policy) line items
# Clean amounts stay below 90% of any cap so they never look "near cap".
def clean_item(
    category: str, d: date, city: str, purpose: str, nights: int = 1
) -> dict:
    c = blank(category, d, city)
    c["business_purpose"] = purpose
    if category == "Airfare":
        c.update(
            merchant=rng.choice(MERCHANTS["Airfare"]),
            fare_class="Economy",
            flight_hours=round(rng.uniform(1.2, 4.8), 1),
            amount=money(rng.uniform(180, 650)),
            description=f"Round-trip economy airfare to {city}",
        )
    elif category == "Lodging":
        cap = CAT["Lodging"]["nightly_cap"][tier(city)]
        nightly = rng.uniform(0.55 * cap, 0.89 * cap)
        c.update(
            merchant=rng.choice(MERCHANTS["Lodging"]),
            nights=nights,
            amount=money(nightly * nights),
            description=f"Hotel, {nights} night(s) at ${nightly:,.2f}/night",
        )
    elif category == "Meals":
        c.update(
            merchant=rng.choice(MERCHANTS["Meals"]),
            amount=money(
                rng.uniform(18, 0.89 * CAT["Meals"]["daily_per_diem"])
            ),
            description="Traveler meals for the day",
        )
    elif category == "Client Meals":
        n = rng.randint(2, 5)
        client = rng.choice(CLIENTS)
        names = rng.sample(CLIENT_PEOPLE, n - 1)
        pp = rng.uniform(35, 0.89 * CAT["Client Meals"]["per_person_cap"])
        c.update(
            merchant=rng.choice(MERCHANTS["Client Meals"]),
            attendees=n,
            attendee_names="; ".join(f"{p} ({client})" for p in names)
            + "; employee",
            amount=money(pp * n),
            description=f"Client dinner with {client}, {n} attendees",
        )
        c["business_purpose"] = (
            f"Dinner with {client} team to discuss {rng.choice(['renewal', 'expansion', 'pilot results', 'Q4 roadmap', 'contract terms'])}"
        )
    elif category == "Ground Transport":
        if rng.random() < 0.25:
            rc = rng.choice(CAT["Ground Transport"]["allowed_rental_classes"])
            c.update(
                merchant=rng.choice(["Enterprise Rent-A-Car", "Hertz"]),
                rental_class=rc,
                amount=money(rng.uniform(120, 380)),
                description=f"{rc} rental car",
            )
        else:
            c.update(
                merchant=rng.choice(
                    ["Uber", "Lyft", "Yellow Cab", "Airport Parking"]
                ),
                amount=money(rng.uniform(12, 85)),
                description="Ride to client site / airport",
            )
    elif category == "Mileage":
        miles = rng.randint(20, 180)
        c.update(
            merchant="Personal vehicle",
            miles=miles,
            amount=money(miles * mileage_rate(d)),
            description=f"{miles} business miles at ${mileage_rate(d)}/mile",
            receipt_attached=False,
        )
    elif category == "Conference":
        conf = rng.choice(CONFERENCES)
        c.update(
            merchant=conf,
            preapproved=True,
            amount=money(
                rng.uniform(300, 0.89 * CAT["Conference"]["per_event_cap"])
            ),
            description=f"{conf} registration",
        )
        c["business_purpose"] = (
            f"Attend {conf} for training and customer networking"
        )
    elif category == "Software":
        v = rng.choice(MERCHANTS["Software"])
        c.update(
            merchant=v,
            amount=money(rng.uniform(10, 300)),
            description=f"{v} monthly subscription",
        )
    elif category == "Home Office":
        item = rng.choice(HOME_OFFICE_ITEMS)
        c.update(
            merchant=rng.choice(MERCHANTS["Home Office"]),
            amount=money(
                rng.uniform(40, 0.89 * CAT["Home Office"]["per_purchase_cap"])
            ),
            description=item,
        )
    elif category == "Office Supplies":
        c.update(
            merchant=rng.choice(MERCHANTS["Office Supplies"]),
            amount=money(
                rng.uniform(
                    8, 0.89 * CAT["Office Supplies"]["per_purchase_cap"]
                )
            ),
            description=rng.choice(SUPPLY_ITEMS),
        )
    # receipts: always for > threshold, mostly for small items
    thr = policy["submission"]["receipt_required_over"]
    if category != "Mileage":
        c["receipt_attached"] = (
            True if c["amount"] > thr else rng.random() < 0.8
        )
    return c


# --------------------------------------------------------------- reports
def build_reports():
    reports, claims = [], []
    for emp_id, name, title, dept, home, mgr in EMPLOYEES:
        for r in range(1, 11):
            report_id = f"R-{emp_id}-{r:02d}"
            travel = rng.random() < TRAVEL_PROB[dept]
            items: list[dict] = []
            if travel:
                dest = rng.choice([c for c in CITIES if c != home])
                start = rand_date(
                    WINDOW_START, WINDOW_END - timedelta(days=40)
                )
                while (
                    start.weekday() > 2
                ):  # trips start Mon–Wed so they end on weekdays
                    start += timedelta(days=1)
                nights = rng.randint(1, 3)
                end = start + timedelta(days=nights)
                is_conf = (
                    dept in ("Engineering", "Marketing") and rng.random() < 0.4
                )
                client = rng.choice(CLIENTS)
                purpose = (
                    f"Attend conference in {dest}"
                    if is_conf
                    else f"On-site visit with {client} in {dest}"
                )
                title_txt = purpose
                items.append(clean_item("Airfare", start, dest, purpose))
                items.append(
                    clean_item("Lodging", start, dest, purpose, nights=nights)
                )
                if is_conf:
                    items.append(
                        clean_item("Conference", start, dest, purpose)
                    )
                for k in range(rng.randint(0, 2)):
                    items.append(
                        clean_item(
                            "Meals",
                            start + timedelta(days=min(k, nights)),
                            dest,
                            purpose,
                        )
                    )
                if dept == "Sales" and rng.random() < 0.7:
                    items.append(
                        clean_item(
                            "Client Meals",
                            start + timedelta(days=rng.randint(0, nights)),
                            dest,
                            purpose,
                        )
                    )
                if rng.random() < 0.5:
                    items.append(
                        clean_item("Ground Transport", start, dest, purpose)
                    )
                items = items[:5]
                last = end
            else:
                month_end = rand_date(
                    WINDOW_START + timedelta(days=25), WINDOW_END
                )
                title_txt = f"Local expenses through {month_end:%b %d, %Y}"
                pool = {
                    "Sales": [
                        "Client Meals",
                        "Client Meals",
                        "Mileage",
                        "Ground Transport",
                        "Office Supplies",
                    ],
                    "Marketing": [
                        "Software",
                        "Client Meals",
                        "Office Supplies",
                        "Home Office",
                        "Mileage",
                    ],
                    "Engineering": [
                        "Software",
                        "Software",
                        "Home Office",
                        "Office Supplies",
                    ],
                    "Operations": [
                        "Mileage",
                        "Office Supplies",
                        "Home Office",
                        "Ground Transport",
                    ],
                    "Finance": [
                        "Software",
                        "Office Supplies",
                        "Mileage",
                        "Client Meals",
                    ],
                }[dept]
                for _ in range(rng.randint(1, 4)):
                    cat = rng.choice(pool)
                    d = month_end - timedelta(days=rng.randint(0, 25))
                    purpose = {
                        "Client Meals": "",  # set inside clean_item
                        "Mileage": f"Drive to {rng.choice(CLIENTS)} office for meeting",
                        "Software": "Tool required for daily work",
                        "Home Office": "Remote work setup",
                        "Office Supplies": "Team office supplies",
                        "Ground Transport": f"Rideshare to {rng.choice(CLIENTS)} meeting",
                    }[cat]
                    items.append(clean_item(cat, d, home, purpose))
                last = max(i["expense_date"] for i in items)
            submitted = min(last + timedelta(days=rng.randint(2, 20)), TODAY)
            reports.append(
                dict(
                    report_id=report_id,
                    employee_id=emp_id,
                    report_title=title_txt,
                    report_type="travel" if travel else "local",
                    submitted_date=submitted,
                )
            )
            for n, it in enumerate(items, 1):
                it.update(
                    report_id=report_id,
                    employee_id=emp_id,
                    line_no=n,
                    claim_id=f"{report_id}-L{n}",
                    submitted_date=submitted,
                    in_policy=True,
                    violation_type="",
                    expected_decision="approve",
                    review_reason="",
                    is_borderline=False,
                    label_note="",
                )
                claims.append(it)
    return reports, claims


# -------------------------------------------------------- violation injectors
PROHIBITED_TEMPLATES = [
    (
        "Meals",
        "Pinstripe Bar & Lounge",
        "Drinks with coworkers after work, no clients present",
        "ALCOHOL_NO_CLIENT",
        (45, 160),
    ),
    (
        "Home Office",
        "Best Buy",
        "AirPods Pro for personal commute",
        "PERSONAL_ITEM",
        (180, 260),
    ),
    (
        "Ground Transport",
        "City Parking Enforcement",
        "Parking ticket near client office",
        "FINE",
        (40, 120),
    ),
    (
        "Lodging",
        "Hotel Spa",
        "Spa massage during trip",
        "WELLNESS_ENTERTAINMENT",
        (90, 220),
    ),
    (
        "Lodging",
        "Marriott",
        "In-room movies",
        "WELLNESS_ENTERTAINMENT",
        (18, 40),
    ),
    (
        "Airfare",
        "Delta Air Lines",
        "Airfare for spouse to join trip",
        "FAMILY_TRAVEL",
        (220, 560),
    ),
    (
        "Office Supplies",
        "Amazon",
        "Amazon gift card for team member birthday",
        "GIFT_CARD",
        (50, 100),
    ),
]
WEIGHTS = {
    "over_cap": 0.22,
    "prohibited_category": 0.20,
    "missing_receipt": 0.14,
    "late_submission": 0.12,
    "duplicate": 0.10,
    "split_transaction": 0.07,
    "personal_extension": 0.08,
    "premium_class": 0.07,
}


def replace(c: dict, new: dict) -> None:
    keep = {
        k: c[k]
        for k in (
            "report_id",
            "employee_id",
            "line_no",
            "claim_id",
            "submitted_date",
        )
    }
    c.clear()
    c.update(new)
    c.update(keep)


def inject(claims: list[dict], reports: dict) -> None:
    n = len(claims)
    k = round(OUT_OF_POLICY_RATE * n)
    selected = set(rng.sample(range(n), k))
    locked: set[int] = set()  # partners for duplicate/split — must stay clean
    by_report: dict[str, list[int]] = {}
    for i, c in enumerate(claims):
        by_report.setdefault(c["report_id"], []).append(i)

    for i in sorted(selected):
        c = claims[i]
        rep = reports[c["report_id"]]
        partners = [
            j
            for j in by_report[c["report_id"]]
            if j != i and j not in selected and j not in locked
        ]
        options = dict(WEIGHTS)
        if rep["report_type"] != "travel":
            options.pop("personal_extension")
            options.pop("premium_class")
        earlier = [
            j for j in partners if j < i
        ]  # a duplicate always copies an EARLIER line
        if not earlier:
            options.pop("duplicate", None)
        if not partners:
            options.pop("split_transaction", None)
        if rep["report_type"] == "travel":
            options.pop("split_transaction", None)
        vtype = rng.choices(list(options), weights=list(options.values()))[0]
        d, city, purpose = (
            c["expense_date"],
            c["city"],
            c["business_purpose"] or rep["report_title"],
        )
        note = ""

        if vtype == "over_cap":
            cats = (
                ["Lodging", "Meals", "Client Meals", "Conference"]
                if rep["report_type"] == "travel"
                else ["Client Meals", "Home Office", "Office Supplies"]
            )
            cat = rng.choice(cats)
            new = clean_item(
                cat, d, city, purpose, nights=c.get("nights") or 2
            )
            if cat == "Lodging":
                cap = CAT["Lodging"]["nightly_cap"][tier(city)]
                nightly = cap * rng.uniform(1.15, 1.6)
                new["amount"] = money(nightly * new["nights"])
                new["description"] = (
                    f"Hotel, {new['nights']} night(s) at ${nightly:,.2f}/night"
                )
                note = f"nightly ${nightly:,.2f} > cap ${cap}"
            elif cat == "Meals":
                new["amount"] = money(
                    CAT["Meals"]["daily_per_diem"] * rng.uniform(1.3, 2.4)
                )
                note = f"daily meals ${new['amount']} > ${CAT['Meals']['daily_per_diem']}"
            elif cat == "Client Meals":
                pp = CAT["Client Meals"]["per_person_cap"] * rng.uniform(
                    1.2, 1.9
                )
                new["amount"] = money(pp * new["attendees"])
                note = f"per person ${pp:,.2f} > ${CAT['Client Meals']['per_person_cap']}"
            elif cat == "Conference":
                new["amount"] = money(
                    CAT["Conference"]["per_event_cap"] * rng.uniform(1.1, 1.6)
                )
                note = f"${new['amount']} > event cap ${CAT['Conference']['per_event_cap']}"
            elif cat == "Home Office":
                new["amount"] = money(
                    CAT["Home Office"]["per_purchase_cap"]
                    * rng.uniform(1.2, 2.5)
                )
                new["description"] = rng.choice(
                    [
                        "Premium ergonomic chair",
                        "Ultrawide 49-inch monitor",
                        "Motorized standing desk",
                    ]
                )
                note = f"${new['amount']} > ${CAT['Home Office']['per_purchase_cap']}"
            else:
                new["amount"] = money(
                    CAT["Office Supplies"]["per_purchase_cap"]
                    * rng.uniform(1.3, 2.5)
                )
                note = f"${new['amount']} > ${CAT['Office Supplies']['per_purchase_cap']}"
            new["receipt_attached"] = True

        elif vtype == "prohibited_category":
            cat, merch, desc, code, (lo, hi) = rng.choice(PROHIBITED_TEMPLATES)
            new = blank(cat, d, city)
            new.update(
                merchant=merch,
                description=desc,
                business_purpose=purpose,
                amount=money(rng.uniform(lo, hi)),
                receipt_attached=True,
            )
            if cat == "Airfare":
                new.update(
                    fare_class="Economy",
                    flight_hours=round(rng.uniform(1.5, 4.5), 1),
                )
            note = code

        elif vtype == "missing_receipt":
            new = dict(c)
            if new["category"] == "Mileage" or new["amount"] <= 75:
                new = clean_item(
                    rng.choice(
                        ["Client Meals", "Home Office", "Conference"]
                        if rep["report_type"] == "local"
                        else ["Lodging", "Airfare"]
                    ),
                    d,
                    city,
                    purpose,
                    nights=2,
                )
                if new["category"] == "Conference":
                    new["preapproved"] = True
            new["receipt_attached"] = False
            note = f"${new['amount']} with no receipt"

        elif vtype == "late_submission":
            new = dict(c)
            days_late = rng.randint(65, 120)
            new["expense_date"] = c["submitted_date"] - timedelta(
                days=days_late
            )
            new["description"] = (
                new["description"] + " (missed in earlier report)"
            )
            if new["category"] == "Mileage":
                new["amount"] = money(
                    new["miles"] * mileage_rate(new["expense_date"])
                )
                new["description"] = (
                    f"{new['miles']} business miles at ${mileage_rate(new['expense_date'])}/mile (missed in earlier report)"
                )
            note = f"submitted {days_late} days after expense"

        elif vtype == "duplicate":
            j = rng.choice(earlier)
            locked.add(j)
            new = {k: v for k, v in claims[j].items()}
            note = f"duplicate of {claims[j]['claim_id']}"

        elif vtype == "split_transaction":
            j = rng.choice(partners)
            locked.add(j)
            cap = CAT["Home Office"]["per_purchase_cap"]
            a1 = money(rng.uniform(300, 0.86 * cap))
            a2 = money(rng.uniform(max(cap + 40 - a1, 150), 0.86 * cap))
            merch = rng.choice(["Amazon", "Best Buy", "IKEA"])
            item = rng.choice(
                [
                    "Motorized standing desk",
                    "Dual monitor setup",
                    "Ergonomic workstation bundle",
                ]
            )
            p = blank("Home Office", d, city)
            p.update(
                merchant=merch,
                description=f"{item} (part 1 of 2)",
                business_purpose="Remote work setup",
                amount=a1,
                receipt_attached=True,
            )
            replace(claims[j], p)
            claims[j].update(
                in_policy=True,
                violation_type="",
                expected_decision="approve",
                review_reason="",
                is_borderline=False,
                label_note="",
            )
            new = dict(p)
            new.update(description=f"{item} (part 2 of 2)", amount=a2)
            note = f"split with {claims[j]['claim_id']}: total ${a1 + a2:,.2f} > ${cap}"

        elif vtype == "personal_extension":
            sat = d
            while sat.weekday() != 5:
                sat += timedelta(days=1)
            new = clean_item("Lodging", sat, city, purpose, nights=2)
            new["description"] = (
                "Hotel, stayed Sat–Sun after trip ended to see the city"
            )
            new["business_purpose"] = "Extended stay"
            note = "weekend nights after business trip"

        else:  # premium_class
            new = blank("Airfare", d, city)
            if rng.random() < 0.5:
                new.update(
                    fare_class="Business",
                    flight_hours=round(rng.uniform(2.0, 5.5), 1),
                    preapproved=True,
                )
                note = (
                    f"business class on {new['flight_hours']}h flight (< 6h)"
                )
            else:
                new.update(
                    fare_class=rng.choice(["Business", "First"]),
                    flight_hours=round(rng.uniform(6.5, 11), 1),
                    preapproved=False,
                )
                note = (
                    f"{new['fare_class']} class without pre-approval"
                    if new["fare_class"] == "Business"
                    else "first class is never reimbursed"
                )
            new.update(
                merchant=rng.choice(MERCHANTS["Airfare"]),
                amount=money(rng.uniform(1200, 4800)),
                description=f"Round-trip {new['fare_class'].lower()}-class airfare to {city}",
                business_purpose=purpose,
                receipt_attached=True,
            )

        replace(c, new)
        c.update(
            in_policy=False,
            violation_type=vtype,
            expected_decision="deny",
            review_reason="",
            is_borderline=False,
            label_note=note,
        )

    # ---------------------------------------------------- borderline (human review)
    clean_idx = [
        i for i, c in enumerate(claims) if c["in_policy"] and i not in locked
    ]
    for i in rng.sample(clean_idx, round(BORDERLINE_RATE * n)):
        c = claims[i]
        caps = {
            "Meals": CAT["Meals"]["daily_per_diem"],
            "Home Office": CAT["Home Office"]["per_purchase_cap"],
            "Office Supplies": CAT["Office Supplies"]["per_purchase_cap"],
        }
        if c["category"] in caps and rng.random() < 0.6:
            c["amount"] = money(caps[c["category"]] * rng.uniform(0.92, 0.995))
            c["receipt_attached"] = True
            reason, note = (
                "near_cap",
                f"${c['amount']} within 10% of ${caps[c['category']]}",
            )
        elif c["category"] == "Lodging" and rng.random() < 0.6:
            cap = CAT["Lodging"]["nightly_cap"][tier(c["city"])]
            nightly = cap * rng.uniform(0.92, 0.995)
            c["amount"] = money(nightly * c["nights"])
            c["description"] = (
                f"Hotel, {c['nights']} night(s) at ${nightly:,.2f}/night"
            )
            reason, note = (
                "near_cap",
                f"nightly ${nightly:,.2f} within 10% of ${cap}",
            )
        else:
            c["business_purpose"] = rng.choice(
                ["Business", "Meeting", "Misc", "Work stuff", "Team"]
            )
            reason, note = "vague_purpose", "business purpose too vague"
        c.update(
            is_borderline=True,
            expected_decision="review",
            review_reason=reason,
            label_note=note,
        )

    # high-value in-policy items -> review (POL-5.1)
    thr = policy["escalation"]["high_value_threshold"]
    for c in claims:
        if (
            c["in_policy"]
            and c["amount"] > thr
            and c["expected_decision"] == "approve"
        ):
            c.update(
                expected_decision="review",
                review_reason="high_value",
                label_note=f"${c['amount']:,.2f} > ${thr:,.0f}",
            )


# ----------------------------------------------------------------- export
IMPORT_COLS = [
    "report_id",
    "employee_id",
    "employee_name",
    "department",
    "manager_id",
    "report_title",
    "submitted_date",
    "claim_id",
    "line_no",
    "expense_date",
    "category",
    "merchant",
    "description",
    "business_purpose",
    "amount",
    "currency",
    "city",
    "nights",
    "attendees",
    "attendee_names",
    "fare_class",
    "flight_hours",
    "rental_class",
    "miles",
    "preapproved",
    "receipt_attached",
]
LABEL_COLS = [
    "claim_id",
    "in_policy",
    "violation_type",
    "expected_decision",
    "review_reason",
    "is_borderline",
    "label_note",
]


def main() -> None:
    reports, claims = build_reports()
    rep_by_id = {r["report_id"]: r for r in reports}
    inject(claims, rep_by_id)

    emp = pd.DataFrame(
        EMPLOYEES,
        columns=[
            "employee_id",
            "employee_name",
            "title",
            "department",
            "home_city",
            "manager_id",
        ],
    )
    df = pd.DataFrame(claims).merge(
        emp[["employee_id", "employee_name", "department", "manager_id"]],
        on="employee_id",
    )
    df["report_title"] = df["report_id"].map(
        lambda r: rep_by_id[r]["report_title"]
    )
    df["currency"] = "USD"
    for col in ("expense_date", "submitted_date"):
        df[col] = pd.to_datetime(df[col]).dt.date.astype(str)
    for col in ("nights", "attendees", "miles"):
        df[col] = df[col].astype("Int64")
    df = df.sort_values(["report_id", "line_no"]).reset_index(drop=True)

    out = ROOT / "data/raw"
    out.mkdir(parents=True, exist_ok=True)
    emp.to_csv(out / "employees.csv", index=False)
    imp = df[IMPORT_COLS]
    imp.to_csv(out / "expense_reports.csv", index=False)
    imp.to_excel(
        out / "expense_reports.xlsx", index=False, sheet_name="claims"
    )
    df[LABEL_COLS].to_csv(out / "ground_truth_labels.csv", index=False)

    # JSON: nested reports -> line_items (the shape an API/app upload would use)
    nested = []
    for rid, g in imp.groupby("report_id", sort=True):
        h = g.iloc[0]
        nested.append(
            {
                "report_id": rid,
                "employee_id": h.employee_id,
                "employee_name": h.employee_name,
                "department": h.department,
                "manager_id": h.manager_id,
                "report_title": h.report_title,
                "submitted_date": h.submitted_date,
                "currency": "USD",
                "line_items": json.loads(
                    g.drop(
                        columns=[
                            "report_id",
                            "employee_id",
                            "employee_name",
                            "department",
                            "manager_id",
                            "report_title",
                            "submitted_date",
                            "currency",
                        ]
                    ).to_json(orient="records")
                ),
            }
        )
    (out / "expense_reports.json").write_text(
        json.dumps({"company": "Techstack.io", "reports": nested}, indent=2)
    )

    # summary
    print(
        f"reports={df.report_id.nunique()}  claims={len(df)}  per-employee reports={df.groupby('employee_id').report_id.nunique().unique()}"
    )
    print(f"out-of-policy rate={(~df.in_policy).mean():.3f}")
    print(df.expected_decision.value_counts().to_string())
    print(df.loc[~df.in_policy, "violation_type"].value_counts().to_string())
    print(df.review_reason.replace("", "-").value_counts().to_string())


if __name__ == "__main__":
    main()
````

### Dataset validator
Save as: `scripts/validate.py`

````python
import pandas as pd, yaml
from datetime import date

p = yaml.safe_load(open("config/policy.yaml"))
C = p["categories"]
HC = set(p["city_tiers"]["high_cost"])
d = pd.read_csv("data/raw/expense_reports.csv").merge(
    pd.read_csv("data/raw/ground_truth_labels.csv"), on="claim_id"
)


def flags(r):
    f = []
    days = (pd.Timestamp(r.submitted_date) - pd.Timestamp(r.expense_date)).days
    if days > 60:
        f.append("late")
    if r.amount > 75 and not r.receipt_attached and r.category != "Mileage":
        f.append("receipt")
    cat = r.category
    if (
        cat == "Lodging"
        and r.nights == r.nights
        and r.amount / r.nights
        > C["Lodging"]["nightly_cap"][
            "high_cost" if r.city in HC else "standard"
        ]
    ):
        f.append("cap")
    if cat == "Meals" and r.amount > 75:
        f.append("cap")
    if (
        cat == "Client Meals"
        and r.attendees == r.attendees
        and r.amount / r.attendees > 100
    ):
        f.append("cap")
    if cat == "Conference" and r.amount > 2000:
        f.append("cap")
    if cat == "Home Office" and r.amount > 500:
        f.append("cap")
    if cat == "Office Supplies" and r.amount > 150:
        f.append("cap")
    if cat == "Airfare" and r.fare_class not in ("Economy", "Premium Economy"):
        f.append("fare")
    return f


d["rf"] = d.apply(flags, axis=1)
clean = d[d.in_policy]
print("in-policy rows with hard-rule flags:", (clean.rf.str.len() > 0).sum())
print(clean[clean.rf.str.len() > 0][["claim_id", "category", "amount", "rf"]])
dup = d.duplicated(
    ["employee_id", "expense_date", "merchant", "amount"], keep="first"
)
print(
    "duplicates detected:",
    dup.sum(),
    "labeled:",
    (d.violation_type == "duplicate").sum(),
    "match:",
    set(d[dup].claim_id) == set(d[d.violation_type == "duplicate"].claim_id),
)
v = d[~d.in_policy]
print(
    "violations caught by simple hard rules:",
    (v.rf.str.len() > 0).sum(),
    "of",
    len(v),
)
print(v[v.rf.str.len() == 0].violation_type.value_counts())
````
