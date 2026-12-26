extends RefCounted
const Native = preload("res://ui/native_campaign.gd")
static var config: Dictionary = {}
static var cache: Dictionary = {}

static func scene_path(terrain: String, vegetation: String, time: String, seed_text: String) -> String:
	if config.is_empty(): config = Native.read_json("res://data/content/battlefield_art.json")
	var land := {"Mountains":"mountains", "Highlands":"mountains", "Hills":"hills", "Desert":"desert"}.get(terrain, "plains") as String
	var plants := {"Forest":"forest", "Woodland":"forest", "Taiga":"forest", "Jungle":"jungle", "Farmlands":"farmlands", "Grassland":"grassland", "Savanna":"grassland", "Shrubland":"shrubland", "Scrub":"shrubland", "Sparse":"sparse", "Tundra":"sparse", "None":"sparse"}.get(vegetation, "grassland") as String
	var hour := str(config.get("time_aliases", {}).get(time, "morning"))
	var variant := 1 + posmod(seed_text.hash(), 2)
	var files: Array = config.get("files", [])
	for pair: Array in [[land, plants], [land, "grassland"], [land, "sparse"], ["plains", plants], ["plains", "grassland"]]:
		var path := "%s/%s/%s/%02d.png" % [pair[0], pair[1], hour, variant]
		if path in files: return str(config.root) + path
	return str(config.root) + str(config.fallback)

static func painting(path: String) -> Texture2D:
	if not cache.has(path):
		if cache.size() >= 4: cache.erase(cache.keys()[0])
		cache[path] = ResourceLoader.load(path, "Texture2D", ResourceLoader.CACHE_MODE_IGNORE)
	return cache[path] as Texture2D
