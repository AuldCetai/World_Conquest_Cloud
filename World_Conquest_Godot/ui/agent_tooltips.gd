extends RefCounted
## Read the task registry once. Newly registered task names appear automatically.
static var _tasks: Dictionary = {}
static func purpose(role: String, display_name: String) -> String:
	if _tasks.is_empty():
		var rules: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/content/country_governance.json"))
		_tasks = rules.get("actors", {}).get("tasks", {})
	var names := PackedStringArray()
	if role == "adventurer": names.append("Fabricate claims")
	for spec: Dictionary in _tasks.values():
		if spec.get("role", "") == role and not spec.get("internal", false): names.append(str(spec.get("name", "")))
	if role == "merchant": names.append("Assign and manage trade routes")
	return "%s — available / maximum.\nPurposes:\n• %s\nAn assignment reserves an agent until completion or cancellation." % [display_name, "\n• ".join(names)]
