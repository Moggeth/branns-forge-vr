extends SceneTree
## A synthetic ledger lets us exercise the success and rejection boundaries
## through Adventure.gather without spending materials or contacting a service.
class Fixture extends Node3D:
	var adventure=preload("res://adventure_runtime.gd").new()
	var rewards=preload("res://presence/rewards.gd").new()
	var feedback=preload("res://interaction_feedback.gd").new()
	var trail=preload("res://presence/contact_runtime.gd").new()
	var camera=Camera3D.new()
	var hand=Node3D.new()
	var state={"tier":1}
	var quests
	var reject=true
	var requests: Array=[]
	func _request(_path,body):
		requests.append(body)
		return {"error":"Test rejection"} if reject else {}
	func _notice(_message): pass
	func _poll(): pass
	func _set_collisions(_node,_enabled): pass
	func _collider(_node,_size,_at): pass
	func local_up_at(_at): return Vector3.UP
	func _owner(node): return node
	func stage():
		add_child(camera)
		add_child(hand)
		hand.position=Vector3(0.4,0.95,-0.55)
		camera.position=Vector3(0,1.6,0)
		add_child(adventure)
		adventure.game=self
		adventure.zone="forge_yard"
		add_child(trail)
		trail.setup(self)
		trail.set_process(false)
		add_child(rewards)
		rewards.game=self
		rewards.set_process(false)
		add_child(feedback)
		feedback.game=self
		preload("res://world_zones.gd").body(self,Vector3(0,-0.1,0),Vector3(30,0.2,30),"floor")
	func drop(id:String,index:int) -> Node3D:
		var node:=Node3D.new()
		add_child(node)
		node.position=Vector3(0,0.35,-1)
		node.set_meta("kind","resource")
		node.set_meta("amount",2)
		node.set_meta("resonant_bonus",1)
		node.set_meta("loot",true)
		preload("res://presence/rewards.gd").decorate(self,node,id,index,2)
		return node

func _initialize():
	run.call_deferred()

func run():
	var game:=Fixture.new()
	root.add_child(game)
	game.stage()
	await physics_frame
	await physics_frame
	var failed: Array=[]
	var a:=game.drop("crystal",0)
	var b:=game.drop("ember_core",1)
	for j in 120: game.rewards._process(1.0/60)
	if absf(a.position.y)>0.001 or a.position.distance_to(b.position)<0.5 or not game.rewards.settling.is_empty(): failed.append("landing")
	if game.trail.events.get("land",0)!=2: failed.append("contact")
	await game.adventure.gather(a,game.hand)
	if not a.visible or not game.rewards.flights.is_empty() or a.get_meta("collecting"): failed.append("failed collection")
	game.reject=false
	await game.adventure.gather(a,game.hand)
	await game.adventure.gather(a,game.hand)
	if game.requests.size()!=2 or game.requests[0]!=game.requests[1] or game.requests[1].amount!=3: failed.append("retry")
	if game.feedback.gathered_count!=1 or game.rewards.flights.size()!=1: failed.append("single award")
	for i in 45:
		game.hand.position.x+=0.002
		game.rewards._process(1.0/60)
	if not game.rewards.flights.is_empty(): failed.append("flight leak")
	for surface in game.trail.fx.SURFACES:
		for event in ["step","land","work","touch","gather"]:
			game.trail.contact(event,surface,Vector3.ZERO,Vector3.RIGHT,0.75)
	game.trail._process(0.016)
	var peak: int=game.trail.fx.stats.active
	for i in 150: game.trail._process(0.1)
	if game.trail.fx.stats.active!=0 or peak<=0 or game.trail.voices.size()!=10: failed.append("pool")
	print("REWARD_RESULT ",[game.requests.size(),game.feedback.gathered_count,game.trail.events,peak,failed])
	quit(0 if failed.is_empty() else 1)
