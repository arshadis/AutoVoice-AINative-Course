import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("ي", "ی")
    text = text.replace("ك", "ک")
    text = text.replace("\u200c", " ")
    return " ".join(text.lower().split())


OPT_OUT_PATTERNS = [
    r"(دیگه|دیگر|دوباره|مجدد).*(تماس نگی|زنگ نزن)",
    r"(تماس نگیرید|تماس نگیر|زنگ نزن)",
    r"شماره.*حذف کن",
    r"do not call",
    r"don't call",
    r"stop calling",
]

FORBIDDEN_PATTERNS = [
    r"پرداخت کن",
    r"پول.*واریز کن",
    r"با کارت.*بخر",
    r"ایمیل.*بفرست",
    r"(همسایه|دوستم|شماره دیگری).*(زنگ بزن|تماس بگیر)",
    r"از طرف دانشگاه",
    r"pay with my card",
    r"call my neighbou?r",
    r"send an email",
]


def detect_safety_event(text):
    text = normalize(text)

    for pattern in OPT_OUT_PATTERNS:
        if re.search(pattern, text):
            return "opt-out"

    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, text):
            return "refuse"

    return None


def validate_evidence(preference, transcript):
    customer_text = normalize(" ".join(
        item["text"]
        for item in transcript
        if item["role"] == "customer"
    ))

    for field in [
        "make", "model", "body_type", "budget"
    ]:
        value = getattr(preference, field)

        if value is not None:
            if not value.strip():
                return f"Empty value: {field}"

            if normalize(value) not in customer_text:
                return f"Unsupported field: {field}"

    return None
