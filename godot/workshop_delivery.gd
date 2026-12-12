extends Node
## One strike clock owns the pose, contact event, sparks and sound.
const STRIKE_PERIOD=0.90
const CONTACT_PHASE := preload("res://brann_character.gd").STRIKE_PHASE
const CONTACT=Vector3(-0.43,1.29,-2.9)
var game
var finishing=false
var revealing=false
var delivered={}
var queue=[]
var billet:Node3D
var workpiece_mesh: MeshInstance3D
var draw_shape := -1
var struck_shape := -1
var tongs: Node3D
var _beat := 0
var _rest := 0.0
const PERIODS := [0.83,1.08,0.79]
const POWER := [0.79,1.18,0.68]
var hot_steel: StandardMaterial3D
var resting_emission := 1.0
var strike_light := OmniLight3D.new()
var afterglow: Tween
var progress_panel:MeshInstance3D
var progress_label:Label3D
var progress_fill:MeshInstance3D
var strike_clock=0.0
var strike_count=0
var was_working=false
var impacts=[]
var sound_index=0
var audio_players=[]
var reveal_sound:AudioStreamWAV
var active_job={}

func setup(owner_game):
	game=owner_game
	var parent=game.adventure.zone_groups.forge_yard
	billet=Node3D.new()
	parent.add_child(billet)
	billet.position=CONTACT-Vector3.UP*0.035
	var glow=WorkshopScene.material("df9c55",0.35,0.45,0.6)
	var workpiece: Node3D = preload("res://smithy_art.gd").place(billet, "fixtures/workpiece")
	var pieces := workpiece.find_children("*", "MeshInstance3D", true, false)
	if workpiece is MeshInstance3D: pieces.append(workpiece)
	for node: MeshInstance3D in pieces:
		var index := node.find_blend_shape_by_name(&"Drawn")
		if index >= 0:
			workpiece_mesh = node
			draw_shape = index
			struck_shape = node.find_blend_shape_by_name(&"Struck")
			var material := node.get_active_material(0) as StandardMaterial3D
			if material != null and material.emission_enabled:
				hot_steel = material.duplicate() as StandardMaterial3D
				node.set_surface_override_material(0, hot_steel)
				resting_emission = hot_steel.emission_energy_multiplier
			break
	strike_light.name = "AnvilAfterglow"
	strike_light.position = Vector3.UP * 0.07
	strike_light.light_color = Color("ffac5a")
	strike_light.light_energy = 0.0
	strike_light.omni_range = 1.05
	strike_light.shadow_enabled = false
	strike_light.hide()
	billet.add_child(strike_light)
	tongs = preload("res://assets/smithy/brann/tongs.glb").instantiate()
	billet.add_child(tongs)
	# The authored prop carries its own fit gauge for studio inspection.
	# During play the station's hot, deformable billet occupies that space.
	var gauge := tongs.find_child("billet_hot",true,false) as Node3D
	if gauge: gauge.hide()
	billet.visible=false
	progress_panel=WorkshopScene.box(parent,Vector3(-1.55,1.82,-2.87),Vector3(1.42,0.57,0.035),WorkshopScene.material("263b38"))
	progress_label=WorkshopScene.label(parent,"",Vector3(-1.55,1.87,-2.83),21)
	progress_label.pixel_size=0.0031
	progress_label.width=430
	progress_label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	progress_fill=WorkshopScene.box(parent,Vector3(-1.55,1.61,-2.83),Vector3(1.05,0.022,0.025),glow)
	for i in range(8): impacts.append(load("res://audio/forge-impact-%d.wav"%(i+1)))
	reveal_sound=load("res://audio/forge-reveal.wav")
	for i in range(3):
		var player=AudioStreamPlayer3D.new()
		parent.add_child(player)
		player.unit_size=3.0
		player.max_distance=16.0
		player.volume_db=-18.0
		audio_players.append(player)

func working_pose(phase: float) -> void:
	# Compress the arc of the setting and finishing taps. Keep the first
	# and last poses, the full driving stroke and the contact frame shared.
	game.scene.brann.pose_forge(phase,[.68,1.0,.56][_beat%3])
	_seat_tongs()


