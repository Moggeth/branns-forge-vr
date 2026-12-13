extends RefCounted
## Glazed plumage for the Forge Yard kingfisher. Strictly visual, local to the
## imported scene. Keep the original shared GLB and its animated surfaces intact.
const PLUMES=preload("res://kingfisher_plumes.gdshader")
const GLAZE=preload("res://kingfisher_glaze.gdshader")
const GOLD=Color("f8b447")
const LIGHT=Color("ffe394")
const INK=Color("102445")
const INDIGO=Color("225490")
const JADE=Color("02929c")
const ICE=Color("6cf5e5")
const FIRE=Color("f07431")
var vertices:=PackedVector3Array()
var normals:=PackedVector3Array()
var colors:=PackedColorArray()
var effects:=PackedVector2Array()
var side:=1.0

func apply(model:Node3D):
	if model.has_node("Kingfisher"): return
	var palette:={}
	for art in model.find_children("*","MeshInstance3D",true,false):
		if art.mesh==null: continue
		for i in art.mesh.get_surface_count():
			var base:Material=art.mesh.surface_get_material(i)
			if not base is StandardMaterial3D: continue
			var key:=base.resource_name
			if key=="SB_Ivory" and art.mesh.get_aabb().size.x<1.: continue
			if not palette.has(key):
				var level:=["SB_Walnut","SB_FeatherEnamel","SB_Ivory"].find(key)
				if level>=0:
					var glaze:=ShaderMaterial.new()
					glaze.shader=GLAZE
					glaze.set_shader_parameter("layer",level)
					if base.albedo_texture!=null: glaze.set_shader_parameter("paint",base.albedo_texture)
					palette[key]=glaze
				elif key in ["SB_Brass","SB_Bronze","SB_Steel","SB_Kingfisher","SB_Horn","SB_Leather"]:
					var surface:=base.duplicate() as StandardMaterial3D
					surface.albedo_color={"SB_Brass":Color("efad50"),"SB_Bronze":Color("a45633"),"SB_Steel":Color("586e86"),
						"SB_Kingfisher":JADE,"SB_Horn":INK,"SB_Leather":Color("80372c")}[key]
					surface.metallic=minf(surface.metallic,.77)
					surface.roughness=maxf(surface.roughness,.32)
					surface.emission_enabled=true
					surface.emission=surface.albedo_color
					surface.emission_energy_multiplier=.105
					palette[key]=surface
			if palette.has(key): art.set_surface_override_material(i,palette[key])
	for s in [-1.,1.]:
		side=s
		_portrait()
		_fan()
		_mantle()
	var arrays:=[]
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX]=vertices
	arrays[Mesh.ARRAY_NORMAL]=normals
	arrays[Mesh.ARRAY_COLOR]=colors
	arrays[Mesh.ARRAY_TEX_UV]=effects
	var batch:=ArrayMesh.new()
	batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	var material:=ShaderMaterial.new()
	material.shader=PLUMES
	var piece:=MeshInstance3D.new()
	piece.name="Kingfisher"
	piece.mesh=batch
	piece.material_override=material
	piece.set_meta("glazes",palette.keys())
	piece.extra_cull_margin=.01
	model.add_child(piece)

func _facet(a:Vector3,b:Vector3,c:Vector3,face:Vector3,color:Color,glass:=0.,vein:=Vector3.ZERO):
	var n:=(c-a).cross(b-a)
	if n.length_squared()<1e-16: return
	if n.dot(face)<0.:
		var swap:=b
		b=c
		c=swap
		vein=Vector3(vein.x,vein.z,vein.y)
		n=-n
	n=n.normalized()
	var dye:=color.srgb_to_linear()
	var j:=0
	for p:Vector3 in [a,b,c]:
		vertices.append(p)
		normals.append(n)
		colors.append(dye)
		effects.append(Vector2(glass,vein[j]))
		j+=1

func _out()->Vector3:
	return Vector3.RIGHT*side

func _p(x:float,y:float,z:float)->Vector3:
	return Vector3(x*side,y,z)

