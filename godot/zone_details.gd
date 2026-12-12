extends Node
## Local scene life: bounded animations, physical props and touchable discoveries.
const Art = preload("res://zone_craft/discoveries.gd")
const Effects = preload("res://zone_craft/weather_art.gd")
const Wayside = preload("res://zone_craft/wayside.gd")
var rotor: Node3D
var game
var touchables=[]
var cups=[]
var clock=0.0
var audio=[]
var sound_index=0
var notes={}
var touching={}

func setup(owner_game):
	game=owner_game
	rotor = game.scene.zones.sky_garden.root.find_child("WindmillRotor",true,false)
	for id in game.adventure.ZONES:
		var p=Node3D.new(); p.name="ArtDirectionDetails"; game.scene.zones[id].root.add_child(p)
		Wayside.dress(p,id)
		match id:
			"sandstone_quarry": cart(p,Vector3(-5,0,6),false)
			"enchanted_kitchen":
				for i in range(3): cup(p,Vector3(-3+i*1.0,1.7,4),i)
			"mushroom_glade":
				var n=discovery(p,Vector3(4,0,4),"mushroom","Touch the cap · a woodland drum",Vector3(0,0.8,0),Vector3(1.1,0.3,1.1))
				var cap=Art.drum(n)
				n.set_meta("visual",cap); n.set_meta("touch_point",Vector3(0,0.9,0))
			"crystal_hollow":
				cart(p,Vector3(6,0,4),true)
				# Clear the fracture seal at (-2.3, 0, 2.8) and the supply crate at (-6, 0, 5).
				for i in range(3):
					var n=discovery(p,Vector3(-5.3+i*0.8,0,4.2),"chime","Touch crystal · play a note",Vector3(0,1,0),Vector3(0.4,1.6,0.4))
					var shard=Art.chime(n,i)
					n.set_meta("pitch",[1.0,1.25,1.5][i]); n.set_meta("touch_point",Vector3(0,1.2,0))
					n.set_meta("visual",shard)
			"sky_garden":
				var n=discovery(p,Vector3(-2,0,3),"wind","Trigger · start / stop the windmill",Vector3(0,1,0),Vector3(0.8,0.8,0.5))
				n.set_meta("visual",Art.wind(n))
	notes.chime=make_note(440.0); notes.mushroom=make_note(130.0)
	for i in range(4):
		var player=AudioStreamPlayer3D.new(); game.add_child(player); player.max_distance=12; audio.append(player)
	print("ZONE_DETAILS ready cups=",cups.size()," discoveries=",touchables.size())

func discovery(p,v,id,hint,center,size):
	var n=Node3D.new(); p.add_child(n); n.position=v
	n.set_meta("kind","discovery"); n.set_meta("discovery",id); n.set_meta("hint",hint)
	WorldZones.body(n,center,size)
	var label=WorldZones.label(n,hint,Vector3(0,2.04 if id == "chime" else 1.8,0),16); label.pixel_size=0.002
	if id != "cart":
		var response = WorldZones.art_root(n, "Response", Vector3.UP * (0.9 if id == "mushroom" else 1.1))
		Effects.answer(response, id)
		n.set_meta("response", response)
	touchables.append(n)
	return n

func cart(p,v,crystal: bool):
	var n=discovery(p,v,"cart","Trigger · send the ore cart",Vector3(0,0.7,0),Vector3(1.1,0.8,1.4))
	n.set_meta("wheels",Art.cart(n,p,v,crystal))
	n.set_meta("base",v); n.set_meta("travel",0.0); n.set_meta("destination",0.0)

func cup(p,v,index):
	var n=Node3D.new(); p.add_child(n); n.position=v
	n.set_meta("mass",0.12)
	n.set_meta("kind","weapon"); n.set_meta("id","enchanted_teacup"); n.set_meta("display_name","Wandering Teacup")
	n.set_meta("use_instructions","Grip to catch · trigger to sip tea (+5 health, 30s refill)")
	n.add_to_group("pickup")
	var tea = Art.cup(n,index)
	WorldZones.body(n,Vector3(0,0.065,0),Vector3(0.34,0.17,0.24))
	cups.append({"node":n,"tea":tea,"parent":p,"home":v,"phase":index*2.0,"caught":false})

func interact(target,hand=null)->bool:
	if target==null or not target.has_meta("discovery"): return false
	if game.elapsed<float(target.get_meta("ready",0)): return true
	target.set_meta("ready",game.elapsed+0.7)
	var id=str(target.get_meta("discovery"))
	var reduced: bool = game.playful_feedback.reduced_motion
	if target.has_meta("response") and not reduced:
		Effects.play(target.get_meta("response"))
	match id:
		"cart": target.set_meta("destination",2.0 if float(target.get_meta("destination"))==0 else 0.0)
		"wind":
			var wheel=target.get_meta("visual")
			create_tween().tween_property(wheel,"rotation:z",wheel.rotation.z+PI/3,0.3)
			if rotor!=null: rotor.set_meta("running",not rotor.get_meta("running",true))
		"chime" when not reduced:
			var visual = target.get_meta("visual")
			var swing = create_tween().set_trans(Tween.TRANS_SINE)
			swing.tween_property(visual, "rotation:z", 0.095, 0.10)
			swing.tween_property(visual, "rotation:z", -0.052, 0.19)
			swing.tween_property(visual, "rotation:z", 0.024, 0.17)
			swing.tween_property(visual, "rotation:z", 0.0, 0.16)
		"mushroom" when not reduced:
			var visual=target.get_meta("visual")
			var tween=create_tween()
			tween.tween_property(visual,"scale",Vector3(1.08,0.85,1.08),0.10)
			tween.tween_property(visual,"scale",Vector3.ONE,0.3)
	if not game.diagnostic_offline:
		var player=audio[sound_index%audio.size()]; sound_index+=1
		player.stream=notes.get(id,game.siegebird.sounds.seat); player.pitch_scale=float(target.get_meta("pitch",0.65)); player.volume_db=-16+linear_to_db(maxf(0.001,game.tuning.value("audio.volume"))); player.global_position=target.global_position; player.play()
	game.adventure.haptic(hand,"ready")
	print("ZONE_DISCOVERY ",id)
	return true

