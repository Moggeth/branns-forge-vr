extends RefCounted
## Reuse one quarter-sawn oak texture set across architectural and worked timber.
const COLOR := "res://assets/smithy/smithy/oak_color.png"
const NORMAL := "res://assets/smithy/smithy/oak_normal.png"
const ROUGHNESS := "res://assets/smithy/smithy/oak_roughness.png"

static func apply(material: StandardMaterial3D, replace_color: bool = true) -> void:
	if replace_color: material.albedo_texture = load(COLOR)
	material.normal_enabled = true
	material.normal_texture = load(NORMAL)
	material.normal_scale = 0.65
	material.roughness_texture = load(ROUGHNESS)
	material.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
	material.roughness = 1.0
	material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC

## Treat named imported surfaces once, before any MultiMesh instances reference them.
## Painted planks keep their seams and colour. Carved timber keeps its own relief.
static func dress_mesh(mesh: Mesh) -> void:
	if mesh == null: return
	for surface in mesh.get_surface_count():
		var mat := mesh.surface_get_material(surface) as StandardMaterial3D
		if mat == null or mat.has_meta(&"oak_finish"): continue
		match mat.resource_name:
			"Timber_Oak", "Timber_Pine", "M_Oak_Worn":
				apply(mat)
				# Separate structural heartwood, sapwood and oiled furniture.
				match mat.resource_name:
					"Timber_Oak": mat.albedo_color *= Color("dec0a3")
					"Timber_Pine": mat.albedo_color *= Color("ffebcc")
					"M_Oak_Worn": mat.albedo_color *= Color("ebc6a8")
			"K_darkwood", "K_oak", "K_floorplank", "mat_wood", "Timber", "M_Oak":
				apply(mat, false)
			_:
				continue
		mat.set_meta(&"oak_finish",true)

static func dress_model(model: Node3D) -> void:
	if model is MeshInstance3D: dress_mesh(model.mesh)
	for part: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		dress_mesh(part.mesh)
