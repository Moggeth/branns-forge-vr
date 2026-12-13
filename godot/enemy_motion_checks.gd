extends SceneTree
## Headless, no saves. Uses the real actor, imported stone parts and death pipeline.
const Zones = preload("res://world_zones.gd")
const Specter = preload("res://enemy_motion/specter.gd")
var failures: Array[String] = []

func _initialize():
	run.call_deferred()

func _check(ok: bool, detail: String):
	if not ok: failures.append(detail)

func _lowest(mesh: MeshInstance3D) -> float:
	var low := INF
	var xf := mesh.global_transform
	for vertex in mesh.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]:
		low = minf(low, (xf * vertex).y)
	return low

func _slam(anim, rig: Dictionary):
	var clearance := []
	for side in ["L", "R"]:
		var name: String = "ForearmHand" + side if rig.type == "golem" else "fingers_" + side.to_lower() + "_mesh"
		var hand := rig.actor.find_child(name, true, false) as MeshInstance3D
		_check(hand != null, name + " missing")
		if hand == null: continue
		var foot_name: String = "Leg" + side + "Mesh" if rig.type == "golem" else "foot_" + side.to_lower() + "_mesh"
		var foot := rig.actor.find_child(foot_name, true, false) as MeshInstance3D
		var raised := INF
		var low := INF
		var high := -INF
		for i in 12:
			var t := i * 0.53
			anim.sample_creature(rig, t, 0.0, 0.0, 0.65, 0.0)
			raised = minf(raised, _lowest(hand))
			anim.sample_creature(rig, t, 0.0, 0.0, 0.725, 0.0)
			_check(foot != null and absf(_lowest(foot)) < 0.025, foot_name + " loses support during impact")
			var y := _lowest(hand)
			low = minf(low, y)
			high = maxf(high, y)
		_check(raised - high > 1.0, name + " lost overhead gather")
		_check(low >= -0.018 and high <= 0.018, name + " misses the floor")
		clearance.append([snappedf(low, 0.001), snappedf(high, 0.001)])
	print("SLAM_CLEARANCE_M ", rig.type, " ", clearance)

func _actor(game, actor: Node3D):
	var anim = game.animation
	var rig: Dictionary = anim.actors[actor.get_instance_id()]
	var id: String = rig.type
	var start := actor.transform
	var count: int = rig.pieces.size()
	var joints: Dictionary = rig.joints
	_check(rig.player == null and count > 6, id + " fallback rig")
	var key: String = {"rat":"tail5", "wisp":"fin_l", "boss":"knee_l", "golem":"elbow_l"}[id]
	var tip: Node3D = joints[key]
	anim.pose(actor, "walk", 0.21)
	var previous := tip.global_transform
	anim.pose(actor, "walk", 0.68)
	_check(not tip.global_transform.is_equal_approx(previous), id + " immobile " + key)
	anim.pose(actor, "walk", 0.21)
	_check(tip.global_transform.is_equal_approx(previous), id + " seek drift")
	if id in ["boss", "golem"]: _slam(anim, rig)
	if id == "wisp":
		anim.sample_creature(rig, 1.0, 0.0, 0.0, 0.65, 0.0)
		var back: float = joints.body.position.z
		anim.sample_creature(rig, 1.0, 0.0, 0.0, 0.725, 0.0)
		_check(joints.body.position.z - back > 0.25, "no wisp dive")
	var begin := Time.get_ticks_usec()
	for i in 480:
		anim.sample_creature(rig, i / 90.0, fposmod(i / 64.0, 1.0), 0.75, (i % 120) / 119.0, 0.0)
	var cost := (Time.get_ticks_usec() - begin) / 480.0
	print("RIG ", id, " joints=", joints.size(), " pieces=", count, " mean_us=", snappedf(cost, 0.1))
	_check(actor.transform.is_equal_approx(start), id + " moved gameplay root")
	actor.set_meta("alive", false)
	game.remains.shatter(actor)
	_check(rig.pieces.is_empty(), id + " shatter")
	anim.restore(actor)
	actor.set_meta("alive", true)
	anim.tick(1.0 / 90.0)
	_check(rig.pieces.size() == count, id + " respawn count")
	for home in rig.homes:
		_check(is_instance_valid(home.piece) and home.piece.get_parent() == home.parent and home.piece.global_transform.is_finite(), id + " invalid restored mesh")
	anim.pose(actor, "walk", 0.21)
	_check(tip.global_transform.is_equal_approx(previous), id + " changed rig after respawn")

func run():
	var game := preload("res://golem_checks.gd").Fixture.new()
	root.add_child(game)
	for kind in ["boss", "golem", "wisp"]:
		Zones.enemy(game, game.scene, "test", Vector3.ZERO, kind)
	var rat := preload("res://workshop_scene.gd").make_rat(2)
	game.add_child(rat)
	game.scene.rats.append(rat)
	game.animation = preload("res://actor_animation.gd").new()
	game.add_child(game.animation)
	game.animation.setup(game)
	game.remains = preload("res://physical_remains.gd").new()
	game.add_child(game.remains)
	game.remains.setup(game)
	for actor in game.scene.enemies + game.scene.rats: _actor(game, actor)
	# A temporary swarm member never respawns. No orphan node templates.
	var temporary := preload("res://workshop_scene.gd").make_rat(3)
	temporary.set_meta("god_role_rat", true)
	game.add_child(temporary)
	game.animation.register(temporary)
	game.remains.shatter(temporary)
	for home in game.animation.actors[temporary.get_instance_id()].homes:
		_check(not home.has("template"), "retired rat retained a mesh")
	game.animation.actors.erase(temporary.get_instance_id())
	temporary.free()
	var art := Node3D.new()
	game.add_child(art)
	var spirit := Specter.build(art)
	Specter.pose(spirit, 1.2, 0.5, 1.0, 0.725, 0.0, 0.0)
	var contact: Transform3D = spirit.mitt_l.global_transform
	Specter.pose(spirit, 1.2, 0.5, 1.0, -1.0, 0.0, 1.0)
	_check(contact.origin.distance_to(spirit.mitt_l.global_position) > 0.15, "ghost fear pose")
	Specter.vanish(spirit, 1.0)
	_check(spirit.body.scale.length() < 0.01, "ghost dissolve")
	Specter.pose(spirit, 1.2, 0.5, 1.0, 0.725, 0.0, 0.0)
	_check(contact.is_equal_approx(spirit.mitt_l.global_transform), "ghost pose drift")
	print("ENEMY_MOTION_RESULT ", failures)
	quit(0 if failures.is_empty() else 1)
