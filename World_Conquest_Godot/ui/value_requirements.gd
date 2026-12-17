extends RefCounted
static func allowed(country: Dictionary, spec: Dictionary) -> bool:
	if spec.has("government_types") and not str(country.get("government_type","")) in spec.government_types:return false
	if country.get("ignore_values_requirements",false):return true
	for axis: String in spec.get("requires_values",{}):
		if not country.get("values",{}).has(axis):return false
		var limit: float=spec.requires_values[axis];var value: float=country.values[axis]
		if (limit>=0 and value<limit) or (limit<0 and value>limit):return false
	return true
static func describe(spec: Dictionary,axes: Array) -> String:
	var result: String=""
	for key: String in spec.get("requires_values",{}):
		var value: float=spec.requires_values[key];var name:=key
		for axis: Dictionary in axes:
			if axis.id==key:name=str(axis.positive if value>=0 else axis.negative)
		result+="\nRequires %s: at least %d" % [name,absi(int(value))]
	if spec.has("government_types"):result+="\nGovernment: "+", ".join(spec.government_types)
	return result

static func effects(spec: Dictionary,axes: Array=[]) -> String:
	var result: String="\nGains while requirements are met:"
	for key: String in spec.get("effects",{}):
		var value:=float(spec.effects[key])
		result+="\n%s: %+.1f%s" % [key.replace("_multiplier","").replace("_"," "),(value-1)*100 if key.ends_with("_multiplier") else value,"%" if key.ends_with("_multiplier") else ""]
	for key: String in spec.get("values",{}):
		var value:=float(spec.values[key]);var title:=key
		for axis: Dictionary in axes:
			if axis.id==key:title=str(axis.positive if value>=0 else axis.negative)
		result+="\n%s: +%d tiers (opposite pole decreases)" % [title,absi(int(value))]
	return result
