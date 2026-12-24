class_name WCEditorMetadata
extends RefCounted
## Direct metadata ports of v235 editor_division.add_tag,
## editor_memberships.set_memberships, and market_geography.catchments.
## No polygon or background mutation is performed by these commands.

static func ensure_catalogs(document: Dictionary, reference: Dictionary) -> void:
	for key: String in ["areas", "regions", "market_assignments"]:
		if not document.has(key):
			document[key] = reference.get(key, {}).duplicate(true)
	_sync_area_fields(document)

static func add_country(document: Dictionary, tag: String, name: String, color: String, capital: String, culture: String = "Unknown", religion: String = "Unknown") -> Array[String]:
	var errors: Array[String] = []
	var expression := RegEx.new()
	expression.compile("^[A-Z0-9]{4}$")
	if expression.search(tag) == null:
		errors.append("Tag must contain exactly four uppercase letters or digits.")
	if document.get("countries", {}).has(tag):
		errors.append("Tag already exists.")
	if name.strip_edges().is_empty() or name.contains("\r") or name.contains("\n") or name.contains("|"):
		errors.append("Enter a country name without separators or newlines.")
	expression.compile("^#[0-9a-fA-F]{6}$")
	if expression.search(color) == null:
		errors.append("Color must be #RRGGBB.")
	var provinces: Dictionary = document.get("provinces", {})
	if not provinces.has(capital):
		errors.append("Select an existing capital province.")
	else:
		var province: Dictionary = provinces[capital]
		if _water(province) or province.get("impassable", false) or not province.get("habitable", false):
			errors.append("Capital must be passable inhabited land.")
		for country: Dictionary in document.get("countries", {}).values():
			if str(country.get("capital", country.get("capital_province", ""))) == capital:
				errors.append("Province is already a national capital.")
	if not errors.is_empty():
		return errors
	var map_id := str(document.get("id", ""))
	var capitals := {"world_1400": null, "world_1401_1350": null, "japan_1400": null, "north_america": null}
	capitals[map_id] = capital
	var country := {"tag": tag, "name": name.strip_edges(), "short_name": name.strip_edges(), "color": color,
		"primary_culture": culture.strip_edges() if not culture.strip_edges().is_empty() else "Unknown",
		"primary_religion": religion.strip_edges() if not religion.strip_edges().is_empty() else "Unknown",
		"continent": provinces[capital].get("continent", "Asia"), "starting_ruler": "Unknown", "capital_name": capital,
		"capital": capital, "capital_province": capital, "capital_provinces": capitals, "nomadic": false,
		"flag_texture": "res://Assets/flags/countries/UNKN.png",
		"historical_context": "Custom editor tag; flag uses unknown fallback unless an asset is installed."}
	if map_id == "japan_1400":
		country["scenario_only"] = ["japan_1400"]
	document["countries"][tag] = country
	provinces[capital]["owner"] = tag
	provinces[capital]["controller"] = tag
	if not provinces[capital].has("cores"):
		provinces[capital]["cores"] = {}
	provinces[capital]["cores"][tag] = {"since_day": 1, "expires_day": null}
	return []

