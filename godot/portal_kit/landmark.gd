extends Node3D
## At the far end of each pocket room, put the landmark from the window in
## the playable world. These installations never process across the yard.
var rig := preload("res://portal_kit/gate_rig.gd").new()
var _check_in := 0.0
var _near := false

func install(parent: Node3D, id: String, at: Vector3, facing: float, width: float) -> void:
	name = id.to_pascal_case()
	parent.add_child(self)
	position = at
	rotation.y = facing
	var model := preload("res://smithy_art.gd").place(self, "portals/" + id)
	rig.bind(model,id)
	preload("res://world_zones.gd").body(self,Vector3(0,1.15,0.12),Vector3(width,2.3,0.84),"solid")

func _process(delta: float) -> void:
	_check_in -= delta
	if _check_in <= 0.0:
		_check_in = 0.4
		var eye := get_viewport().get_camera_3d()
		_near = eye != null and is_visible_in_tree() and eye.global_position.distance_squared_to(global_position) < 38.0 * 38.0
	if _near: rig.advance(delta,0,0)
