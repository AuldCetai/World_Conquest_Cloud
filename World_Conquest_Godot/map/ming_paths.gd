extends RefCounted
## Decorative connections only. These strips stay out of the road picker.
const FILE := "res://data/regions/ming/paths.bin"
const CELL := 160
var _source: FileAccess
var _cells := {}

func configure() -> void:
	_cells.clear()
	_source = null
	var file := FileAccess.open(FILE, FileAccess.READ)
	if not file or file.get_length() < 16 or file.get_buffer(8).get_string_from_ascii() != "MNGPATH1":
		push_error("Missing or invalid Ming footpaths")
		return
	var step := file.get_32()
	var count := file.get_32()
	var offset := 16+count*20
	if step != CELL or count < 1 or offset > file.get_length():
		push_error("Invalid Ming footpath index")
		return
	var rows := file.get_buffer(count*20).to_int32_array()
	for i in range(0,rows.size(),5):
		var key := Vector2i(rows[i],rows[i+1])
		_cells[key] = [offset,rows[i+2],rows[i+3],rows[i+4]]
		offset += rows[i+4]
	if offset != file.get_length():
		_cells.clear()
		push_error("Incomplete Ming footpath index")
		return
	_source = file

func read_cell(key: Vector2i) -> ArrayMesh:
	if _source == null or not _cells.has(key): return null
	var row: Array = _cells[key]
	var vertices := int(row[1])
	var indices := int(row[2])
	var size := vertices*24 + indices*4
	if vertices < 3 or indices < 3 or indices % 3 or size > 4194304: return null
	_source.seek(int(row[0]))
	var raw := _source.get_buffer(int(row[3])).decompress(size,FileAccess.COMPRESSION_DEFLATE)
	if raw.size() != size:
		push_error("Incomplete Ming footpath batch")
		return null
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = raw.slice(0,vertices*8).to_vector2_array()
	arrays[Mesh.ARRAY_COLOR] = raw.slice(vertices*8,vertices*24).to_color_array()
	arrays[Mesh.ARRAY_INDEX] = raw.slice(vertices*24).to_int32_array()
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	return mesh
