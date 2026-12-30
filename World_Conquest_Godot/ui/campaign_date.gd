extends RefCounted
## A shared Gregorian display adapter; simulation deadlines remain day indices.
const MONTHS := ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
static func at_day(day: int, state: Dictionary) -> String:
	var current: Dictionary = state.get("date",{"year":1400,"month":1,"day":1})
	var stamp := Time.get_unix_time_from_datetime_dict(current) + (day-int(state.get("day",1)))*86400
	var date := Time.get_datetime_dict_from_unix_time(stamp)
	return "%d %s %d" % [date.day,MONTHS[int(date.month)-1],date.year]
static func expires(day: int, state: Dictionary) -> String:
	return at_day(day,state)+" (%d days)" % maxi(0,day-int(state.get("day",1)))
static func after(days: int, state: Dictionary) -> String:
	return expires(int(state.get("day",1))+days,state)
static func month_deadline(month: int, state: Dictionary) -> String:
	var date := {"year":1400+floori((month-1)/12.0),"month":posmod(month-1,12)+1,"day":1}
	var current: Dictionary = state.get("date",{"year":1400,"month":1,"day":1})
	var remaining := int((Time.get_unix_time_from_datetime_dict(date)-Time.get_unix_time_from_datetime_dict(current))/86400)
	return after(remaining,state)
