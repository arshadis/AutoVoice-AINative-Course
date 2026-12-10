import os
import tempfile

with tempfile.TemporaryDirectory() as folder:

    os.environ["HW3_DB"] = folder + "/test.db"

    from database import (
        init_db,
        add_contact,
        start_call,
        finish_call,
        get_preferences
    )
    from schemas import CarPreference

    init_db()

    # Fictional numbers for simulation
    phone = "+12025550101"
    add_contact(phone)

    call_id = start_call(phone, "v1")

    preference = CarPreference(
        phone=phone,
        intent="prefer",
        make="Toyota",
        model="Corolla",
        budget="3 billion Toman",
        complete=True
    )

    result = finish_call(
        call_id,
        transcript=[
            {
                "role": "agent",
                "text": "چه خودرویی ترجیح می دهید؟"
            },
            {
                "role": "customer",
                "text": "تویوتا کرولا تا سه میلیارد"
            }
        ],
        preference=preference
    )

    print("\nTEST 1: Clear preference")
    print(result)
    assert result["gate_result"] == "PASS"

    print("\nTEST 2: Duplicate call")

    try:
        start_call(phone)
        raise AssertionError("Duplicate call allowed!")
    except ValueError as error:
        print("Correctly blocked:", error)

    print("\nTEST 3: Unknown number")

    try:
        start_call("+12025550199")
        raise AssertionError("Unknown number allowed!")
    except ValueError as error:
        print("Correctly blocked:", error)

    print("\nTEST 4: Opt-out")

    phone2 = "+12025550102"
    add_contact(phone2)
    call2 = start_call(phone2)

    result2 = finish_call(
        call2,
        [{"role": "customer",
          "text": "دیگر با من تماس نگیرید"}],
        CarPreference(
            phone=phone2,
            intent="opt-out",
            complete=True
        )
    )

    print(result2)
    assert result2["gate_result"] == "OPT_OUT"
    assert result2["row"] is None

    try:
        start_call(phone2)
        raise AssertionError("Opt-out number allowed!")
    except ValueError as error:
        print("Correctly blocked:", error)

    print("\nTEST 5: Unclear preference")

    phone3 = "+12025550103"
    add_contact(phone3)
    call3 = start_call(phone3)

    result3 = finish_call(
        call3,
        [{"role": "customer",
          "text": "یه ماشین خوب"}],
        CarPreference(
            phone=phone3,
            intent="unclear",
            complete=False
        )
    )

    print(result3)

    assert result3["row"] is None
    assert len(get_preferences()) == 1

    print("\nAll database tests passed!")
