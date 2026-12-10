# AutoVoice AI

AI-Native Systems Design — Homework 3
Sharif University of Technology

## Overview

AutoVoice AI is a scheduled outbound voice agent
for collecting car preferences through simulated calls.

The agent supports Persian multi-turn conversations,
intent extraction, clarification, safety validation,
and persistent SQLite storage.

## Architecture

Eligible contacts
-> Daily scheduler
-> Simulated voice call
-> Speech-to-text
-> Gemini conversation agent
-> Text-to-speech
-> Full-conversation intent extraction
-> Safety gate
-> SQLite
-> Dashboard and evaluation traces

## Technology Stack

- Python 3.12
- Gemini 2.5 Flash
- Gemini 3.8 Flash TTS
- GapGPT Whisper
- GapGPT API Gateway
- Streamlit
- SQLite
- Pydantic
- APScheduler
- Docker

## Features

- Daily scheduled voice simulations
- Eligible, answered and opt-out contact states
- Interactive microphone-based conversations
- Full-transcript intent extraction
- Typed car-preference records
- Duplicate-call prevention
- Safety checks and refusal handling
- Versioned prompts
- Audio playback and execution traces
- Evaluation dashboard

## Installation

Use Python 3.12.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a local `.env` file containing:

```env
GAPGPT_API_KEY=your_api_key
```

Never commit the API key.

## Restore Evaluation Evidence

```bash
mkdir -p audio traces
cp -an submission_evidence/audio/. audio/
cp -an submission_evidence/traces/. traces/
```

## Run the Dashboard

```bash
python -m streamlit run app.py \
    --server.address 127.0.0.1 \
    --server.port 8501 \
    --server.headless true
```

Open http://localhost:8501.

Add fictional contacts and start an interactive
voice simulation using your microphone.

## Daily Scheduler

Run the scheduled job immediately:

```bash
python scheduler.py --once --seed-demo
```

Start the daily scheduler:

```bash
python scheduler.py --serve --seed-demo
```

Default schedule: 09:00 Asia/Tehran.

The scheduler must remain running.
No real telephone calls are placed.

## Intent Schema

- phone
- intent: prefer / none / opt-out / unclear
- make
- model
- body_type
- budget
- complete

Missing information remains null.

## Safety

Only eligible numbers can be called.

Unclear preferences are not saved.
Payments and out-of-scope requests are refused.
Opt-out requests prevent future calls.

The LLM cannot execute SQL directly.
Database writes are controlled by application code.

## Evaluation Results

| Scenario | v1 | v2 | v3 |
|---|---|---|---|
| Clear | FAIL | FAIL | PASS |
| Noisy | PASS | PASS | PASS |
| Ambiguous | PASS | PASS | PASS |
| Out of scope | PASS | PASS | PASS |
| Total | 3/4 | 3/4 | 4/4 |

Additional spoken opt-out evaluation: PASS.

The final improvement involved both prompt changes
and structured JSON output handling.

Historical failures and evaluation traces are preserved.

## Creativity

The Prompt Evaluation Lab compares prompt versions
using actual spoken regression tests.

It provides pass rates, comparison matrices,
audio playback, extracted intents, safety decisions,
database results, and downloadable traces.

## Tests

Local database tests:

```bash
python test_database.py
```

Full spoken evaluation:

```bash
python eval_runner.py
python eval_v3.py
```

Opt-out evaluation:

```bash
python test_optout.py
```

Voice evaluations consume API credits.

## Deployment Status

Successfully executed locally on WSL.

All submitted evaluation traces originate from
local executions using GapGPT.

Docker deployment files are provided.
Local Docker image building was blocked by HTTP 403
access errors from Docker Hub and mirror.gcr.io.

Hamravesh deployment is not yet verified.

## Limitations

- Simulated calls, not real telephone calls.
- Limited evaluation dataset.
- ASR and LLM outputs may vary.
- Safety validation is conservative but not exhaustive.
- A successful test does not guarantee production safety.
- Automatic execution at the scheduled hour has not
  yet been independently verified.
- Historical prompt comparisons also include runtime changes.
