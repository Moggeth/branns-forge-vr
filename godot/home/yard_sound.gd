extends Node3D
## Positional sources are silent inside pocket rooms, on travel and under sound mute.
const Beds := [
	[preload("res://home/coals.wav"), Vector3(-3.1, 1.05, -4.12), 10.0, -13.5],
	[preload("res://home/water.wav"), Vector3(-6.0, 2.1, 18.6), 25.0, -8.0],
	[preload("res://home/canopy.wav"), Vector3(6.0, 4.0, 13.3), 28.0, -14.0],
]

var weather: Node
var sources: Array[AudioStreamPlayer3D] = []
var _cooldown := 0.0

func setup(adapter: Node) -> void:
	weather = adapter
	for spec in Beds:
		var player := AudioStreamPlayer3D.new()
		var bed := spec[0] as AudioStreamWAV
		bed.loop_mode = AudioStreamWAV.LOOP_FORWARD
		bed.loop_end = roundi(bed.get_length() * bed.mix_rate)
		player.stream = bed
		player.position = spec[1]
		player.unit_size = 3.5
		player.max_distance = spec[2]
		player.volume_db = spec[3]
		player.max_db = -9.0
		player.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
		add_child(player)
		sources.append(player)
	visibility_changed.connect(sync)
	sync()

func sync() -> void:
	if weather == null or weather.engine == null: return
	var audible := is_visible_in_tree() and not bool(weather.engine.muted)
	for source in sources:
		if audible and not source.playing:
			source.play()
		elif not audible and source.playing:
			source.stop()
	if not audible: return
	var quiet: bool = weather.engine.hour < 6.0 or weather.engine.hour > 19.0 or weather.engine.weather == "rain"
	sources[2].volume_db = -32.0 if quiet else -14.0

func _process(delta: float) -> void:
	_cooldown -= delta
	if _cooldown <= 0.0:
		_cooldown = .2
		sync()
