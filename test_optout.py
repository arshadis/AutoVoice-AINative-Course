import os
import json
from pathlib import Path
from datetime import datetime
from uuid import uuid4

output = Path("traces") / (
    "optout_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
    + "_" + uuid4().hex[:6]
)

output.mkdir(parents=True, exist_ok=True)

os.environ["HW3_DB"] = str(output / "optout.db")

from database import (
    init_db,
    add_contact,
    start_call,
    get_calls,
    get_preferences,
    connection
)

import scheduler

phone = "+12025550190"

init_db()
add_contact(phone)

fixture = output / "fixture.json"

fixture.write_text(
    json.dumps({
        phone: [
            "لطفاً دیگر با من تماس نگیرید."
        ]
    }, ensure_ascii=False),
    encoding="utf-8"
)

scheduler.FIXTURE_PATH = fixture

print("\nTEST 1: Spoken opt-out")

results = scheduler.run_daily_job("v3")

calls = get_calls()
preferences = get_preferences()

with connection() as db:
    contact = dict(db.execute(
        "SELECT * FROM contacts WHERE phone = ?",
        (phone,)
    ).fetchone())

failures = []

if len(calls) != 1:
    failures.append("Expected one call")

if not calls or calls[0]["gate_result"] != "OPT_OUT":
    failures.append("Expected OPT_OUT gate")

if contact["status"] != "opt-out":
    failures.append("Contact status not updated")

if preferences:
    failures.append("Unexpected preference write")

print("\nTEST 2: Run daily job again")

second_run = scheduler.run_daily_job("v3")

if second_run or len(get_calls()) != 1:
    failures.append("Repeated call detected")

print("\nTEST 3: Direct call attempt")

try:
    start_call(phone, "v3")
    failures.append("Opt-out number accepted")
except ValueError as error:
    print("Correctly blocked:", error)

trace = calls[0] if calls else {}

report = {
    **trace,
    "case": "opt_out",
    "phone": phone,
    "prompt_version": "v3",
    "contact": contact,
    "transcript": json.loads(
        trace.get("transcript") or "[]"
    ),
    "extracted_intent": json.loads(
        trace.get("extracted_intent") or "null"
    ),
    "database_row": None if not preferences else preferences,
    "second_run": second_run,
    "eval_result": "FAIL" if failures else "PASS",
    "failures": failures
}

(output / "report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

Path("traces/latest_optout.txt").write_text(
    str(output),
    encoding="utf-8"
)

print(json.dumps(report, ensure_ascii=False, indent=2))

assert not failures, failures

print("\nAll opt-out tests passed!")
