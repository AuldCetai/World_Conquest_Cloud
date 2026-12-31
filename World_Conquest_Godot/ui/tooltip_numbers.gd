extends RefCounted
## Display precision only. Never round simulation inputs, saves or action payloads.
static var _cache:Dictionary={}
static var _numbers:RegEx

static func _plain(value:String) -> String:
	if _numbers==null:
		_numbers=RegEx.new()
		_numbers.compile("(?<![\\w./-])([+-]?(?:\\d{1,3}(?:,\\d{3})+|\\d+)(?:\\.\\d{3,}(?:[eE][+-]?\\d+)?|\\.\\d+[eE][+-]?\\d+|[eE][+-]?\\d+))(?![\\d_.])")
	var matches:=_numbers.search_all(value)
	for i in range(matches.size()-1,-1,-1):
		var m:RegExMatch=matches[i]
		var raw:=m.get_string()
		var number:=float(raw.replace(",",""))
		var shown:=String.num(snappedf(number,0.01),2)
		while shown.contains(".") and shown.ends_with("0"):shown=shown.trim_suffix("0")
		shown=shown.trim_suffix(".")
		if shown=="-0":shown="0"
		if raw.begins_with("+") and not shown.begins_with("-"):shown="+"+shown
		value=value.substr(0,m.get_start())+shown+value.substr(m.get_end())
	return value

static func text(value:String) -> String:
	if _cache.has(value):return _cache[value]
	# Preserve BBCode metadata/URLs, dates, version identifiers and file paths.
	var out:="";var start:=0
	while start<value.length():
		var bracket:=value.find("[",start)
		var end:=value.find("]",bracket) if bracket>=0 else -1
		if bracket<0 or end<0:out+=_plain(value.substr(start));break
		var tag:=value.substr(bracket+1,end-bracket-1).trim_prefix("/").get_slice("=",0).get_slice(" ",0)
		if tag.is_valid_identifier():out+=_plain(value.substr(start,bracket-start))+value.substr(bracket,end-bracket+1)
		else:out+=_plain(value.substr(start,end-start+1))
		start=end+1
	if _cache.size()>=2048:_cache.clear()
	_cache[value]=out
	return out

static func panel(root:Control) -> Control:
	if root==null:return null
	root.set_meta("numeric_tooltip",true)
	_walk(root)
	return root

static func _walk(node:Node) -> void:
	if node is Label or node is RichTextLabel:node.text=text(node.text)
	if node is Control:node.tooltip_text=text(node.tooltip_text)
	for child:Node in node.get_children():_walk(child)

static func content(node:Node) -> bool:
	while node!=null:
		if node.has_meta("numeric_tooltip"):return true
		node=node.get_parent()
	return false