# Each leaf is a folded jewel between two fine gold borders.
func _leaf(a:Vector3,b:Vector3,wing:Vector3,normal:Vector3,dye:Color,shine:=.25):
	var left:=a
	var mid:=a
	var right:=a
	var ridge:=normal*wing.length()*.41
	var last_l:=a
	var last_r:=a
	for point:Vector2 in [Vector2(.26,.86),Vector2(.59,1),Vector2(.86,.51),Vector2(1,0)]:
		var centre:=a.lerp(b,point.x)+wing*.16*point.y
		var l:=centre-wing*point.y
		var r:=centre+wing*point.y
		var m:=centre+ridge*point.y
		var inner_l:=l.lerp(m,.14)
		var inner_r:=r.lerp(m,.14)
		for edge in [[left,l,inner_l,last_l],[right,last_r,inner_r,r]]:
			_facet(edge[0],edge[1],edge[2],normal,GOLD)
			_facet(edge[0],edge[2],edge[3],normal,GOLD)
		_facet(last_l,inner_l,m,normal,dye,shine,Vector3.BACK)
		_facet(last_l,m,mid,normal,dye,shine,Vector3(0,1,1))
		_facet(mid,m,inner_r,normal,dye.darkened(.27),shine,Vector3(1,1,0))
		_facet(mid,inner_r,last_r,normal,dye.darkened(.27),shine,Vector3.RIGHT)
		left=l
		right=r
		mid=m
		last_l=inner_l
		last_r=inner_r

func _jewel(centre:Vector3,ry:float,rz:float,dye:Color,shine:=.0,depth:=.0):
	var crown:=centre+_out()*minf(ry,rz)*.16
	for i in 16:
		var a:=TAU*i/16.
		var b:=a+TAU/16.
		var prev:=centre+Vector3(0,ry*cos(a),rz*sin(a))
		var next:=centre+Vector3(0,ry*cos(b),rz*sin(b))
		_facet(prev,next,crown,_out(),dye,shine)
		if depth>0.:
			var inward:=-_out()*depth
			var wall:=prev-centre
			_facet(prev,prev+inward,next,wall,dye.darkened(.32))
			_facet(next,prev+inward,next+inward,wall,dye.darkened(.32))

func _portrait():
	var n:=_out()
	# Swept cheek feathers and eyebrow, a black pupil and a pin of reflected sky.
	for i in 5:
		var y:=.115+absf(i-2.)*.025
		_leaf(_p(.038,.347,.058-i*.006),_p(.033,y,.094-i*.025),Vector3.BACK*.019,n,[INDIGO,JADE,INK,FIRE,INDIGO][i],.27)
	_leaf(_p(.039,.395,.054),_p(.032,.194,.113),Vector3.BACK*.019,n,JADE)
	_leaf(_p(.043,.372,.015),_p(.034,.24,-.017),Vector3.BACK*.015,n,FIRE)
	_leaf(_p(.044,.344,.039),_p(.044,.495,.034),Vector3.BACK*.014,n,GOLD)
	_jewel(_p(.043,.338,.043),.062,.051,GOLD,0.,.022)
	_jewel(_p(.046,.338,.043),.055,.046,INK)
	_leaf(_p(.054,.407,.079),_p(.044,.243,.072),Vector3.BACK*.017,n,JADE,.37)
	_leaf(_p(.054,.392,.033),_p(.044,.257,.006),Vector3.BACK*.012,n,ICE,.28)
	_jewel(_p(.055,.352,.049),.026,.026,LIGHT,0.,.009)
	_jewel(_p(.057,.352,.049),.022,.022,INK)
	_jewel(_p(.059,.352,.049),.016,.016,FIRE,.98)
	_jewel(_p(.061,.352,.049),.009,.011,INK)
	_jewel(_p(.063,.356,.055),.004,.004,ICE,1.)

func _fan():
	for i in 3:
		_leaf(_p(.009,.182,.085-i*.003),_p(.023+.031*i,-.038+.025*i,.079-.003*i),
			_out()*.019,Vector3.BACK,[INDIGO,JADE,FIRE][i],.37)
	_leaf(_p(.011,.218,.102),_p(.024,.025,.086),_out()*.014,Vector3.BACK,JADE,.42)

func _mantle():
	# Small overlapping cap of enamel, following the curve of the shoulders.
	for i in 4:
		var shift:=i*.015
		_leaf(_p(.047+shift,.926-shift,.152),_p(.033+shift,.754+shift,.127),
			_out()*.017,Vector3.BACK,[INDIGO,JADE,INK,FIRE][i],.29)
	_jewel(_p(.108,.871,.092),.047,.046,GOLD,0.,.018)
	_jewel(_p(.111,.871,.092),.041,.04,INK)
	for i in 7:
		var a:=TAU*i/7.
		_leaf(_p(.119,.871,.092),_p(.116,.871+.038*cos(a),.092+.038*sin(a)),Vector3(0,-sin(a),cos(a))*.009,_out(),JADE,.4)
	_jewel(_p(.12,.871,.092),.014,.014,LIGHT,.85,.006)
