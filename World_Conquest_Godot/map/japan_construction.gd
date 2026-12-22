extends RefCounted
## Active, player-owned jobs come from the normal campaign snapshot.
## Construction advances in parallel, one day per day of province control.
const Markers = preload("res://map/japan_site_markers.gd")
const Badge = preload("res://map/japan_army_badge.gd")
const MIN_ZOOM := 7.5
const MONTHS := ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
const GOLD := Color("#ebc881")
const PAUSED := Color("#ff9d83")
const LIME := Color("#c8e696")
const PAPER := Color("#fff3d4")
const INK := Color("#101914")
var _badge: Badge
var _player := ""
var _cache := {}
var _date := {}
var sites := {}
var records: Array[Dictionary] = []

func clear() -> void:
	_player = ""
	sites = {}
	_date = {}
	records.clear()
	_cache.clear()

func update(overlay: Control, state: Dictionary) -> bool:
	var changed: bool = _player != overlay.player_tag
	if changed:
		clear()
		_player = overlay.player_tag
	if not state.has("building_projects"): return changed
	var jobs: Dictionary = state.building_projects
	var date: Dictionary = state.get("date",_date)
	if jobs == sites and (jobs.is_empty() or date == _date): return changed
	_date = date.duplicate()
	# Only the native snapshot can add or remove a job. Leave partial map
	# updates alone and discard stale hit targets as soon as a site closes.
	sites = jobs.duplicate(true)
	records = records.filter(func(card: Dictionary): return sites.has(card.province))
	_cache.clear()
	return true

func enabled(overlay: Control) -> bool:
	return not sites.is_empty() and overlay.show_locations and overlay.map_view.zoom >= MIN_ZOOM \
		and overlay.data.scenario.get("id","") == "japan_1400" and not _player.is_empty() and _player == overlay.player_tag

func visible_at(overlay: Control, id: String) -> bool:
	return enabled(overlay) and sites.has(id) and overlay.data.owner(id) == _player and overlay.data.centers.has(id) \
		and int(overlay.data.visibility.get(id, 0)) == 2

func pick(overlay: Control, point: Vector2) -> String:
	for card: Dictionary in records:
		if card.rect.has_point(point) and visible_at(overlay,card.province): return card.province
	return ""

static func completion(date: Dictionary, remaining: int) -> String:
	# Simulation uses the Gregorian calendar, with 1 Jan as day 1.
	if date.is_empty(): return ""
	var now := Time.get_unix_time_from_datetime_dict(date)
	var finish := Time.get_date_dict_from_unix_time(now + remaining * 86400)
	return "%d %s %d" % [finish.day, MONTHS[finish.month - 1], finish.year]

func _rows(id: String) -> Array[Dictionary]:
	var lines: Array[Dictionary] = []
	for kind: String in sites[id]:
		var job: Dictionary = sites[id][kind]
		var days := maxi(1, int(job.days))
		var done := clampi(int(job.progress), 0, days)
		var left := days - done
		var paused := bool(job.get("paused",false))
		var date := "" if paused else completion(_date,left)
		var eta := "Paused" if paused else "%d %s" % [left, "day" if left == 1 else "days"]
		lines.append({"title":kind,"remaining":left,"paused":paused,"date":date,"eta":eta,
				"days":days,"done":done,"progress":float(done)/days})
	lines.sort_custom(func(a: Dictionary,b: Dictionary): return a.remaining < b.remaining if a.remaining != b.remaining else a.title < b.title)
	return lines

func summary(id: String) -> String:
	var lines := PackedStringArray()
	var rows := _rows(id)
	for index in mini(rows.size(),8):
		var row: Dictionary = rows[index]
		var finish: String = "Paused" if row.paused else row.date
		lines.append("%s   ·   %d/%d days   ·   %s" % [row.title,row.done,row.days,finish])
	if rows.size()>8: lines.append("+%d more projects in Buildings" % (rows.size()-8))
	if rows.any(func(job: Dictionary): return job.paused):
		lines.append("Construction resumes when you regain control.")
	return "\n".join(lines)

func _width(text: String, px: int) -> float:
	return ceilf(_badge.face.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x)

