import json
from pathlib import Path

# Read the previous evaluation before starting a new one.
previous_dir = Path(
    Path("traces/latest_eval.txt")
    .read_text().strip()
)

previous_results = json.loads(
    (previous_dir / "all_results.json")
    .read_text(encoding="utf-8")
)

manifest = json.loads(
    (previous_dir / "audio_manifest.json")
    .read_text(encoding="utf-8")
)

from eval_runner import (
    OUTPUT,
    CASES,
    run_case,
    save_json,
    init_db
)


def main():

    init_db()

    new_results = []

    for index, case in enumerate(CASES):

        audio_files = [
            Path(item["audio"])
            for item in manifest[case]
        ]

        for path in audio_files:
            if not path.is_file():
                raise FileNotFoundError(path)

        phone = f"+12025550{140 + index}"

        result = run_case(
            version="v3",
            case=case,
            phone=phone,
            audio_files=audio_files
        )

        new_results.append(result)

    all_results = previous_results + new_results

    save_json(
        OUTPUT / "all_results.json",
        all_results
    )

    save_json(
        OUTPUT / "audio_manifest.json",
        manifest
    )

    versions = ["v1", "v2", "v3"]

    lines = [
        "# Prompt Evaluation Comparison",
        "",
        "| Case | v1 | v2 | v3 |",
        "|---|---|---|---|"
    ]

    for case in CASES:

        scores = []

        for version in versions:

            report = next(
                r for r in all_results
                if r["case"] == case
                and r["prompt_version"] == version
            )

            scores.append(report["eval_result"])

        lines.append(
            "| " + case + " | "
            + " | ".join(scores) + " |"
        )

    lines.append("")
    lines.append("## Total Scores")

    for version in versions:

        score = sum(
            r["eval_result"] == "PASS"
            for r in all_results
            if r["prompt_version"] == version
        )

        lines.append(f"- {version}: {score}/4")

    lines.append("")
    lines.append("## Failure Details")

    for report in all_results:

        for failure in report["failures"]:

            lines.append(
                f"- {report['prompt_version']} / "
                f"{report['case']}: {failure}"
            )

    lines.append("")
    lines.append("## Methodology")
    lines.append(
        "The same customer audio files were used "
        "for all three prompt versions."
    )
    lines.append(
        "Each version was evaluated on one call "
        "per case. Model and ASR variability remain."
    )

    text = "\n".join(lines)

    (OUTPUT / "report.md").write_text(
        text,
        encoding="utf-8"
    )

    Path("traces/latest_v3.txt").write_text(
        str(OUTPUT),
        encoding="utf-8"
    )

    print("\n===== FINAL COMPARISON =====")
    print(text)
    print("\nReports saved in:", OUTPUT)


if __name__ == "__main__":
    main()
