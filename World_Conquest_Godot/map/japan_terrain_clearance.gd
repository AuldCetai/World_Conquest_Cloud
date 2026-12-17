extends RefCounted
## One sparse index per survey. Instances remain in their normal batched
## draw lists. Only the affected transforms change when a site changes level.
const PATH := "res://data/scenarios/japan_1400/irrigation_clearance.json"
const HIDDEN := Transform2D(Vector2.ZERO,Vector2.ZERO,Vector2.ZERO)
static var _sites: Dictionary
static var _indices: Dictionary
static var mine_sites: Dictionary
const MINE_PLANS := "res://data/scenarios/japan_1400/mine_sites.json"
const MINE_KEY := "mine:"
const FORT_KEY := "fort:"
const JAPAN_SITES := "res://data/scenarios/japan_1400/fort_sites.json"
const FORT_CLEARINGS := "res://data/scenarios/japan_1400/fort_clearance.json"
const ISLAND_SITES := "res://data/regions/ryukyu/fort_sites.json"
static var fort_sites: Dictionary
const SHORE_PATH := "res://data/scenarios/japan_1400/shore_gaps.json"
static var _shore: Dictionary

# These sparse adjustments are independent of construction and keep all
# instance IDs intact. Apply before uploading a tile and before saving the
# transforms that are restored after a mine or dam is removed.
static func fit_shore(key: String, start: int, buffer: PackedFloat32Array) -> void:
	if _shore.is_empty():
		_shore = JSON.parse_string(FileAccess.get_file_as_string(SHORE_PATH))
	if not _shore.has(key): return
	var changes: Array = _shore[key]
	for row: Array in changes:
		var i := (int(row[0])-start)*16
		if i<0: continue
		if i>=buffer.size(): break
		var scale := float(row[1])*.01
		if scale == 0.:
			buffer[i+11] = 0.
		else:
			# Rice edge and crop scale together in the same quad.
			buffer[i] *= scale
			buffer[i+1] *= scale
			buffer[i+4] *= scale
			buffer[i+5] *= scale

class Binding:
	var batch: MultiMesh
	var local: int
	var original: Transform2D
	var covers := 0

var _groups := {}
var _stages := {}

func _init() -> void:
	if not _sites.is_empty(): return
	var catalog = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	if not catalog is Dictionary or catalog.get("version")!=1:
		push_error("Missing or invalid Japanese irrigation clearance data.")
		return
	_sites = catalog.sites
	# A mine and a dam can shade the same crown. Share the original
	# transforms and reference counts while retaining independent stages.
	var mines = JSON.parse_string(FileAccess.get_file_as_string(MINE_PLANS))
	if mines is Dictionary and mines.get("schema")==1:
		for id: String in mines.sites:
			var stages: Array = mines.clearance.get(id,[])
			if stages.size()!=1: continue
			mine_sites[id] = mines.sites[id]
			_sites[MINE_KEY+id] = stages
	else:
		push_error("Missing or invalid Japanese mine survey.")
	fort_sites = JSON.parse_string(FileAccess.get_file_as_string(JAPAN_SITES))
	const KOREA := "res://data/regions/korea/fort_sites.json"
	if FileAccess.file_exists(KOREA):
		var sites: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(KOREA))
		fort_sites.merge(sites)
	var clearings: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(FORT_CLEARINGS))
	for id: String in clearings:
		_sites[FORT_KEY+id] = [clearings[id]]
	if FileAccess.file_exists(ISLAND_SITES):
		var islands: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(ISLAND_SITES))
		for id: String in islands:
			var site: Dictionary = islands[id]
			site.island = true
			fort_sites[id] = site
			_sites[FORT_KEY+id] = [{"country":{"ryukyu:trees":site.get("trees",[]),
				"ryukyu:plants:"+id:site.get("plants",[])}}]
	var by_group := {}
	for stages: Array in _sites.values():
		for delta: Dictionary in stages:
			_index(by_group,"trees",delta.get("trees",[]))
			var country: Dictionary = delta.get("country",{})
			for key: String in country:
				_index(by_group,key,country[key])
	for key: String in by_group:
		var ids := PackedInt32Array(by_group[key].keys())
		ids.sort()
		_indices[key] = ids

static func _index(groups: Dictionary, key: String, ids: Array) -> void:
	if not groups.has(key): groups[key] = {}
	for id in ids: groups[key][int(id)] = true

func _binding(key: String, id: int) -> Binding:
	if not _groups.has(key): _groups[key] = {}
	var group: Dictionary = _groups[key]
	if not group.has(id): group[id] = Binding.new()
	return group[id]

func bind_batch(key: String, start: int, batch: MultiMesh, buffer: PackedFloat32Array) -> void:
	# Batches are loaded on demand, possibly long after construction.
	# Read original transforms directly from the CPU upload, never from the GPU.
	if not _indices.has(key): return
	var ids: PackedInt32Array = _indices[key]
	var pos := ids.bsearch(start)
	var end := start + batch.instance_count
	while pos<ids.size() and ids[pos]<end:
		var item := _binding(key,ids[pos])
		item.batch = batch
		item.local = ids[pos]-start
		var b := item.local*16
		item.original = Transform2D(Vector2(buffer[b],buffer[b+4]),Vector2(buffer[b+1],buffer[b+5]),Vector2(buffer[b+3],buffer[b+7]))
		if item.covers>0: batch.set_instance_transform_2d(item.local,HIDDEN)
		pos+=1

func bind_plants(id: String, batch: MultiMesh, records: Array) -> void:
	var key := "ryukyu:plants:"+id
	if not _indices.has(key): return
	for slot: int in _indices[key]:
		var item := _binding(key,slot)
		var row: Array = records[slot]
		item.batch = batch
		item.local = slot
		item.original = Transform2D(float(row[3]),Vector2.ONE*float(row[2]),0.,Vector2(row[0],row[1]))
		if item.covers>0: batch.set_instance_transform_2d(slot,HIDDEN)

func set_stage(id: String, stage: int) -> void:
	# -1 means no visible works. Stage 0 is the completed reservoir.
	var old := int(_stages.get(id,-1))
	if old==stage or not _sites.has(id): return
	var stages: Array = _sites[id]
	var amount := 1 if stage>old else -1
	for level in range(mini(old,stage)+1,maxi(old,stage)+1):
		var delta: Dictionary = stages[level]
		_change("trees",delta.get("trees",[]),amount)
		var country: Dictionary = delta.get("country",{})
		for key: String in country:
			_change(key,country[key],amount)
	if stage<0: _stages.erase(id)
	else: _stages[id] = stage

func _change(key: String, ids: Array, amount: int) -> void:
	for id in ids:
		var item := _binding(key,int(id))
		item.covers+=amount
		# A large countryside object can reach two neighbouring sites.
		if item.batch!=null and (item.covers==0 or item.covers==1 and amount>0):
			item.batch.set_instance_transform_2d(item.local,HIDDEN if item.covers>0 else item.original)