func _content(overlay: Control, id: String, compact: bool) -> Dictionary:
	var cache_key := preload("res://ui/localization.gd").language + id + ("-" if compact else "+")
	if _cache.has(cache_key): return _cache[cache_key]
	var rows := _rows(id)
	var count := mini(rows.size(),1 if compact else 3)
	var extra := rows.size() - count
	rows.resize(count)
	var heading := str(overlay.data.provinces[id].get("name",id))
	if extra > 0: heading += "  ·  +%d more" % extra
	heading = preload("res://ui/localization.gd").text(heading)
	var width := _width(heading,12) + 35.0
	for row: Dictionary in rows:
		for field: String in ["title", "eta", "date"]:
			row[field] = preload("res://ui/localization.gd").text(row[field])
		row.eta_width = _width(row.eta,13) + 10.0
		width = maxf(width,_width(row.title,15) + row.eta_width + 39)
		width = maxf(width,_width(row.date,12) + _width(heading,12) + 46)
	var card := {"province":id,"heading":heading,"rows":rows,"accent":PAUSED if rows[0].paused else GOLD,
		"size":Vector2(width, 43*count+3)}
	_cache[cache_key] = card
	return card

func build(overlay: Control) -> void:
	records.clear()
	if not enabled(overlay): return
	var area: Rect2 = overlay.map_view.visible_map_rect().intersection(overlay.marker_bounds())
	var anchors := {}
	for id: String in sites:
		if not visible_at(overlay,id) or sites[id].is_empty(): continue
		var anchor: Vector2 = overlay.army_location(id)
		if area.has_point(anchor): anchors[id] = anchor
	if anchors.is_empty(): return
	if _badge == null: _badge = Badge.new()
	var reserved := Markers.obstacles(overlay,anchors)
	for card: Dictionary in overlay.recruitment.records: reserved.append(card.rect.grow(6))
	for id: String in anchors:
		for compact: bool in [false,true] if sites[id].size()>1 else [false]:
			var card := _content(overlay,id,compact)
			var box := Markers.place(anchors[id],card.size,area.grow(-5),reserved,3 if not compact else 5)
			if not box.has_area(): continue
			reserved.append(box.grow(6))
			card.rect = box
			card.anchor = anchors[id]
			records.append(card)
			break

func draw_leaders(overlay: Control) -> void:
	Markers.draw_leaders(overlay, records)

func _house(canvas: Control, at: Vector2) -> void:
	# Small gold-tiled storehouse, distinct from the recruitment banner.
	var eaves := PackedVector2Array([at+Vector2(-9,-1),at+Vector2(-4,-7),at+Vector2(4,-7),at+Vector2(9,-1)])
	canvas.draw_colored_polygon(eaves,GOLD)
	canvas.draw_line(at+Vector2(-9,-1),at+Vector2(9,-1),PAPER,1)
	canvas.draw_rect(Rect2(at+Vector2(-6,1),Vector2(12,6)),GOLD)
	canvas.draw_rect(Rect2(at+Vector2(-2,2),Vector2(4,5)),INK)
	canvas.draw_line(at+Vector2(-8,8),at+Vector2(8,8),PAPER,1)

func draw(overlay: Control) -> void:
	for card: Dictionary in records:
		var rect: Rect2 = card.rect
		_badge._plate(overlay,rect,Color("#274035"),GOLD,overlay.map_view.hovered_province==card.province)
		for index in card.rows.size():
			var row: Dictionary = card.rows[index]
			var origin := rect.position + Vector2(0,43*index)
			var accent := PAUSED if row.paused else LIME
			_house(overlay,origin+Vector2(15,21))
			var heading: String = card.heading if index==0 else "%d%%" % floori(row.progress*100)
			overlay.draw_string(_badge.face,origin+Vector2(27,15),heading,HORIZONTAL_ALIGNMENT_LEFT,-1,12,GOLD)
			overlay.draw_string(_badge.face,origin+Vector2(27,15),row.date,HORIZONTAL_ALIGNMENT_RIGHT,rect.size.x-34,12,PAPER)
			overlay.draw_string(_badge.face,origin+Vector2(27,33),row.title,HORIZONTAL_ALIGNMENT_LEFT,-1,15,PAPER)
			var timer_box := Rect2(Vector2(rect.end.x-6-row.eta_width,origin.y+19),Vector2(row.eta_width,17))
			overlay.draw_rect(timer_box,INK)
			overlay.draw_string(_badge.face,timer_box.position+Vector2(0,13),row.eta,HORIZONTAL_ALIGNMENT_CENTER,timer_box.size.x,13,accent)
			var bar := Rect2(origin+Vector2(6,40),Vector2(rect.size.x-12,3))
			overlay.draw_rect(bar, Color("#55655b"))
			bar.size.x = roundf(bar.size.x*row.progress)
			if bar.has_area(): overlay.draw_rect(bar,accent)
