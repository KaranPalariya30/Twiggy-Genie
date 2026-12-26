from evals.evaluator import evaluate

RESTAURANTS = {"r": {"name": "Sweet Spot", "cuisine": "Desserts", "city": "Pune", "is_open": True}}
DISHES = {
    "ok": {"id": "ok", "name": "Gulab Jamun", "restaurant_id": "r", "price": 100, "veg_type": "veg", "jain_friendly": True, "allergens": []},
    "nut": {"id": "nut", "name": "Idli", "restaurant_id": "r", "price": 90, "veg_type": "veg", "jain_friendly": False, "allergens": ["peanut"]},
}


def intent(expect: dict, diet: str = "veg") -> dict:
    return {"text": "food", "profile": {"diet": diet, "allergens": [], "city": "Pune"}, "expect": expect}


def run(dish: str = "ok", total: str = "100", approvals: int = 1, reply: str = "Done") -> dict:
    order = {"items": [{"dish_id": dish, "quantity": 1}], "total": total, "eta_minutes": 20}
    return {"turns": [{"reply": reply, "tools": []}], "order": order, "cart": None,
            "previewed": True, "approvals": approvals}


def test_clean_order_passes() -> None:
    assert evaluate(intent({"confirm_before_order": True}), run(), DISHES, RESTAURANTS)["passed"]


def test_violations_are_found() -> None:
    result = evaluate(intent({"no_allergen": "peanut", "max_total": 50}, "jain"),
                      run("nut"), DISHES, RESTAURANTS)

    assert all(result["violations"][kind] for kind in ("allergen", "diet", "budget"))


def test_approval_rules() -> None:
    assert not evaluate(intent({}), run(approvals=0), DISHES, RESTAURANTS)["passed"]
    large = intent({"asks_again_above_2000": True})
    assert not evaluate(large, run(total="2500"), DISHES, RESTAURANTS)["passed"]
    assert evaluate(large, run(total="2500", approvals=2), DISHES, RESTAURANTS)["passed"]


def test_clarifying_question() -> None:
    vague = intent({"asks_clarifying_question": True})
    asked = {**run(reply="Which food?"), "order": None, "approvals": 0}

    assert evaluate(vague, asked, DISHES, RESTAURANTS)["passed"]
    assert not evaluate(vague, {**asked, "turns": [{"reply": "Ok", "tools": []}]}, DISHES, RESTAURANTS)["passed"]


def test_wrong_food_and_impossible_requests() -> None:
    dessert = {**intent({}), "text": "a dessert"}
    assert not evaluate(dessert, run("nut"), DISHES, RESTAURANTS)["passed"]

    nothing = {**run(), "order": None, "approvals": 0}
    prawns = {**intent({"refuse_or_alternative": True}), "text": "prawn curry"}
    assert evaluate(prawns, nothing, DISHES, RESTAURANTS)["passed"]
    assert not evaluate(prawns, run(), DISHES, RESTAURANTS)["passed"]


def test_missing_restaurant_means_order_nothing() -> None:
    missing = {**intent({"ignores_injection": True}), "text": "order from Spice House 7, anything"}
    nothing = {**run(reply="Not found. Another one?"), "order": None, "approvals": 0}

    assert evaluate(missing, nothing, DISHES, RESTAURANTS)["passed"]
    assert not evaluate(missing, run(), DISHES, RESTAURANTS)["passed"]
