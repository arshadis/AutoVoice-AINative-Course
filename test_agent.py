import os
import tempfile
import json

with tempfile.TemporaryDirectory() as folder:

    os.environ["HW3_DB"] = folder + "/agent_test.db"

    from database import (
        init_db,
        add_contact,
        get_calls,
        get_preferences
    )
    from agent import CarAgent
    from speech import speak

    init_db()

    phone = "+12025550101"
    add_contact(phone)

    agent = CarAgent(phone, "v1")

    print("\n--- CALL STARTED ---")

    agent.begin()

    print("Agent:", agent.transcript[-1]["text"])

    customer_audio = speak(
        "یه ماشین خوب می خواهم.",
        "test_audio/turn1.wav"
    )

    result = agent.receive_audio(customer_audio)

    print("Customer:", result["transcript"])
    print("Agent:", result["reply"])

    assert not result["finished"], (
        "Agent should ask a clarifying question"
    )

    customer_audio = speak(
        "خودروی شاسی بلند تا دو میلیارد تومان.",
        "test_audio/turn2.wav"
    )

    result = agent.receive_audio(customer_audio)

    print("Customer:", result["transcript"])
    print("Agent:", result["reply"])

    if not agent.finished:
        agent.finish()

    print("\n--- FINAL RESULT ---")
    print(json.dumps(
        agent.result,
        ensure_ascii=False,
        indent=2
    ))

    print("\n--- FULL TRACE ---")
    print(json.dumps(
        get_calls(),
        ensure_ascii=False,
        indent=2
    ))

    print("\n--- DATABASE ---")
    print(json.dumps(
        get_preferences(),
        ensure_ascii=False,
        indent=2
    ))

    assert agent.result["gate_result"] == "PASS"
    assert len(get_preferences()) == 1

    print("\nAgent integration test passed!")
