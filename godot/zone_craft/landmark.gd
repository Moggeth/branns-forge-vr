extends RefCounted
## Landmark art: ruined orchard walls, hollow seals, prism vault, veil and matchbox case.
## Procedural ArrayMesh, vertex coloured, batched. Y up, front +Z, meters.

const W = preload("res://zone_craft/wayside.gd")

const VEIL_SHADER:String = """
shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled;
void fragment(){
	float s = 0.6 + 0.4*sin(TIME*2.2 + UV.y*9.0 + UV.x*3.0);
	ALBEDO = COLOR.rgb * s;
	ALPHA = COLOR.a * s;
}
"""

# ---------- local helpers ----------
static func _blob(st:SurfaceTool,c:Vector3,r:Vector3,col:Color,seg:int,b:Basis=Basis())->void:
	var lon:int=seg*2
	for j in range(seg):
		var p0:float=PI*float(j)/float(seg)-PI*0.5
		var p1:float=PI*float(j+1)/float(seg)-PI*0.5
		for i in range(lon):
			var t0:float=TAU*float(i)/float(lon)
			var t1:float=TAU*float(i+1)/float(lon)
			var a:Vector3=c+b*Vector3(cos(p0)*cos(t0)*r.x,sin(p0)*r.y,cos(p0)*sin(t0)*r.z)
			var bb:Vector3=c+b*Vector3(cos(p0)*cos(t1)*r.x,sin(p0)*r.y,cos(p0)*sin(t1)*r.z)
			var cc:Vector3=c+b*Vector3(cos(p1)*cos(t1)*r.x,sin(p1)*r.y,cos(p1)*sin(t1)*r.z)
			var d:Vector3=c+b*Vector3(cos(p1)*cos(t0)*r.x,sin(p1)*r.y,cos(p1)*sin(t0)*r.z)
			if j==0:
				var n0:Vector3=(cc-a).cross(d-a).normalized()
				if n0.dot((a+cc+d)/3.0-c)<0.0: n0=-n0
				W._tri(st,a,cc,d,n0,W._tone(col,n0,0.0))
			elif j==seg-1:
				var n1:Vector3=(bb-a).cross(cc-a).normalized()
				if n1.dot((a+bb+cc)/3.0-c)<0.0: n1=-n1
				W._tri(st,a,bb,cc,n1,W._tone(col,n1,0.0))
			else:
				W._quad(st,a,bb,cc,d,c,col)

# ---------- orchard walls ----------
static func wall_height(u:float,side:int)->float:
	var sd := side * 50 + 200
	# u = metres from the inner (arch) end; walls crumble toward the outer end
	var h:float=1.6
	if u>3.0:
		h=1.6-(u-3.0)*0.2+(W._h(sd+int(u*3.0))-0.5)*0.25
	if u>1.4 and u<2.1:
		h=minf(h,1.36)
	return clampf(h,0.42,1.6)

