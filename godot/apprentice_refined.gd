extends RefCounted
## Copperpot's Promise. Both player displays use the same eight material batches.
const FINISH=preload("res://copperpot_finish.gdshader")
var _tone:=Color.WHITE
var _surfaces: Dictionary = {}
var _materials: Dictionary = {}

func _material(color:String,metal:float,roughness:float,grain:=0.0,glow:=false)->ShaderMaterial:
	var result:=ShaderMaterial.new()
	result.shader=FINISH
	result.set_shader_parameter("tint",Color(color))
	result.set_shader_parameter("metal",metal)
	result.set_shader_parameter("finish",roughness)
	result.set_shader_parameter("grain",grain)
	result.set_shader_parameter("fireglass",glow)
	return result

func _begin() -> void:
	_materials={
		"steel":_material("254453",.53,.43),
		"edge":_material("becdd0",.59,.32),
		"copper":_material("c26735",.47,.39),
		"brass":_material("f3bd65",.48,.34),
		"wood":_material("985032",0,.64,1),
		"leather":_material("423034",.04,.82,.25),
		"stitch":_material("16817d",.18,.35),
		"stamp":_material("ff9c35",.23,.22,0,true)
	}
	for key in _materials:
		var tool := SurfaceTool.new()
		tool.begin(Mesh.PRIMITIVE_TRIANGLES)
		if key in ["steel","edge","stamp","copper","brass"]: tool.set_smooth_group(-1)
		_surfaces[key] = tool

func _triangle(key: String, a: Vector3, b: Vector3, c: Vector3) -> void:
	var tool: SurfaceTool = _surfaces[key]
	tool.set_color(_tone)
	tool.add_vertex(a)
	tool.add_vertex(b)
	tool.add_vertex(c)

func _quad(key: String, a: Vector3, b: Vector3, c: Vector3, d: Vector3) -> void:
	_triangle(key, a, b, c)
	_triangle(key, a, c, d)

func _ring_box(key: String, rings: Array, center_y: float) -> void:
	# Each ring is (x, half-height, half-depth); the eight-sided section softens the forged edges.
	var ordered: Array = rings.duplicate()
	if ordered[0].x > ordered[ordered.size()-1].x: ordered.reverse()
	var sections: Array = []
	for ring in ordered:
		var x: float = ring.x
		var hy: float = ring.y
		var hz: float = ring.z
		var cut: float = minf(hy, hz) * 0.28
		var section: Array[Vector3] = [
			Vector3(x, center_y-hy+cut, -hz), Vector3(x, center_y+hy-cut, -hz),
			Vector3(x, center_y+hy, -hz+cut), Vector3(x, center_y+hy, hz-cut),
			Vector3(x, center_y+hy-cut, hz), Vector3(x, center_y-hy+cut, hz),
			Vector3(x, center_y-hy, hz-cut), Vector3(x, center_y-hy, -hz+cut)
		]
		sections.append(section)
	for s in range(sections.size()-1):
		var left: Array = sections[s]
		var right: Array = sections[s+1]
		for i in range(8):
			var next := (i+1)%8
			# Winding is chosen for outward-facing side normals along the X axis.
			_quad(key, left[i], right[i], right[next], left[next])
	var first: Array = sections[0]
	var last: Array = sections[sections.size()-1]
	for i in range(8):
		var next := (i+1)%8
		# Godot treats clockwise triangles as front-facing: lower and upper caps need opposite winding.
		_triangle(key, Vector3(ordered[0].x, center_y, 0), first[i], first[next])
		_triangle(key, Vector3(ordered[-1].x, center_y, 0), last[next], last[i])

func _lathe(key: String, profile: Array, sides := 12) -> void:
	var rings: Array = []
	for point in profile:
		var ring: Array[Vector3] = []
		for i in range(sides):
			var angle := TAU*float(i)/float(sides)
			ring.append(Vector3(cos(angle)*point.y, point.x, sin(angle)*point.y))
		rings.append(ring)
	for j in range(rings.size()-1):
		for i in range(sides):
			var next := (i+1)%sides
			# Reverse the ring quad so the outside of each turned section faces the camera.
			_quad(key, rings[j][i], rings[j][next], rings[j+1][next], rings[j+1][i])

# Relief is authored once in the plane of the emblem. Mirroring X and Z
# together keeps the back legible with back-face culling enabled.
func _medal(key:String,center:Vector3,side:float,levels:Array,n:=12,phase:=0.0):
	var rings:=[]
	for section in levels:
		var row:=[]
		for i in n:
			var a:=TAU*i/n+phase
			row.append(center+Vector3(side*cos(a)*section.x,sin(a)*section.x,side*section.y))
		rings.append(row)
	for k in range(rings.size()-1):
		for i in n:
			var j:=(i+1)%n
			if levels[k+1].x==0:
				_triangle(key,rings[k][j],rings[k][i],rings[k+1][i])
			else:
				_quad(key,rings[k][j],rings[k][i],rings[k+1][i],rings[k+1][j])

