from itertools import product

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from commerce_api.domain import Diet
from commerce_api.models import Dish, Restaurant, UserProfile
from commerce_api.policies import allowed_dish_conditions, violations


def dish(veg_type: str, jain: bool, allergens: list[str]) -> Dish:
    return Dish(veg_type=veg_type, jain_friendly=jain, allergens=allergens)


def profile(diet: str, *allergens: str) -> UserProfile:
    return UserProfile(diet=diet, allergens=list(allergens))


@pytest.mark.parametrize(
    ("diet", "veg_type", "jain", "allowed"),
    [
        ("veg", "veg", False, True),
        ("veg", "egg", False, False),
        ("eggetarian", "egg", False, True),
        ("eggetarian", "nonveg", False, False),
        ("jain", "veg", False, False),
        ("jain", "veg", True, True),
        ("nonveg", "nonveg", False, True),
    ],
)
def test_diet_rules(diet: str, veg_type: str, jain: bool, allowed: bool) -> None:
    assert (violations(dish(veg_type, jain, []), profile(diet)) == []) is allowed


def test_allergens_block_even_for_nonveg() -> None:
    assert violations(dish("veg", False, ["peanut", "dairy"]), profile("nonveg", "peanut"))


def test_missing_allergen_information_is_not_safe() -> None:
    unknown = Dish(veg_type="veg", jain_friendly=True, allergens=None)

    assert violations(unknown, profile("veg"))


def test_sql_and_python_rules_agree(db: Session) -> None:
    some = db.scalars(select(Restaurant.id).limit(1)).first()
    if some is None:
        pytest.skip("import the dataset first")
    dishes = db.scalars(select(Dish)).all()
    for diet, allergens in product(Diet, ([], ["peanut"], ["dairy", "gluten"])):
        user = profile(diet.value, *allergens)
        from_sql = set(db.scalars(select(Dish.id).where(allowed_dish_conditions(user))))
        from_python = {d.id for d in dishes if not violations(d, user)}
        assert from_sql == from_python
