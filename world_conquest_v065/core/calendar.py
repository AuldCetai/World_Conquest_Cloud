"""Pure campaign-calendar helpers; callers supply scenario-specific dates."""


def date_for_turn(turn_number, start_date, end_date, timedelta_type):
    """Map daily turn 1 to start_date and clamp later turns to end_date."""
    days = max(0, int(turn_number) - 1)
    value = start_date + timedelta_type(days=days)
    return min(end_date, value)


def turn_for_date(value, start_date, end_date):
    """Return the one-based daily turn for a date, clamped to campaign bounds."""
    value = min(end_date, max(start_date, value))
    return (value - start_date).days + 1


def legacy_month_turn(value, start_year, months_per_year=12):
    """Legacy month index retained for old event min_turn/max_turn fields."""
    return (value.year - int(start_year)) * int(months_per_year) + value.month