func held_action(hand)->bool:
	var item=game.held.get(str(hand.get_instance_id()))
	if not is_instance_valid(item) or item.get_meta("id","")!="enchanted_teacup": return false
	if game.elapsed<float(item.get_meta("refill",0)): game._notice("The teacup is brewing another sip."); return true
	game.adventure.hp=minf(100,game.adventure.hp+5); item.set_meta("refill",game.elapsed+30)
	game._notice("A warm sip · +5 health. Tea refills in 30 seconds.")
	game.adventure.haptic(hand,"ready")
	return true

func _process(delta):
	clock+=delta
	for entry in cups:
		entry.tea.visible = game.elapsed >= float(entry.node.get_meta("refill", 0.0))
		if entry.node.get_parent()!=entry.parent: entry.caught=true
		if not entry.caught and entry.node.is_visible_in_tree():
			entry.node.position=entry.home+Vector3(0,sin(clock+entry.phase)*0.10,0)
			entry.node.rotation.y=sin(clock*0.4+entry.phase)*0.2
	for n in touchables:
		if not n.is_visible_in_tree(): continue
		if n.get_meta("discovery")=="cart":
			var travel=move_toward(float(n.get_meta("travel")),float(n.get_meta("destination")),delta*0.6)
			for wheel in n.get_meta("wheels",[]): wheel.rotate_x((travel-float(n.get_meta("travel")))/0.23)
			n.set_meta("travel",travel); n.position=n.get_meta("base")+Vector3(0,0,travel)
		if n.get_meta("discovery") in ["chime","mushroom"]:
			for hand in game.hands:
				var key=str(n.get_instance_id())+":"+str(hand.get_instance_id())
				var contact=hand.global_position.distance_to(n.to_global(n.get_meta("touch_point")))<0.22
				if contact and not touching.get(key,false): interact(n,hand)
				touching[key]=contact
	if rotor!=null and rotor.is_visible_in_tree() and rotor.get_meta("running",true): rotor.rotate_z(delta*0.25)

func make_note(frequency:float)->AudioStreamWAV:
	var bytes=PackedByteArray(); bytes.resize(22050*2)
	for i in range(22050):
		var t=float(i)/22050.0
		var sample=(sin(TAU*frequency*t)+0.3*sin(TAU*frequency*2.01*t))*exp(-t*6)*minf(1,t*200)
		bytes.encode_s16(i*2,int(sample*17000))
	var wav=AudioStreamWAV.new(); wav.format=AudioStreamWAV.FORMAT_16_BITS; wav.mix_rate=22050; wav.data=bytes
	return wav

func checks(failures:Array):
	var entry=cups[0]; var cup_node=entry.node
	var parent=cup_node.get_parent(); var transform=cup_node.transform
	var hand=Node3D.new(); game.add_child(hand); hand.global_position=cup_node.global_position
	game.grips._attach(hand,cup_node)
	_process(0.01)
	if not entry.caught: failures.append("caught teacup still floating")
	var health=game.adventure.hp; game.adventure.hp=50
	if not held_action(hand): failures.append("teacup trigger not handled")
	held_action(hand)
	if game.adventure.hp!=55: failures.append("tea healing or refill cooldown")
	game.adventure.hp=health; cup_node.remove_meta("refill")
	var key=str(hand.get_instance_id()); game.held.erase(key); game.grips.grips.erase(key)
	game.tool_physics.drop(cup_node,Vector3.ZERO,Vector3.ZERO)
	var body=cup_node.get_meta("drop_body")
	if body.collision_layer!=8 or absf(body.mass-0.12)>0.001: failures.append("cup physics mass/layer")
	game.tool_physics.detach(cup_node); cup_node.reparent(parent); cup_node.transform=transform
	game._set_collisions(cup_node,true); entry.caught=false; hand.queue_free()
	for n in touchables:
		if n.get_meta("discovery")=="cart":
			interact(n)
			if float(n.get_meta("destination"))!=2: failures.append("cart activation")
			n.set_meta("destination",0.0); n.remove_meta("ready")
		if n.get_meta("discovery")=="wind":
			var running=rotor.get_meta("running",true); interact(n)
			if rotor.get_meta("running")==running: failures.append("windmill control")
			rotor.set_meta("running",running); n.remove_meta("ready")
	print("ZONE_DETAIL_CHECK ",JSON.stringify(failures))
