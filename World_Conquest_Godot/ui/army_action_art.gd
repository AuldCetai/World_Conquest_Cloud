extends RefCounted
## Large, distinct silhouettes in one retained transparent command sheet.
const PATH := "res://Assets/ui/army_actions/command_symbols_v292.png"
const KEYS := ["replenish", "retreat", "stop", "general", "commands", "recruit", "units", "impress", "merge", "merge_all", "queue", "details"]
static var sheet: Texture2D
static var tiles: Dictionary = {}
static var compact_frames: Dictionary = {}
static func painting(action: String) -> Texture2D:
	var index := KEYS.find(action)
	if index < 0: return null
	if tiles.has(action): return tiles[action]
	if sheet == null:
		if ResourceLoader.exists(PATH): sheet = load(PATH) as Texture2D
		else:
			var image := Image.load_from_file(ProjectSettings.globalize_path(PATH))
			if image == null or image.is_empty(): return null
			sheet = ImageTexture.create_from_image(image)
	var cell := sheet.get_size() / Vector2(4,3)
	var tile := AtlasTexture.new()
	tile.atlas = sheet
	tile.region = Rect2(Vector2(index % 4, floori(index / 4.0))*cell, cell).grow(-2)
	tile.filter_clip = true
	tiles[action] = tile
	return tile
static func apply(button: Button, action: String) -> void:
	button.icon = painting(action)
	button.expand_icon = true
	button.add_theme_constant_override("icon_max_width",36)
	button.custom_minimum_size = Vector2(44,44)
	compact_button(button)
static func compact_button(button: Button) -> void:
	# Preserve the existing gilt frame while giving the symbol its intended area.
	for state: String in ["normal","hover","pressed","disabled","focus"]:
		var source: StyleBox=button.get_theme_stylebox(state)
		var key: int=source.get_instance_id()
		if not compact_frames.has(key):
			var box: StyleBox=source.duplicate() as StyleBox
			box.set_content_margin_all(4)
			compact_frames[key]=box
		button.add_theme_stylebox_override(state,compact_frames[key])
