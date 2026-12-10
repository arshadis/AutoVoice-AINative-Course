import argparse
import json
import logging

from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler

from database import (
    init_db,
    add_contact,
    get_eligible_contacts
)

from agent import CarAgent
from speech import speak


TIMEZONE = ZoneInfo("Asia/Tehran")

FIXTURE_PATH = Path("fixtures/demo.json")

Path("traces").mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            "traces/scheduler.log",
            encoding="utf-8"
        ),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("daily_job")


def load_fixtures():
    return json.loads(
        FIXTURE_PATH.read_text(encoding="utf-8")
    )


def seed_demo_contacts():
    fixtures = load_fixtures()

    for phone in fixtures:
        add_contact(phone)

    logger.info("Demo contacts initialized")


def run_daily_job(prompt_version="v3"):

    logger.info(
        "DAILY JOB STARTED | %s",
        datetime.now(TIMEZONE).isoformat()
    )

    fixtures = load_fixtures()
    contacts = get_eligible_contacts()

    logger.info(
        "Eligible contacts: %d",
        len(contacts)
    )

    results = []

    for contact in contacts:

        phone = contact["phone"]

        # Never simulate an unknown person's preference.
        if phone not in fixtures:
            logger.warning(
                "SKIPPED %s: No simulation fixture",
                phone
            )
            continue

        agent = None

        try:
            logger.info("Starting simulated call: %s", phone)

            agent = CarAgent(
                phone=phone,
                prompt_version=prompt_version
            )

            agent.begin()

            print(
                "\nAgent:",
                agent.transcript[-1]["text"]
            )

            for index, customer_text in enumerate(
                fixtures[phone]
            ):

                if agent.finished:
                    break

                audio_path = agent.audio_dir / (
                    f"customer_{index}.wav"
                )

                speak(customer_text, audio_path)

                turn = agent.receive_audio(audio_path)

                print("Customer:", turn["transcript"])
                print("Agent:", turn["reply"])

            # The simulation has no further customer turns.
            if not agent.finished:

                agent.blocked_reason = (
                    "Simulation ended before resolution"
                )

                agent.finish()

            result = {
                "phone": phone,
                "call_id": agent.call_id,
                "prompt_version": prompt_version,
                **agent.result
            }

            results.append(result)

            logger.info(
                "CALL FINISHED | %s | %s | %s",
                phone,
                agent.result["gate_result"],
                agent.result["reason"]
            )

        except Exception as error:

            logger.error(
                "CALL ERROR | %s | %s | %s",
                phone,
                type(error).__name__,
                str(error)
            )

            # Preserve a failed-call trace if possible.
            if agent is not None and not agent.finished:

                agent.blocked_reason = (
                    "Runtime failure: "
                    + type(error).__name__
                )

                try:
                    agent.finish()

                except Exception:
                    logger.error(
                        "Could not finalize call %s",
                        agent.call_id
                    )

    logger.info("DAILY JOB FINISHED")

    return results


def start_scheduler(hour, minute, prompt_version):

    scheduler = BlockingScheduler(
        timezone=TIMEZONE
    )

    scheduler.add_job(
        run_daily_job,
        trigger="cron",
        hour=hour,
        minute=minute,
        kwargs={
            "prompt_version": prompt_version
        },
        id="daily_car_preference_calls",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600
    )

    logger.info(
        "Scheduler started: %02d:%02d Tehran time",
        hour,
        minute
    )

    try:
        scheduler.start()

    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    mode.add_argument(
        "--once",
        action="store_true"
    )

    mode.add_argument(
        "--serve",
        action="store_true"
    )

    parser.add_argument(
        "--seed-demo",
        action="store_true"
    )

    parser.add_argument(
        "--hour",
        type=int,
        choices=range(24),
        default=9
    )

    parser.add_argument(
        "--minute",
        type=int,
        choices=range(60),
        default=0
    )

    parser.add_argument(
        "--prompt-version",
        default="v3"
    )

    args = parser.parse_args()

    init_db()

    if args.seed_demo:
        seed_demo_contacts()

    if args.once:

        results = run_daily_job(
            args.prompt_version
        )

        print("\n--- DAILY JOB RESULTS ---")

        print(json.dumps(
            results,
            ensure_ascii=False,
            indent=2
        ))

    elif args.serve:

        start_scheduler(
            args.hour,
            args.minute,
            args.prompt_version
        )
