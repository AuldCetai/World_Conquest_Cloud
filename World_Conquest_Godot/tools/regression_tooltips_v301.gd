extends SceneTree
const Numbers=preload("res://ui/tooltip_numbers.gd")
var checks:=0
var failures:=0
func check(ok:bool,why:String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",why)
func _initialize() -> void:run.call_deferred()
func run() -> void:
	var cases:Dictionary={"Income 3.14159265":"Income 3.14","Amount:1.234567":"Amount:1.23","Ratio 1.234567/4":"Ratio 1.23/4","Cost -0.00999":"Cost -0.01","Chance +0.625%":"Chance +0.63%","Bonus 9.9999":"Bonus 10","Tiny 0.0001":"Tiny 0","Factor 1.234567x":"Factor 1.23x","Scientific 1.234e-2":"Scientific 0.01","Date 24.03.1603":"Date 24.03.1603","ID JP_IND_04":"ID JP_IND_04","Version v1.234567":"Version v1.234567","res://test_1.234567.png":"res://test_1.234567.png","[url=1.234567]Gain 1.234567[/url]":"[url=1.234567]Gain 1.23[/url]","Values [1.234567, 9.876543]":"Values [1.23, 9.88]"}
	for raw:String in cases:check(Numbers.text(raw)==cases[raw],raw+" -> "+Numbers.text(raw))
	var host:=Control.new();root.add_child(host)
	var presentation=preload("res://ui/realm_text.gd").new();host.add_child(presentation);presentation.setup(host)
	var label:=Label.new();host.add_child(label);label.text="Unchanged 1.234567";label.tooltip_text="Tooltip 1.234567"
	presentation._sync(label)
	check(label.tooltip_text=="Tooltip 1.23","Plain Control tooltip precision")
	check(label.text=="Unchanged 1.234567","Ordinary text and underlying values unaffected")
	var custom:=VBoxContainer.new();var child:=Label.new();child.text="Custom +4.56789%";custom.add_child(child);Numbers.panel(custom)
	check(child.text=="Custom +4.57%","Custom tooltip precision")
	host.add_child(custom);var dynamic:=Label.new();dynamic.text="Dynamic 2.718281828";custom.add_child(dynamic);presentation._sync(dynamic)
	check(dynamic.text=="Dynamic 2.72","Later custom-tooltip rows inherit precision")
	var menu:=OptionButton.new();host.add_child(menu);menu.add_item("Option");menu.set_item_tooltip(0,"Amount 1.234567");presentation._sync(menu)
	check(menu.get_item_tooltip(0)=="Amount 1.23","Dropdown tooltip precision")
	print("v301 tooltip checks: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
