"""Trip context: facts about a claim that sit on other lines of its report.

POL-2.3 covers meals only "while traveling overnight", but a claim is
reviewed alone, so the reviewer cannot see the hotel line that proves
the trip (06 cell 7b). Plain code looks it up; no model is involved.

Only dates leave this module. Free text from another line(merchant,
description, purpose) is never copied into a claim's review message.
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta

from expense_agent.models import Claim

STAY_SOURCE = "hotel line on the same expense report"


def stay_dates(claim: Claim) -> tuple[date, date] | None:
    """Return check-in and check-out if this claim is a hotel stay.

    A lodging line without nights (a spa charge) is not a stay.
    """
    if claim.category != "Lodging" or not claim.nights:
        return None
    return claim.expense_date, claim.expense_date + timedelta(days=claim.nights)


def overnight_stays(claims: Sequence[Claim]) -> dict[str, dict[str, str]]:
    """Map each meal eaten during a hotel stay to that stay (POL-2.3).

    The check-out day counts: the employee is still on the trip (12-28).
    A meal with no matching sty is left out rather than marked "not
    traveling", because the hotel may be on another report.
    """
    stays_by_report = defaultdict(list)
    for claim in claims:
        if (dates := stay_dates(claim)) is not None:
            stays_by_report[claim.report_id].append(dates)

    found = {}
    for claim in claims:
        if claim.category != "Meals":
            continue
        for check_in, check_out in stays_by_report[claim.report_id]:
            if check_in <= claim.expense_date <= check_out:
                found[claim.claim_id] = {
                    "source": STAY_SOURCE,
                    "check_in": check_in.isoformat(),
                    "check_out": check_out.isoformat(),
                }
                break
    return found
