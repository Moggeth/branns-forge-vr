extends RefCounted
## A single shared aperture for the travel and pocket gates. The concentric
## loops carry a continuous rim coordinate even across the curved lintel.
const RADIUS := 0.85
const SPRING := 1.94
const HEIGHT := SPRING + RADIUS
const LOOPS := 14
static var _window: ArrayMesh

static func mesh() -> ArrayMesh:
	if _window: return _window
	var border := PackedVector2Array()
	for i in 16: border.append(Vector2(-RADIUS, SPRING * i / 16.0))
	for i in 49:
		var angle := PI * (1.0 - i / 48.0)
		border.append(Vector2(0, SPRING) + RADIUS * Vector2.from_angle(angle))
	for i in 16: border.append(Vector2(RADIUS, SPRING * (15 - i) / 16.0))
	for i in range(1, 16): border.append(Vector2(RADIUS * (1.0 - i / 8.0), 0))

	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var uvs := PackedVector2Array()
	var depths := PackedColorArray()
	var indices := PackedInt32Array()
	var n := border.size()
	for ring in LOOPS + 1:
		var t := float(ring) / LOOPS
		for i in (1 if ring == LOOPS else n):
			var v := border[i].lerp(Vector2(0, HEIGHT * 0.5), t)
			points.append(Vector3(v.x, v.y, 0))
			normals.append(Vector3.BACK)
			uvs.append(Vector2(v.x / (2.0 * RADIUS) + 0.5, 1.0 - v.y / HEIGHT))
			depths.append(Color(t,t,t))
			if ring == LOOPS: break
			var a := ring * n + i
			var b := ring * n + (i + 1) % n
			if ring == LOOPS - 1:
				indices.append_array([a,b,n * LOOPS])
			else:
				indices.append_array([a,b,b+n,a,b+n,a+n])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = depths
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices
	_window = ArrayMesh.new()
	_window.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return _window
