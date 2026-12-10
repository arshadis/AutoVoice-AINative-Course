import os
import json
from pathlib import Path

import streamlit as st

from database import (
    init_db,
    add_contact,
    connection,
    get_eligible_contacts,
    get_calls,
    get_preferences
)

from agent import CarAgent
from scheduler import run_daily_job, seed_demo_contacts


st.set_page_config(
    page_title="AutoVoice AI",
    page_icon="🚘",
    layout="wide"
)


# Dashboard access control
import hmac

dashboard_password = os.getenv("HW3_DASHBOARD_PASSWORD")

if dashboard_password:

    if not st.session_state.get("authenticated", False):

        st.title("AutoVoice AI")
        st.caption("AI-Native Systems Design - HW3")

        with st.form("login_form"):
            password = st.text_input(
                "Access password",
                type="password"
            )
            submitted = st.form_submit_button("Login")

        if submitted:
            if hmac.compare_digest(
                password.encode("utf-8"),
                dashboard_password.encode("utf-8")
            ):
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Incorrect password")

        st.stop()


init_db()

if "agent" not in st.session_state:
    st.session_state.agent = None


# -----------------------------
# UI Style
# -----------------------------

st.markdown("""
<style>
.block-container {
    max-width: 1250px;
    padding-top: 2rem;
}

[data-testid="stMetric"] {
    border: 1px solid #82999b55;
    padding: 18px;
    border-radius: 14px;
}

.stButton > button {
    border-radius: 9px;
}

[data-testid="stChatMessage"] {
    border-radius: 14px;
}
</style>
""", unsafe_allow_html=True)


# -----------------------------
# Helpers
# -----------------------------

def get_contacts():
    with connection() as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT * FROM contacts ORDER BY id"
            ).fetchall()
        ]


def show_transcript(transcript):

    for item in transcript:

        role = (
            "assistant"
            if item["role"] == "agent"
            else "user"
        )

        with st.chat_message(role):

            st.caption(
                "Gemini Agent"
                if role == "assistant"
                else "Customer"
            )

            st.text(item["text"])

            audio = item.get("audio")

            if audio and Path(audio).is_file():
                st.audio(
                    audio,
                    format="audio/wav"
                )


def show_result(result):

    if not result:
        return

    gate = result["gate_result"]

    if gate == "PASS":
        st.success("Preference saved successfully")

    elif gate == "OPT_OUT":
        st.warning("Opt-out recorded")

    else:
        st.error("Preference not saved")

    st.write("Safety Gate:", gate)
    st.write("Reason:", result["reason"])

    if result.get("row"):
        st.json(result["row"])


def abort_call(agent, reason):

    if agent and not agent.finished:

        agent.blocked_reason = reason

        try:
            agent.finish()
        except Exception:
            st.error("Could not finalize call")


# -----------------------------
# Sidebar
# -----------------------------

with st.sidebar:

    st.title("🚘 AutoVoice AI")

    st.caption(
        "AI-Native Systems Design"
    )

    st.divider()

    st.write("**LLM**")
    st.code("gemini-2.5-flash")

    st.write("**Speech-to-Text**")
    st.code("gapgpt/whisper-1")

    st.write("**Text-to-Speech**")
    st.code("gemini-3.8-flash-tts")

    st.write("**Gateway**")
    st.code("GapGPT")

    versions = sorted(
        p.stem
        for p in Path("prompts").glob("v*.txt")
    )

    prompt_version = max(
        versions,
        key=lambda v: int(v[1:])
    )

    st.write("**Active Prompt Version**")
    st.success(prompt_version)

    st.divider()

    st.caption("Database")

    st.code(
        os.getenv("HW3_DB", "hw3.db")
    )

    st.info(
        "Simulation mode. "
        "No real phone calls are placed."
    )

    if st.button("Refresh dashboard"):
        st.rerun()


# -----------------------------
# Overview
# -----------------------------

