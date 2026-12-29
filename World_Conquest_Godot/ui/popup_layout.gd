extends RefCounted
## Compact campaign dialogs grow to fit content, then scroll within the window.

static func attach(dialog: AcceptDialog, body: VBoxContainer) -> void:
	var scroll := ScrollContainer.new()
	scroll.name = "PopupContent"
	scroll.follow_focus = true
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	dialog.add_child(scroll)
	scroll.add_child(body)
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.set_meta("dialog", dialog)
	dialog.set_meta("content", body)
	body.minimum_size_changed.connect(func(): _queue_fit(dialog))
	var viewport := dialog.get_parent().get_window()
	var resize := func(): _queue_fit(dialog)
	viewport.size_changed.connect(resize)
	dialog.tree_exiting.connect(func():
		if is_instance_valid(viewport) and viewport.size_changed.is_connected(resize):
			viewport.size_changed.disconnect(resize))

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
	# Embedded windows and the HUD share a scaled canvas. When it changes
	# size, centre once, then leave user-dragged windows where they are.
	var resized := Vector2(dialog.get_meta("fit_view",available)) != available
	dialog.set_meta("fit_view", available)
	var body: VBoxContainer = dialog.get_meta("content")
	var content := body.get_combined_minimum_size()
	var dimensions := Vector2i(minf(maxf(560, content.x + 44), available.x - 40),
		minf(maxf(available.y / 3.0, content.y + 92), available.y - 56))
	if dialog.has_meta("fixed_content_size"):
		var requested: Vector2 = dialog.get_meta("fixed_content_size")
		dimensions = Vector2i(requested.min(available - Vector2(40,56)))
	# AcceptDialog wraps its controls and otherwise shrinks a ScrollContainer
	# back to its scrollbar-only minimum after the first layout pass.
	dialog.min_size = dimensions
	if dialog.visible:
		# A FlowContainer may report its full unwrapped height for a frame.
		# Keep auto-sized content centred until it has its real size.
		var refit := not dialog.has_meta("fixed_content_size") and dialog.size != dimensions
		dialog.size = dimensions
		if resized or refit: dialog.position = (Vector2i(available) - dimensions) / 2
		# The embedded title (including the close button) extends above the content.
		var low := Vector2i(4,32)
		dialog.position = dialog.position.clamp(low,(Vector2i(available)-dimensions-Vector2i(4,4)).max(low))
	else:
		dialog.popup_centered(dimensions)

static func show_body(body: VBoxContainer) -> void:
	fit(body.get_meta("dialog"))
