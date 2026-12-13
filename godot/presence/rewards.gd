extends Node3D
## One visual per real drop. Reward authority stays with the original owner.
const Art = preload("res://presence/resource_art.gd")
const Motion = preload("res://presence/pickup_motion.gd")
var game
var settling: Array[Dictionary] = []
var flights: Array[Dictionary] = []

static func decorate(world,drop: Node3D,id: String,index := 0,total := 1):
	var visual := Art.make(id)
	drop.add_child(visual)
	visual.scale=Vector3.ONE*1.36
	drop.set_meta("resource",id)
	drop.set_meta("pickup_art",visual)
	if world.get("rewards")!=null:
		world.rewards.place(drop,id,index,total)
	world._collider(drop,Vector3(0.31,0.28,0.31),Vector3(0,0.12,0))

func floor_at(at: Vector3,up: Vector3) -> Dictionary:
	if game.adventure.zone=="orchard_planet" and game.get("orchard_planet")!=null:
		var planet = game.orchard_planet
		var radial: Vector3=planet.direction_at(at)
		return {"position":planet.surface_point(radial),"normal":planet.normal_at(radial)}
	var query:=PhysicsRayQueryParameters3D.create(at+up*0.35,at-up*4.0,1)
	var skip: Array[RID] = []
	for i in 8:
		var hit:=get_world_3d().direct_space_state.intersect_ray(query)
		if hit.is_empty(): return {}
		var owner_node = game._owner(hit.collider)
		if hit.normal.dot(up)>0.5 and (owner_node==null or owner_node.get_meta("kind","") in ["floor","solid","bridge",""]):
			return hit
		skip.append(hit.rid)
		query.exclude=skip
	return {}

func place(drop: Node3D,id: String,index: int,total: int):
	var start := drop.global_position
	var up: Vector3=game.local_up_at(start)
	var yaw:=TAU*float(index)/maxi(1,total)
	var tangent: Vector3=(-game.camera.global_basis.z).slide(up)
	if tangent.length_squared()<0.001: tangent=game.camera.global_basis.x.slide(up)
	var outward := tangent.normalized().rotated(up,yaw)
	var landing := start + outward*(0.33 if total>1 else 0.0)
	var floor_hit:=floor_at(landing,up)
	if floor_hit.is_empty(): floor_hit=floor_at(start,up)
	if floor_hit.is_empty():
		# Collision streaming can lag the defeat. Re-probe without losing the item.
		drop.global_basis=Basis.looking_at(tangent.normalized(),up)
	else:
		landing=floor_hit.position
		up=floor_hit.normal
	var aim:=tangent.slide(up)
	if aim.length_squared()<0.001: aim=outward.cross(up)
	var rest := Transform3D(Basis.looking_at(aim.normalized(),up),landing)
	var duration := 1.27 if id in ["crystal","ember_core","star_gem"] else (0.72 if id in ["spore","sky_bloom","rat_tail"] else 0.92)
	settling.append({"node":drop,"id":id,"start":start,"rest":rest,"age":0.0,
		"duration":duration,"hit":false,"waiting":floor_hit.is_empty(),"retry":0.0})

func collect(point: Vector3,id: String,hand=null):
	if point.distance_squared_to(game.camera.global_position)>144.0: return
	if id=="meteor_gem": id="star_gem"
	var up: Vector3=game.local_up_at(point)
	var target = hand if is_instance_valid(hand) and hand!=game.camera else game.workshop.pouch
	game.trail.contact("gather",id,point,up,0.8,hand)
	if game.get("playful_feedback")!=null and game.playful_feedback.reduced_motion: return
	if flights.size()>=16: flights.pop_front().art.queue_free()
	var piece:=Art.make(id)
	add_child(piece)
	piece.global_position=point
	flights.append({"art":piece,"id":id,"up":up,"start":point,"age":0.0,"target":target,
		"zone":game.adventure.zone,"basis":game.camera.global_basis.orthonormalized()})

func _process(delta: float):
	for i in range(settling.size()-1,-1,-1):
		var entry := settling[i]
		var node = entry.node
		if not is_instance_valid(node) or not node.visible:
			settling.remove_at(i)
			continue
		if not node.is_visible_in_tree(): continue
		entry.age+=delta
		if entry.waiting:
			if entry.age<entry.retry: continue
			entry.retry=entry.age+0.75
			var hit:=floor_at(entry.start,entry.rest.basis.y)
			if hit.is_empty(): continue
			entry.rest=Transform3D(Basis.looking_at((-entry.rest.basis.z).slide(hit.normal),hit.normal),hit.position)
			entry.waiting=false
			entry.age=0.0
		var rest: Transform3D=entry.rest
		if game.get("playful_feedback")!=null and game.playful_feedback.reduced_motion:
			node.global_transform=rest
			settling.remove_at(i)
			continue
		if entry.age<0.34:
			var u: float=entry.age/0.34
			var contact: Transform3D=rest*Motion.settle(entry.id,0)
			node.global_transform=Transform3D(contact.basis,entry.start.lerp(contact.origin,u)+rest.basis.y*0.58*u*(1-u))
			continue
		if not entry.hit:
			entry.hit=true
			game.trail.contact("land",entry.id,rest.origin,rest.basis.y,0.48)
		var portion := clampf((entry.age-0.34)/entry.duration,0,1)
		node.global_transform=rest*Motion.settle(entry.id,portion)
		if portion>=1: settling.remove_at(i)
	for i in range(flights.size()-1,-1,-1):
		var f:=flights[i]
		f.age+=delta
		var t:=clampf(f.age/0.48,0.0,1.0)
		if not is_instance_valid(f.target) or game.adventure.zone!=f.zone or t>=1.0:
			f.art.queue_free()
			flights.remove_at(i)
			continue
		var destination: Vector3=f.target.global_position
		var path: Vector3=f.start.lerp(destination,smoothstep(0.0,1.0,t))
		f.art.global_transform=Transform3D(f.basis,path)*Motion.flight(f.id,t)
		f.art.visible=f.art.global_position.distance_squared_to(game.camera.global_position)>0.045