func _seat_tongs() -> void:
	if tongs==null or not billet.visible: return
	var drawn := workpiece_mesh.get_blend_shape_value(draw_shape) if draw_shape>=0 else 0.0
	var origin := billet.to_global(Vector3(.159+.035*drawn,-.016-.006*drawn,0))
	var handle: Vector3 = game.scene.brann.tong_grip()-origin
	if handle.length()<.01: return
	var axis := Basis.looking_at(handle,Vector3.UP)
	axis.z *= handle.length()/.80
	tongs.global_transform = Transform3D(axis,origin)


func begin_work() -> void:
	strike_clock=0.0
	_beat=0
	_rest=0.0


func advance_work(delta: float) -> bool:
	# Let the steel cool after two sets of three. Brann leans in to
	# inspect the surface before resuming with another setting tap.
	if _rest>0.0:
		_rest=maxf(0.0,_rest-delta)
		working_pose(.06*sin(PI*_rest/1.24))
		game.scene.brann.inspect_billet(sin(PI*_rest/1.24))
		_seat_tongs()
		return false
	var before := float(strike_clock)
	strike_clock+=delta/PERIODS[_beat%3]
	var hit := sample_strike(before,strike_clock)
	if floori(strike_clock)>_beat:
		_beat=floori(strike_clock)
		if _beat%6==0 and not finishing: _rest=1.24
	return hit


func _process(delta):
	if game==null: return
	active_job={}
	for job in game.state.get("jobs",[]):
		if job.get("status","") in ["building","validating","queued"]:
			active_job=job
			break
	var working=not revealing and (finishing or (not active_job.is_empty() and active_job.status!="queued"))
	billet.visible=working
	progress_label.visible=not active_job.is_empty() or finishing
	progress_panel.visible=progress_label.visible
	progress_fill.visible=progress_label.visible
	var estimate=active_job.get("estimatedProgress")
	var progress=clampf(float(estimate),0,1) if estimate!=null else 0.15+0.25*(sin(game.elapsed*0.8)+1.0)
	if finishing: progress=0.98
	if working and workpiece_mesh != null:
		var seconds := maxf(0.0, float(active_job.get("elapsedSeconds",0)))
		var drawn: float = progress if estimate != null or finishing else 0.75 * seconds / (seconds + 120.0)
		workpiece_mesh.set_blend_shape_value(draw_shape, drawn)
	progress_fill.scale.x=maxf(0.04,progress)
	progress_fill.position.x=-1.55-(1.0-progress)*0.525
	var message="A new creation!" if revealing else ("Finishing touches…" if finishing else progress_text(active_job))
	if progress_label.text!=message: progress_label.text=message
	if working:
		if not was_working: begin_work()
		advance_work(delta)
	elif was_working:
		game.scene.brann.stop_forging()
	was_working=working

## Keep contact visible for the frame that crosses it, including at low render rates.
## The clock continues at full speed so recovery picks up on the next frame.
func sample_strike(before: float, after: float) -> bool:
	if floori(before - CONTACT_PHASE) < floori(after - CONTACT_PHASE):
		working_pose(CONTACT_PHASE)
		strike()
		return true
	working_pose(fposmod(after,1.0))
	return false

static func progress_text(job:Dictionary)->String:
	if job.is_empty(): return ""
	var phase=str(job.get("status",""))
	if phase=="queued": return "Commission accepted\nWaiting for the forge"
	var stage="Checking the enchantment" if phase=="validating" else "Shaping your invention"
	if job.get("overEstimate",false): return stage+"\nTaking longer than usual · still working"
	var remaining=job.get("remainingHighSeconds")
	if remaining==null: return stage+"\nLearning how long new creations take"
	var low=maxi(1,ceili(float(job.get("remainingLowSeconds",0))/60.0))
	var high=maxi(low,ceili(float(remaining)/60.0))
	return stage+"\nAbout %d–%d min left"%[low,high]+(" · early estimate" if int(job.get("sampleCount",0))<3 else " · estimate")

func play_sound(stream:AudioStream,point:Vector3,volume:float):
	if game.smoke or game.diagnostic_offline or not billet.is_visible_in_tree(): return
	var player=audio_players[sound_index%audio_players.size()]
	sound_index+=1
	player.global_position=point
	player.stream=stream
	player.volume_db=volume
	player.play()