static func set_memberships(document: Dictionary, selection: Array, target_area: String, market: String = "automatic", centre: bool = false, graph: Dictionary = {}) -> Array[String]:
	var errors: Array[String] = []
	var provinces: Dictionary = document.get("provinces", {})
	var ids: Array[String] = []
	for value: Variant in selection:
		var id := str(value)
		if not ids.has(id):
			ids.append(id)
	ids.sort()
	if ids.is_empty():
		return ["Choose existing land provinces."]
	var areas: Dictionary = document.get("areas", {}).duplicate(true)
	if not areas.has(target_area):
		return ["Choose an existing Area."]
	for id: String in ids:
		if not provinces.has(id) or _water(provinces[id]):
			return ["Areas and markets apply to existing land provinces."]
		if str(provinces[id].get("region", "")) != str(areas[target_area].get("region", "")):
			return ["An Area must stay within one Region."]
	var affected: Dictionary = {target_area: true}
	for id: String in ids:
		var previous := str(provinces[id].get("area_id", ""))
		if not previous.is_empty():
			affected[previous] = true
	for key: String in affected:
		if not areas.has(key):
			continue
		var members: Array = areas[key].get("provinces", []).duplicate()
		for id: String in ids:
			if key == target_area and not members.has(id):
				members.append(id)
			elif key != target_area:
				members.erase(id)
		members.sort()
		areas[key]["provinces"] = members
	if graph.is_empty():
		graph = _area_graph(document)
	for key: String in affected:
		if not areas.has(key):
			continue
		var members: Array = areas[key]["provinces"]
		if members.is_empty():
			areas.erase(key)
			continue
		if members.size() > 5:
			return ["Areas can contain at most 5 provinces; move a smaller selection."]
		var seen: Dictionary = {str(members[0]): true}
		var todo: Array = [members[0]]
		var links: Array = []
		while not todo.is_empty():
			var p := str(todo.pop_back())
			var adjacent: Array = graph.get(p, {}).keys()
			adjacent.sort()
			for q: Variant in adjacent:
				if members.has(q) and not seen.has(q):
					seen[q] = true
					todo.append(q)
					links.append([p, q])
		if seen.size() != members.size():
			return ["Area members must remain geographically adjacent."]
		areas[key]["links"] = links
		if members.size() < 3:
			areas[key]["exception"] = "Editor assignment: temporarily below 3 provinces"
		else:
			areas[key].erase("exception")
	var hubs: Dictionary = document.get("market_centres", {}).duplicate(true)
	if market not in ["automatic", "unassigned"] and not hubs.has(market):
		return ["Unknown Market."]
	if hubs.has(market):
		for id: String in ids:
			if provinces[id].get("impassable", false) or not provinces[id].get("habitable", false):
				return ["Market members need habitable land."]
	if market != "automatic":
		for hub_id: String in hubs:
			if ids.has(hubs[hub_id]["province"]) and hub_id != market:
				return ["Move the existing Market centre before assigning its province to another Market."]
	var overrides: Dictionary = document.get("market_assignments", {}).duplicate(true)
	for id: String in ids:
		if market == "automatic":
			overrides.erase(id)
		else:
			overrides[id] = null if market == "unassigned" else market
	if centre:
		if ids.size() != 1:
			return ["A Market centre must be one inspected province."]
		var id: String = ids[0]
		var effective: Dictionary = automatic_markets(document)
		var hub := str(effective.get(id, "")) if market == "automatic" else market
		if not hubs.has(hub):
			return ["Choose a Market before setting its centre."]
		if provinces[id].get("impassable", false) or not provinces[id].get("habitable", false):
			return ["A centre needs habitable land."]
		for other: String in hubs:
			if other != hub and hubs[other]["province"] == id:
				return ["This province is already another Market centre."]
		hubs[hub]["province"] = id
		hubs[hub]["placement"] = "manually moved in editor"
		hubs[hub].erase("offset_map_units")
		overrides[id] = hub
	elif ids.size() == 1:
		for hub: Dictionary in hubs.values():
			if hub["province"] == ids[0]:
				return ["Each Market keeps one centre. Check Market centre to retain or move it."]
	document["areas"] = areas
	document["market_centres"] = hubs
	document["market_assignments"] = overrides
	_sync_area_fields(document)
	recompute_markets(document)
	return errors

static func _sync_area_fields(document: Dictionary) -> void:
	for key: String in document.get("areas", {}):
		var area: Dictionary = document["areas"][key]
		for id: Variant in area.get("provinces", []):
			if document["provinces"].has(id):
				document["provinces"][id]["area_id"] = key
				document["provinces"][id]["area"] = area.get("name", key)
				document["provinces"][id]["region"] = area.get("region", "")

static func _area_graph(document: Dictionary) -> Dictionary:
	var provinces: Dictionary = document["provinces"]
	var graph: Dictionary = {}
	for id: String in provinces:
		graph[id] = {}
		for neighbor: Variant in provinces[id].get("neighbors", []):
			graph[id][str(neighbor)] = true
	for edge: Array in document.get("render_edges", []):
		var a := str(edge[4])
		var b := str(edge[5])
		if graph.has(a) and graph.has(b) and a != b:
			graph[a][b] = true
			graph[b][a] = true
	var border_path := str(document.get("borders_binary", ""))
	if document.get("render_edges", []).is_empty() and not border_path.is_empty() and FileAccess.file_exists(border_path):
		var file := FileAccess.open(border_path, FileAccess.READ)
		var rows := file.get_buffer(file.get_length()).to_float32_array()
		var ids: Array = provinces.keys()
		ids.sort()
		for base in range(0, rows.size(), 6):
			var left := int(rows[base + 4])
			var right := int(rows[base + 5])
			if left < 0 or right < 0 or left == right or left >= ids.size() or right >= ids.size():
				continue
			var dx := float(rows[base]) - float(rows[base + 2])
			var dy := float(rows[base + 1]) - float(rows[base + 3])
			if dx * dx + dy * dy < 0.00000000000001:
				continue
			graph[ids[left]][ids[right]] = true
			graph[ids[right]][ids[left]] = true
	for province: Dictionary in provinces.values():
		if str(province.get("continent", "")) != "Sea Zone":
			continue
		var land: Array[String] = []
		for neighbor: Variant in province.get("neighbors", []):
			if provinces.has(str(neighbor)) and not _water(provinces[str(neighbor)]):
				land.append(str(neighbor))
		for a: String in land:
			for b: String in land:
				if a != b:
					graph[a][b] = true
	return graph