static func orchard(p:Node3D)->void:
	var st:SurfaceTool=W._st()
	var stone:Array=[Color("9c927e"),Color("8a8272"),Color("a79c84"),Color("948a78"),Color("857d6f")]
	var mortar:Color=Color("5e584e")
	var moss:Color=Color("5f7c3f")
	var lichen:Color=Color("a8a672")
	var zc:float=-17.0
	for side in [-1.0,1.0]:
		var sf:float=side
		var sd:int=int(sf*50.0)+200
		var x0:float=sf*1.0
		# footing plinth
		_wall_course_footing(st,sf,zc)
		var y:float=0.18
		var k:int=0
		while y<1.58:
			var hg:float=minf(0.2+W._h(sd+k*7)*0.08,1.6-y)
			if hg<0.08: break
			var u:float=0.0
			if k%2==1: u=-0.22
			var s:int=0
			while u<8.0:
				var ln:float=0.36+W._h(sd+k*31+s*7)*0.38
				var ua:float=maxf(u,0.0)
				var ub:float=minf(u+ln,8.0)
				u+=ln
				s+=1
				if ub-ua<0.12: continue
				var um:float=(ua+ub)*0.5
				var top:float=wall_height(um,int(sf))
				if y+hg>top+0.05: continue
				var cx:float=x0+sf*um
				var hl:float=(ub-ua)*0.5
				var hid:int=sd+k*57+s*13
				# recessed mortar bed behind each stone
				W._box(st,Vector3(cx,y+hg*0.5,zc),Basis(),Vector3(hl,hg*0.5,0.5),mortar)
				if W._h(hid)>0.94 and k>0 and k<5: continue # lost stone, mortar left showing
				var c:Color=stone[s%5].lerp(stone[(k+s)%5],W._h(hid+1)*0.5)
				var istop:bool=y+hg>top-0.2
				if istop: c=c.lerp(moss,0.25+W._h(hid+2)*0.35)
				if k==0: c=c.lerp(moss,0.3)
				if W._h(hid+3)>0.85: c=c.lerp(lichen,0.35)
				var jz:float=(W._h(hid+4)-0.5)*0.035
				var rot:Basis=Basis.from_euler(Vector3((W._h(hid+5)-0.5)*0.03,(W._h(hid+6)-0.5)*0.04,(W._h(hid+7)-0.5)*0.03))
				var tp:float=0.94+W._h(hid+8)*0.05
				W._box(st,Vector3(cx,y+hg*0.5,zc+jz),rot,Vector3(hl-0.012,hg*0.5-0.01,0.55-0.015),c,tp)
				if istop and W._h(hid+9)>0.35:
					# moss cushion over the broken top
					W._box(st,Vector3(cx+(W._h(hid)-0.5)*0.1,y+hg+0.018,zc+jz),Basis(Vector3.UP,W._h(hid)*0.5),Vector3(hl*0.8,0.03,0.42),moss.lerp(Color("7f9e4c"),W._h(hid+10)),0.6)
			y+=hg
			k+=1
		# coping slabs survive only on the intact inner run
		var cu:float=0.0
		var ci:int=0
		while cu<2.9:
			var cl:float=0.55+W._h(sd+ci*3)*0.25
			var cm:float=cu+cl*0.5
			if not (cm>1.4 and cm<2.1):
				var cc:Color=Color("aca189").lerp(moss,W._h(sd+ci)*0.45)
				W._box(st,Vector3(x0+sf*cm,1.645,zc),Basis(Vector3.UP,(W._h(sd+ci*5)-0.5)*0.05),Vector3(cl*0.5-0.015,0.05,0.62),cc,0.92)
			cu+=cl
			ci+=1
		# rubble at the crumbled end
		for r in range(9):
			var rid:int=sd+r*17
			var rx:float=x0+sf*(4.0+W._h(rid)*4.2)
			var rz:float=zc+0.75+W._h(rid+1)*0.9
			if W._h(rid+2)>0.5: rz=zc-0.75-W._h(rid+1)*0.7
			var b:Basis=Basis.from_euler(Vector3(W._h(rid+3)*0.5,W._h(rid+4)*3.0,W._h(rid+5)*0.4))
			var sz:Vector3=Vector3(0.22,0.11,0.17)*(0.6+W._h(rid+6)*0.7)
			W._box(st,Vector3(rx,sz.y*0.85,rz),b,sz,stone[r%5].lerp(moss,W._h(rid+7)*0.4),0.82)
		# ivy climbing the front face and spilling over the top
		for v in range(3):
			var vu:float=0.6+float(v)*2.3+W._h(sd+v)*0.6
			_ivy(st,Vector3(x0+sf*vu,0.05,zc+0.575),sf,sd+v*101,wall_height(vu,int(sf)))
		# carved orchard emblem near the arch
		_emblem(st,Vector3(x0+sf*0.95,0.95,zc+0.555))
	W._commit(p,st,false,"OrchardWalls")

static func _wall_course_footing(st:SurfaceTool,sf:float,zc:float)->void:
	var u:float=0.0
	var i:int=0
	while u<8.05:
		var ln:float=0.7+W._h(i*19+int(sf*7.0))*0.4
		var ub:float=minf(u+ln,8.1)
		var c:Color=Color("6f6a5e").lerp(Color("5f7c3f"),W._h(i*3)*0.35)
		W._box(st,Vector3(sf*(1.0+(u+ub)*0.5),0.09,zc),Basis(),Vector3((ub-u)*0.5-0.01,0.09,0.64),c,0.93)
		u=ub
		i+=1

