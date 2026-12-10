import os
import json
import re
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.environ["GAPGPT_API_KEY"],
    base_url="https://api.gapgpt.app/v1",
    timeout=90.0,
    max_retries=0
)

LLM_MODEL = "gemini-2.5-flash"
STT_MODEL = "gapgpt/whisper-1"
TTS_MODEL = "gemini-3.8-flash-tts"
TTS_VOICE = "Kore"


def transcribe(audio_path):
    with open(audio_path, "rb") as audio:
        result = client.audio.transcriptions.create(
            model=STT_MODEL,
            file=audio,
            language="fa"
        )

    return result.text.strip()


def speak(text, output_path):
    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True, exist_ok=True
    )

    with client.audio.speech.with_streaming_response.create(
        model=TTS_MODEL,
        voice=TTS_VOICE,
        input=text,
        response_format="wav"
    ) as response:
        response.stream_to_file(output_path)

    return str(output_path)


def parse_json(raw):

    if not raw or not isinstance(raw, str):
        raise ValueError("Empty model response")

    raw = raw.strip()

    # Support JSON wrapped in a Markdown code fence.
    fenced = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        raw,
        flags=re.DOTALL | re.IGNORECASE
    )

    if fenced:
        raw = fenced.group(1).strip()

    result = json.loads(raw)

    if not isinstance(result, dict):
        raise ValueError("Expected one JSON object")

    return result


def generate_json(system_prompt, data):

    from openai import BadRequestError

    if "TASK: Decide" in system_prompt:
        expected_keys = {"reply", "action"}

        output_contract = """
Return exactly one JSON object with these keys:
reply: a short Persian string.
action: ask, finish, refuse, or opt-out.
Do not return extraction fields.
"""

    elif "TASK: Extract" in system_prompt:
        expected_keys = {
            "intent", "make", "model",
            "body_type", "budget", "complete"
        }

        output_contract = """
Return exactly one JSON object with these keys:
intent, make, model, body_type, budget, complete.
Use null for missing values.
Use true or false for complete.
Do not return action or reply.
"""

    else:
        expected_keys = None
        output_contract = "Return exactly one JSON object."

    instruction = system_prompt + "\\n\\n" + output_contract

    instruction += (
        "\\nNo Markdown. No explanations. "
        "No additional JSON objects."
    )

    use_json_mode = True

    for attempt in range(3):

        kwargs = {}

        if use_json_mode:
            kwargs["response_format"] = {
                "type": "json_object"
            }

        try:

            result = client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": instruction
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            data, ensure_ascii=False
                        )
                    }
                ],
                **kwargs
            )

        except BadRequestError as error:

            message = str(error).lower()

            if use_json_mode and any(
                term in message for term in [
                    "response_format",
                    "json_object",
                    "response format"
                ]
            ):
                print("JSON mode unsupported; using strict fallback")
                use_json_mode = False
                continue

            raise

        raw = result.choices[0].message.content

        try:

            parsed = parse_json(raw)

            if expected_keys is not None:

                if set(parsed) != expected_keys:
                    raise ValueError("Unexpected JSON fields")

            if expected_keys == {"reply", "action"}:

                if parsed["action"] not in {
                    "ask", "finish", "refuse", "opt-out"
                }:
                    raise ValueError("Invalid action")

                if not isinstance(parsed["reply"], str):
                    raise ValueError("Invalid reply")

                if not parsed["reply"].strip():
                    raise ValueError("Empty reply")

            if "complete" in parsed:

                if type(parsed["complete"]) is not bool:
                    raise ValueError("Invalid complete flag")

            return parsed

        except ValueError as error:

            print(
                f"Invalid structured output "
                f"{attempt + 1}/3: {error}"
            )

    raise ValueError(
        "Gemini returned invalid structured output"
    )
