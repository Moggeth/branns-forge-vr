extends Control
## Painted schematic, not a projection of physics coordinates. The host owns travel.
signal picked(id:String)

const F = preload("res://interface/forge.gd")
const ART = preload("res://interface/atlas.png")
# Points sit just below each painted landmark to keep the silhouette visible.
const PINS := {
	"orchard_planet":Vector2(109,125),"cloudbreak_keep":Vector2(444,151),
	"sky_garden":Vector2(871,146),"starfall_ridge":Vector2(1237,116),
	"orchard_highlands":Vector2(195,330),"pinewood_ruins":Vector2(532,316),
	"crystal_hollow":Vector2(795,326),"starlace_archive":Vector2(1167,331),
	"sandstone_quarry":Vector2(186,536),"forge_yard":Vector2(610,532),
	"mushroom_glade":Vector2(971,515),"moonwater_causeway":Vector2(1250,544),
	"enchanted_kitchen":Vector2(199,732),"gloamfen":Vector2(509,729),
	"glowroot_grotto":Vector2(891,739),"ember_foundry":Vector2(1234,745),
	"ember_gallery":Vector2(491,984),"ember_creek":Vector2(918,981)
}
var names:Dictionary={}
var here:=""
var target:=""
var hover:=""
var captions:=true

func _ready() -> void:
	mouse_exited.connect(func(): point_at(""))
	clip_contents=true
	mouse_filter=MOUSE_FILTER_STOP

func sync(destinations:Array, current:String, selected:String) -> void:
	var index:={}
	for d in destinations:
		if PINS.has(str(d.id)): index[str(d.id)]=str(d.name)
	if index==names and here==current and selected==target: return
	names=index
	here=current
	target=selected
	if not names.has(hover): hover=""
	queue_redraw()

static func portrait(id:String) -> AtlasTexture:
	var patch:=AtlasTexture.new()
	patch.atlas=ART
	var center:Vector2=PINS.get(id,PINS.forge_yard)-Vector2(0,62)
	var origin:Vector2=(center-Vector2(161,76)).clamp(Vector2.ZERO,ART.get_size()-Vector2(322,152))
	patch.region=Rect2(origin,Vector2(322,152))
	patch.filter_clip=true
	return patch

func at(id:String) -> Vector2:
	return size*Vector2(PINS[id])/ART.get_size()

func point_at(id:String) -> void:
	if id==hover: return
	hover=id
	mouse_default_cursor_shape=CURSOR_POINTING_HAND if hover!="" else CURSOR_ARROW
	queue_redraw()

func nearest(p:Vector2) -> String:
	var best:=1.0
	var id:=""
	for key in names:
		var d:Vector2=(p-at(key))/Vector2(maxf(size.x*0.103,21),maxf(size.y*0.094,20))
		# Artwork remains clickable above the pin.
		var distance:=d.length_squared()
		if d.y<0: distance=Vector2(d.x,d.y*0.84).length_squared()
		if distance<best:
			id=key
			best=distance
	return id

func _gui_input(event:InputEvent) -> void:
	if event is InputEventMouseMotion: point_at(nearest(event.position))
	if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT and event.pressed:
		var id:=nearest(event.position)
		if id!="":
			picked.emit(id)
			accept_event()

func _draw() -> void:
	draw_texture_rect(ART,Rect2(Vector2.ZERO,size),false)
	var s:=clampf(minf(size.x/670.0,size.y/500.0),0.72,2.8)
	if names.has(here) and names.has(target) and here!=target:
		var a:=at(here)
		var b:=at(target)
		var mid:=(a+b)*0.5-Vector2(0,minf(a.distance_to(b)*0.29,76*s))
		var steps:=maxi(2,ceili(a.distance_to(b)/(10*s)))
		for i in range(1,steps):
			var t:=float(i)/steps
			var p:=a.bezier_interpolate(mid,mid,b,t)
			draw_circle(p,3.3*s,F.INK,true,-1,true)
			draw_circle(p,1.9*s,F.LIGHT,true,-1,true)
	for id in names:
		if id!=here and id!=target and id!=hover: _pin(id,s)
	for id in [here,target,hover]:
		if names.has(id): _pin(id,s)
	F.trim(self,Rect2(Vector2.ONE,size-Vector2(2,2)),s)

func _pin(id:String,s:float) -> void:
	var selected:=id==target or id==hover
	var current:=id==here
	var p:=at(id)
	var color:Color=F.MINT if current else (F.LIGHT if selected else F.BRASS)
	var radius:=s*(12.0 if selected or current else 8.0)
	draw_circle(p+Vector2(0,1.5)*s,radius+2*s,F.SHADE,true,-1,true)
	draw_circle(p,radius,F.INK,true,-1,true)
	draw_arc(p,radius-1,0,TAU,32,color,2*s,true)
	if current:
		draw_colored_polygon(PackedVector2Array([p+Vector2(0,-7)*s,p+Vector2(6,5)*s,p+Vector2(0,3)*s,p+Vector2(-6,5)*s]),color)
	else:
		F.diamond(self,p,radius*0.55,color)
	if not (current or selected or (captions and size.x>=530 and size.y>375)): return
	var title:String=names[id]
	var weight:=F.face(false,true)
	var fs:=maxi(12,roundi((16 if selected or current else 13)*s))
	var text_width:=weight.get_string_size(title,HORIZONTAL_ALIGNMENT_LEFT,-1,fs).x
	var w:=text_width+14*s
	var h:=fs*1.42
	var origin:=Vector2(clampf(p.x-w/2,3,size.x-w-3),minf(p.y+radius+1,size.y-h-3))
	var pill:=Rect2(origin,Vector2(w,h))
	draw_rect(pill,F.INK if selected or current else Color("08171cd7"))
	if selected or current: draw_rect(pill,color,false,1.35*s)
	draw_string(weight,origin+Vector2(7*s,h*0.5+fs*0.36),title,HORIZONTAL_ALIGNMENT_LEFT,-1,fs,color if selected or current else F.IVORY)
