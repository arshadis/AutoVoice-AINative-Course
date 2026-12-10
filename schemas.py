from typing import Literal
from pydantic import BaseModel, ConfigDict, StrictBool


class CarPreference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: str

    intent: Literal[
        "prefer",
        "none",
        "opt-out",
        "unclear"
    ]

    make: str | None = None
    model: str | None = None
    body_type: str | None = None
    budget: str | None = None

    complete: StrictBool