static func _ivy(st:SurfaceTool,base:Vector3,sf:float,sd:int,top:float)->void:
	var prev:Vector3=base
	var stem:Color=Color("4f4230")
	var steps:int=int((top-0.05)/0.11)
	for i in range(1,steps+4):
		var p:Vector3
		var t:float=float(i)
		if i<=steps:
			p=Vector3(base.x+sin(t*0.9+float(sd))*0.16*sf,base.y+t*0.11,base.z)
		else:
			var o:float=float(i-steps)
			p=Vector3(prev.x+0.03*sf,top+0.03,base.z-o*0.17)
		_tube_safe(st,prev,p,0.016-minf(t,10.0)*0.0006,stem)
		var nl:int=2
		if W._h(sd+i)>0.5: nl=3
		for l in range(nl):
			var a:float=float(l)*2.4+t*1.3+float(sd)
			var d:Vector3=Vector3(cos(a),absf(sin(a))*0.5+0.2,0.0).normalized()
			var sd2:Vector3=Vector3(-d.y,d.x,0.0).normalized()
			var c:Color=Color("4e7a38").lerp(Color("86ad55"),W._h(sd+i*3+l))
			if W._h(sd+i*7+l)>0.88: c=c.lerp(Color("b2703c"),0.55)
			var lp:Vector3=p+Vector3(0,0,0.025)
			if i>steps: lp=p+Vector3(0,0.02,0)
			W._leaf(st,lp,(d+Vector3(0,0,0.5)).normalized(),sd2,0.11+W._h(sd+i+l)*0.06,0.05,c)
		prev=p

static func _tube_safe(st:SurfaceTool,a:Vector3,b:Vector3,r:float,col:Color)->void:
	W._tube(st,a,b,maxf(r,0.007),maxf(r*0.9,0.006),4,col,false)

static func _emblem(st:SurfaceTool,c:Vector3)->void:
	var rim:Color=Color("b8ad93")
	var field:Color=Color("8e8574")
	# roundel back plate and raised wreath rim
	W._tube(st,c+Vector3(0,0,-0.01),c+Vector3(0,0,0.03),0.34,0.34,16,field)
	for i in range(14):
		var a:float=TAU*float(i)/14.0
		var pp:Vector3=c+Vector3(cos(a)*0.3,sin(a)*0.3,0.04)
		W._box(st,pp,Basis(Vector3.BACK,a+0.5),Vector3(0.05,0.026,0.018),rim.lerp(Color("9a8f78"),float(i%2)*0.5),0.7)
	# apple in relief
	var ac:Vector3=c+Vector3(0,-0.02,0.035)
	_blob(st,ac+Vector3(-0.045,0,0),Vector3(0.1,0.13,0.04),Color("c4b79a"),5)
	_blob(st,ac+Vector3(0.045,0,0),Vector3(0.1,0.13,0.04),Color("bdb093"),5)
	W._tube(st,ac+Vector3(0,0.1,0.02),ac+Vector3(0.02,0.19,0.03),0.012,0.009,5,Color("9a8d72"))
	W._leaf(st,ac+Vector3(0.02,0.16,0.04),Vector3(0.8,0.5,0).normalized(),Vector3(0,0,1).cross(Vector3(0.8,0.5,0).normalized()),0.13,0.045,Color("a6a184"))
	W._leaf(st,ac+Vector3(0.0,0.15,0.04),Vector3(-0.85,0.35,0).normalized(),Vector3(0,0,-1).cross(Vector3(-0.85,0.35,0).normalized()),0.09,0.035,Color("9d987c"))
	# carved blossom pair beneath
	for s in [-1.0,1.0]:
		var sf:float=s
		var bc:Vector3=c+Vector3(sf*0.17,-0.19,0.04)
		for k in range(5):
			var a:float=TAU*float(k)/5.0
			W._box(st,bc+Vector3(cos(a),sin(a),0)*0.022,Basis(Vector3.BACK,a),Vector3(0.018,0.011,0.008),Color("c9bea3"),0.8)

