extends RefCounted
## Wayside art: voussoir arches, supply crate and authored zone dressings.
## Procedural ArrayMesh, vertex coloured, batched per assembly. Y up, front +Z, meters.

const CLOTH_SHADER:String = """
shader_type spatial;
render_mode cull_disabled;
void vertex(){
	float w = UV.y;
	float t = TIME;
	VERTEX.z += w * (sin(t*1.7 + UV.y*4.0 + UV.x*2.0)*0.10 + sin(t*2.9 + UV.y*7.5)*0.03);
	VERTEX.x += w * sin(t*1.3 + UV.y*3.0)*0.035;
}
void fragment(){ ALBEDO = COLOR.rgb; ROUGHNESS = 0.88; }
"""

# ---------- core helpers ----------
static func _h(i:int)->float:
	return fposmod(sin(float(i)*12.9898+1.7)*43758.5453,1.0)

static func _st()->SurfaceTool:
	var st:SurfaceTool=SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	return st

static func _commit(n:Node3D,st:SurfaceTool,glow:bool,nm:String)->MeshInstance3D:
	var m:StandardMaterial3D=StandardMaterial3D.new()
	m.vertex_color_use_as_albedo=true
	m.roughness=0.85
	if glow:
		m.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
	var mi:MeshInstance3D=MeshInstance3D.new()
	mi.name=nm
	mi.mesh=st.commit()
	mi.material_override=m
	if glow:
		mi.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.add_child(mi)
	return mi

static func _tone(c:Color,nrm:Vector3,j:float)->Color:
	var k:float=0.8+0.2*(nrm.y*0.5+0.5)+j
	return Color(c.r*k,c.g*k,c.b*k,c.a)

static func _tri(st:SurfaceTool,a:Vector3,b:Vector3,c:Vector3,n:Vector3,col:Color)->void:
	var bb:Vector3=b
	var cc:Vector3=c
	if (b-a).cross(c-a).dot(n)>0.0: # Godot front faces are clockwise
		bb=c
		cc=b
	st.set_color(col)
	st.set_normal(n)
	st.add_vertex(a)
	st.add_vertex(bb)
	st.add_vertex(cc)

static func _quad(st:SurfaceTool,a:Vector3,b:Vector3,c:Vector3,d:Vector3,ctr:Vector3,col:Color)->void:
	var n:Vector3=(c-a).cross(d-b).normalized()
	if n.dot((a+b+c+d)*0.25-ctr)<0.0:
		n=-n
	var t:Color=_tone(col,n,0.0)
	_tri(st,a,b,c,n,t)
	_tri(st,a,c,d,n,t)

