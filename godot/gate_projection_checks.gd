extends SceneTree
## Headless check of actual label sizing. No GPU, eye buffer or tracking required.
const World = preload("res://world_zones.gd")

func _initialize() -> void:
	var failed := false
	for title in ["Forge Yard", "Enchanted Kitchen", "Orchard Highlands"]:
		var gate := Node3D.new()
		World.gate_name(gate, title)
		var plate := gate.get_node("DestinationName") as Label3D
		var width := plate.font.get_string_size(plate.text, HORIZONTAL_ALIGNMENT_LEFT, -1, plate.font_size).x * plate.pixel_size
		var em := plate.font_size * plate.pixel_size
		# Centred, facing the plaque. 720 vertical pixels and a 70 degree vertical field.
		var focal := 360.0 / tan(deg_to_rad(35.0))
		print("%s width %.3f m, nominal em at 3/6/10 m %.2f/%.2f/%.2f px" % [title, width, focal*em/3, focal*em/6, focal*em/10])
		if width > 1.401 or focal*em/3 < 14 or plate.visibility_range_end < 10 or plate.outline_size < 1:
			push_error("Check destination label fit and approach size for " + title)
			failed = true
		gate.free()
	quit(1 if failed else 0)
