extends RichTextLabel
## Keep the unfiltered records untouched and follow the end only if the
## reader hasn't scrolled back. No per-frame work while the log is closed.
var _search: LineEdit
var _count: Label
var _lines := PackedStringArray()
var _realm: Node
var _query := ""

func setup(body: VBoxContainer, realm: Node) -> void:
	_realm = realm
	var bar := HBoxContainer.new()
	body.add_child(bar)
	bar.add_child(preload("res://ui/economy_style.gd").icon("culture",32))
	_search = LineEdit.new()
	_search.name = "SearchLog"
	_search.placeholder_text = "Find a country, battle or event…"
	_search.clear_button_enabled = true
	_search.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_search.custom_minimum_size.y = 36
	_search.text_changed.connect(_filter)
	bar.add_child(_search)
	_count = Label.new()
	_count.custom_minimum_size.x = 86
	_count.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	bar.add_child(_count)
	custom_minimum_size = Vector2(634,338)
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	selection_enabled = true
	context_menu_enabled = true
	scroll_following = true
	add_theme_constant_override("line_separation",3)
	add_theme_stylebox_override("normal",preload("res://ui/imperial_controls.gd").plate("#f2e6cb","#9d7951",12))
	add_theme_color_override("default_color",Color("#271f15"))
	body.add_child(self)

func refresh(records: Array) -> void:
	var source := PackedStringArray(records)
	if source == _lines: return
	_lines = source
	_render(false)

func _filter(keyword: String) -> void:
	_query = keyword.strip_edges().to_lower()
	_render(true)

func _render(searching: bool) -> void:
	var scroll := get_v_scroll_bar()
	var old := scroll.value
	var follow := _query.is_empty() and (searching or old + scroll.page >= scroll.max_value - 2)
	var matches := PackedStringArray()
	for record in _lines:
		var display: String = _realm.text(record)
		if _query.is_empty() or _query in display.to_lower() or _query in record.to_lower():
			matches.append(display)
	_count.text = "%d / %d" % [matches.size(),_lines.size()]
	scroll_following = follow
	text = "\n\n".join(matches) if not matches.is_empty() else ("No entries yet." if _lines.is_empty() else "No matching entries.")
	if follow:
		scroll_to_line.call_deferred(get_line_count()-1)
	else:
		scroll.set_deferred("value",0.0 if searching else old)

