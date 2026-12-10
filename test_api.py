import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv("GAPGPT_API_KEY")

if not api_key:
    raise ValueError("GAPGPT_API_KEY not found in .env")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.gapgpt.app/v1",
    timeout=30.0,
    max_retries=0
)

print("Connecting to GapGPT...")

models = client.models.list()

print("Connection successful!")
print("\nAvailable relevant models:\n")

keywords = [
    "gemini", "whisper", "tts",
    "audio", "speech", "transcribe", "realtime"
]

for model in sorted(models.data, key=lambda m: m.id):
    if any(k in model.id.lower() for k in keywords):
        print(model.id)
