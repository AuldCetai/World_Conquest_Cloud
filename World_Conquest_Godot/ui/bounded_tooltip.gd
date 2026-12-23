extends ScrollContainer
## Short tooltips fit their text; unusually long text remains viewport bounded.
func _ready() -> void:
	_fit.call_deferred()
	get_child(0).minimum_size_changed.connect(_fit)

func _fit() -> void:
	var content := get_child(0) as Control
	var limit := get_tree().root.size.y * 0.65
	custom_minimum_size.y = minf(content.get_combined_minimum_size().y + 4, limit)
	# The tooltip parent owns its stretched height; the minimum is sufficient.