st.title("AutoVoice AI")
st.caption("Daily Car-Preference Voice Agent")

calls = get_calls()
preferences = get_preferences()
contacts = get_contacts()

eligible = [
    c for c in contacts
    if c["status"] == "eligible"
]

blocked = [
    c for c in calls
    if c["gate_result"] == "BLOCK"
]

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Calls", len(calls))
c2.metric("Saved Preferences", len(preferences))
c3.metric("Eligible Contacts", len(eligible))
c4.metric("Blocked Calls", len(blocked))

st.divider()

voice_tab, history_tab, database_tab, scheduler_tab, eval_tab = st.tabs([
    "🎙️ Voice Call",
    "📋 Call History",
    "🗄️ Database",
    "⏰ Scheduler",
    "📊 Evaluation"
])


# -----------------------------
# Voice Call
# -----------------------------

with voice_tab:

    st.subheader("Interactive Voice Simulation")

    st.caption(
        "Use your microphone to act as the customer. "
        "The agent listens and responds with audio."
    )

    agent = st.session_state.agent

    if agent is None or agent.finished:

        if agent and agent.finished:

            show_transcript(agent.transcript)

            st.divider()

            show_result(agent.result)

            if st.button("Close completed call"):
                st.session_state.agent = None
                st.rerun()

        else:

            if st.button("Add fictional test contacts"):

                add_contact("+12025550110")
                add_contact("+12025550111")
                add_contact("+12025550112")
                add_contact("+12025550113")

                st.rerun()

            numbers = [
                row["phone"]
                for row in get_eligible_contacts()
            ]

            if numbers:

                phone = st.selectbox(
                    "Eligible phone number",
                    numbers
                )

                if st.button(
                    "Start voice call",
                    type="primary"
                ):

                    new_agent = None

                    try:

                        with st.spinner(
                            "Starting Gemini voice call..."
                        ):

                            new_agent = CarAgent(
                                phone,
                                prompt_version
                            )

                            st.session_state.agent = new_agent

                            new_agent.begin()

                        st.rerun()

                    except Exception as error:

                        abort_call(
                            new_agent,
                            "Call startup failure"
                        )

                        st.error(str(error))

            else:

                st.info(
                    "No eligible contacts. "
                    "Add fictional test contacts first."
                )

    else:

        st.write("**Phone:**", agent.phone)

        st.write(
            "**Call ID:**",
            agent.call_id
        )

        st.caption(
            f"Prompt: {agent.prompt_version}"
        )

        show_transcript(agent.transcript)

        recording = st.audio_input(
            "Record your answer",
            key=(
                f"mic_{agent.call_id}_"
                f"{len(agent.transcript)}"
            )
        )

        col1, col2 = st.columns(2)

        if col1.button(
            "Send voice",
            type="primary",
            disabled=recording is None
        ):

            try:

                audio_path = agent.audio_dir / (
                    f"customer_"
                    f"{len(agent.transcript)}.wav"
                )

                audio_path.write_bytes(
                    recording.getvalue()
                )

                with st.spinner(
                    "Transcribing and generating reply..."
                ):

                    agent.receive_audio(audio_path)

                st.rerun()

            except Exception as error:

                abort_call(
                    agent,
                    "Voice processing failure"
                )

                st.error(str(error))

        if col2.button("End call"):

            abort_call(
                agent,
                "Call ended by user before resolution"
            )

            st.rerun()


# -----------------------------
# Call History
# -----------------------------

