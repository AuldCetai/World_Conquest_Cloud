extends MeshInstance2D
## A small, retained strip. The main road is drawn over its far end so
## upgraded kerbs and paving remain continuous at the junction.
const HALF_WIDTH := .17

func build(points: Array) -> void:
	var route := PackedVector2Array()
	for xy: Array in points:
		var point := Vector2(xy[0],xy[1])
		if route.is_empty() or point.distance_squared_to(route[-1])>.000001:
			route.append(point)
	if route.size()<2: return
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()
	var distance := 0.
	for i in route.size():
		var p := route[i]
		var ahead := route[mini(i+1,route.size()-1)]
		var behind := route[maxi(0,i-1)]
		var tangent := (p.direction_to(ahead)+behind.direction_to(p)).normalized()
		var wing := tangent.orthogonal()*HALF_WIDTH
		distance += behind.distance_to(p)
		vertices.append(p-wing)
		vertices.append(p+wing)
		uvs.append(Vector2(-1.,distance))
		uvs.append(Vector2(1.,distance))
		if i>0:
			var k := 2*i
			indices.append_array(PackedInt32Array([k-2,k-1,k,k,k-1,k+1]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices
	var strip := ArrayMesh.new()
	strip.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	mesh = strip
