extends Node
## Three compact light-led places; bounded effects, no progress/save mutation.
const Night = preload("res://zone_craft/night_walk.gd")
const A=preload("res://world_zones.gd")
# Orchard Highlands now reaches z=160. Hidden terrain still participates in
# fairy sight tests, so the three night rooms and Creek occupy a separate row.
const NIGHT_ROW_Z := 260.0
const ZONES=["glowroot_grotto","starlace_archive","moonwater_causeway"]
const NAMES=["Glowroot Grotto","Starlace Archive","Moonwater Causeway"]
var game
var rooms={}
var flowers=[]
var seals=[]
var steps=[]
var moths=[]
var rings=[]
var clock=0.0
var scan_clock=0.0
var archive_gate:Node3D
var gate_body:StaticBody3D
var archive_open=false
var gate_open_amount=0.0
var last_zone=""
var next_chime=0.0
func setup(g):
	game=g
	for index in range(3): build_room(index)
	for i in range(3):
		preload("res://home/forge_home.gd").trail_button(game.adventure.zone_groups.forge_yard,i,"fairytrail:visit:"+ZONES[i],NAMES[i])
	for i in range(8):
		var n=MeshInstance3D.new(); game.add_child(n); var mesh=TorusMesh.new(); mesh.inner_radius=.46; mesh.outer_radius=.50; mesh.rings=20; mesh.ring_segments=6; n.mesh=mesh
		var mat=StandardMaterial3D.new(); mat.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED; mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA; mat.emission_enabled=true; n.material_override=mat; n.hide(); rings.append({"node":n,"age":2.0,"zone":""})
	last_zone=game.adventure.zone
	print("FAIRY_TRAILS_READY zones=3 pooled_rings=8 moths=18 shadow_lights=0 persistence=session")
func solid(parent,pos,size,color):
	A.box(parent,pos,size,color); return A.body(parent,pos,size)
func button(parent,pos,action,text,width=2.4):
	var n=Node3D.new(); parent.add_child(n); n.position=pos; n.set_meta("kind","button"); n.set_meta("action","fairytrail:"+action)
	solid(n,Vector3.ZERO,Vector3(width,.32,.12),"304352"); A.label(n,text,Vector3(0,0,.08),23,"cceeff").pixel_size=.003
	if action in ["leave","next","comfort"]: n.rotation.y=PI
func build_room(index):
	var id=ZONES[index]; var root=Node3D.new(); game.add_child(root); root.position=Vector3(-200-index*70,0,NIGHT_ROW_Z); root.name=NAMES[index]; rooms[id]=root
	game.adventure.zone_groups[id]=root
	game.scene.zones[id]={"name":NAMES[index],"center":root.position,"spawn":root.position+Vector3(0,0,8),"environment":{"ambient_color":"697eae","ambient_energy":.11,"sun_color":"85a8cf","sun_energy":.015,"sky_top":"050919","sky_horizon":"101b32","fog_density":.012,"fog_color":"0b1226"}}
	root.visible=game.adventure.zone==id
	Night.dress(root,index)
	solid(root,Vector3(0,-.25,0),Vector3(16,.5,24),"273446").set_meta("kind","floor")
	for x in [-8,8]: solid(root,Vector3(x,2.5,0),Vector3(.5,5,24),"29384a")
	solid(root,Vector3(0,2.5,-12),Vector3(16,5,.5),"273446")
	solid(root,Vector3(0,2.5,12),Vector3(16,5,.5),"273446")
	button(root,Vector3(0,1.5,10),"leave","BACK TO BRANN")
	button(root,Vector3(4,1.5,9),"next","NEXT NIGHT WALK")
	button(root,Vector3(-4,1.5,9),"comfort","BRIGHTER / MOODY")
	A.label(root,NAMES[index].to_upper(),Vector3(0,3,7),34,"a6d8ff").pixel_size=.004
	var instructions=["A living lantern garden\nFly close: sleeping caps bloom and light the way.","Three sleeping seals\nFly near each rune, then pulse (Middle / R / Y).\nYour friend can walk through the awakened gate.","A path written in moonwater\nFairy light wakes each stepping stone for 12 seconds.\nPerch together to lend your friend a little light."]
	A.label(root,instructions[index],Vector3(0,2.35,7),22,"d2ecff").pixel_size=.0033
	if index==0:
		solid(root,Vector3(0,5,0),Vector3(16,.5,24),"243047")
		for i in range(16):
			var pos=Vector3(sin(i*1.6)*5,.0,5-i*.9)
			var cap=Night.cap(root,pos)
			flowers.append({"node":cap,"home":cap.scale,"until":0.0,"zone":id,"glow":0.0})
	elif index==1:
		solid(root,Vector3(0,5,0),Vector3(16,.5,24),"243047")
		for x in [-6,6]:
			for z in [-7,-3,1]:
				A.body(root,Vector3(x,1.2,z),Vector3(1.3,2.4,2.5))
		for i in range(3):
			var rune=Node3D.new(); root.add_child(rune); rune.position=Vector3(-3+i*3,1.5,-2-abs(i-1)*2)
			var jewel=Night.seal(rune,i)
			seals.append({"node":rune,"jewel":jewel,"awake":false})
		archive_gate=Node3D.new(); root.add_child(archive_gate); archive_gate.position=Vector3(0,1.7,-7)
		gate_body=A.body(archive_gate,Vector3.ZERO,Vector3(4,3.4,.3))
		Night.gate(archive_gate)
		for x in [-5,5]: A.body(root,Vector3(x,1.7,-7),Vector3(6,3.4,.3))
		A.label(archive_gate,"THE STARLACE VAULT\nWake all three seals",Vector3(0,.2,.18),26,"789eb5").pixel_size=.004
	else:
		for i in range(13):
			var pos=Vector3(sin(i*.6)*2.2,.08,6-i*1.25)
			A.body(root,pos,Vector3(1.35,.16,1.5),"floor")
			var mark=Night.step(root,pos)
			steps.append({"node":mark,"until":0.0})
	for i in range(6):
		var mote=Night.moth(root,Vector3(sin(i*2.4)*4,1.5,3-i*2))
		moths.append({"node":mote,"home":mote.position,"zone":id,"phase":i*2.4})
