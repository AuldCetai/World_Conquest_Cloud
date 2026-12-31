extends Node
## Presentation only: never rewrite country IDs, metadata, saves or action payloads.
var names: Dictionary = {}
var cache: Dictionary = {}
var tokens := RegEx.new()
var jargon := RegEx.new()
const Numbers=preload("res://ui/tooltip_numbers.gd")
const Locale=preload("res://ui/localization.gd")
var host: Control
var pending: Dictionary = {}
var text_nodes: Dictionary = {}

func setup(app: Control) -> void:
	host=app
	jargon.compile("(?i)\\b(scenarios?|campaigns?|gameplay|games?|players?|AI)\\b")
	get_tree().node_added.connect(_attach)
	_walk(app)

func configure(countries: Dictionary) -> void:
	names.clear();cache.clear()
	for tag: String in countries:
		names[tag]=str(countries[tag].get("short_name",countries[tag].get("name",tag)))
	var keys:=names.keys();keys.sort_custom(func(a,b):return a.length()>b.length())
	var escaped: Array[String]=[]
	for key: String in keys: escaped.append("\\Q"+key+"\\E")
	tokens.compile("(?<![\\w./:-])(?:"+"|".join(escaped)+")(?![\\w./-])")
	_walk(host)

func language_changed() -> void:
	cache.clear()
	if is_instance_valid(host):_walk(host)

func _source(object: Object, slot: String, current: String) -> String:
	var rows: Dictionary=object.get_meta("english_sources",{})
	var previous: Dictionary=rows.get(slot,{})
	var original: String=str(previous.get("original",current)) if current==previous.get("shown") else current
	var shown:=text(original)
	if slot.begins_with("tooltip") or (slot=="text" and object is Node and Numbers.content(object)):shown=Numbers.text(shown)
	rows[slot]={"original":original,"shown":shown};object.set_meta("english_sources",rows)
	return str(rows[slot].shown)

func text(raw: String) -> String:
	if raw.is_empty():return raw
	if cache.has(raw):return cache[raw]
	# Preserve BBCode URLs/actions; only visible spans are translated.
	var out:="";var start:=0
	while start<raw.length():
		var bracket:=raw.find("[",start)
		var end:=raw.find("]",bracket) if bracket>=0 else -1
		if bracket<0 or end<0:out+=_plain(raw.substr(start));break
		out+=_plain(raw.substr(start,bracket-start))+raw.substr(bracket,end-bracket+1)
		start=end+1
	if cache.size()>2048:cache.clear()
	cache[raw]=out
	return out

func _plain(raw: String) -> String:
	var out:=raw
	if not names.is_empty():
		var matches:=tokens.search_all(out)
		for i in range(matches.size()-1,-1,-1):
			var m: RegExMatch=matches[i]
			out=out.substr(0,m.get_start())+str(names.get(m.get_string(),m.get_string()))+out.substr(m.get_end())
	var matches:=jargon.search_all(out)
	for i in range(matches.size()-1,-1,-1):
		var m: RegExMatch=matches[i]
		var word:=m.get_string();var lower:=word.to_lower()
		var replacement:="chronicle"
		if lower.begins_with("scenario"):replacement="historical setting"
		elif lower=="gameplay":replacement="statecraft"
		elif lower.begins_with("player"):replacement="ruler"
		elif lower=="ai":replacement="other rulers"
		if lower.ends_with("s"):replacement+="s"
		if word[0]==word[0].to_upper():replacement=replacement.capitalize()
		out=out.substr(0,m.get_start())+replacement+out.substr(m.get_end())
	return Locale.text(out)

func _walk(node: Node) -> void:
	_attach(node)
	for child: Node in node.get_children():_walk(child)

