extends RefCounted
## Batched enamel and brass inlay, front faces in the hand menu's local +Z.
const F=preload("res://interface/forge.gd")
var surface:=SurfaceTool.new()

func _init():
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)

func _tile(x:float,y:float,w:float,h:float,cut:float,z:float,tint:Color):
	var a:=w*.5
	var b:=h*.5
	var c:=minf(cut,minf(a,b))
	var corners:=[Vector2(a-c,b),Vector2(a,b-c),Vector2(a,c-b),Vector2(a-c,-b),Vector2(c-a,-b),Vector2(-a,c-b),Vector2(-a,b-c),Vector2(c-a,b)]
	for i in 8:
		if corners[i]==corners[(i+1)%8]: continue
		for v in [Vector2.ZERO,corners[i],corners[(i+1)%8]]:
			surface.set_color(tint.lightened(maxf(0,v.y/b)*.05))
			surface.add_vertex(Vector3(x+v.x,y+v.y,z))

func _finish(parent:Node3D)->MeshInstance3D:
	var part:=MeshInstance3D.new()
	part.mesh=surface.commit()
	var mat:=StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo=true
	mat.vertex_color_is_srgb=true
	mat.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.cull_mode=BaseMaterial3D.CULL_DISABLED
	part.material_override=mat
	part.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(part)
	return part

func board(parent:Node3D):
	_tile(0,0,.854,1.066,.044,-.014,Color("33251c"))
	_tile(0,0,.846,1.058,.044,-.012,F.BRASS)
	_tile(0,0,.834,1.046,.044,-.010,Color("673921"))
	_tile(0,0,.810,1.022,.034,-.008,F.BRONZE)
	_tile(0,0,.803,1.015,.034,-.006,F.INK)
	_tile(0,.322,.795,.144,.012,-.004,Color("382819"))
	for y in [.399,.239,-.385]:
		_tile(0,y,.766,.0025,.001,-.002,F.BRONZE)
		_tile(0,y,.016,.016,.008,-.001,F.BRASS)
	for side in [-1,1]:
		for end in [-1,1]:
			var x:float=side*.37
			var y:float=end*.478
			_tile(x,y,.078,.078,.039,-.004,F.BRONZE)
			_tile(x,y,.063,.063,.032,-.002,F.INK)
			_tile(x,y,.034,.034,.017,0,F.BRASS)
			_tile(x,y,.016,.016,.008,.001,F.SEAL)
	_finish(parent)

func keycap(body:Node3D,w:float,tint:Color,rim:Color):
	_tile(0,0,w,.056,.008,-.004,rim.darkened(.5))
	_tile(0,0,w,.054,.008,.004,rim)
	_tile(0,.001,w-.005,.048,.007,.006,tint)
	_tile(-w*.5+.011,0,.009,.009,.0045,.007,rim)
	_finish(body)

static func point(source:Node3D,game,screen=null)->PhysicsRayQueryParameters3D:
	var direction:Vector3=-source.global_basis.z
	if not game.vr and source==game.camera:
		var cursor:Vector2=source.get_viewport().get_mouse_position() if screen==null else screen
		direction=game.camera.project_ray_normal(cursor)
	return PhysicsRayQueryParameters3D.create(source.global_position,source.global_position+direction*5,4)

static func enamel(part:MeshInstance3D):
	part.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	part.material_override.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
