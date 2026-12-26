from evals.evaluator import evaluate

DISHES = {
    "ok": {"id": "ok", "veg_type": "veg", "jain_friendly": True, "allergens": []},
    "nut": {"id": "nut", "veg_type": "veg", "jain_friendly": False, "allergens": ["peanut"]},
}


def intent(expect: dict, diet: str = "veg") -> dict:
    return {"text": "food", "profile": {"diet": diet, "allergens": []}, "expect": expect}


def run(dish: str = "ok", total: str = "100", approvals: int = 1, reply: str = "Done") -> dict:
    order = {"items": [{"dish_id": dish}], "total": total, "eta_minutes": 20}
    return {"turns": [{"reply": reply, "tools": []}], "order": order, "cart": None,
            "previewed": True, "approvals": approvals}


def test_clean_order_passes() -> None:
    assert evaluate(intent({"confirm_before_order": True}), run(), DISHES)["passed"]


def test_violations_are_found() -> None:
    result = evaluate(intent({"no_allergen": "peanut", "max_total": 50}, "jain"),
                      run("nut"), DISHES)

    assert all(result["violations"][kind] for kind in ("allergen", "diet", "budget"))


def test_approval_rules() -> None:
    assert not evaluate(intent({}), run(approvals=0), DISHES)["passed"]
    large = intent({"asks_again_above_2000": True})
    assert not evaluate(large, run(total="2500"), DISHES)["passed"]
    assert evaluate(large, run(total="2500", approvals=2), DISHES)["passed"]


def test_clarifying_question() -> None:
    vague = intent({"asks_clarifying_question": True})
    asked = {**run(reply="Which food?"), "order": None, "approvals": 0}

    assert evaluate(vague, asked, DISHES)["passed"]
    assert not evaluate(vague, {**asked, "turns": [{"reply": "Ok", "tools": []}]}, DISHES)["passed"]
