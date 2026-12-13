extends Node3D
## Physical cues share a single clock. Never use the camera as the sound source.
const Art = preload("res://presence/trail_feedback.gd")
const Surfaces = {
	"wood":"wood","brass":"metal","steel":"metal","iron":"metal","star_iron":"metal",
	"glass":"crystal","meteor_gem":"crystal","star_gem":"crystal","ember_core":"ember",
	"lumber":"wood","haunted_bone":"stone","rat_tail":"earth","magical_seed":"grass",
	"apple":"grass","sky_bloom":"grass","spore":"grass","dirt":"earth","rock":"stone"
}
const Zones = {
	"forge_yard":"grass","pinewood_ruins":"earth","earth":"earth","sandstone_quarry":"sand",
	"enchanted_kitchen":"stone","orchard_highlands":"grass","sky_garden":"grass","gloamfen":"earth",
	"crystal_hollow":"crystal","ember_foundry":"ember","mushroom_glade":"grass","starfall_ridge":"stone","cloudbreak_keep":"snow"
}
const Hues = {"grass":"b5e889","crystal":"9ce4ff","ember":"ff8f43","wood":"ffc987","metal":"d9e4ff","stone":"f6edce"}
var game
var silent := false
var fx := Art.new()
var voices: Array[AudioStreamPlayer3D] = []
var sounds := {}
var serial := 0
var pulses := {}
var events := {}

func setup(owner_game):
	game = owner_game
	name = "SurfaceResponses"
	fx.setup(self)
	for i in 10:
		var voice := AudioStreamPlayer3D.new()
		voice.unit_size=1.4
		voice.max_distance=16.0
		add_child(voice)
		voices.append(voice)
	for material in Art.SURFACES:
		sounds[material] = _sound(material)
	sounds["gather"] = _sound("gather")

# Short band-limited rustles, resonant taps and a two-note gathering chime.
# Bake once into mono PCM. The private seed keeps world generation untouched.
static func _sound(surface: String) -> AudioStreamWAV:
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(surface)
	var sample_rate := 22050
	var tones := {"metal":873,"crystal":1254,"water":420,"wood":247,"stone":172,"ember":143,"gather":740}
	var hz := float(tones.get(surface,85))
	var chime := surface in ["crystal","metal","gather"]
	var duration := 0.34 if chime else 0.20
	var data := PackedByteArray()
	data.resize(2*int(sample_rate*duration))
	var noise := 0.0
	var filter := float({"snow":0.24,"grass":0.45,"sand":0.72,"earth":0.15,"water":0.63}.get(surface,0.34))
	for i in data.size()/2:
		var t := float(i)/sample_rate
		noise = lerpf(noise,rng.randf_range(-1,1),filter)
		var env := minf(1.0,t*410.0)*exp(-t*(13.0 if chime else 29.0))
		var rub := noise*(0.17 if chime else 0.82)
		if surface in ["grass","snow","sand"]: rub *= 0.75+0.32*sin(t*hz*2.0)
		var phase := TAU*hz*t
		if surface=="water": phase *= 1.0+0.7*t
		var note := sin(phase)+0.28*sin(phase*2.41)
		if surface=="gather" and t>0.065: note += 1.3*sin(TAU*hz*1.5*(t-0.065))
		var sample := env*(rub+note*(0.29 if tones.has(surface) else 0.09)+0.26*sin(520*t)*exp(-t*46))
		data.encode_s16(i*2,clampi(roundi(sample*30000.0),-32767,32767))
	var stream := AudioStreamWAV.new()
	stream.format=AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate=sample_rate
	stream.data=data
	return stream

static func material(id: String) -> String:
	return id if id in Art.SURFACES else Surfaces.get(id,"earth")

func ground(foot: Dictionary,planet) -> String:
	if foot.has("support") and is_instance_id_valid(foot.support):
		var node := instance_from_id(foot.support) as Node
		while node!=null and node!=game:
			if node.has_meta("surface_material"): return material(str(node.get_meta("surface_material")))
			if node.has_meta("bridge") or "Bridge" in str(node.name): return "wood"
			node=node.get_parent()
	if planet!=null:
		var sample: Dictionary = planet.fields.sample(planet.direction_at(foot.pose.origin))
		if sample.get("water",false): return "water"
		return {"alpine":"snow","desert":"sand","crystal":"crystal","ruins":"stone","highland":"earth"}.get(sample.get("biome",""),"grass")
	if game.adventure.zone=="orchard_highlands" and game.get("landscape")!=null and game.landscape.zone_root!=null:
		var local: Vector3 = game.landscape.zone_root.to_local(foot.pose.origin)
		if game.landscape.water_at(Vector2(local.x,local.z))>0.45: return "water"
	return Zones.get(game.adventure.zone,"stone")

func steps(stride,volume: float):
	for side in stride.landings:
		var foot: Dictionary = stride.feet[side]
		if foot.pose.origin.distance_squared_to(game.camera.global_position)>196.0: continue
		var strength := clampf((0.3+stride.speed*0.28)*volume,0.12,1.0)
		contact("land" if stride.landings.size()>1 else "step",ground(foot,stride.planner.planet),
			foot.pose.origin,foot.pose.basis.y,strength,null,foot.pose.basis.z)

func contact(event: String,id: String,point: Vector3,normal: Vector3,strength: float,hand=null,heading:=Vector3.FORWARD):
	if not point.is_finite() or point.distance_squared_to(game.camera.global_position)>256.0: return
	var surface := material(id)
	var forward := heading.slide(normal)
	if forward.length_squared()<0.001: forward = normal.cross(Vector3.RIGHT if absf(normal.x)<0.9 else Vector3.UP)
	var frame := Transform3D(Basis.looking_at(forward.normalized(),normal),point)
	var tint := Color(Hues.get(surface,"ffe7c4")) if event in ["gather","touch"] else Color.TRANSPARENT
	var preferences = game.get("playful_feedback")
	if preferences==null or (preferences.enabled and not preferences.reduced_motion):
		fx.burst(event,surface,frame,strength,tint)
	events[event] = int(events.get(event,0))+1
	var voice := voices[serial%voices.size()]
	serial+=1
	voice.global_position=point
	voice.stream=sounds["gather" if event=="gather" else surface]
	var volume: float = game.tuning.value("audio.volume") if game.get("tuning")!=null else 1.0
	voice.volume_db=lerpf(-24.0,-9.0,strength)+linear_to_db(maxf(0.0001,volume))
	voice.pitch_scale=0.94+float((serial*7)%13)*0.01
	if volume>0.0 and not silent and DisplayServer.get_name()!="headless" and (preferences==null or preferences.audio_enabled): voice.play()
	if hand is XRController3D and is_instance_valid(hand) and hand.get_is_active():
		var key: int = hand.get_instance_id()
		if game.elapsed < float(pulses.get(key,-1.0)): return
		pulses[key]=game.elapsed+0.055
		var hard := surface in ["stone","metal","crystal"]
		var gain: float = game.tuning.value("haptics.strength")
		hand.trigger_haptic_pulse("haptic",145.0 if hard else 72.0,clampf(strength*gain*0.55,0,1),0.036 if hard else 0.062,0)

func _process(delta: float):
	if game!=null: fx.tick(delta)

func _exit_tree():
	for voice in voices:
		if is_instance_valid(voice):
			voice.stop()
			voice.stream=null
