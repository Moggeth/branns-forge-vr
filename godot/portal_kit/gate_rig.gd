extends RefCounted
## One binding per moving pivot. Compose all its tracks from the imported rest
## transform each frame, so opening a gate repeatedly never accumulates drift.
const MOTION := "res://portal_kit/motion/"
const KINDS := ["swing", "turn", "bob", "open", "slide", "pulse", "glow"]

class Track:
	var kind: String
	var axis: Vector3
	var speed: float
	var phase: float
	var amount: float
	var boost: float

	func _init(row: Dictionary) -> void:
		kind = row.kind
		var xyz: Array = row.get("axis", [0,0,1])
		axis = Vector3(xyz[0],xyz[1],xyz[2]).normalized()
		speed = float(row.get("speed", 1.0))
		phase = float(row.get("phase", 0.0))
		amount = float(row.get("amount", 1.0))
		boost = float(row.get("boost", 0.0))

class Joint:
	var pivot: Node3D
	var rest: Transform3D
	var channels: Array[Track] = []

	func pose(clock: float, surge: float, wake: float) -> void:
		var xf := rest
		for track in channels:
			var theta := track.phase + track.speed * (clock + track.boost * surge)
			var value := track.amount * sin(theta)
			match track.kind:
				"turn": xf.basis = xf.basis.rotated(track.axis, theta)
				"swing": xf.basis = xf.basis.rotated(track.axis, value)
				"bob": xf.origin += track.axis * value
				"pulse": xf.basis = xf.basis.scaled(Vector3.ONE * (1.0 + value))
				"open": xf.basis = xf.basis.rotated(track.axis, track.amount * wake)
				"slide": xf.origin += track.axis * track.amount * wake
		pivot.transform = xf

class Lamp:
	var track: Track
	var surface: StandardMaterial3D
	var energy: float

var joints: Array[Joint] = []
var lamps: Array[Lamp] = []
var _time := 0.0
var _surge := 0.0
var _deferred := 0.0
var _awake := 0.0
var failures: Array[String] = []

func _error(message: String) -> void:
	failures.append(message)
	push_error(message)

func bind(model: Node3D, id: String) -> void:
	var path := MOTION + id + ".json"
	var rows = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not rows is Array or rows.is_empty():
		_error("Gate has no valid motion score in " + path)
		return
	var pivots := {}
	var glows := {}
	for row in rows:
		if not row is Dictionary or not row.get("kind","") in KINDS:
			_error("Unknown gate motion in " + path)
			continue
		var track := Track.new(row)
		var part: String = row.node
		if track.kind == "glow":
			glows[part] = track
			continue
		if not pivots.has(part):
			var joint := Joint.new()
			joint.pivot = model.find_child(part,true,false) as Node3D
			if joint.pivot == null:
				_error(id + " missing pivot " + part)
				continue
			joint.rest = joint.pivot.transform
			pivots[part] = joint
			joints.append(joint)
		pivots[part].channels.append(track)
	var local := {}
	for piece: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		var mesh := piece.mesh
		if mesh == null: continue
		for i in mesh.get_surface_count():
			var base := piece.get_active_material(i) as StandardMaterial3D
			if base == null: continue
			if mesh.surface_get_format(i) & Mesh.ARRAY_FORMAT_COLOR:
				base.vertex_color_use_as_albedo = true
			if base.albedo_texture != null:
				base.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
			if not glows.has(base.resource_name): continue
			# Never pulse a shared material on a different instance of this gate.
			if not local.has(base.resource_name):
				var lamp := Lamp.new()
				lamp.track = glows[base.resource_name]
				lamp.surface = base.duplicate() as StandardMaterial3D
				lamp.surface.emission_enabled = true
				lamp.energy = maxf(0.1,base.emission_energy_multiplier)
				local[base.resource_name] = lamp.surface
				lamps.append(lamp)
			piece.set_surface_override_material(i, local[base.resource_name])
	for key in glows:
		if not local.has(key): _error(id + " missing emissive material " + str(key))
	sample(0,0,0)

func advance(delta: float, approach: float, tier: int) -> void:
	if tier >= 2: return
	_time += delta
	_surge += delta * approach
	_deferred += delta
	# Keep a moving silhouette across the plaza. Budget full-rate motion to
	# nearby gates. Use the integral of approach to change speed continuously.
	if tier == 1 and _deferred < 0.05 and _awake == 0.0: return
	_deferred = 0.0
	sample(_time,_surge,approach)

func sample(clock: float, surge: float, approach: float) -> void:
	_awake = smoothstep(0.0,1.0,approach)
	for joint in joints: joint.pose(clock,surge,_awake)
	for lamp in lamps:
		var track := lamp.track
		var theta := track.phase + track.speed * (clock + surge * track.boost)
		lamp.surface.emission_energy_multiplier = lamp.energy * (1.0 + 0.45 * _awake) * maxf(0.08,1.0 + track.amount * sin(theta))

func settle() -> void:
	sample(_time,_surge,0.0)
