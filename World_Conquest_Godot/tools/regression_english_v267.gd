extends SceneTree
const Locale=preload("res://ui/localization.gd")
const Realm=preload("res://ui/realm_text.gd")
var failures:=0
var checks:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",label)
func _initialize() -> void:run.call_deferred()
func run() -> void:
	Locale.set_language("en")
	check(Locale.text("Đại Việt · Ōuchi · Nguyễn")=="Dai Viet · Ouchi · Nguyen","Vietnamese and Japanese")
	check(Locale.text("München Łódź Æthelred Straße")=="Munchen Lodz Aethelred Strasse","Nondecomposing Latin letters")
	check(Locale.text("e\u0301 O\u0304")=="e O","Combining accents")
	check(Locale.text("Ярославль Κρήτη")=="Yaroslavl Krete","Cyrillic and Greek transcription")
	check(Locale.text("★ → 25% — Infantry")=="★ → 25% — Infantry","Interface symbols preserved")
	var realm=Realm.new()
	var host=Control.new();root.add_child(host);host.add_child(realm);realm.setup(host)
	check(realm.text("[url=country:ĐẠI]Đại Việt[/url]")=="[url=country:ĐẠI]Dai Viet[/url]","Rich text action attributes preserved")
	var label=Label.new()
	var original:="Árvíztűrő Ōuchi"
	var english:String=realm._source(label,"text",original)
	check(english=="Arvizturo Ouchi","Original node source tracked")
	Locale.set_language("hu");realm.language_changed()
	check(Locale.text("Đại Việt · Ōuchi")=="Đại Việt · Ōuchi","Other-language names preserved")
	check(Locale.text("Buildings")!="Buildings","Hungarian catalogue remains active")
	check(realm._source(label,"text",english)==original,"Source restored after language switch")
	Locale.set_language("en");realm.language_changed()
	check(realm._source(label,"text",original)==english,"English restored without losing original")
	for i in 4200:Locale.text("Ōuchi %d" % i)
	check(Locale.english_cache.size()<=4096,"Transcription cache bounded")
	label.free();host.free()
	print("English transcription: %d checks, %d failures" % [checks,failures])
	quit(1 if failures else 0)
