extends RefCounted
## Public render data only. Full replacement snapshots never borrow authored
## development or retain live paved status after a province leaves sight.
const PAVED_THRESHOLD := 6
var texture: ImageTexture
var width := 1
var updates := 0
var paved_count := 0
var ids: Array[String] = []
var indices := {}
var _data
var _development := {}
var _observer := ""
var _manual := false
var _upgrades := {}
var _pixels := PackedByteArray()
var _snapshot_seen := false

func configure(data, province_ids: Array, manual_upgrades := false) -> void:
	_data=data
	_manual=manual_upgrades
	_observer=""
	_upgrades={}
	ids.clear();indices.clear();_development.clear()
	for id: Variant in province_ids:
		indices[str(id)]=ids.size()
		ids.append(str(id))
	width=maxi(1,ids.size())
	_snapshot_seen=false
	_pixels.resize(width*4);_pixels.fill(0)
	# Observer-free editor preview uses authored development. The first real
	# public snapshot replaces this completely, including an empty dictionary.
	paved_count=0
	for i in ids.size():
		var development: Dictionary=_data.provinces.get(ids[i],{}).get("development",{})
		var total:=0
		for focus: String in ["Agriculture","Commerce","Infrastructure"]:total+=int(development.get(focus,0))
		_development[ids[i]]=total
		_pixels[i*4]=255 if total>=PAVED_THRESHOLD else 0
		_pixels[i*4+1]=255
		_pixels[i*4+3]=255
		if total>=PAVED_THRESHOLD:paved_count+=1
	texture=ImageTexture.create_from_image(Image.create_from_data(width,1,false,Image.FORMAT_RGBA8,_pixels))
	updates=0

func apply_snapshot(state: Dictionary, _visibility_changed: bool=false) -> bool:
	if not _snapshot_seen and not state.has("settlement_development") and not state.has("visibility") and not (_manual and state.has("road_upgrades")):return false
	var observer := str(state.get("player_tag", _observer))
	var reset := not _snapshot_seen or observer != _observer
	var incoming: Dictionary=state.get("settlement_development",{} if reset else _development)
	var upgrades: Dictionary=state.get("road_upgrades",{} if reset else _upgrades) if _manual else {}
	if not reset and not _visibility_changed and incoming==_development and upgrades==_upgrades:return false
	_observer=observer
	_snapshot_seen=true
	if incoming!=_development:_development=incoming.duplicate()
	if upgrades!=_upgrades:_upgrades=upgrades.duplicate()
	var pixels:=PackedByteArray()
	pixels.resize(width*4);pixels.fill(0)
	paved_count=0
	for i in ids.size():
		var id:=ids[i]
		var visibility:=int(_data.visibility.get(id,0))
		var tier:=clampi(int(_upgrades.get(id,0)),0,2) if visibility==2 else 0
		var paved:=tier>0 or (visibility==2 and int(_development.get(id,0))>=PAVED_THRESHOLD)
		pixels[i*4]=255 if paved else 0
		pixels[i*4+1]=255 if visibility>0 else 0
		pixels[i*4+2]=tier*127
		pixels[i*4+3]=255
		if paved:paved_count+=1
	if pixels==_pixels:return false
	_pixels=pixels
	texture.update(Image.create_from_data(width,1,false,Image.FORMAT_RGBA8,_pixels))
	updates+=1
	return true

func encoded(id: String, cap: bool=false) -> Color:
	var index:=int(indices.get(id,0))
	return Color(float(index>>8)/255.,1. if cap else 0.,float(index%256)/255.,1.)

func paved(id: String) -> bool:
	return indices.has(id) and _pixels[int(indices[id])*4]>0

func upgrade_level(id: String) -> int:
	return int(_pixels[int(indices[id])*4+2])/127 if indices.has(id) else 0

func selectable(id: String) -> bool:
	return not _snapshot_seen or int(_data.visibility.get(id,0)) == 2
