extends RefCounted
## Compact Japanese command record, shared by the roster and army inspector.
const Art = preload("res://ui/economy_style.gd")
const PATH := "res://assets/ui/battle/commanders.png"
static var _sheet: Texture2D
static var _tiles: Dictionary = {}


static func emblem(index: int) -> Texture2D:
	if index < 0 or index >= 8: return null
	if _tiles.has(index): return _tiles[index]
	if _sheet == null:
		if ResourceLoader.exists(PATH):
			_sheet = load(PATH) as Texture2D
		elif FileAccess.file_exists(PATH):
			var source := Image.load_from_file(PATH)
			if source != null and not source.is_empty():
				source.generate_mipmaps()
				_sheet = ImageTexture.create_from_image(source)
	if _sheet == null: return null
	var size := _sheet.get_size() / Vector2(4, 2)
	var tile := AtlasTexture.new()
	tile.atlas = _sheet
	tile.region = Rect2((size * Vector2(index % 4, floori(index / 4.0))).round(), size.floor()).grow(-4)
	tile.filter_clip = true
	_tiles[index] = tile
	return tile


static func info(career: Dictionary) -> String:
	if career.is_empty(): return ""
	var rank := int(career.rank)
	var preferred := str(career.get("preferred_name", ""))
	var lines := PackedStringArray([
		"%s   ·   Rank %d of 5   ·   %d XP" % [career.rank_name, rank, int(career.xp)],
		"%d days in battle   ·   %d battles   ·   %d wins" % [career.days, career.battles, career.wins],
		"Each day earns 1 XP, plus 1 for leading the side.",
		"Remaining on the winning field earns 4 more XP.",
		"",
		"Rank bonus    %.1f%% less morale damage from attacks" % float(career.resistance_pct),
		"%s%s    %s" % [career.trait_name, " (unlocks at rank 2)" if rank < 2 else "", career.trait_effect]
	])
	if not preferred.is_empty():
		lines.append("%s    %d× selection weight when available" % [preferred, int(career.preference_weight)])
		if rank < 3: lines.append("At rank 3 the preferred stratagem gains 3× weight.")
	lines.append("If the general dies, the assigned army loses 4 morale points.")
	return "\n".join(lines)


static func add_card(parent: Control, career: Dictionary) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.name = "CommandRecord"
	panel.mouse_filter = Control.MOUSE_FILTER_PASS
	var box := StyleBoxFlat.new()
	box.bg_color = Art.NAVY
	box.set_border_width_all(1)
	box.border_color = Color("#ab8645")
	box.set_content_margin_all(5)
	box.set_corner_radius_all(3)
	panel.add_theme_stylebox_override("panel", box)
	parent.add_child(panel)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 9)
	panel.add_child(row)
	var badge := TextureRect.new()
	badge.custom_minimum_size = Vector2(54, 54)
	badge.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	badge.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	badge.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	row.add_child(badge)
	var body := VBoxContainer.new()
	body.add_theme_constant_override("separation", 2)
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_child(body)
	var heading := HBoxContainer.new()
	body.add_child(heading)
	var title := Art.label("", 15, Art.INK, true)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	heading.add_child(title)
	var xp := Art.label("", 13, Art.GOLD)
	heading.add_child(xp)
	var progress := ProgressBar.new()
	progress.custom_minimum_size.y = 4
	progress.show_percentage = false
	for key: String in ["background", "fill"]:
		var fill := StyleBoxFlat.new()
		fill.bg_color = Art.GOLD if key == "fill" else Color("#4b4638")
		progress.add_theme_stylebox_override(key, fill)
	body.add_child(progress)
	var specialty := Art.label("", 13, Art.GOLD)
	specialty.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_child(specialty)
	panel.set_meta("parts", {"badge":badge, "title":title, "xp":xp, "progress":progress, "specialty":specialty})
	for child: Node in panel.find_children("*", "Control", true, false):
		(child as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
	refresh(panel, career)
	return panel


static func refresh(panel: PanelContainer, career: Dictionary) -> void:
	panel.visible = not career.is_empty()
	if career.is_empty(): return
	var parts: Dictionary = panel.get_meta("parts")
	var rank := int(career.rank)
	var next := int(career.next_xp)
	parts.badge.texture = emblem(int(career.trait_index))
	parts.title.text = "%s  ·  %d" % [career.rank_name, rank]
	parts.xp.text = "%d / %d XP" % [career.xp, next] if next else "%d XP  ·  Max" % career.xp
	parts.progress.max_value = maxi(1, next - int(career.base_xp))
	parts.progress.value = int(career.xp) - int(career.base_xp) if next else 1
	parts.specialty.text = "%s%s    ·    %s" % [career.trait_name, " at rank 2" if rank < 2 else "", career.preferred_name]
	panel.tooltip_text = info(career)