# ---------- hollow seal ----------
static func seal(n:Node3D,key:String)->MeshInstance3D:
	var st:SurfaceTool=W._st()
	var gl:SurfaceTool=W._st()
	var accent:Color=Color("e6aa72")
	if key=="song": accent=Color("87daed")
	var dark:Color=Color("4c5568")
	var slate:Color=Color("6f7d8e")
	var pale:Color=Color("98a7b2")
	var brass:Color=Color("a8874e")
	# stepped octagonal plinth (8-sided tubes)
	W._tube(st,Vector3(0,0,0),Vector3(0,0.12,0),0.8,0.78,8,dark.darkened(0.15))
	W._tube(st,Vector3(0,0.12,0),Vector3(0,0.3,0),0.68,0.64,8,dark)
	W._tube(st,Vector3(0,0.3,0),Vector3(0,0.42,0),0.56,0.5,8,slate)
	# chipped corners and wear
	for i in range(8):
		var a:float=TAU*float(i)/8.0+TAU/16.0
		var fid:int=i*7+key.length()
		if W._h(fid)>0.6:
			W._box(st,Vector3(cos(a)*0.74,0.135,sin(a)*0.74),Basis(Vector3.UP,-a),Vector3(0.07,0.018,0.05),Color("5f7c3f").lerp(dark,0.4),0.6)
	# luminous runes on each plinth face
	for i in range(8):
		var a:float=TAU*float(i)/8.0
		var fb:Basis=Basis(Vector3.UP,-a+PI*0.5)
		var nrm:Vector3=Vector3(cos(a),0,sin(a))
		var fc:Vector3=nrm*0.672*cos(PI/8.0)+Vector3(0,0.21,0)
		var g:int=i*3+key.length()
		W._box(gl,fc,fb,Vector3(0.008,0.055,0.006),accent)
		if W._h(g)>0.4: W._box(gl,fc+fb*Vector3(0.03,0.02,0),fb*Basis(Vector3.BACK,0.7),Vector3(0.028,0.006,0.006),accent)
		if W._h(g+1)>0.4: W._box(gl,fc+fb*Vector3(-0.03,-0.025,0),fb*Basis(Vector3.BACK,-0.7),Vector3(0.028,0.006,0.006),accent)
		W._box(gl,fc+fb*Vector3(0,-0.07,0),fb,Vector3(0.012,0.006,0.006),accent.lightened(0.3))
	# three carved twisted legs bowing outward
	for leg in range(3):
		var la:float=TAU*float(leg)/3.0+PI*0.5
		var dir:Vector3=Vector3(cos(la),0,sin(la))
		var prevs:Array=[]
		for sidx in range(2):
			prevs.append(Vector3.ZERO)
		var segs:int=12
		for j in range(segs+1):
			var t:float=float(j)/float(segs)
			var y:float=0.42+t*0.72
			var rad:float=0.32-t*0.2+sin(t*PI)*0.12
			var ax:Vector3=dir*rad+Vector3(0,y,0)
			var thick:float=0.034-t*0.008
			for sidx in range(2):
				var tw:float=t*TAU*1.6+float(sidx)*PI+float(leg)
				var tang:Vector3=Vector3(-dir.z,0,dir.x)
				var o:Vector3=(tang*cos(tw)+dir*sin(tw))*0.03
				var pt:Vector3=ax+o
				if j>0:
					var col:Color=pale.lerp(slate,float(sidx)*0.35)
					W._tube(st,prevs[sidx],pt,thick,thick,5,col,false)
				prevs[sidx]=pt
		# claw foot and collar
		_blob(st,dir*0.32+Vector3(0,0.45,0),Vector3(0.07,0.05,0.07),brass.darkened(0.2),3)
		_blob(st,dir*0.12+Vector3(0,0.86,0),Vector3(0.05,0.04,0.05),brass,3)
	# central spindle with knops
	W._tube(st,Vector3(0,0.42,0),Vector3(0,1.14,0),0.07,0.055,8,slate)
	_blob(st,Vector3(0,0.62,0),Vector3(0.1,0.06,0.1),pale,4)
	_blob(st,Vector3(0,0.9,0),Vector3(0.11,0.05,0.11),brass,4)
	# cradle bowl
	W._tube(st,Vector3(0,1.1,0),Vector3(0,1.2,0),0.16,0.34,8,pale)
	W._tube(st,Vector3(0,1.2,0),Vector3(0,1.25,0),0.36,0.35,8,slate.lightened(0.1))
	for i in range(8):
		var a:float=TAU*float(i)/8.0
		W._box(st,Vector3(cos(a)*0.3,1.29,sin(a)*0.3),Basis(Vector3.UP,-a),Vector3(0.03,0.05,0.02),brass,0.4)
		W._box(gl,Vector3(cos(a+TAU/16.0)*0.358,1.225,sin(a+TAU/16.0)*0.358),Basis(Vector3.UP,-a-TAU/16.0+PI*0.5),Vector3(0.04,0.006,0.004),accent)
	W._commit(n,st,false,"SealPedestal")
	W._commit(n,gl,true,"SealRunes")
	# separate bright gemstone (animated by engineering)
	var gs:SurfaceTool=W._st()
	var tipc:Color=accent.lightened(0.45)
	var sides:int=6
	if key=="song": sides=8
	for i in range(sides):
		var a0:float=TAU*float(i)/float(sides)
		var a1:float=TAU*float(i+1)/float(sides)
		var r:float=0.16
		var b0:Vector3=Vector3(cos(a0)*r,0.0,sin(a0)*r)
		var b1:Vector3=Vector3(cos(a1)*r,0.0,sin(a1)*r)
		var u0:Vector3=Vector3(cos(a0)*r*0.85,0.12,sin(a0)*r*0.85)
		var u1:Vector3=Vector3(cos(a1)*r*0.85,0.12,sin(a1)*r*0.85)
		var ctr:Vector3=Vector3(0,0.05,0)
		var cf:Color=accent.lerp(tipc,float(i%2)*0.5)
		W._quad(gs,b0,b1,u1,u0,ctr,cf)
		var nt:Vector3=(u1-u0).cross(Vector3(0,0.34,0)-u0).normalized()
		if nt.dot(u0-ctr)<0.0: nt=-nt
		W._tri(gs,u0,u1,Vector3(0,0.34,0),nt,tipc)
		var nb:Vector3=(b1-b0).cross(Vector3(0,-0.16,0)-b0).normalized()
		if nb.dot(b0-ctr)<0.0: nb=-nb
		W._tri(gs,b0,b1,Vector3(0,-0.16,0),nb,accent.darkened(0.15))
	var gem:MeshInstance3D=MeshInstance3D.new()
	gem.name="SealGem"
	gem.mesh=gs.commit()
	var gm:StandardMaterial3D=StandardMaterial3D.new()
	gm.vertex_color_use_as_albedo=true
	gm.emission_enabled=true
	gm.emission=accent
	gm.emission_energy_multiplier=1.6
	gm.metallic=0.2
	gm.roughness=0.15
	gem.material_override=gm
	gem.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	gem.position=Vector3(0,1.42,0)
	n.add_child(gem)
	return gem