func _attach(node: Node) -> void:
	# Editor inputs deliberately expose authored identifiers and may read their
	# text as input. Keep that tooling outside the simulation's presentation layer.
	var ancestor: Node=node
	while ancestor!=null:
		var script=ancestor.get_script()
		if ancestor.name=="MapEditor" or (script!=null and str(script.resource_path).begins_with("res://editor/")):return
		ancestor=ancestor.get_parent()
	if node is Control:
		if not node.has_meta("realm_text_hook"):
			node.set_meta("realm_text_hook",true)
			if node is Label or node is RichTextLabel or node is BaseButton or node is Tree or node is TabContainer:
				text_nodes[node.get_instance_id()]=weakref(node)
			if node is Label or node is RichTextLabel or node is BaseButton or node is Tree or node is TabContainer or node is TextureRect or not node.tooltip_text.is_empty():
				node.draw.connect(_queue.bind(node))
			if node is OptionButton:
				var callback:=_sync.bind(node)
				if not node.get_popup().about_to_popup.is_connected(callback):node.get_popup().about_to_popup.connect(callback)
		_queue(node)
	elif node is Window:
		if not node.has_meta("realm_text_hook"):
			node.set_meta("realm_text_hook",true)
			var callback:=_sync.bind(node)
			if not node.about_to_popup.is_connected(callback):node.about_to_popup.connect(callback)
			node.visibility_changed.connect(_window_visibility.bind(node))
		_queue(node)

func _input(event:InputEvent) -> void:
	if not event is InputEventMouseMotion or not is_instance_valid(host):return
	var hovered:Control=host.get_viewport().gui_get_hovered_control()
	while hovered!=null:
		if not hovered.tooltip_text.is_empty():_queue(hovered)
		hovered=hovered.get_parent_control()

func _window_visibility(window: Window) -> void:
	if window.visible:return
	# Shared system-font atlases can grow while a popup is open. Refresh cached
	# draw commands once on close; retain the widgets, layout and values.
	for id: int in text_nodes.keys():
		var node=text_nodes[id].get_ref()
		if node==null:text_nodes.erase(id)
		elif node.is_visible_in_tree():node.queue_redraw()

func _queue(node: Node) -> void:
	if pending.has(node.get_instance_id()):return
	pending[node.get_instance_id()]=true
	_sync.call_deferred(node)

func _sync(node: Node) -> void:
	if not is_instance_valid(node):return
	pending.erase(node.get_instance_id())
	if node.is_queued_for_deletion():return
	if node is Window:
		var title:=_source(node,"title",node.title)
		if title!=node.title:node.title=title
	if node is Control:
		var tooltip:=_source(node,"tooltip",node.tooltip_text)
		if tooltip!=node.tooltip_text:node.tooltip_text=tooltip
	if node is Label or node is RichTextLabel:
		# Dynamic font atlases require normal filtering; flag mipmaps must not
		# leak into the sidebar's cached glyph textures.
		node.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR
	if node is TextureRect and node.texture!=null and node.texture.has_meta("historical_flag"):
		node.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	if node is Button and node.icon!=null and node.icon.has_meta("historical_flag") and node.text.is_empty():
		node.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	if node is Label or node is RichTextLabel or node is BaseButton:
		var shown:=_source(node,"text",node.text)
		if shown!=node.text:node.text=shown
	if node is OptionButton or node is PopupMenu:
		for i in node.item_count:
			var original: String=node.get_item_text(i)
			var shown:=_source(node,"item/"+str(i),original)
			if shown!=original:node.set_item_text(i,shown)
			var tip:String=node.get_item_tooltip(i)
			var formatted:=_source(node,"tooltip/item/"+str(i),tip)
			if formatted!=tip:node.set_item_tooltip(i,formatted)
	if node is TabContainer:
		for i in node.get_tab_count():
			var original: String=node.get_tab_title(i);var shown:=_source(node,"tab/"+str(i),original)
			if original!=shown:node.set_tab_title(i,shown)
	if node is Tree:
		for i in node.columns:
			var original: String=node.get_column_title(i);var shown:=_source(node,"column/"+str(i),original)
			if original!=shown:node.set_column_title(i,shown)
		var root: TreeItem=node.get_root()
		if root!=null:_tree(root,node.columns)

func _tree(item: TreeItem, columns: int) -> void:
	for i in columns:
		var value:=item.get_text(i);var shown:=_source(item,"text/"+str(i),value)
		if shown!=value:item.set_text(i,shown)
		var tooltip:=item.get_tooltip_text(i);var translated:=_source(item,"tooltip/"+str(i),tooltip)
		if translated!=tooltip:item.set_tooltip_text(i,translated)
	for child: TreeItem in item.get_children():_tree(child,columns)
