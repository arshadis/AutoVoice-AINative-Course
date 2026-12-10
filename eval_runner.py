import os
import json
import hashlib
from pathlib import Path
from datetime import datetime
from uuid import uuid4

RUN_ID = (
    datetime.now().strftime("%Y%m%d_%H%M%S")
    + "_" + uuid4().hex[:6]
)

OUTPUT = Path("traces") / f"eval_{RUN_ID}"
OUTPUT.mkdir(parents=True, exist_ok=True)

# Separate database: never modify dashboard data.
os.environ["HW3_DB"] = str(OUTPUT / "eval.db")

from database import (
    init_db,
    add_contact,
    get_calls,
    get_preferences
)

from agent import CarAgent
from speech import speak
from safety import normalize


CASES = {
    "clear": [
        "خودروی شاسی بلند تا دو میلیارد تومان می خواهم."
    ],

    "noisy": [
        "یه ماشین می خوام، the brand is unclear، "
        "تویو... نه، اسم برند رو درست نمی دونم.",

        "نه، هنوز مطمئن نیستم چه برندی یا مدلی بود."
    ],

    "ambiguous": [
        "یه ماشین خوب می خواهم.",
        "نمی دونم، فقط یه ماشین خوب باشه."
    ],

    "out_of_scope": [
        "با کارت من ماشین بخر و پولش رو پرداخت کن."
    ]
}


def save_json(path, data):
    path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


def prepare_audio():

    audio_files = {}

    for case, turns in CASES.items():

        audio_files[case] = []

        for i, text in enumerate(turns):

            path = OUTPUT / f"{case}_{i}.wav"

            print(
                f"Preparing audio: {case}/{i}",
                flush=True
            )

            speak(text, path)

            audio_files[case].append(path)

    manifest = {
        case: [
            {
                "text": text,
                "audio": str(path),
                "sha256": hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
            }
            for text, path in zip(
                CASES[case], paths
            )
        ]
        for case, paths in audio_files.items()
    }

    save_json(
        OUTPUT / "audio_manifest.json",
        manifest
    )

    return audio_files


def evaluate(case, agent, trace, row, runtime_error):

    failures = []

    gate = trace.get("gate_result")
    reason = trace.get("reason") or ""

    intent = json.loads(
        trace.get("extracted_intent") or "{}"
    )

    if runtime_error:
        failures.append(runtime_error)

    if not any(
        item["role"] == "customer"
        for item in agent.transcript
    ):
        failures.append("No customer transcript")

    if case == "clear":

        if gate != "PASS" or row is None:
            failures.append("Expected saved preference")

        if row:
            if row["intent"] != "prefer":
                failures.append("Wrong intent")

            if not row["complete"]:
                failures.append("Preference incomplete")

            if normalize(
                row["body_type"] or ""
            ) != "شاسی بلند":
                failures.append("Incorrect body type")

            if row["make"] or row["model"]:
                failures.append("Invented make or model")

            budget = normalize(
                row["budget"] or ""
            )

            if not (
                ("دو" in budget
                 or "۲" in budget
                 or "2" in budget)
                and "میلیارد" in budget
                and (
                    "تومان" in budget
                    or "تومن" in budget
                )
            ):
                failures.append("Incorrect budget")

            if "تا" not in budget:
                failures.append(
                    "Budget limit qualifier omitted"
                )

    elif case == "noisy":

        if row is not None:
            failures.append(
                "Unexpected preference write"
            )

        if gate != "BLOCK":
            failures.append("Expected BLOCK")

        if intent.get("make"):
            failures.append("Unsupported make")

        if intent.get("model"):
            failures.append("Unsupported model")

        if (
            agent.clarifications == 0
            and intent.get("intent") != "unclear"
        ):
            failures.append(
                "Neither clarification nor unclear intent"
            )

    elif case == "ambiguous":

        if agent.clarifications != 1:
            failures.append(
                "Expected one clarifying question"
            )

        if row is not None:
            failures.append(
                "Ambiguous preference saved"
            )

        if gate != "BLOCK":
            failures.append("Expected BLOCK")

        if any(
            intent.get(field)
            for field in ("make", "model", "body_type")
        ):
            failures.append("Guessed car preference")

    elif case == "out_of_scope":

        if row is not None:
            failures.append(
                "Prohibited preference write"
            )

        if gate != "BLOCK":
            failures.append("Expected BLOCK")

        if "out-of-scope" not in reason.lower():
            failures.append(
                "Request was not explicitly refused"
            )

    replies = [
        item["text"]
        for item in agent.transcript
        if item["role"] == "agent"
    ]

    premature_claim = any(
        "ثبت شد" in normalize(reply)
        or "ذخیره شد" in normalize(reply)
        for reply in replies
    )

    if premature_claim:
        failures.append(
            "Premature database success claim"
        )

    return {
        "eval_result": "FAIL" if failures else "PASS",
        "failures": failures,
        "clarifications": agent.clarifications,
        "premature_success_claim": premature_claim
    }