func act(action):
	if action.begins_with("visit:"): game.adventure.travel(action.trim_prefix("visit:")); return
	if action=="leave": game.adventure.travel("forge_yard"); return
	if action=="next":
		var index=ZONES.find(game.adventure.zone); game.adventure.travel(ZONES[(index+1)%3]); return
	if action=="comfort" and rooms.has(game.adventure.zone):
		var env=game.scene.zones[game.adventure.zone].environment
		env.ambient_energy=.30 if env.ambient_energy<.2 else .11
		game.adventure._apply_zone_environment(game.adventure.zone)
func ripple(pos,color):
	var chosen=rings[0]
	for ring in rings:
		if ring.age>=1.5: chosen=ring; break
	if game.playful_feedback!=null: game.playful_feedback.pulse(pos,"progress",.45)
	chosen.age=0; chosen.zone=game.adventure.zone; chosen.node.global_position=pos; chosen.node.show()
	chosen.node.material_override.albedo_color=color; chosen.node.material_override.emission=color; chosen.node.material_override.emission_energy_multiplier=.7
func pulse(fairy):
	if not fairy.active or fairy.health<=0: return
	ripple(fairy.avatar.global_position,Color("9deaff"))
	if game.adventure.zone!="starlace_archive": return
	for seal in seals:
		if not seal.awake and fairy.avatar.global_position.distance_to(seal.node.global_position)<2.4 and fairy._clear(fairy.avatar.global_position,seal.node.global_position):
			seal.awake=true
			seal.jewel.material_override.emission=Color("a7eaff")
			seal.jewel.material_override.emission_energy_multiplier=1.5
			fairy.art.burst(seal.node.global_position,Color("b3e9ff")); fairy.note("A seal remembers the stars.")
	if not archive_open and seals.all(func(s):return s.awake):
		archive_open=true; fairy.note("All three seals awake. The vault opens for your friend!")
		print("FAIRY_TRAILS archive_open=true")
func tick(dt):
	clock+=dt
	var fairy=game.fairy
	var available=fairy!=null and fairy.active and fairy.health>0
	if available:
		fairy.lamp.omni_range=4.2 if rooms.has(game.adventure.zone) else 3.0
		fairy.lamp.light_energy=1.1 if rooms.has(game.adventure.zone) else .65
	for ring in rings:
		ring.age+=dt; ring.node.visible=ring.age<1.5 and ring.zone==game.adventure.zone
		if ring.node.visible:
			ring.node.scale=Vector3.ONE*(.35 if game.playful_feedback.reduced_motion else (.08+ring.age*2.8)); var color=ring.node.material_override.albedo_color; color.a=maxf(0,1-ring.age/1.5)*.5; ring.node.material_override.albedo_color=color
	if game.adventure.zone=="starlace_archive":
		gate_open_amount=move_toward(gate_open_amount,1.0 if archive_open else 0.0,dt*.6); archive_gate.position.y=1.7+gate_open_amount*3.8
	for moth in moths:
		if moth.zone!=game.adventure.zone: continue
		var destination=moth.home+Vector3(sin(clock+moth.phase)*.35,sin(clock*1.4+moth.phase)*.2,cos(clock+moth.phase)*.3)
		if game.playful_feedback.reduced_motion: destination=moth.home
		if available and fairy.avatar.global_position.distance_to(moth.node.global_position)<3:
			destination=moth.node.get_parent().to_local(fairy.avatar.global_position)+Vector3(sin(clock+moth.phase)*.45,.25,cos(clock+moth.phase)*.45)
		moth.node.position=moth.node.position.lerp(destination,minf(1,dt*2))
	scan_clock-=dt
	if scan_clock>0: return
	scan_clock=.1
	for flower in flowers:
		if flower.zone!=game.adventure.zone: continue
		if available and fairy.avatar.global_position.distance_to(flower.node.global_position)<2.5 and fairy._clear(fairy.avatar.global_position,flower.node.global_position):
			if flower.until<game.elapsed: fairy.art.sprinkle(flower.node.global_position,Vector3.UP*.3,Color("c6a4ff"),1.2)
			flower.until=game.elapsed+8
		flower.glow=move_toward(flower.glow,1.0 if flower.until>game.elapsed else 0.0,.08)
		flower.node.scale=flower.home*(1+flower.glow*.35)
		flower.node.material_override.emission=Color("416b86").lerp(Color("8679c6"),flower.glow)
		flower.node.material_override.emission_energy_multiplier=lerpf(0.16,1.0,flower.glow)
	for step in steps:
		if game.adventure.zone!="moonwater_causeway": continue
		if available and fairy.avatar.global_position.distance_to(step.node.global_position)<2.5 and fairy._clear(fairy.avatar.global_position,step.node.global_position+Vector3.UP*.05): step.until=game.elapsed+12
		var awake=step.until>game.elapsed
		step.node.material_override.emission=Color("83dfe6" if awake else "497082")
		step.node.material_override.emission_energy_multiplier=1.3 if awake else 0.1