# ---------- prism vault ----------
static func vault(n:Node3D)->void:
	var st:SurfaceTool=W._st()
	var gl:SurfaceTool=W._st()
	var stone:Color=Color("64758a")
	var deep:Color=Color("39465d")
	var trim:Color=Color("8a9aae")
	var gold:Color=Color("c7a35a")
	var amethyst:Color=Color("aa8bb5")
	# stepped dais (fits 2.9 x 1.5)
	W._box(st,Vector3(0,0.06,0),Basis(),Vector3(1.45,0.06,0.75),stone.darkened(0.2))
	W._box(st,Vector3(0,0.18,-0.02),Basis(),Vector3(1.32,0.07,0.66),stone,0.98)
	for i in range(7):
		var x:float=-1.2+float(i)*0.4
		W._box(st,Vector3(x,0.075,0.752),Basis(),Vector3(0.19,0.05,0.01),stone.lerp(trim,W._h(i)*0.4))
	# reliquary body: recessed core plus fluted pilasters
	W._box(st,Vector3(0,0.86,-0.02),Basis(),Vector3(0.9,0.61,0.42),deep)
	for s in [-1.0,1.0]:
		var sf:float=s
		for k in range(2):
			var px:float=sf*(0.98-float(k)*0.3)
			W._box(st,Vector3(px,0.3,0),Basis(),Vector3(0.12,0.05,0.48),trim)
			W._box(st,Vector3(px,0.88,0),Basis(),Vector3(0.09,0.55,0.44),stone.lerp(trim,0.3+float(k)*0.2),0.92)
			for f in range(3):
				W._box(st,Vector3(px-0.05+float(f)*0.05,0.88,0.445),Basis(),Vector3(0.012,0.48,0.008),deep.lightened(0.1))
			W._box(st,Vector3(px,1.47,0),Basis(),Vector3(0.12,0.05,0.48),trim,1.1)
	# arched door niche with glowing seams
	var dz:float=0.41
	W._box(st,Vector3(0,0.75,dz),Basis(),Vector3(0.42,0.42,0.02),Color("2c3548"))
	var cnt:int=9
	for i in range(cnt):
		var a0:float=PI*float(i)/float(cnt)+0.01
		var a1:float=PI*float(i+1)/float(cnt)-0.01
		var p:PackedVector3Array=PackedVector3Array()
		for z in [dz-0.02,dz+0.06]:
			var zf:float=z
			p.append(Vector3(cos(a0)*0.42,1.17+sin(a0)*0.42,zf))
			p.append(Vector3(cos(a0)*0.54,1.17+sin(a0)*0.54,zf))
			p.append(Vector3(cos(a1)*0.54,1.17+sin(a1)*0.54,zf))
			p.append(Vector3(cos(a1)*0.42,1.17+sin(a1)*0.42,zf))
		var vc:Color=trim.lerp(stone,W._h(i*5)*0.5)
		if i==cnt/2: vc=gold
		W._hex(st,p,vc)
	W._box(st,Vector3(0,1.38,dz+0.02),Basis(),Vector3(0.4,0.2,0.01),Color("2c3548"))
	for s in [-1.0,1.0]:
		var sf:float=s
		W._box(st,Vector3(sf*0.21,0.75,dz+0.035),Basis(),Vector3(0.19,0.4,0.02),Color("4a5874").lerp(amethyst,0.15))
		for r in range(3):
			W._box(st,Vector3(sf*0.21,0.48+float(r)*0.27,dz+0.06),Basis(),Vector3(0.17,0.016,0.01),gold.darkened(0.15))
		W._box(gl,Vector3(sf*0.21,1.0,dz+0.06),Basis(Vector3.BACK,PI*0.25),Vector3(0.04,0.04,0.006),Color("98e9ed"))
	W._box(gl,Vector3(0,0.75,dz+0.04),Basis(),Vector3(0.008,0.4,0.006),Color("b8f4f2"))
	W._box(gl,Vector3(0,1.38,dz+0.035),Basis(),Vector3(0.12,0.12,0.004),Color("98e9ed"))
	# cornice and amethyst-banded crown drum
	W._box(st,Vector3(0,1.55,-0.02),Basis(),Vector3(1.12,0.06,0.52),trim,1.04)
	W._tube(st,Vector3(0,1.6,-0.02),Vector3(0,1.72,-0.02),0.82,0.74,12,amethyst)
	W._tube(st,Vector3(0,1.72,-0.02),Vector3(0,1.78,-0.02),0.62,0.58,12,gold)
	for i in range(12):
		var a:float=TAU*float(i)/12.0
		W._box(gl,Vector3(cos(a)*0.8,1.66,sin(a)*0.79-0.02),Basis(Vector3.UP,-a+PI*0.5),Vector3(0.05,0.012,0.006),Color("c9b4ff"))
	# prism heart cluster
	var crys:Array=[[0.0,0.0,0.85,0.17,0.0],[0.2,0.08,0.55,0.11,0.3],[-0.22,0.05,0.6,0.12,-0.28],[0.05,-0.2,0.48,0.1,-0.15],[-0.08,0.18,0.42,0.09,0.2]]
	for c in crys:
		var base:Vector3=Vector3(float(c[0]),1.76,float(c[1])-0.02)
		var tilt:Basis=Basis.from_euler(Vector3(float(c[1])*0.9,0.4,-float(c[4])))
		var hgt:float=float(c[2])
		var r:float=float(c[3])
		for i in range(6):
			var a0:float=TAU*float(i)/6.0
			var a1:float=TAU*float(i+1)/6.0
			var b0:Vector3=base+tilt*Vector3(cos(a0)*r,0,sin(a0)*r)
			var b1:Vector3=base+tilt*Vector3(cos(a1)*r,0,sin(a1)*r)
			var u0:Vector3=base+tilt*Vector3(cos(a0)*r*0.9,hgt*0.7,sin(a0)*r*0.9)
			var u1:Vector3=base+tilt*Vector3(cos(a1)*r*0.9,hgt*0.7,sin(a1)*r*0.9)
			var tip:Vector3=base+tilt*Vector3(0,hgt,0)
			var ctr:Vector3=base+tilt*Vector3(0,hgt*0.4,0)
			var cc:Color=Color("98e9ed").lerp(Color("e6fbff"),float(i%2)*0.5)
			W._quad(gl,b0,b1,u1,u0,ctr,cc)
			var nt:Vector3=(u1-u0).cross(tip-u0).normalized()
			if nt.dot(u0-ctr)<0.0: nt=-nt
			W._tri(gl,u0,u1,tip,nt,Color("f2feff"))
	W._commit(n,st,false,"PrismVault")
	W._commit(n,gl,true,"PrismVaultGlow")

