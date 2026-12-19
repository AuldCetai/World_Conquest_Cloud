extends RefCounted

const STYLES := ["isles","viet","cham","hills","steppe","taiga","arctic","amur","formosa"]
const PATH := "res://assets/backgrounds/frontier_landscapes.png"

static func landscape(style: String) -> Texture2D:
	var i := STYLES.find(style)
	if i < 0: return null
	var sheet := load(PATH) as Texture2D if ResourceLoader.exists(PATH) else null
	if sheet == null:
		var file := Image.load_from_file(ProjectSettings.globalize_path(PATH))
		if file == null or file.is_empty(): return null
		sheet = ImageTexture.create_from_image(file)
	var size := sheet.get_size() / 3.0
	var art := AtlasTexture.new()
	art.atlas = sheet
	art.region = Rect2((Vector2(i % 3, floori(i / 3.0)) * size).round(),size.floor()).grow(-6)
	art.filter_clip = true
	return art