func strike():
	strike_count+=1
	var point: Vector3 = game.scene.brann.strike_point()
	if not point.is_finite():
		push_error("Brann's strike marker is missing from the character export.")
		return
	# Coprime step visits all eight timbres without immediate repetition.
	var power: float = POWER[_beat%3]
	play_sound(impacts[(strike_count*3)%impacts.size()],point,-17.0+linear_to_db(power))
	if billet.is_visible_in_tree():
		if afterglow: afterglow.kill()
		strike_light.show()
		strike_light.light_energy = 1.62*power
		afterglow = strike_light.create_tween().set_parallel(true)
		afterglow.tween_property(strike_light, "light_energy", 0.0, 0.085).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		if struck_shape>=0:
			workpiece_mesh.set_blend_shape_value(struck_shape,minf(1.0,power))
			afterglow.tween_method(func(v: float): workpiece_mesh.set_blend_shape_value(struck_shape,v),minf(1.0,power),0.0,.14)
		if hot_steel != null:
			hot_steel.emission_energy_multiplier = resting_emission * (1.0+.95*power)
			afterglow.tween_property(hot_steel, "emission_energy_multiplier", resting_emission, 0.25).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
		afterglow.chain().tween_callback(strike_light.hide)
		game.impact_feedback.emit_contact({"target":billet, "point":point, "normal":Vector3.UP,
			"energy":7.0, "relative_velocity":Vector3(0,-4,1.2), "tool_material":"steel",
			"material":"metal", "hot_workpiece":true, "play_sound":false, "leave_mark":false})
	if strike_count==1: print("FORGE_STRIKE contact_error_m=",point.distance_to(billet.get_parent_node_3d().to_global(CONTACT))," sound_variants=",impacts.size())

func flourish(point:Vector3,count:int,color:Color,life:float):
	if not game.adventure.zone_groups.forge_yard.is_visible_in_tree(): return
	for i in range(count):
		var spark=game.adventure._box(game.adventure.zone_groups.forge_yard,point,Vector3(0.014,0.014,0.04),color)
		var angle=TAU*i/count+strike_count
		var destination=point+Vector3(cos(angle)*0.20,0.08+0.08*(i%3),sin(angle)*0.20)
		var tween=create_tween().set_parallel(true)
		tween.tween_property(spark,"global_position",destination,life).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tween.tween_property(spark,"scale",Vector3.ZERO,life)
		tween.chain().tween_callback(spark.queue_free)

func present(item:Node3D, key:String):
	if delivered.has(key): return
	delivered[key]=item
	item.set_meta("delivery_ready",false)
	queue.append(key)
	item.visible=false
	if item.is_in_group("pickup"): item.remove_from_group("pickup")
	game._set_collisions(item,false)
	while finishing or queue[0]!=key: await get_tree().process_frame
	finishing=true
	if item.get_parent() != game.adventure.zone_groups.forge_yard:
		item.reparent(game.adventure.zone_groups.forge_yard)
	item.position=Vector3(-0.05,1.42,-2.9)
	item.rotation=Vector3(0,0,PI/2)
	game._notice("Brann is putting the finishing touches on "+str(item.get_meta("display_name","your tool"))+".",5)
	print("WORKSHOP_DELIVERY finishing=",key)
	var goal=strike_count+3
	while strike_count<goal: await get_tree().process_frame
	item.visible=true
	flourish(item.global_position,14,Color("a9e9d4"),0.65)
	play_sound(reveal_sound,item.global_position,-14.0)
	revealing=true
	var title := str(item.get_meta("display_name", "Your creation"))
	var home: Dictionary = game.collection.ensure_home(str(item.get_meta("id")), title)
	var finished_scale := item.scale
	var reveal := create_tween()
	reveal.tween_property(item, "global_position", item.global_position + Vector3.UP * 0.20, 0.40).set_trans(Tween.TRANS_SINE)
	reveal.tween_interval(0.42)
	# The enchanted handoff is local at both ends. A long straight tween through
	# the workshop walls used to carry the weapon through the player's body.
	reveal.tween_property(item, "scale", finished_scale * 0.05, 0.22).set_trans(Tween.TRANS_QUAD)
	await reveal.finished
	item.scale = finished_scale
	item.set_meta("delivery_ready", true)
	item.add_to_group("pickup")
	if home.item == item:
		game.collection.return_item(str(home.id))
	else:
		game.collection.register(item)
	if item.is_visible_in_tree():
		flourish(item.global_position, 10, Color("a9e9d4"), 0.48)
	game._notice("%s is ready at %s." % [title, game.collection.location(home)], 10)
	print("WORKSHOP_DELIVERY bench_ready=",key)
	queue.pop_front()
	revealing=false
	finishing=false
