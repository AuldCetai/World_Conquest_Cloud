extends RefCounted
## Read-only presentation shared by the queue and the map. A training day is
## not always a calendar day. Only orders sent to an army use capital supply.
static func orders(military: Dictionary) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	var queue: Array = military.get("recruitment_queue", [])
	if queue.is_empty(): return result
	var roster := {}
	for unit: Dictionary in military.get("unit_roster", []):
		roster[unit.id] = unit
	var occupied := {}
	var local_slot_taken := false
	for entry: Dictionary in queue:
		var order := entry.duplicate()
		var site := str(entry.province)
		var kind := str(entry.unit)
		var unit: Dictionary = roster.get(kind, {})
		var local := str(entry.get("reinforce_army", "")).is_empty()
		# Japan trains local orders in one national queue. Separate sites
		# assigned to a field army can be active at the same time.
		var waiting := (local and local_slot_taken) or occupied.has(site)
		if local: local_slot_taken = true
		if not waiting: occupied[site] = true
		var quote: Dictionary = military.get("recruitment_prices", {}).get(kind, {})
		var training: Dictionary = military.get("recruitment_training", {}).get(site, {})
		var days := maxi(1, int(quote.get("days", training.get("days", unit.get("days", 1)))))
		var supply := 1.0 if local else float(training.get("supply", 1.0))
		var done := float(entry.get("training_days", 0))
		if not local: done += float(entry.get("supply_fraction", 0.0))
		var reason := "" if waiting else str(training.get("reason", ""))
		if not waiting and supply <= 0.0 and reason.is_empty():
			reason = "No supply from the capital."
		var eta := 0
		if not waiting and reason.is_empty():
			eta = maxi(1, ceili((days - done) / supply - 1e-8))
		order.name = str(unit.get("name", kind.capitalize()))
		order.code = str(unit.get("code", kind.left(3).to_upper()))
		order.waiting = waiting
		order.reason = reason
		order.supply = supply
		order.days = days
		order.eta = eta
		order.progress = clampf(done / days, 0.0, 1.0)
		order.gold = float(quote.get("gold", training.get("gold", 0.0)))
		result.append(order)
	return result
