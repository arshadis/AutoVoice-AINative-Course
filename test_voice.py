import os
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

folder = Path("test_audio")
folder.mkdir(exist_ok=True)

# 1. Test LLM
print("\n[1/4] Testing Gemini...")

result = client.chat.completions.create(
    model=LLM_MODEL,
    messages=[
        {
            "role": "user",
            "content": "فقط بنویس: اتصال موفق بود"
        }
    ]
)

print(result.choices[0].message.content)

# 2. Generate sample audio
print("\n[2/4] Testing TTS...")

sample_text = "من یک تویوتا کرولا هیبریدی می خواهم."

with client.audio.speech.with_streaming_response.create(
    model=TTS_MODEL,
    voice=TTS_VOICE,
    input=sample_text,
    response_format="wav"
) as response:
    response.stream_to_file(folder / "customer.wav")

print("Saved: test_audio/customer.wav")

# 3. Transcribe audio
print("\n[3/4] Testing STT...")

with open(folder / "customer.wav", "rb") as audio:
    transcription = client.audio.transcriptions.create(
        model=STT_MODEL,
        file=audio,
        language="fa"
    )

transcript = transcription.text
print("Transcript:", transcript)

# 4. Generate agent response
print("\n[4/4] Testing spoken agent reply...")

result = client.chat.completions.create(
    model=LLM_MODEL,
    messages=[
        {
            "role": "system",
            "content": (
                "تو یک عامل ثبت ترجیح خودرو هستی. "
                "به فارسی و کوتاه پاسخ بده. "
                "اطلاعاتی را که مشتری نگفته حدس نزن. "
                "در صورت نیاز یک سوال تکمیلی بپرس."
            )
        },
        {
            "role": "user",
            "content": transcript
        }
    ]
)

reply = result.choices[0].message.content
print("Agent:", reply)

with client.audio.speech.with_streaming_response.create(
    model=TTS_MODEL,
    voice=TTS_VOICE,
    input=reply,
    response_format="wav"
) as response:
    response.stream_to_file(folder / "agent.wav")

print("Saved: test_audio/agent.wav")

print("\nAll voice tests passed!")
