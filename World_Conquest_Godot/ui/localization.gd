extends RefCounted
## Explicit English source catalogue. IDs, actions and saved content remain language independent.
static var language: String="en"
static var catalogue: Dictionary={}
static var words: RegEx
static func set_language(value: String) -> void:
 language=value if value in ["en","hu"] else "en"
 TranslationServer.set_locale(language)
 if catalogue.is_empty():
  catalogue=preload("res://ui/native_campaign.gd").read_json("res://data/localization/hu.json").get("strings",{})
  var keys:=catalogue.keys();keys.sort_custom(func(a,b):return a.length()>b.length())
  var escaped: PackedStringArray=[]
  for key: String in keys:escaped.append("\\Q"+key+"\\E")
  words=RegEx.new();words.compile("(?<![\\p{L}\\p{N}_./:-])(?:"+"|".join(escaped)+")(?![\\p{L}\\p{N}_./-])")
static func text(source: String) -> String:
 if language=="en" or source.is_empty():return source
 if catalogue.has(source):return str(catalogue[source])
 # Translate whole known phrases in formatted rows; leave unknown narrative and proper names intact.
 var output:=source
 var matches:=words.search_all(source)
 for index in range(matches.size()-1,-1,-1):
  var found: RegExMatch=matches[index]
  output=output.substr(0,found.get_start())+str(catalogue[found.get_string()])+output.substr(found.get_end())
 return output
