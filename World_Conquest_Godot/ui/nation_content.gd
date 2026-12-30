extends RefCounted
## Derived from installed content, never from TODO placeholders.
const Native = preload("res://ui/native_campaign.gd")
static var _history: Dictionary = {}
static var _governance: Dictionary = {}
static func features(catalog: Dictionary, nation: Dictionary) -> PackedStringArray:
 if _history.is_empty(): _history = Native.read_json("res://data/events/japan_timeline.json")
 if _governance.is_empty(): _governance = Native.read_json("res://data/content/country_governance.json")
 var result := PackedStringArray()
 var tag := str(nation.get("tag", ""))
 var capital := str(nation.get("capital", nation.get("capital_province", "")))
 var home: Dictionary = catalog.get("provinces", {}).get(capital, {})
 var regional: bool = str(home.get("region", "")) in _history.get("capital_regions", []) and not _history.get("events", []).is_empty()
 if regional: result.append("Regional World Events: Japan historical timeline")
 if regional: result.append("Regional Japanese events and event chains")
 elif nation.get("region_pack", "") in ["frontier", "southern"]: result.append("Regional events: local communities and trade")
 var monarchy: bool = str(_governance.get("government_type_by_tag", {}).get(tag, nation.get("government_type", "monarchy"))) == "monarchy"
 if regional and monarchy and nation.get("primary_culture", "") == "Japanese":
  result.append("Special government reform: Japanese clans; Imperial Court")
 if tag == "JMNG": result.append("Governing institution: Mandate of Heaven")
 var origin: Dictionary = Native.invoke("clan_origins", {"tags": [tag]}).get("entries", {}).get(tag, {})
 if str(origin.get("origin", "Landholders")) != "Landholders":
  result.append("Starter idea: " + str(origin.get("origin", "Landholders")) + " - " + str(origin.get("benefit", "")))
 for key: String in ["unique_ideas", "national_ideas", "tag_events", "unique_reforms"]:
  if not nation.get(key, {}).is_empty(): result.append({"unique_ideas":"Unique ideas", "national_ideas":"National ideas", "tag_events":"Nation-specific events", "unique_reforms":"Nation-specific reforms"}[key])
 return result
static func tooltip(catalog: Dictionary, nation: Dictionary) -> String:
 var entries := features(catalog, nation)
 return "Distinctive content\n" + "\n".join(entries) if not entries.is_empty() else "Shared content; no dedicated nation or regional content listed.\nRegions without a historical World Event sequence use Random events."
static func marker(catalog: Dictionary, nation: Dictionary) -> String:
 var entries := features(catalog, nation)
 return "Content: %d features (hover for details)" % entries.size() if not entries.is_empty() else "Content: shared systems; Random World Event fallback"
