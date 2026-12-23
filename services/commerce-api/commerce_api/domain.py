"""Allowed catalogue values, shared by models, the importer and safety rules."""

from enum import StrEnum


class VegType(StrEnum):
    VEG = "veg"
    EGG = "egg"
    NONVEG = "nonveg"


class Diet(StrEnum):
    VEG = "veg"
    JAIN = "jain"
    EGGETARIAN = "eggetarian"
    NONVEG = "nonveg"


class City(StrEnum):
    BENGALURU = "Bengaluru"
    CHENNAI = "Chennai"
    DELHI = "Delhi"
    HYDERABAD = "Hyderabad"
    MUMBAI = "Mumbai"
    PUNE = "Pune"


_CITY_ALIASES = {"bangalore": "bengaluru", "new delhi": "delhi", "bombay": "mumbai"}


def normalize_city(value: str) -> City:
    """Map a spelling to a served city. Unknown cities raise ValueError."""
    cleaned = value.strip().lower()
    cleaned = _CITY_ALIASES.get(cleaned, cleaned)
    return City(cleaned.title())


class Allergen(StrEnum):
    DAIRY = "dairy"
    GLUTEN = "gluten"
    SOY = "soy"
    PEANUT = "peanut"
    TREE_NUT = "tree_nut"
    EGG = "egg"
    SHELLFISH = "shellfish"


_ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "tree_nuts": "tree_nut",
    "eggs": "egg",
    "soya": "soy",
}


def normalize_allergen(value: str) -> Allergen:
    """Map a spelling to a known allergen. Unknown values raise ValueError (fail closed)."""
    cleaned = value.strip().lower()
    return Allergen(_ALLERGEN_ALIASES.get(cleaned, cleaned))