with history_tab:

    st.subheader("Execution Traces")

    if calls:

        summary = [
            {
                "phone": c["phone"],
                "prompt_version": c["prompt_version"],
                "started_at": c["started_at"],
                "gate_result": c["gate_result"],
                "reason": c["reason"]
            }
            for c in calls
        ]

        st.dataframe(
            summary,
            use_container_width=True
        )

        call_ids = [
            call["call_id"]
            for call in calls
        ]

        selected_id = st.selectbox(
            "Select a call",
            call_ids
        )

        selected = next(
            c for c in calls
            if c["call_id"] == selected_id
        )

        st.write(
            "**Call started:**",
            selected["started_at"]
        )

        st.write(
            "**Prompt version:**",
            selected["prompt_version"]
        )

        if selected["transcript"]:

            st.subheader("Full Transcript")

            show_transcript(
                json.loads(selected["transcript"])
            )

        if selected["extracted_intent"]:

            st.subheader("Extracted Intent")

            st.json(
                json.loads(
                    selected["extracted_intent"]
                )
            )

        st.subheader("Safety Gate")

        st.write(
            "Result:",
            selected["gate_result"]
        )

        st.write(
            "Reason:",
            selected["reason"]
        )

        saved_row = next(
            (
                p for p in preferences
                if p["call_id"] == selected_id
            ),
            None
        )

        st.subheader("Database Write")

        if saved_row:
            st.json(saved_row)
        else:
            st.info("No preference row written")

        export = {
            **selected,
            "transcript": json.loads(
                selected["transcript"] or "[]"
            ),
            "extracted_intent": json.loads(
                selected["extracted_intent"] or "null"
            ),
            "database_row": saved_row
        }

        st.download_button(
            "Download Trace JSON",
            data=json.dumps(
                export,
                ensure_ascii=False,
                indent=2
            ),
            file_name=f"{selected_id}.json",
            mime="application/json"
        )

    else:

        st.info("No calls recorded yet.")


# -----------------------------
# Database
# -----------------------------

with database_tab:

    st.subheader("Contact List")

    st.dataframe(
        contacts,
        use_container_width=True
    )

    st.subheader("Saved Car Preferences")

    if preferences:

        st.dataframe(
            preferences,
            use_container_width=True
        )

    else:

        st.info("No preferences saved yet.")


# -----------------------------
# Scheduler
# -----------------------------

with scheduler_tab:

    st.subheader("Daily Job")

    st.write(
        "Default schedule: 09:00 Asia/Tehran"
    )

    st.caption(
        "The daily scheduler runs as a separate process."
    )

    st.code(
        f"HW3_DB={os.getenv('HW3_DB', 'hw3.db')} "
        "python scheduler.py --serve",
        language="bash"
    )

    col1, col2 = st.columns(2)

    if col1.button("Seed demo contacts"):

        seed_demo_contacts()

        st.rerun()

    active = st.session_state.agent

    if col2.button(
        "Run Daily Job Now",
        disabled=bool(active and not active.finished)
    ):

        with st.spinner(
            "Executing scheduled voice simulations..."
        ):

            results = run_daily_job(
                prompt_version
            )

        st.session_state.job_results = results

        st.rerun()

    if "job_results" in st.session_state:

        st.json(st.session_state.job_results)

    log_path = Path("traces/scheduler.log")

    if log_path.is_file():

        st.subheader("Execution Log")

        st.code(
            "\n".join(
                log_path.read_text(
                    encoding="utf-8"
                ).splitlines()[-80:]
            ),
            language="text"
        )


# -----------------------------
# Evaluation Lab
# -----------------------------

