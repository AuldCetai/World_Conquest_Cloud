"""Pure simulation calculations for World Conquest v061.

These functions deliberately avoid Tkinter and mutation of caller-owned state.
The legacy runtime can pass its current game data and apply returned results.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Mapping


def calculate_ownership(provinces: Iterable[str], province_owners: Mapping[str, str | None]):
    """Return province lists and counts keyed by owner, including neutral provinces."""
    owned = defaultdict(list)
    for province in provinces:
        owner = province_owners.get(province)
        owned[owner].append(province)
    return {owner: tuple(items) for owner, items in owned.items()}


def calculate_province_economy(province: Mapping, owner_modifiers: Mapping | None = None):
    """Return one province's income and resource yields from explicit province data."""
    modifiers = owner_modifiers or {}
    base_income = float(province.get("income", 0) or 0)
    income_mult = float(modifiers.get("income_multiplier", 1) or 0)
    income_add = float(modifiers.get("income_add", 0) or 0)
    yields = {}
    for resource, amount in (province.get("resources", {}) or {}).items():
        yields[resource] = float(amount or 0) * float(modifiers.get("resource_multipliers", {}).get(resource, 1) or 0)
    return {"income": max(0.0, base_income * income_mult + income_add), "resources": yields}


def calculate_national_economy(province_results: Iterable[Mapping], national_modifiers: Mapping | None = None):
    """Aggregate province income/resources into a nation's economy."""
    modifiers = national_modifiers or {}
    income = 0.0
    resources = defaultdict(float)
    for result in province_results:
        income += float(result.get("income", 0) or 0)
        for resource, amount in (result.get("resources", {}) or {}).items():
            resources[resource] += float(amount or 0)
    income = max(0.0, income * float(modifiers.get("income_multiplier", 1) or 0)
                 + float(modifiers.get("income_add", 0) or 0))
    return {"income": income, "resources": dict(resources)}


def calculate_recruitment_cost(unit_type: str, quantity: int, costs: Mapping[str, float]):
    """Calculate resource cost for a non-negative recruitment quantity."""
    quantity = int(quantity)
    if quantity < 0:
        raise ValueError("Recruitment quantity cannot be negative")
    if unit_type not in costs:
        raise KeyError(f"Unknown unit type: {unit_type}")
    return max(0.0, float(costs[unit_type])) * quantity


def calculate_recruitment_shortage(required: Mapping[str, float], available: Mapping[str, float]):
    """Return positive shortages by resource; fully funded resources are omitted."""
    return {key: max(0.0, float(amount) - float(available.get(key, 0) or 0))
            for key, amount in required.items()
            if float(amount) > float(available.get(key, 0) or 0)}


def validate_recruitment_queue(queue: Iterable[Mapping], valid_unit_types: Iterable[str]):
    """Validate queued entries; return (valid_entries, error_messages)."""
    allowed = set(valid_unit_types)
    valid, errors = [], []
    for index, entry in enumerate(queue):
        unit = entry.get("unit_type")
        quantity = entry.get("quantity", 0)
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            errors.append(f"Entry {index + 1}: invalid quantity")
            continue
        if unit not in allowed:
            errors.append(f"Entry {index + 1}: unknown unit type")
        elif quantity <= 0:
            errors.append(f"Entry {index + 1}: quantity must be positive")
        else:
            valid.append({"unit_type": unit, "quantity": quantity})
    return valid, errors
