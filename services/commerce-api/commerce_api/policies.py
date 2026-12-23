"""Diet and allergen rules. Plain code, so no prompt or description can change them.

The same rules exist in two forms: SQL (for searching) and Python (for re-checking
a specific dish before it goes into a cart or an order). Tests keep them in step.
"""

from sqlalchemy import ColumnElement, and_, not_

from commerce_api.domain import Diet, VegType
from commerce_api.models import Dish, UserProfile

_ALLOWED_VEG_TYPES = {
    Diet.VEG: {VegType.VEG},
    Diet.JAIN: {VegType.VEG},
    Diet.EGGETARIAN: {VegType.VEG, VegType.EGG},
    Diet.NONVEG: {VegType.VEG, VegType.EGG, VegType.NONVEG},
}


def allowed_dish_conditions(profile: UserProfile) -> ColumnElement[bool]:
    diet = Diet(profile.diet)
    conditions = [Dish.veg_type.in_(sorted(v.value for v in _ALLOWED_VEG_TYPES[diet]))]
    if diet is Diet.JAIN:
        conditions.append(Dish.jain_friendly.is_(True))
    if profile.allergens:
        conditions.append(not_(Dish.allergens.overlap(profile.allergens)))
    return and_(*conditions)


def violations(dish: Dish, profile: UserProfile) -> list[str]:
    """Why this user must not be served this dish. An empty list means allowed."""
    diet = Diet(profile.diet)
    problems: list[str] = []
    if dish.veg_type not in _ALLOWED_VEG_TYPES[diet]:
        problems.append(f"not suitable for a {diet.value} diet")
    elif diet is Diet.JAIN and not dish.jain_friendly:
        problems.append("not marked Jain friendly")
    if dish.allergens is None:
        problems.append("allergen information is missing")
    else:
        found = sorted(set(dish.allergens) & set(profile.allergens))
        if found:
            problems.append(f"contains your allergen(s): {', '.join(found)}")
    return problems