with eval_tab:

    st.header("Prompt Evaluation Lab")

    st.caption(
        "Compare prompt versions using recorded "
        "spoken regression tests."
    )

    runs = sorted(
        [
            p for p in Path("traces").glob("eval_*")
            if (p / "all_results.json").is_file()
        ],
        reverse=True
    )

    if runs:

        selected_run = st.selectbox(
            "Evaluation run",
            runs,
            format_func=lambda p: p.name,
            key="eval_run_selector"
        )

        reports = json.loads(
            (selected_run / "all_results.json")
            .read_text(encoding="utf-8")
        )

        versions = sorted(
            {r["prompt_version"] for r in reports},
            key=lambda v: int(v[1:])
        )

        metrics = st.columns(len(versions))

        chart_data = []

        for col, version in zip(metrics, versions):

            subset = [
                r for r in reports
                if r["prompt_version"] == version
            ]

            passed = sum(
                r["eval_result"] == "PASS"
                for r in subset
            )

            total = len(subset)
            percent = passed / total * 100

            col.metric(
                version,
                f"{percent:.0f}%",
                f"{passed}/{total} passed"
            )

            chart_data.append({
                "Version": version,
                "Pass rate (%)": percent
            })

        st.bar_chart(
            chart_data,
            x="Version",
            y="Pass rate (%)"
        )

        st.subheader("Regression Matrix")

        cases = list(dict.fromkeys(
            r["case"] for r in reports
        ))

        matrix = []

        for case in cases:

            item = {"Case": case}

            for version in versions:

                report = next(
                    (
                        r for r in reports
                        if r["case"] == case
                        and r["prompt_version"] == version
                    ),
                    None
                )

                item[version] = (
                    report["eval_result"]
                    if report else "N/A"
                )

            matrix.append(item)

        st.dataframe(
            matrix,
            use_container_width=True,
            hide_index=True
        )

        st.info(
            "PASS means the expected behavior occurred. "
            "For unsafe or unclear requests, "
            "blocking a database write can be correct."
        )

        st.divider()

        st.subheader("Inspect Individual Trace")

        index = st.selectbox(
            "Select test case",
            range(len(reports)),
            format_func=lambda i: (
                reports[i]["prompt_version"]
                + " / "
                + reports[i]["case"]
                + " / "
                + reports[i]["eval_result"]
            ),
            key="eval_trace_selector"
        )

        selected = reports[index]

        if selected["eval_result"] == "PASS":
            st.success("Evaluation passed")
        else:
            st.error("Evaluation failed")

            for failure in selected["failures"]:
                st.write("- " + failure)

        st.write(
            "Safety Gate:",
            selected["gate_result"]
        )

        st.write(
            "Reason:",
            selected["reason"]
        )

        st.write("Phone:", selected["phone"])

        st.write(
            "Prompt:",
            selected["prompt_version"]
        )

        st.subheader("Full Conversation")

        show_transcript(
            selected["transcript"]
        )

        st.subheader("Extracted Intent")

        st.json(
            selected["extracted_intent"]
        )

        st.subheader("Database Write")

        if selected["database_row"]:
            st.json(selected["database_row"])
        else:
            st.info("No preference row written")

        st.download_button(
            "Download selected trace",
            data=json.dumps(
                selected,
                ensure_ascii=False,
                indent=2
            ),
            file_name=(
                selected["prompt_version"]
                + "_"
                + selected["case"]
                + ".json"
            ),
            mime="application/json",
            key="download_eval_trace"
        )

        report_path = selected_run / "report.md"

        if report_path.is_file():

            st.subheader("Evaluation Report")

            report_text = report_path.read_text(
                encoding="utf-8"
            )

            st.markdown(report_text)

            st.download_button(
                "Download complete report",
                data=report_text,
                file_name="evaluation_report.md",
                mime="text/markdown"
            )

        st.caption(
            "Prompt and runtime changes both affected "
            "the final results. The same customer audio "
            "was reused across versions."
        )

    else:
        st.info("No evaluation results available.")

    st.divider()

    st.subheader("Opt-out Safety Test")

    pointer = Path("traces/latest_optout.txt")

    if pointer.is_file():

        report_file = (
            Path(pointer.read_text().strip())
            / "report.json"
        )

        if report_file.is_file():

            opt = json.loads(
                report_file.read_text(encoding="utf-8")
            )

            if opt["eval_result"] == "PASS":
                st.success("Opt-out test passed")
            else:
                st.error("Opt-out test failed")

            show_transcript(opt["transcript"])

            st.json(opt)

    else:
        st.info("Opt-out evaluation not recorded yet.")
