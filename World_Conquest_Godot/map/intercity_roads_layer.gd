extends Node2D
## Exact province-clipped curved roads; two retained batches. Development only
## updates the small shader lookup, never camera-time or daily road geometry.
const DATA := "res://data/scenarios/japan_1400/roads.json"
const PARTITIONS := "res://data/scenarios/japan_1400/road_provinces.json"
const SURFACE := "res://map/road_surface.gdshader"
const State = preload("res://map/road_development.gd")
const MODES := ["Political", "Provinces", "Ownership (polygons)", "Terrain", "Connections"]
const SHOULDER := .06
var mesh_builds := 0
var road_count := 0
var point_count := 0
var triangle_count := 0
var vertex_count := 0
var mesh_bytes := 0
var data_loads := 0
var active := false
var _mode := "Political"
var _zoom := 1.0
var _source_sha256 := ""
var _road_state
var _data

func configure(data) -> void:
	for child: Node in get_children():
		remove_child(child)
		child.queue_free()
	_data=data
	mesh_builds=0;road_count=0;point_count=0;triangle_count=0
	vertex_count=0;mesh_bytes=0;data_loads=0;active=false
	_source_sha256="";_road_state=null
	if data==null or str(data.scenario.get("id",""))!="japan_1400":
		_update_visibility()
		return
	if not FileAccess.file_exists(PARTITIONS):
		_update_visibility()
		return
	var config: Dictionary=data._read_json(PARTITIONS)
	if int(config.get("schema",0))!=1 or config.get("map_id","")!="japan_1400":return
	_source_sha256=FileAccess.get_sha256(DATA)
	if config.get("source_sha256",{}).get("roads.json","")!=_source_sha256:
		push_error("Province road cache is stale. Run tools/prepare_road_provinces.py.")
		_update_visibility()
		return
	var file:=FileAccess.open(str(config.get("binary","")),FileAccess.READ)
	if file==null or file.get_buffer(4).get_string_from_ascii()!="WRPV" or file.get_32()!=1:return
	data_loads=1
	_road_state=State.new()
	_road_state.configure(data,config.get("province_ids",[]))
	for section: Dictionary in config.get("meshes",[]):
		file.seek(int(section.offset))
		var count:=file.get_32()
		var index_count:=file.get_32()
		var records:=file.get_buffer(count*24).to_float32_array()
		var indices:=file.get_buffer(index_count*4).to_int32_array()
		if records.size()!=count*6 or indices.size()!=index_count:continue
		var vertices:=PackedVector2Array()
		var uv:=PackedVector2Array()
		var colors:=PackedColorArray()
		vertices.resize(count);uv.resize(count);colors.resize(count)
		for i in count:
			var offset:=i*6
			vertices[i]=Vector2(records[offset],records[offset+1])
			uv[i]=Vector2(records[offset+2],records[offset+3])
			var province:=int(records[offset+4])
			colors[i]=Color(float(province>>8)/255.,records[offset+5],float(province%256)/255.,1.)
		var arrays:=[]
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX]=vertices
		arrays[Mesh.ARRAY_TEX_UV]=uv
		arrays[Mesh.ARRAY_COLOR]=colors
		arrays[Mesh.ARRAY_INDEX]=indices
		var batch:=ArrayMesh.new()
		batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
		var shader:=ShaderMaterial.new()
		shader.shader=load(SURFACE) as Shader
		shader.set_shader_parameter("province_state",_road_state.texture)
		shader.set_shader_parameter("province_count",float(_road_state.width))
		var shoulder:=str(section.name)=="shoulders"
		shader.set_shader_parameter("shoulder",shoulder)
		shader.set_shader_parameter("base_color",Color(.48,.44,.34,.36) if shoulder else Color(.71,.65,.53,.80))
		var instance:=MeshInstance2D.new()
		instance.name="RoadShoulders" if shoulder else "RoadSurface"
		instance.mesh=batch;instance.material=shader
		add_child(instance)
		triangle_count+=index_count/3;vertex_count+=count
		mesh_bytes+=count*32+index_count*4
	if get_child_count()==2:
		mesh_builds=1;active=true
	road_count=int(config.get("road_count",0))
	point_count=int(config.get("point_count",0))
	_update_visibility()

func apply_snapshot(state: Dictionary, visibility_changed: bool=false) -> void:
	if _road_state!=null:_road_state.apply_snapshot(state,visibility_changed)

func is_paved(province_id: String) -> bool:
	return _road_state!=null and _road_state.paved(province_id)

func set_map_mode(mode: String) -> void:
	_mode=mode
	_update_visibility()

func set_zoom(zoom: float) -> void:
	_zoom=zoom
	_update_visibility()

func _update_visibility() -> void:
	var opacity:=smoothstep(2.,6.,_zoom)
	visible=active and _mode in MODES and opacity>.001
	modulate=Color(1,1,1,opacity*(.88 if _mode=="Terrain" else .78))

func debug_stats() -> Dictionary:
	return {"active":active,"visible":visible,"mode":_mode,"zoom":_zoom,
		"mesh_builds":mesh_builds,"roads":road_count,"points":point_count,
		"triangles":triangle_count,"vertices":vertex_count,"mesh_bytes":mesh_bytes,
		"data_loads":data_loads,"draw_calls":get_child_count(),"source_sha256":_source_sha256,
		"paved_provinces":_road_state.paved_count if _road_state!=null else 0,
		"state_updates":_road_state.updates if _road_state!=null else 0}
