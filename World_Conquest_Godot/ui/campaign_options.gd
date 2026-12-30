extends RefCounted
## Both setup views share the same pending options; only Native.start persists
## them. Loading a campaign uses its saved choices, never these menu controls.
const EVENTS := ["historical", "random"]
const FORMS := ["historical", "plausible", "all"]
static func add_selectors(host: Control, parent: Control) -> void:
 var row := HBoxContainer.new()
 row.name = "CampaignOptions"
 row.add_theme_constant_override("separation",16)
 parent.add_child(row)
 for key: String in ["world_events","formables"]:
  var box := VBoxContainer.new()
  box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
  row.add_child(box)
  var label := Label.new()
  label.text = "World Events" if key=="world_events" else "Formables"
  box.add_child(label)
  var selector := OptionButton.new()
  selector.name = "WorldEventsSelector" if key=="world_events" else "FormablesSelector"
  selector.size_flags_horizontal = Control.SIZE_EXPAND_FILL
  var values: Array = EVENTS if key=="world_events" else FORMS
  var labels: Array = ["Historical","Random"] if key=="world_events" else ["Historical Only","Plausible","All"]
  for caption: String in labels:selector.add_item(caption)
  selector.select(values.find(host.campaign_options[key]))
  selector.tooltip_text = "Historical: dated regional events where available; regions without a dedicated sequence use Random events. Random: use the existing World Event pool. Local events and personal chains continue in both modes." if key=="world_events" else "Historical Only: formables from 1400-1603, including Ryukyu; excludes unified Japan. Plausible: also earlier/later states, including unified Japan and China. All: also fictional nations, including Shangri La and Luggnagg."
  box.add_child(selector)
  selector.set_meta("option_key",key)
  selector.add_to_group("campaign_option_selectors")
  selector.item_selected.connect(func(index: int):
   host.campaign_options[key]=values[index]
   for peer: Node in host.get_tree().get_nodes_in_group("campaign_option_selectors"):
    if peer.get_meta("option_key","")==key:peer.select(index))
  selector.visibility_changed.connect(func():
   if selector.visible:selector.select(values.find(host.campaign_options[key])))

 var ironman := CheckBox.new()
 ironman.name = "IronmanSelector"
 ironman.text = "Ironman mode"
 ironman.button_pressed = bool(host.campaign_options.get("ironman",false))
 ironman.tooltip_text = "Disables developer tools. One campaign save slot, overwritten by manual saves and monthly autosaves. Cannot be changed after starting."
 row.add_child(ironman)
 ironman.add_to_group("ironman_selectors")
 ironman.toggled.connect(func(enabled: bool):
  host.campaign_options.ironman=enabled
  for peer: Node in host.get_tree().get_nodes_in_group("ironman_selectors"):
   peer.set_pressed_no_signal(enabled))
