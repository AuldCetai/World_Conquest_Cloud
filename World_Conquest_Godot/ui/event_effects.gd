extends RefCounted
## Read-only tooltip projection for the generic event catalogue.
static func block(effect: Dictionary) -> String:
 var lines: PackedStringArray=[]
 for key: String in effect:
  var value=effect[key]
  var caption: String=key.replace("_"," ").capitalize()
  if value is int or value is float:lines.append("%s: %+.2f" % [caption,float(value)])
  else:lines.append(caption+": "+JSON.stringify(value))
 return "\n".join(lines)
static func tooltip(option: Dictionary) -> String:
 var lines: PackedStringArray=[]
 var outcome: String=str(option.get("outcome",""))
 if not outcome.is_empty():lines.append(outcome)
 var effects:=block(option.get("effect",{}))
 if not effects.is_empty():lines.append(effects)
 var chance: Dictionary=option.get("chance",option.get("random_outcome",{}))
 if not chance.is_empty():
  lines.append("Chance: %d%%\n%s\n%s" % [int(chance.get("good_chance_percent",50)),str(chance.get("good_outcome","")),block(chance.get("good_effect",{}))])
  lines.append("Otherwise:\n%s\n%s" % [str(chance.get("other_outcome","")),block(chance.get("other_effect",{}))])
 return "\n\n".join(lines)
