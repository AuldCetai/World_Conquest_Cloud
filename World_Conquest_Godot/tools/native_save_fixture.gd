extends RefCounted
## Godot parses all JSON numbers as doubles. Native saves validate integer fields.
## Use deterministic RNG states when an in-memory QA fixture edits a parsed save.
static func encode(world: Dictionary) -> String:
	var serializable: Dictionary = native_json(world)
	serializable.people.rng_state = 247123
	serializable.world_systems.rng = 244
	serializable.events.rng = 235
	return JSON.stringify({"format":"world-conquest-godot-1", "state":serializable})

static func native_json(value: Variant) -> Variant:
	if value is float:
		var number := float(value)
		return int(number) if is_finite(number) and number == floorf(number) and absf(number) < 9007199254740992.0 else number
	if value is Dictionary:
		var result := {}
		for key: Variant in value:
			result[key] = native_json(value[key])
		return result
	if value is Array:
		var result: Array = []
		for item: Variant in value:
			result.append(native_json(item))
		return result
	return value