const FACES:Array=[[0,1,2,3],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
static func _hex(st:SurfaceTool,p:PackedVector3Array,col:Color)->void:
	var ctr:Vector3=Vector3.ZERO
	for v in p: ctr+=v
	ctr/=8.0
	for f in FACES:
		_quad(st,p[f[0]],p[f[1]],p[f[2]],p[f[3]],ctr,col)

static func _box(st:SurfaceTool,c:Vector3,b:Basis,h:Vector3,col:Color,taper:float=1.0)->void:
	var p:PackedVector3Array=PackedVector3Array()
	var sg:Array=[[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]]
	for s in sg:
		var k:float=1.0
		if int(s[1])>0: k=taper
		p.append(c+b*Vector3(float(s[0])*h.x*k,float(s[1])*h.y,float(s[2])*h.z*k))
	_hex(st,p,col)

static func _tube(st:SurfaceTool,a:Vector3,b:Vector3,r0:float,r1:float,sides:int,col:Color,caps:bool=true)->void:
	var ax:Vector3=(b-a)
	if ax.length()<0.0001: return
	ax=ax.normalized()
	var up:Vector3=Vector3.UP
	if absf(ax.dot(up))>0.9: up=Vector3.RIGHT
	var u:Vector3=ax.cross(up).normalized()
	var v:Vector3=ax.cross(u)
	var mid:Vector3=(a+b)*0.5
	for i in range(sides):
		var t0:float=TAU*float(i)/float(sides)
		var t1:float=TAU*float(i+1)/float(sides)
		var d0:Vector3=u*cos(t0)+v*sin(t0)
		var d1:Vector3=u*cos(t1)+v*sin(t1)
		_quad(st,a+d0*r0,a+d1*r0,b+d1*r1,b+d0*r1,mid,col)
		if caps:
			_tri(st,a,a+d0*r0,a+d1*r0,-ax,_tone(col,-ax,0.0))
			_tri(st,b,b+d1*r1,b+d0*r1,ax,_tone(col,ax,0.0))

static func _ring(st:SurfaceTool,c:Vector3,b:Basis,rr:float,r:float,col:Color)->void:
	var prev:Vector3=c+b*Vector3(rr*1.35,0,0)
	for i in range(1,9):
		var t:float=TAU*float(i)/8.0
		var p:Vector3=c+b*Vector3(cos(t)*rr*1.35,sin(t)*rr,0)
		_tube(st,prev,p,r,r,4,col,false)
		prev=p

static func _leaf(st:SurfaceTool,p:Vector3,dir:Vector3,side:Vector3,ln:float,wid:float,col:Color)->void:
	var tip:Vector3=p+dir*ln
	var m:Vector3=p+dir*ln*0.45
	var l:Vector3=m+side*wid
	var r:Vector3=m-side*wid
	var n:Vector3=dir.cross(side).normalized()
	var off:Vector3=n*0.002
	var t:Color=_tone(col,n,0.0)
	_tri(st,p+off,l+off,tip+off,n,t)
	_tri(st,p+off,tip+off,r+off,n,t)
	var bk:Color=t.darkened(0.15)
	_tri(st,p-off,l-off,tip-off,-n,bk)
	_tri(st,p-off,tip-off,r-off,-n,bk)

# ---------- arch ----------
static func arch(n:Node3D,radius:float,color:String,broken:bool)->Array[PackedVector3Array]:
	var stones: Array[PackedVector3Array] = []
	var st:SurfaceTool=_st()
	var base:Color=Color(color)
	var moss:Color=Color("5f7c3f")
	var hw:float=0.39
	var hd:float=0.47
	var sd:int=int(radius*97.0)
	for s in [-1.0,1.0]:
		var sf:float=s
		var x:float=sf*radius
		_box(st,Vector3(x,0.07,0),Basis(),Vector3(hw+0.13,0.07,hd+0.13),base.darkened(0.25))
		_box(st,Vector3(x,0.23,0),Basis(),Vector3(hw+0.07,0.09,hd+0.07),base.darkened(0.14),0.94)
		var y:float=0.32
		var k:int=0
		while y<2.77:
			var hg:float=minf(0.32+_h(sd+k*7+int(sf*3.0))*0.18,2.78-y)
			var j:float=(_h(sd+k*13+int(sf*5.0))-0.5)*0.035
			var c:Color=base.lerp(Color("8c8070"),_h(sd+k*3)*0.25)
			if broken and _h(k*11+int(sf))>0.55: c=c.lerp(moss,0.35+0.3*(1.0-y/2.8))
			_box(st,Vector3(x+j,y+hg*0.5,j*0.5),Basis(Vector3.UP,j*1.2),Vector3(hw-0.012,hg*0.5-0.014,hd-0.012),c)
			y+=hg
			k+=1
		_box(st,Vector3(x,2.85,0),Basis(),Vector3(hw+0.04,0.07,hd+0.04),base.lightened(0.06),1.08)
		_box(st,Vector3(x,2.985,0),Basis(),Vector3(hw+0.09,0.065,hd+0.09),base.lightened(0.1))
	var cnt:int=int(PI*radius/0.42)
	if cnt%2==0: cnt+=1
	cnt=maxi(cnt,9)
	var ri:float=radius-hw
	for i in range(cnt):
		var key:bool=i==cnt/2
		if broken and i>=int(float(cnt)*0.58) and i<cnt-2: continue
		var a0:float=PI*float(i)/float(cnt)+0.008
		var a1:float=PI*float(i+1)/float(cnt)-0.008
		var ro:float=radius+hw+(_h(sd+i*5)-0.3)*0.06
		var dd:float=hd
		if key:
			ro+=0.16
			dd+=0.05
		var sag:float=0.0
		if broken and i==int(float(cnt)*0.58)-1: sag=-0.05
		var p:PackedVector3Array=PackedVector3Array()
		for z in [-dd,dd]:
			var zf:float=z
			p.append(Vector3(cos(a0)*ri,3.05+sin(a0)*ri+sag,zf))
			p.append(Vector3(cos(a0)*ro,3.05+sin(a0)*ro+sag,zf))
			p.append(Vector3(cos(a1)*ro,3.05+sin(a1)*ro+sag,zf))
			p.append(Vector3(cos(a1)*ri,3.05+sin(a1)*ri+sag,zf))
		var c:Color=base.lerp(Color("a39880"),_h(sd+i*17)*0.3)
		if key: c=base.lightened(0.12)
		if broken and _h(i*23)>0.5: c=c.lerp(moss,0.4)
		_hex(st,p,c)
		stones.append(p)
	if broken:
		for r in range(5):
			var rx:float=-radius+0.6+_h(r*31)*1.6
			var rz:float=0.8+_h(r*7)*0.9
			var b:Basis=Basis.from_euler(Vector3(_h(r*3)*0.6,_h(r*5)*3.0,_h(r*9)*0.5))
			var sz:Vector3=Vector3(0.36,0.2,0.4)*(0.6+_h(r*13)*0.5)
			_box(st,Vector3(rx,sz.y*0.8,rz),b,sz,base.lerp(moss,0.3+_h(r)*0.3),0.85)
		for t in range(16):
			var a:float=_h(t*41)*TAU
			var pp:Vector3=Vector3(-radius+cos(a)*0.62,0.02,sin(a)*0.66)
			_leaf(st,pp,Vector3(cos(a),0.6,sin(a)).normalized(),Vector3(-sin(a),0,cos(a)),0.22,0.05,Color("6f9446"))
	_commit(n,st,false,"VoussoirArch")
	return stones

# ---------- crate ----------
static func crate(n:Node3D)->void:
	var st:SurfaceTool=_st()
	var wood:Array=[Color("b08452"),Color("9a7044"),Color("c19560"),Color("a67a4a")]
	var iron:Color=Color("3c3a3e")
	_box(st,Vector3(0,0.5,0),Basis(),Vector3(0.455,0.455,0.455),Color("3a2a1c"))
	for side in range(4):
		var rb:Basis=Basis(Vector3.UP,float(side)*PI*0.5)
		for k in range(4):
			var y:float=0.17+float(k)*0.22
			var c:Color=wood[(k+side)%4]
			_box(st,rb*Vector3(0,y,0.472),rb*Basis(Vector3.FORWARD,(_h(side*9+k)-0.5)*0.012),Vector3(0.4,0.1,0.014),c)
		for sx in [-1.0,1.0]:
			var f:float=sx
			_box(st,rb*Vector3(f*0.43,0.5,0.485),rb,Vector3(0.05,0.5,0.018),Color("8a6038"))
		for yy in [0.05,0.95]:
			var fy:float=yy
			_box(st,rb*Vector3(0,fy,0.488),rb,Vector3(0.38,0.05,0.016),Color("8f643a"))
		var ang:float=atan2(0.78,0.74)
		if side%2==1: ang=-ang
		_box(st,rb*Vector3(0,0.5,0.498),rb*Basis(Vector3.BACK,ang),Vector3(0.5,0.045,0.012),Color("94683c"))
		for cx in [-1.0,1.0]:
			for cy in [0.0,1.0]:
				var fx:float=cx
				var fyy:float=cy
				var yb:float=0.06+fyy*0.88
				_box(st,rb*Vector3(fx*0.44,yb,0.505),rb,Vector3(0.065,0.065,0.006),iron)
				_box(st,rb*Vector3(fx*0.44,yb,0.512),rb,Vector3(0.012,0.012,0.005),Color("6b6660"))
	for k in range(5):
		var x:float=-0.36+float(k)*0.18
		_box(st,Vector3(x,0.988,0),Basis(Vector3.RIGHT,(_h(k*3)-0.5)*0.01),Vector3(0.085,0.014,0.46),wood[k%4])
	_box(st,Vector3(0,1.004,-0.3),Basis(),Vector3(0.47,0.012,0.04),Color("8a6038"))
	_box(st,Vector3(0,1.004,0.3),Basis(),Vector3(0.47,0.012,0.04),Color("8a6038"))
	_commit(n,st,false,"SupplyCrate")

# ---------- zone dressings ----------
static func dress(n:Node3D,id:String)->void:
	match id:
		"pinewood_ruins": _pinewood(n)
		"enchanted_kitchen": _kitchen(n)
		"mushroom_glade": _glade(n)
		"sky_garden": _sky(n)
		"ember_foundry": _foundry(n)

static func _pinewood(n:Node3D)->void:
	var st:SurfaceTool=_st()
	for i in range(5):
		var x:float=-10.0+float(i)*1.3
		var tilt:Basis=Basis.from_euler(Vector3((_h(i*3)-0.5)*0.08,_h(i)*0.6,(_h(i*7)-0.5)*0.1))
		var hgt:float=1.05+_h(i*5)*0.15
		_box(st,Vector3(x,hgt*0.5,7),tilt,Vector3(0.07,hgt*0.5,0.07),Color("7d5a38").lerp(Color("6a6250"),_h(i*2)*0.5))
		_box(st,Vector3(x,hgt+0.06,7)+tilt*Vector3(0,0.0,0),tilt,Vector3(0.072,0.06,0.072),Color("8a6a46"),0.15)
		_box(st,Vector3(x,0.06,7),Basis(),Vector3(0.12,0.06,0.12),Color("6b6a5c"),0.7)
		if i<4:
			for r in range(2):
				var y:float=0.42+float(r)*0.44
				var a:Vector3=Vector3(x+0.05,y+(_h(i*4+r)-0.5)*0.05,7.0+0.06*float(1-2*r))
				var b:Vector3=Vector3(x+1.25,y+(_h(i*4+r+9)-0.5)*0.05,7.0+0.06*float(1-2*r))
				if i==3 and r==1:
					b=Vector3(x+0.75,0.12,7.25)
				_tube(st,a,b,0.05,0.042,5,Color("9c764c").lerp(Color("7f7a62"),_h(i+r*5)*0.4))
	var ivy:Color=Color("5f8a43")
	for side in [-1.0,1.0]:
		var sf:float=side
		var prev:Vector3=Vector3(sf*2.2,0.3,-5.36)
		for i in range(11):
			var p:Vector3=Vector3(sf*2.2+sin(float(i)*1.3+sf)*0.17,0.4+float(i)*0.27,-5.36)
			_tube(st,prev,p,0.018,0.015,4,Color("5a4a32"),false)
			for l in range(3):
				var a:float=float(l)*2.1+float(i)*0.9
				var d:Vector3=Vector3(cos(a),sin(a)*0.6+0.3,0.35).normalized()
				var c:Color=ivy.lerp(Color("8ab456"),_h(i*3+l))
				if _h(i*5+l)>0.8: c=c.lerp(Color("a2683a"),0.5)
				_leaf(st,p,d,Vector3(-d.y,d.x,0).normalized(),0.15+_h(i+l)*0.06,0.06,c)
			prev=p
	_commit(n,st,false,"PinewoodFenceIvy")

static func _kitchen(n:Node3D)->void:
	var st:SurfaceTool=_st()
	_box(st,Vector3(-4.15,3.57,-11.65),Basis(),Vector3(1.15,0.05,0.05),Color("6e4f33"))
	for s in [-1.0,1.0]:
		var sf:float=s
		_box(st,Vector3(-4.15+sf*1.08,3.5,-11.7),Basis(),Vector3(0.04,0.1,0.04),Color("5a3e28"))
	var herbs:Array=[["8aa07a","b8c9a8"],["4f6b45","6f8a5c"],["7e8a5c","9b80c4"],["6e8f55","8fb06c"],["557a3c","6e9448"],["7a9a60","f0e7b8"]]
	for i in range(6):
		var top:Vector3=Vector3(-5.0+float(i)*0.34,3.52,-11.65)
		var hang:float=0.4+_h(i*3)*0.18
		var knot:Vector3=top-Vector3(0,hang,0)
		_tube(st,top,knot,0.008,0.008,3,Color("c8b48a"),false)
		_tube(st,knot+Vector3(0,0.04,0),knot-Vector3(0,0.05,0),0.03,0.034,6,Color("b39a6a"))
		var hc:Color=Color(herbs[i][0])
		var tip:Color=Color(herbs[i][1])
		for k in range(7):
			var a:float=float(k)*0.9+float(i)
			var spread:float=0.05+_h(i*7+k)*0.05
			var end:Vector3=knot+Vector3(cos(a)*spread,-0.3-_h(k+i)*0.08,sin(a)*spread*0.6)
			_tube(st,knot+Vector3(0,0.08,0),end,0.006,0.004,3,Color("6b6b40"),false)
			for l in range(4):
				var t:float=0.3+float(l)*0.2
				var p:Vector3=knot.lerp(end,t)
				var d:Vector3=Vector3(cos(a+float(l)),-1.2,sin(a+float(l))).normalized()
				_leaf(st,p,d,Vector3(-d.z,0,d.x).normalized(),0.06,0.018,hc.lerp(tip,t))
			_box(st,end,Basis(Vector3.UP,a),Vector3(0.012,0.025,0.012),tip)
	_commit(n,st,false,"KitchenHerbs")

static func _glade(n:Node3D)->void:
	var st:SurfaceTool=_st()
	var gl:SurfaceTool=_st()
	for i in range(12):
		var c:Vector3=Vector3(1.0+sin(float(i)*2.4)*3.6,0.06,-3.0+cos(float(i)*2.4)*3.2)
		var r:float=0.24+float(i%3)*0.06
		var notch:float=_h(i*11)*TAU
		var seg:int=14
		var pc:Color=Color("6f9a50").lerp(Color("8fb860"),_h(i))
		for s in range(seg):
			var a0:float=notch+0.3+(TAU-0.6)*float(s)/float(seg)
			var a1:float=notch+0.3+(TAU-0.6)*float(s+1)/float(seg)
			var p0:Vector3=c+Vector3(cos(a0)*r,0.012,sin(a0)*r)
			var p1:Vector3=c+Vector3(cos(a1)*r,0.012,sin(a1)*r)
			var mid:Vector3=c+Vector3(0,0.02,0)
			_tri(st,mid,p0,p1,Vector3.UP,pc.lerp(Color("a4c870"),0.3*float(s%2)))
			_tri(st,c,p0-Vector3(0,0.012,0),p1-Vector3(0,0.012,0),Vector3.DOWN,pc.darkened(0.4))
			_quad(st,p0,p1,p1-Vector3(0,0.014,0),p0-Vector3(0,0.014,0),c,Color("5a7a3c").lerp(Color("9a5a4a"),0.3))
		if i%3==0:
			var fc:Vector3=c+Vector3(0.05,0.03,0.03)
			for k in range(8):
				var a:float=float(k)*TAU/8.0
				var d:Vector3=Vector3(cos(a),0.9,sin(a)).normalized()
				_leaf(st,fc,d,Vector3(-sin(a),0,cos(a)),0.1,0.035,Color("f6dbe6").lerp(Color("e48fb6"),float(k%2)*0.4))
			_box(gl,fc+Vector3(0,0.03,0),Basis(),Vector3(0.025,0.02,0.025),Color("ffd36a"),0.6)
	for i in range(7):
		var v:Vector3=Vector3(-6.0+float(i)*0.26,0,3.0+sin(float(i))*0.3)
		var mid:Vector3=v+Vector3(0.03,0.38,0)
		var top:Vector3=v+Vector3(0.13,0.66,0)
		_tube(st,v,mid,0.014,0.011,4,Color("5f8a5c"))
		_tube(st,mid,top,0.011,0.008,4,Color("6b9466"))
		_leaf(st,v+Vector3(0,0.05,0),Vector3(-0.4,1,0.2).normalized(),Vector3(0,0,1),0.28,0.04,Color("5f8a50"))
		_tube(gl,top+Vector3(0.02,0.0,0),top+Vector3(0.05,-0.13,0),0.03,0.075,8,Color("bfeef0").lerp(Color("e3d6ff"),_h(i)),false)
		_box(gl,top+Vector3(0.05,-0.15,0),Basis(),Vector3(0.01,0.025,0.01),Color("fff3b0"))
	_commit(n,st,false,"GladeLilies")
	_commit(n,gl,true,"GladeGlow")

static func _sky(n:Node3D)->void:
	var st:SurfaceTool=_st()
	var gl:SurfaceTool=_st()
	var wood:Color=Color("8e7654")
	_tube(st,Vector3(4.35,0,0),Vector3(4.35,3.45,0),0.07,0.05,8,wood)
	_tube(st,Vector3(4.35,0,0),Vector3(4.35,0.25,0),0.12,0.1,8,Color("6c6a62"))
	_tube(st,Vector3(4.3,3.3,0),Vector3(5.62,3.3,0),0.03,0.025,6,Color("7d603e"))
	_box(st,Vector3(5.62,3.3,0),Basis(),Vector3(0.04,0.04,0.04),Color("c9a24e"),0.5)
	_tube(st,Vector3(4.35,2.85,0),Vector3(4.95,3.28,0),0.018,0.018,4,Color("7d603e"))
	for k in range(5):
		var a0:float=PI*0.5+TAU*float(k)/5.0
		var a1:float=a0+TAU/10.0
		var a2:float=a0+TAU/5.0
		var c:Vector3=Vector3(4.35,3.66,0)
		var p0:Vector3=c+Vector3(cos(a0),sin(a0),0)*0.17
		var p1:Vector3=c+Vector3(cos(a1),sin(a1),0)*0.07
		var p2:Vector3=c+Vector3(cos(a2),sin(a2),0)*0.17
		for z in [0.025,-0.025]:
			var zf:float=z
			var nz:Vector3=Vector3(0,0,signf(zf))
			_tri(gl,c+nz*0.04,p0,p1,nz,Color("ffe08a"))
			_tri(gl,c+nz*0.04,p1,p2,nz,Color("f2c45a"))
	_commit(n,st,false,"PennantPole")
	_commit(n,gl,true,"PennantStar")
	# flowing cloth with embroidered star; pinned top edge, wind in shader
	var cl:SurfaceTool=_st()
	var nu:int=14
	var nv:int=26
	var pts:Array=[]
	for j in range(nv+1):
		for i in range(nu+1):
			var u:float=float(i)/float(nu)
			var v:float=float(j)/float(nv)
			var tail:float=1.0-0.24*(1.0-absf(u-0.5)*2.0)
			var vv:float=v*tail
			var pos:Vector3=Vector3(4.5+u*1.0-vv*0.05,3.26-vv*1.9,sin(u*PI*3.0+vv*2.0)*0.035*(0.3+vv))
			var col:Color=Color("3d6390").lerp(Color("24406a"),vv)
			var dx:float=u-0.5
			var dy:float=(vv-0.4)*1.9
			var rr:float=sqrt(dx*dx+dy*dy)
			var ang:float=atan2(dy,dx)
			var star:float=0.09+0.07*(0.5+0.5*cos(ang*5.0+PI*0.5))
			if rr<star: col=Color("e9d7a6")
			if u<0.06 or u>0.94 or vv<0.04 or v>0.94: col=Color("c9a24e")
			pts.append([pos,col,Vector2(u,vv)])
	for j in range(nv):
		for i in range(nu):
			var ids:Array=[j*(nu+1)+i,j*(nu+1)+i+1,(j+1)*(nu+1)+i+1,j*(nu+1)+i,(j+1)*(nu+1)+i+1,(j+1)*(nu+1)+i]
			for id in ids:
				var e:Array=pts[id]
				cl.set_color(e[1])
				cl.set_uv(e[2])
				cl.set_normal(Vector3.BACK)
				cl.add_vertex(e[0])
	var mi:MeshInstance3D=MeshInstance3D.new()
	mi.name="StarPennantCloth"
	mi.mesh=cl.commit()
	var sh:Shader=Shader.new()
	sh.code=CLOTH_SHADER
	var sm:ShaderMaterial=ShaderMaterial.new()
	sm.shader=sh
	mi.material_override=sm
	n.add_child(mi)

static func _foundry(n:Node3D)->void:
	var st:SurfaceTool=_st()
	var gl:SurfaceTool=_st()
	var iron:Color=Color("494450")
	var brass:Color=Color("b0823e")
	for s in [-1.0,1.0]:
		var sf:float=s
		var x:float=sf*5.8
		_box(st,Vector3(x,5.55,-11.0),Basis(),Vector3(0.08,0.1,0.65),Color("3a3640"))
		_box(st,Vector3(x,5.3,-11.6),Basis(),Vector3(0.12,0.4,0.05),Color("3a3640"))
		_tube(st,Vector3(x,4.95,-11.58),Vector3(x,5.48,-10.6),0.035,0.035,5,iron)
		_box(st,Vector3(x,5.55,-10.35),Basis(),Vector3(0.1,0.12,0.1),brass,0.7)
		var y:float=5.35
		for i in range(11):
			_ring(st,Vector3(x,y,-10.5),_link_basis(i),0.09,0.022,iron.lerp(Color("6a5a50"),_h(i)*0.4))
			y-=0.25
		var top:float=y+0.1
		if sf<0.0:
			# ornate cage brazier
			var c:Vector3=Vector3(x,top-0.55,-10.5)
			_tube(st,c+Vector3(0,0.55,0),c+Vector3(0,0.35,0),0.02,0.12,8,iron)
			for k in range(8):
				var a:float=TAU*float(k)/8.0
				var o:Vector3=Vector3(cos(a),0,sin(a))
				_tube(st,c+Vector3(0,0.35,0)+o*0.12,c+o*0.22,0.014,0.014,4,iron,false)
				_tube(st,c+o*0.22,c+Vector3(0,-0.3,0)+o*0.15,0.014,0.014,4,iron,false)
				_box(st,c+o*0.22,Basis(Vector3.UP,-a),Vector3(0.025,0.025,0.025),brass,0.6)
			_tube(st,c+Vector3(0,-0.3,0),c+Vector3(0,-0.42,0),0.17,0.05,8,iron)
			_tube(st,c+Vector3(0,-0.42,0),c+Vector3(0,-0.52,0),0.02,0.04,6,brass)
			_tube(gl,c+Vector3(0,-0.28,0),c+Vector3(0,0.05,0),0.13,0.05,7,Color("ff9a3a"))
			_tube(gl,c+Vector3(0,-0.2,0),c+Vector3(0,0.18,0),0.06,0.0,6,Color("ffd583"),false)
		else:
			# hook with bound ingot bundle
			var c2:Vector3=Vector3(x,top,-10.5)
			var prev:Vector3=c2
			for k in range(1,8):
				var a:float=PI*float(k)/7.0*1.3
				var p:Vector3=c2+Vector3(sin(a)*0.13,-0.12-(1.0-cos(a))*0.08-float(k)*0.01,0)
				_tube(st,prev,p,0.032,0.028,5,iron,false)
				prev=p
			var bc:Vector3=c2+Vector3(0,-0.75,0)
			for k in range(3):
				var yk:float=float(k)*0.11
				for m in range(2-k%2):
					var ox:float=(float(m)-0.5*float(1-k%2))*0.24
					_box(st,bc+Vector3(ox,yk,0),Basis(),Vector3(0.11,0.05,0.2),Color("c07a4a").lerp(Color("e0a060"),_h(k*3+m)*0.5),0.8)
			_box(st,bc+Vector3(0,0.1,0.12),Basis(),Vector3(0.26,0.16,0.012),Color("4a3a2a"))
			_box(st,bc+Vector3(0,0.1,-0.12),Basis(),Vector3(0.26,0.16,0.012),Color("4a3a2a"))
			_tube(st,bc+Vector3(-0.1,0.27,0),c2+Vector3(0.02,-0.3,0),0.012,0.012,3,Color("6a6058"))
			_tube(st,bc+Vector3(0.1,0.27,0),c2+Vector3(0.02,-0.3,0),0.012,0.012,3,Color("6a6058"))
			_box(gl,bc+Vector3(0,0.24,0),Basis(),Vector3(0.05,0.008,0.15),Color("ffb860"))
	_commit(n,st,false,"FoundryChains")
	_commit(n,gl,true,"FoundryGlow")

static func _link_basis(i:int)->Basis:
	if i%2==0:
		return Basis(Vector3.FORWARD,PI*0.5)
	return Basis(Vector3.UP,PI*0.5)*Basis(Vector3.FORWARD,PI*0.5)
