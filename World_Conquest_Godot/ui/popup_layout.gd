extends RefCounted
## Compact campaign dialogs grow to fit content, then scroll within the window.

static func attach(dialog: AcceptDialog, body: VBoxContainer) -> void:
	var scroll := ScrollContainer.new()
	scroll.name = "PopupContent"
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	dialog.add_child(scroll)
	scroll.add_child(body)
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.set_meta("dialog", dialog)
	dialog.set_meta("content", body)
	body.minimum_size_changed.connect(func(): _queue_fit(dialog))

static func _queue_fit(dialog: AcceptDialog) -> void:
	if not is_instance_valid(dialog) or not dialog.visible or dialog.get_meta("fit_queued", false): return
	dialog.set_meta("fit_queued", true)
	_fit_if_visible.call_deferred(dialog)

static func _fit_if_visible(dialog: AcceptDialog) -> void:
	if not is_instance_valid(dialog):
		return
	dialog.set_meta("fit_queued", false)
	if dialog.visible:
		fit(dialog)

static func fit(dialog: AcceptDialog) -> void:
	if not is_instance_valid(dialog): return
	dialog.set_meta("fit_queued", false)
	var available := dialog.get_parent().get_window().get_visible_rect().size
	var body: VBoxContainer = dialog.get_meta("content")
	var content := body.get_combined_minimum_size()
	var dimensions := Vector2i(minf(maxf(560, content.x + 32), available.x - 40),
		minf(maxf(available.y / 3.0, content.y + 70), available.y - 56))
	if dialog.has_meta("fixed_content_size"):
		var requested: Vector2 = dialog.get_meta("fixed_content_size")
		dimensions = Vector2i(requested.min(available - Vector2(40,56)))
	# AcceptDialog wraps its controls and otherwise shrinks a ScrollContainer
	# back to its scrollbar-only minimum after the first layout pass.
	dialog.min_size = dimensions
	if dialog.visible and dialog.has_meta("fixed_content_size"):
		dialog.size = dimensions
		dialog.position = dialog.position.clamp(Vector2i.ZERO,Vector2i(available)-dimensions)
	else:
		dialog.popup_centered(dimensions)

static func show_body(body: VBoxContainer) -> void:
	fit(body.get_meta("dialog"))
