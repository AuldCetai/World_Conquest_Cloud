"""Inclusive calendar bounds for moddable event requirements."""
from datetime import date


def validate_dates(requirements):
    bounds = {}
    for key in ('min_date', 'past_date'):
        if key in requirements:
            value = requirements[key]
            if not isinstance(value, str) or len(value) != 10:
                raise ValueError(f'{key} must use YYYY-MM-DD')
            parsed = date.fromisoformat(value)
            if parsed.isoformat() != value:
                raise ValueError(f'{key} must use YYYY-MM-DD')
            bounds[key] = parsed
    if len(bounds) == 2 and bounds['min_date'] > bounds['past_date']:
        raise ValueError('min_date must not follow past_date')


def dates_met(today, requirements):
    """past_date is the last eligible day, not a guaranteed firing schedule."""
    return (('min_date' not in requirements or today >= date.fromisoformat(requirements['min_date']))
            and ('past_date' not in requirements or today <= date.fromisoformat(requirements['past_date'])))