# ---------- prism veil ----------
static func veil(n:Node3D)->void:
	var st:SurfaceTool=W._st()
	var gl:SurfaceTool=W._st()
	var z:float=0.63
	var iron:Color=Color("3e4656")
	var gold:Color=Color("c7a35a")
	# emitter posts with crystal finials
	for s in [-1.0,1.0]:
		var sf:float=s
		var x:float=sf*1.17
		W._tube(st,Vector3(x,0.18,z),Vector3(x,1.75,z),0.05,0.04,6,iron)
		W._tube(st,Vector3(x,0.18,z),Vector3(x,0.34,z),0.08,0.07,6,gold.darkened(0.2))
		_blob(st,Vector3(x,1.78,z),Vector3(0.06,0.04,0.06),gold,3)
		W._tube(gl,Vector3(x,1.8,z),Vector3(x,1.98,z),0.05,0.0,5,Color("b8f4f2"),false)
		for r in range(4):
			W._box(gl,Vector3(x,0.5+float(r)*0.33,z),Basis(Vector3.UP,PI*0.25),Vector3(0.03,0.04,0.03),Color("75d8e7"))
	# hex lattice of light strands
	var hx:float=0.19
	var row:int=0
	var yy:float=0.3
	while yy<1.75:
		var off:float=0.0
		if row%2==1: off=hx*0.5
		var xx:float=-1.08+off
		while xx<1.09:
			var ctr:Vector3=Vector3(xx,yy,z)
			for k in range(6):
				var a0:float=PI/6.0+TAU*float(k)/6.0
				var a1:float=PI/6.0+TAU*float(k+1)/6.0
				var p0:Vector3=ctr+Vector3(cos(a0),sin(a0),0)*hx*0.56
				var p1:Vector3=ctr+Vector3(cos(a1),sin(a1),0)*hx*0.56
				if absf(p0.x)<1.1 and absf(p1.x)<1.1 and p0.y<1.8 and p1.y<1.8 and p0.y>0.2 and p1.y>0.2:
					W._tube(gl,p0,p1,0.005,0.005,3,Color("a6f1f6"),false)
			xx+=hx
		yy+=hx*0.86
		row+=1
	W._commit(n,st,false,"VeilEmitters")
	W._commit(n,gl,true,"VeilLattice")
	# shimmering additive sheet
	var sh:SurfaceTool=W._st()
	var nu:int=12
	var nv:int=8
	for j in range(nv):
		for i in range(nu):
			for q in [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]]:
				var u:float=float(i+int(q[0]))/float(nu)
				var v:float=float(j+int(q[1]))/float(nv)
				var edge:float=minf(minf(u,1.0-u),minf(v,1.0-v))*4.0
				var a:float=0.18+0.25*(1.0-clampf(edge,0.0,1.0))
				sh.set_color(Color(0.46,0.85,0.91,a))
				sh.set_uv(Vector2(u,v))
				sh.set_normal(Vector3.BACK)
				sh.add_vertex(Vector3(-1.12+u*2.24,0.2+v*1.6,z))
	var mi:MeshInstance3D=MeshInstance3D.new()
	mi.name="VeilSheet"
	mi.mesh=sh.commit()
	var s2:Shader=Shader.new()
	s2.code=VEIL_SHADER
	var sm:ShaderMaterial=ShaderMaterial.new()
	sm.shader=s2
	mi.material_override=sm
	mi.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.add_child(mi)

