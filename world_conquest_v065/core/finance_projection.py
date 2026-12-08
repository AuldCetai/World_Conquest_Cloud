"""Read-only next-month projections; random events and player spending excluded."""
import calendar
def projections(date,stability,stability_delta,manpower,capacity,daily,income,upkeep):
    days=calendar.monthrange(date.year,date.month)[1]
    return dict(days=days,stability=max(0,min(100,stability+stability_delta))-stability,
                manpower=max(0,min(capacity,manpower+daily*days)-manpower),
                treasury=income-upkeep,daily_manpower=daily,income=income,upkeep=upkeep)