static func _water(province: Dictionary) -> bool:
	return bool(province.get("water", false)) or str(province.get("continent", "")) in ["Sea Zone", "Ocean"]

static func automatic_markets(document: Dictionary) -> Dictionary:
	var provinces: Dictionary = document["provinces"]
	var hubs: Dictionary = document.get("market_centres", {})
	var distance: Dictionary = {}
	var assignment: Dictionary = {}
	var queue: Array = []
	var keys: Array = hubs.keys()
	keys.sort()
	for key: String in keys:
		var id := str(hubs[key].get("province", ""))
		if not provinces.has(id) or _water(provinces[id]) or provinces[id].get("impassable", false):
			continue
		distance[id] = [0.0, key]
		_heap_push(queue, [0.0, key, id])
	while not queue.is_empty():
		var item: Array = _heap_pop(queue)
		var cost := float(item[0])
		var key := str(item[1])
		var id := str(item[2])
		if not distance.has(id) or distance[id][0] != cost or distance[id][1] != key:
			continue
		assignment[id] = key
		for neighbor: Variant in provinces[id].get("neighbors", []):
			var next := str(neighbor)
			if not provinces.has(next) or provinces[next].get("impassable", false) or str(provinces[next].get("continent", "")) == "Ocean":
				continue
			var a: Dictionary = provinces[id]
			var b: Dictionary = provinces[next]
			var dx := float(a["x"]) - float(b["x"])
			var dy := float(a["y"]) - float(b["y"])
			var water := str(a.get("continent", "")) == "Sea Zone" or str(b.get("continent", "")) == "Sea Zone"
			var step := maxf(1.0, sqrt(dx * dx + dy * dy)) * (2.0 if water else 1.0)
			var candidate := cost + step
			if candidate > float(hubs[key].get("reach", INF)):
				continue
			if not distance.has(next) or candidate < float(distance[next][0]) or (candidate == float(distance[next][0]) and key < str(distance[next][1])):
				distance[next] = [candidate, key]
				_heap_push(queue, [candidate, key, next])
	for id: String in assignment.keys():
		if _water(provinces[id]):
			assignment.erase(id)
	return assignment

static func recompute_markets(document: Dictionary) -> void:
	var automatic := automatic_markets(document)
	var overrides: Dictionary = document.get("market_assignments", {})
	for id: String in document["provinces"]:
		var province: Dictionary = document["provinces"][id]
		var market: Variant = overrides.get(id, automatic.get(id, ""))
		province["market"] = "" if market == null or _water(province) or province.get("impassable", false) or not province.get("habitable", false) else str(market)

static func validate_markets(document: Dictionary) -> Array[String]:
	var seen: Dictionary = {}
	var provinces: Dictionary = document["provinces"]
	var hubs: Dictionary = document.get("market_centres", {})
	for key: String in hubs:
		var id := str(hubs[key].get("province", ""))
		if seen.has(id):
			return ["Each Market needs one distinct centre."]
		seen[id] = true
		if not provinces.has(id) or _water(provinces[id]) or provinces[id].get("impassable", false) or not provinces[id].get("habitable", false):
			return ["Move the invalid Market centre: " + str(hubs[key].get("name", key))]
		if document.get("market_assignments", {}).has(id) and document["market_assignments"][id] != key:
			return ["A Market centre must belong to its own Market."]
	for id: String in document.get("market_assignments", {}):
		var hub: Variant = document["market_assignments"][id]
		if not provinces.has(id) or _water(provinces[id]) or (hub != null and (not hubs.has(str(hub)) or provinces[id].get("impassable", false) or not provinces[id].get("habitable", false))):
			return ["Invalid Market membership override: " + id]
	return []

static func _less(a: Array, b: Array) -> bool:
	if float(a[0]) != float(b[0]):
		return float(a[0]) < float(b[0])
	if str(a[1]) != str(b[1]):
		return str(a[1]) < str(b[1])
	return str(a[2]) < str(b[2])

static func _heap_push(heap: Array, value: Array) -> void:
	heap.append(value)
	var index := heap.size() - 1
	while index > 0:
		var parent := (index - 1) / 2
		if not _less(heap[index], heap[parent]):
			break
		var temporary: Array = heap[parent]
		heap[parent] = heap[index]
		heap[index] = temporary
		index = parent

static func _heap_pop(heap: Array) -> Array:
	var result: Array = heap[0]
	var last: Array = heap.pop_back()
	if heap.is_empty():
		return result
	heap[0] = last
	var index := 0
	while true:
		var left := index * 2 + 1
		if left >= heap.size():
			break
		var right := left + 1
		var best := right if right < heap.size() and _less(heap[right], heap[left]) else left
		if not _less(heap[best], heap[index]):
			break
		var temporary: Array = heap[index]
		heap[index] = heap[best]
		heap[best] = temporary
		index = best
	return result
