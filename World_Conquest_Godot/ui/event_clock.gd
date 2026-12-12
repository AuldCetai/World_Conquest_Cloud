extends HBoxContainer
## This control lives in the modal window's viewport. It only edits the
## speed and resume preference for when the last pending event is resolved.
const Ink = preload("res://ui/title_style.gd")
const Keys = preload("res://ui/keybindings.gd")
const SpeedControl = preload("res://ui/speed_control.gd")

var speed := SpeedControl.new()
var status: Label
var hint: Label

func _init() -> void:
	name = "EventClock"
	add_theme_constant_override("separation", 14)
	status = Ink.label(self, "", 17, Ink.GOLD, true)
	status.name = "ResumeStatus"
	status.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	status.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hint = Ink.label(self, "", 15, Ink.MUTED)
	hint.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	add_child(speed)

func set_clock(level: int, resume: bool) -> void:
	var key := Keys.caption("pause")
	status.text = "After events   ·   Resume at speed %d" % level if resume else "After events   ·   Stay paused  (speed %d)" % level
	var action := "Stay paused" if resume else "Resume after events"
	hint.text = "1–5  Speed     %s  %s" % [key, action] if key.length() <= 9 else "1–5  Speed"
	speed.set_clock(level, not resume, "%s (%s)" % [action, key])

func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or not event is InputEventKey:
		return
	var pause := Keys.code_for(event) == Keys.code("pause")
	var level := Keys.speed_level(event)
	if not pause and level == 0:
		return
	# Consume both edges and repeats so Space never selects a focused choice.
	get_viewport().set_input_as_handled()
	if not event.pressed or event.echo:
		return
	if pause:
		speed.pause_requested.emit()
	else:
		speed.speed_requested.emit(level)