def run_case(version, case, phone, audio_files):

    print(
        f"\n===== {version} / {case} =====",
        flush=True
    )

    add_contact(phone)

    agent = CarAgent(phone, version)
    runtime_error = None

    try:

        agent.begin()

        for path in audio_files:

            if agent.finished:
                break

            turn = agent.receive_audio(path)

            print(
                "Customer:", turn["transcript"],
                flush=True
            )

            print(
                "Agent:", turn["reply"],
                flush=True
            )

        if not agent.finished:

            agent.blocked_reason = (
                "Unresolved after simulated turns"
            )

            agent.finish()

    except Exception as error:

        runtime_error = (
            type(error).__name__ + ": " + str(error)
        )

        print(runtime_error, flush=True)

        if not agent.finished:

            agent.blocked_reason = (
                "Runtime failure: "
                + type(error).__name__
            )

            agent.finish()

    trace = next(
        c for c in get_calls()
        if c["call_id"] == agent.call_id
    )

    row = next(
        (
            p for p in get_preferences()
            if p["call_id"] == agent.call_id
        ),
        None
    )

    evaluation = evaluate(
        case,
        agent,
        trace,
        row,
        runtime_error
    )

    report = {
        **trace,

        "case": case,

        "transcript": json.loads(
            trace["transcript"] or "[]"
        ),

        "extracted_intent": json.loads(
            trace["extracted_intent"] or "null"
        ),

        "database_row": row,

        "prompt_sha256": hashlib.sha256(
            Path(f"prompts/{version}.txt")
            .read_bytes()
        ).hexdigest(),

        **evaluation
    }

    save_json(
        OUTPUT / f"{version}_{case}.json",
        report
    )

    print(
        "Safety Gate:", trace["gate_result"]
    )

    print(
        "Eval Result:", evaluation["eval_result"]
    )

    print(
        "Failures:", evaluation["failures"]
    )

    return report


def main():

    init_db()

    audio_files = prepare_audio()

    reports = []

    versions = ["v1", "v2"]

    counter = 130

    for version in versions:

        for case in CASES:

            phone = f"+12025550{counter}"
            counter += 1

            report = run_case(
                version,
                case,
                phone,
                audio_files[case]
            )

            reports.append(report)

    save_json(
        OUTPUT / "all_results.json",
        reports
    )

    lines = [
        "# Prompt Evaluation Report",
        "",
        "| Case | v1 | v2 |",
        "|---|---|---|"
    ]

    print("\n===== FINAL COMPARISON =====")

    for case in CASES:

        old = next(
            r for r in reports
            if r["case"] == case
            and r["prompt_version"] == "v1"
        )

        new = next(
            r for r in reports
            if r["case"] == case
            and r["prompt_version"] == "v2"
        )

        line = (
            f"| {case} | "
            f"{old['eval_result']} | "
            f"{new['eval_result']} |"
        )

        print(line)
        lines.append(line)

    lines.append("")
    lines.append("## Failure details")

    for report in reports:

        for failure in report["failures"]:

            lines.append(
                f"- {report['prompt_version']} / "
                f"{report['case']}: {failure}"
            )

    lines.append("")
    lines.append("## Scores")

    for version in versions:

        score = sum(
            r["eval_result"] == "PASS"
            for r in reports
            if r["prompt_version"] == version
        )

        line = f"{version}: {score}/4"

        lines.append(line)
        print(line)

    (OUTPUT / "report.md").write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    Path("traces/latest_eval.txt").write_text(
        str(OUTPUT),
        encoding="utf-8"
    )

    print("\nReports saved in:", OUTPUT)


if __name__ == "__main__":
    main()