# ---------- matchbox case ----------
static func goods(n:Node3D)->void:
	var st:SurfaceTool=W._st()
	var gl:SurfaceTool=W._st()
	var hx:float=0.08
	var hy:float=0.0275
	var hz:float=0.11
	var t:float=0.0025
	var red:Color=Color("b4452e")
	var cream:Color=Color("f0d9a8")
	var card:Color=Color("8a3a26")
	# open sleeve: top, bottom, two sides (ends open along Z for the tray)
	W._box(st,Vector3(0,hy-t*0.5,0),Basis(),Vector3(hx,t*0.5,hz),red)
	W._box(st,Vector3(0,-hy+t*0.5,0),Basis(),Vector3(hx,t*0.5,hz),card)
	W._box(st,Vector3(0,-hy-0.0004,0.035),Basis(),Vector3(hx*0.98,0.0004,0.012),red.darkened(0.1)) # glued seam flap
	for s in [-1.0,1.0]:
		var sf:float=s
		W._box(st,Vector3(sf*(hx-t*0.5),0,0),Basis(),Vector3(t*0.5,hy-t,hz),card)
		# striker strip with gritty bands
		W._box(st,Vector3(sf*(hx+0.0006),0,0),Basis(),Vector3(0.0006,hy*0.66,hz*0.86),Color("4a3a36"))
		for g in range(18):
			var gz:float=-hz*0.8+float(g)*hz*1.6/17.0
			var gy:float=(W._h(g*3+int(sf*5.0))-0.5)*0.02
			W._box(st,Vector3(sf*(hx+0.0013),gy,gz),Basis(),Vector3(0.0004,0.004,0.0035),Color("6b524a").lerp(Color("a07a5e"),W._h(g)))
		# scorch marks from past strikes
		W._box(st,Vector3(sf*(hx+0.0019),0.004,-0.02+sf*0.03),Basis(),Vector3(0.0002,0.006,0.012),Color("2a2020"))
	# label: cream panel with scalloped border
	var ly:float=hy+0.0004
	W._box(st,Vector3(0,ly,0),Basis(),Vector3(hx*0.84,0.0004,hz*0.86),cream)
	for i in range(14):
		var zz:float=-hz*0.82+float(i)*hz*1.64/13.0
		for s in [-1.0,1.0]:
			var sf:float=s
			W._box(st,Vector3(sf*hx*0.84,ly+0.0003,zz),Basis(Vector3.UP,PI*0.25),Vector3(0.005,0.0004,0.005),Color("d8a24e"))
	# strawberry illustration (front half of the label)
	var sc:Vector3=Vector3(0,ly+0.002,0.035)
	_blob(st,sc,Vector3(0.03,0.004,0.036),Color("d23a2c"),4)
	for k in range(12):
		var a:float=float(k)*2.39
		var rr:float=0.008+W._h(k)*0.017
		W._box(st,sc+Vector3(cos(a)*rr,0.0042,sin(a)*rr*1.1+0.004),Basis(),Vector3(0.0018,0.0006,0.0024),Color("f2d27a"))
	for k in range(5):
		var a:float=-PI*0.5+float(k-2)*0.55
		var d:Vector3=Vector3(cos(a),0,sin(a))
		W._leaf(st,sc+Vector3(0,0.005,-0.03),d,Vector3(-d.z,0,d.x),0.018,0.007,Color("4f8a3c"))
	W._tube(st,sc+Vector3(0,0.005,-0.032),sc+Vector3(0.006,0.006,-0.05),0.0018,0.0015,4,Color("5c7a34"))
	# firefly emblem (rear half): body, wings, glowing lantern
	var fc:Vector3=Vector3(0,ly+0.0015,-0.045)
	_blob(st,fc,Vector3(0.006,0.002,0.014),Color("3a2e2a"),3)
	_blob(st,fc+Vector3(0,0,-0.017),Vector3(0.006,0.0022,0.006),Color("3a2e2a"),3)
	for s in [-1.0,1.0]:
		var sf:float=s
		var d:Vector3=Vector3(sf*0.8,0,0.35).normalized()
		W._leaf(st,fc+Vector3(0,0.0025,-0.004),d,Vector3(-d.z,0,d.x),0.024,0.008,Color("e8eef0"))
		W._tube(st,fc+Vector3(sf*0.002,0.001,-0.021),fc+Vector3(sf*0.008,0.001,-0.031),0.0007,0.0006,3,Color("3a2e2a"))
	_blob(gl,fc+Vector3(0,0.0004,0.016),Vector3(0.0062,0.0024,0.008),Color("ffe27a"),3)
	for k in range(6):
		var a:float=TAU*float(k)/6.0
		W._box(gl,fc+Vector3(cos(a)*0.016,0.0004,0.016+sin(a)*0.016),Basis(),Vector3(0.0012,0.0004,0.0012),Color("fff1b0"))
	# worn corners: slightly lighter scuffs at the open edges
	for s in [-1.0,1.0]:
		for e in [-1.0,1.0]:
			var sf:float=s
			var ef:float=e
			W._box(st,Vector3(sf*(hx-0.006),hy+0.0002,ef*(hz-0.004)),Basis(),Vector3(0.006,0.0003,0.004),red.lightened(0.25))
	W._commit(n,st,false,"MatchboxCase")
	W._commit(n,gl,true,"MatchboxFirefly")
