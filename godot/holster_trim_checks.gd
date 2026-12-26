extends SceneTree

func _initialize():
	var grips = preload("res://grip_runtime.gd").new()
	var adventure = self
	grips.game = {"adventure":adventure}
	var failed := false
	for side in [-1, 1]:
		var slot := Node3D.new()
		grips._build_holster(slot, side)
		var leather := bounds(slot.get_node("Scabbard"))
		var mouth := bounds(slot.get_node("BrassMouth"))
		var tip := bounds(slot.get_node("BrassTip"))
		var seam := leather.end.y - mouth.position.y
		print("Hip ", side, " rim overlap (m) ", seam)
		if seam <= 0 or seam > 0.005 or not leather.intersects(tip):
			failed = true
		slot.free()
	grips.free()
	quit(1 if failed else 0)

func bounds(piece: MeshInstance3D) -> AABB:
	return piece.transform * piece.get_aabb()

# The unrelated belt strap uses the adventure scene's box factory.
func _box(_parent, _position, _size, _color):
	pass
