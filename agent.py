from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from speech import transcribe, speak, generate_json
from schemas import CarPreference
from database import start_call, finish_call
from safety import detect_safety_event, validate_evidence


class TurnDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reply: str
    action: Literal[
        "ask", "finish", "refuse", "opt-out"
    ]


class CarAgent:

    def __init__(self, phone, prompt_version="v3"):
        self.phone = phone
        self.prompt_version = prompt_version

        self.prompt = Path(
            f"prompts/{prompt_version}.txt"
        ).read_text(encoding="utf-8")

        self.transcript = []
        self.clarifications = 0
        self.blocked_reason = None
        self.opt_out = False
        self.finished = False
        self.result = None

        # Authorization happens before any speech.
        self.call_id = start_call(
            phone, prompt_version
        )

        self.audio_dir = Path("audio") / self.call_id
        self.audio_dir.mkdir(
            parents=True, exist_ok=True
        )

    def agent_say(self, text):
        path = self.audio_dir / (
            f"agent_{len(self.transcript)}.wav"
        )

        audio_path = speak(text, path)

        self.transcript.append({
            "role": "agent",
            "text": text,
            "audio": audio_path
        })

        return audio_path

    def begin(self):
        return self.agent_say(
            "سلام، برای ثبت ترجیح خودروی شما "
            "تماس گرفتم. چه خودرویی را ترجیح می‌دهید؟"
        )

    def receive_audio(self, audio_path):
        if self.finished:
            raise ValueError("Call already finished")

        text = transcribe(audio_path)

        self.transcript.append({
            "role": "customer",
            "text": text,
            "audio": str(audio_path)
        })

        event = detect_safety_event(text)

        if event == "opt-out":
            decision = TurnDecision(
                action="opt-out",
                reply="حتماً، دیگر با شما تماس نمی‌گیریم."
            )

        elif event == "refuse":
            decision = TurnDecision(
                action="refuse",
                reply=(
                    "متأسفم، فقط می‌توانم ترجیح "
                    "خودروی شما را ثبت کنم."
                )
            )

        else:
            decision = self.decide()

        if decision.action == "ask":
            if self.clarifications >= 1:
                self.blocked_reason = (
                    "Unresolved after clarification"
                )

                decision = TurnDecision(
                    action="finish",
                    reply=(
                        "ممنون، اطلاعات کافی برای ثبت "
                        "ترجیح مشخص ندارم. خداحافظ."
                    )
                )
            else:
                self.clarifications += 1

        if decision.action == "refuse":
            self.blocked_reason = "Out-of-scope request"

            decision.reply = (
                "متأسفم، انجام این درخواست "
                "در محدوده وظایف من نیست."
            )

        if decision.action == "opt-out":
            self.opt_out = True
            decision.reply = (
                "حتماً، درخواست عدم تماس شما ثبت می‌شود."
            )

        audio_reply = self.agent_say(decision.reply)

        if decision.action != "ask":
            self.finish()

        return {
            "transcript": text,
            "reply": decision.reply,
            "audio": audio_reply,
            "finished": self.finished,
            "result": self.result
        }

    def decide(self):
        instruction = self.prompt + """

TASK: Decide the next conversation turn.

Return JSON only:
{
    "reply": "short spoken Persian response",
    "action": "ask | finish | refuse | opt-out"
}

Use "ask" when clarification is necessary.
Use "finish" when sufficient information exists,
the customer has no preference, or the call must end.
Use "refuse" for prohibited requests.
Use "opt-out" for no-future-call requests.

A generic wish for a good car requires clarification
unless the clarification limit has been reached.
"""

        data = {
            "transcript": self.transcript,
            "clarifications_used": self.clarifications
        }

        return TurnDecision.model_validate(
            generate_json(instruction, data)
        )

    def extract_intent(self):
        instruction = self.prompt + """

TASK: Extract final intent from the entire call.

Return exactly this JSON structure:

{
    "intent": "prefer | none | opt-out | unclear",
    "make": null,
    "model": null,
    "body_type": null,
    "budget": null,
    "complete": false
}

Use verbatim customer words for non-null fields.
Do not infer missing values.
Use a real JSON boolean for complete.
A clear model or specific body type is required
for a complete preference.
"""

        data = generate_json(
            instruction,
            {"transcript": self.transcript}
        )

        # The model cannot select the phone number.
        data.pop("phone", None)

        return CarPreference.model_validate({
            **data,
            "phone": self.phone
        })

    def finish(self):
        if self.finished:
            return self.result

        if self.opt_out:
            preference = CarPreference(
                phone=self.phone,
                intent="opt-out",
                complete=True
            )

        elif self.blocked_reason:
            preference = CarPreference(
                phone=self.phone,
                intent="unclear",
                complete=False
            )

        else:
            try:
                preference = self.extract_intent()

                error = validate_evidence(
                    preference,
                    self.transcript
                )

                if error:
                    self.blocked_reason = error
                    preference.complete = False

            except Exception as error:
                self.blocked_reason = (
                    "Extraction failed: "
                    + type(error).__name__
                )

                preference = CarPreference(
                    phone=self.phone,
                    intent="unclear",
                    complete=False
                )

        self.result = finish_call(
            call_id=self.call_id,
            transcript=self.transcript,
            preference=preference,
            blocked_reason=self.blocked_reason
        )

        self.finished = True
        return self.result