func _crest(y:float, side:float):
	var center:=Vector3(0,y,0)
	_medal("copper",center,side,[Vector2(.073,.081),Vector2(.065,.098),Vector2(.056,.099)],8,PI/8)
	_medal("brass",center,side,[Vector2(.058,.099),Vector2(.054,.103),Vector2(.05,.103)])
	_medal("steel",center,side,[Vector2(.052,.102),Vector2(.044,.103),Vector2(0,.103)])
	for i in 8:
		var a:=TAU*i/8
		var d:=Vector3(cos(a)*side,sin(a),0)
		var e:=Vector3(-sin(a)*side,cos(a),0)
		var o:=center+Vector3(0,0,.104*side)
		var tip:=o+d*(.048 if i%2==0 else .040)
		var facet:=o+d*.028+Vector3(0,0,.003*side)
		_triangle("brass",tip,o+d*.018-e*.01,facet)
		_triangle("brass",tip,facet,o+d*.018+e*.01)
	_medal("brass",center,side,[Vector2(.026,.103),Vector2(.021,.107),Vector2(0,.107)],8)
	_medal("stamp",center,side,[Vector2(.019,.1075),Vector2(.015,.109),Vector2(0,.109)],8)
	for direction in [-1.,1.]:
		var dx:float=side*direction
		var base:=center+Vector3(dx*.113,0,0)
		_medal("brass",base,side,[Vector2(.021,.080),Vector2(.017,.091),Vector2(0,.091)],4)
		_medal("stitch",base,side,[Vector2(.012,.0915),Vector2(0,.097)],4)
		for vertical in [-1.,1.]:
			var dy:float=vertical
			var path:=[Vector3(.050,.041,.089),Vector3(.083,.035,.08),Vector3(.122,.024,.079),Vector3(.148,.037,.085),Vector3(.166,.045,.096)]
			for k in range(4):
				var a:Vector3=center+path[k]*Vector3(dx,dy,side)
				var b:Vector3=center+path[k+1]*Vector3(dx,dy,side)
				var lip:=Vector3(0,.0045*direction,.0002*side)
				_quad("brass",a,a+lip,b+lip,b)

func _body(y:float):
	# Recessed enamel centre, deep scallops and individually lit bevels.
	var rings:=[Vector3(0,.079,.089),Vector3(.054,.079,.087),Vector3(.083,.061,.079),Vector3(.122,.055,.078),Vector3(.148,.065,.084),Vector3(.166,.079,.095),Vector3(.195,.080,.097),Vector3(.218,.073,.087),Vector3(.2285,.061,.074)]
	var mirrored:=[]
	for i in range(rings.size()-1,0,-1): mirrored.append(rings[i]*Vector3(-1,1,1))
	_ring_box("steel",mirrored+rings,y)
	for side in [-1.,1.]:
		_ring_box("edge",[Vector3(side*.207,.078,.095),Vector3(side*.218,.078,.095),Vector3(side*.227,.066,.081)],y)
		_ring_box("copper",[Vector3(side*.163,.077,.095),Vector3(side*.174,.084,.104),Vector3(side*.189,.084,.107),Vector3(side*.2,.081,.101)],y)
		for x in [.173,.197]:
			_ring_box("brass",[Vector3(side*(x-.003),.084,.104),Vector3(side*x,.085,.109),Vector3(side*(x+.003),.083,.105)],y)
		_ring_box("stitch",[Vector3(side*.179,.0849,.1085),Vector3(side*.19,.0849,.109)],y)
		_crest(y,side)

func build(parent:Node3D,height:=.60)->Dictionary:
	_surfaces.clear()
	_tone=Color.WHITE
	_begin()
	_materials.steel.set_shader_parameter("indigo",true)
	_materials.steel.set_shader_parameter("centre",height)
	_body(height)
	_lathe("wood",[Vector2(.008,.029),Vector2(.16,.031),Vector2(.255,.029),Vector2(height-.17,.033),Vector2(height-.08,.041)])
	_lathe("copper",[Vector2(.002,.001),Vector2(.002,.031),Vector2(.012,.042),Vector2(.027,.046),Vector2(.045,.037)])
	for i in 8:
		var y:=.044+.025*i
		var r:=.037+.003*sin(i*PI/7)
		_tone=Color.WHITE if i%2 else Color("ded1bd")
		_lathe("leather",[Vector2(y-.002,r-.004),Vector2(y+.005,r+.002),Vector2(y+.023,r),Vector2(y+.026,r-.005)])
	_tone=Color.WHITE
	for y in [.034,.244,height-.168,height-.109]:
		_lathe("brass",[Vector2(y-.007,.035),Vector2(y-.004,.046),Vector2(y+.004,.046),Vector2(y+.007,.035)])
	_lathe("stitch",[Vector2(.247,.04),Vector2(.264,.037),Vector2(.269,.028)])
	_lathe("steel",[Vector2(height-.17,.037),Vector2(height-.157,.047),Vector2(height-.126,.04),Vector2(height-.08,.065),Vector2(height-.065,.052)])
	_lathe("copper",[Vector2(height-.103,.046),Vector2(height-.087,.063),Vector2(height-.079,.068),Vector2(height-.061,.054)])
	# A shadow line between wraps and tapered glints above the cuff.
	for i in 7:
		var seam:=.068+i*.025
		_lathe("leather",[Vector2(seam-.002,.037),Vector2(seam,.0385),Vector2(seam+.002,.037)])
	for dir in [-1.,1.]:
		var p:=Vector3(0,.262,dir*.031)
		var q:=Vector3(0,height-.166,dir*.034)
		var w:Vector3=Vector3.RIGHT*.006*dir
		_triangle("brass",q,p-w,p+w)
		_triangle("brass",p,q+w,q-w)
	var mesh_count := 0
	var triangle_count := 0
	for key in _surfaces:
		var tool: SurfaceTool = _surfaces[key]
		tool.generate_normals()
		var mesh := tool.commit()
		if mesh.get_surface_count() == 0: continue
		var instance := MeshInstance3D.new()
		instance.name = "CopperpotPromise_"+str(key).capitalize()
		instance.mesh = mesh
		instance.material_override = _materials[key]
		parent.add_child(instance)
		mesh_count += 1
		triangle_count += int(mesh.get_faces().size()/3)
	return {"mesh_count":mesh_count,"triangle_count":triangle_count,"height":height,"bounds":Vector3(.457,height+.083,.218)}
