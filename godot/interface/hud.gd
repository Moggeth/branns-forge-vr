extends Control
## The scaled safe frame keeps the horizon and both hands free of panels.
const F=preload("res://interface/forge.gd")
const VEIL=Color("08171eed")
const ACTIONS=["M   Atlas","I   Supplies","J   Journal","F1   Help","Esc   Menu"]
var game
var vitals:Label
var xp:Label
var idle:Label
var goal:Label
var toast:Label
var keys:HBoxContainer
var guide_template:String
var help_title:Label
var help_keys:Label
var hp:=-1
var ratio:=-1.0
var heading:=-1
var until:=0.0
var quiet:=false
var item_bounds:=Rect2()
var last_hint:=""

func _label(px:int,tint:Color,book:=false,strong:=false)->Label:
	var node:=Label.new()
	add_child(node)
	node.add_theme_font_override("font",F.face(book,strong))
	node.add_theme_font_size_override("font_size",px)
	node.add_theme_color_override("font_color",tint)
	node.mouse_filter=MOUSE_FILTER_IGNORE
	node.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
	return node

func setup(owner_game)->void:
	game=owner_game
	theme=F.theme()
	mouse_filter=MOUSE_FILTER_IGNORE
	vitals=_label(15,F.IVORY,false,true)
	xp=_label(14,F.MINT)
	game.hud=_label(20,F.LIGHT,true,true)
	game.info=_label(15,F.IVORY)
	game.info.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	game.info.max_lines_visible=3
	game.travel_target=_label(15,F.MINT,false,true)
	goal=_label(20,F.LIGHT,true,true)
	idle=_label(15,F.MINT,false,true)
	idle.text="F   Choose a destination"
	toast=_label(16,F.IVORY,false,true)
	toast.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER
	toast.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	toast.max_lines_visible=3
	toast.add_theme_stylebox_override("normal",F.plate(VEIL,F.BRONZE,9))
	keys=HBoxContainer.new()
	add_child(keys)
	keys.add_theme_constant_override("separation",6)
	for caption in ACTIONS:
		var b:=Button.new()
		b.text=caption
		b.focus_mode=FOCUS_NONE
		b.mouse_default_cursor_shape=CURSOR_POINTING_HAND
		b.custom_minimum_size=Vector2(0,37)
		b.add_theme_font_size_override("font_size",14)
		b.pressed.connect(_shortcut.bind(keys.get_child_count()))
		keys.add_child(b)
	var page:=PanelContainer.new()
	game.desktop_help_panel=page
	add_child(page)
	page.add_theme_stylebox_override("panel",F.cover(24))
	var guide:=Label.new()
	page.add_child(guide)
	guide.size_flags_vertical=SIZE_SHRINK_BEGIN
	guide.add_theme_font_size_override("font_size",16)
	guide.add_theme_constant_override("line_spacing",13)
	guide_template="\n\nWASD move   ·   Shift sprint   ·   Space jump   ·   Mouse look   ·   {escape}\n{hands}   ·   X throw   ·   Left / right click for item actions\n1–8 equip tools    ·    Hold right click and swing the axe for Power Cleave\n9 equip    ·    R reload or hold to reel    ·    C fit or return reel at rack\n0 equip    ·    Hold left click to draw, release to fire    ·    Right click to bend\n1 then right click for Forge Pulse    ·    Only fire hurts ghosts\nCarry the basket    ·    F store or take a skull    ·    Deposit three\nM atlas   ·   {travel}   ·   T teleport   ·   J journal\nP pouch    ·    I supplies    ·    Tab toolbelt    ·    U workshop    ·    V talk\nF8 Little Wing    ·    F9 World Builder    ·    F11 fullscreen"
	refresh_controls(true)
	help_keys=_label(16,F.BRASS,false,true)
	help_keys.add_theme_constant_override("line_spacing",13)
	help_keys.text="\n\nMovement\nHands\nTools\nSiegebird\nEmberwing\nFire\nSkulls\nTravel\nWorkshop\nView"
	help_title=_label(25,F.LIGHT,true,true)
	help_title.text="The adventurer’s handbook"
	page.hide()
	get_viewport().size_changed.connect(_fit)
	_fit()

func refresh_controls(classic:bool):
	var guide:Label=game.desktop_help_panel.get_child(0)
	guide.text=guide_template.format({
		"escape":"Esc cursor" if classic else "Esc menu",
		"hands":"E take or drop" if classic else "E interact / take   ·   G drop",
		"travel":"F next stop   ·   G travel" if classic else "Enter to travel on map"
	})
	idle.text="F   Choose a destination" if classic else "M   Open atlas"

func _shortcut(index:int)->void:
	match index:
		0,1: game.travel_navigation.show_for(game,"map" if index==0 else "supplies")
		2: game.discoveries.show_menu()
		3: toggle_help()
		4:
			if game.desktop_menu!=null and not (game.fairy!=null and game.fairy.active): game.desktop_menu.open_menu()

func toggle_help()->void:
	game.desktop_help_panel.visible=not game.desktop_help_panel.visible
	if game.desktop_help_panel.visible:
		F.reveal(game.desktop_help_panel)
		game.desktop_look.release_capture()
		game._desktop_cancel_swing()
		if game.archery!=null: game.archery.cancel_draw()
	queue_redraw()

func _fit()->void:
	var viewport:=get_viewport_rect().size
	var s:=minf(clampf(viewport.y/900,1,2.4),minf(viewport.x/940,viewport.y/582))
	scale=Vector2.ONE*maxf(0.1,s)
	size=viewport/scale
	var w:=size.x
	var h:=size.y
	vitals.position=Vector2(95,23)
	xp.position=Vector2(95,60)
	goal.position=Vector2(w-293,26)
	goal.size=Vector2(269,27)
	game.travel_target.position=Vector2(w-293,56)
	game.travel_target.size=Vector2(269,23)
	keys.size=keys.get_combined_minimum_size()
	keys.position=Vector2(w-keys.size.x-22,h-63)
	idle.position=game.travel_target.position
	idle.size=game.travel_target.size
	vitals.size=Vector2(196,24)
	xp.size=Vector2(198,22)
	help_title.size=Vector2(710,44)
	help_keys.size=Vector2(131,454)
	last_hint=""
	var origin:=((size-Vector2(798,514))/2).floor()
	game.desktop_help_panel.position=origin
	game.desktop_help_panel.size=Vector2(798,514)
	game.desktop_help_panel.get_child(0).add_theme_stylebox_override("normal",F.plate(Color.TRANSPARENT,Color.TRANSPARENT,0,0,0))
	game.desktop_help_panel.get_child(0).get_theme_stylebox("normal").content_margin_left=134
	help_keys.position=origin+Vector2(25,24)
	help_title.position=origin+Vector2(25,21)
	queue_redraw()

func notice(message:String,seconds:float)->void:
	if game.elapsed<0.5 or message.is_empty() or message.length()>205: return
	toast.text=message
	until=game.elapsed+minf(5,seconds)

func sync(item:String)->void:
	var a=game.adventure
	var tier=int(game.state.get("tier",1))
	var data:Dictionary=game.quests.data if game.quests!=null else {}
	var level:float=float(data.get("levelXp",0))/maxf(1,float(data.get("nextLevelXp",100)))
	var north:=posmod(roundi(game.camera.global_rotation.y*180/PI),360)
	var hide_frame:bool=(game.travel_navigation!=null and game.travel_navigation.hero_modal_open()) or (game.discoveries!=null and game.discoveries.opened) or (game.qol!=null and game.qol.opened) or (game.workshop!=null and game.workshop.desktop_reading) or game.desktop_help_panel.visible
	if heading!=north or hp!=ceili(a.hp) or ratio!=level or quiet!=hide_frame:
		heading=north
		hp=ceili(a.hp)
		ratio=level
		quiet=hide_frame
		queue_redraw()
	help_title.visible=game.desktop_help_panel.visible
	help_keys.visible=help_title.visible
	for node in [vitals,xp,game.info,game.hud,goal,game.travel_target,keys]:
		node.visible=not quiet
	vitals.text="%d / 100   ·   Forge tier %d"%[hp,tier]
	xp.text=game.quests.level_line() if not data.is_empty() else "Local adventure"
	goal.text=game.scene.zones.get(a.zone,{}).get("name",str(a.zone).capitalize())
	var targeted:bool=game.travel_navigation!=null and game.travel_navigation.selected!=a.zone
	game.travel_target.visible=targeted and not quiet
	idle.visible=not targeted and not quiet
	game.hud.text=item
	var signature:=item+" "+str(game.info.text)
	if signature!=last_hint:
		last_hint=signature
		var span:=minf(680,keys.position.x-83)
		var width:=maxf(F.face(true,true).get_string_size(item,HORIZONTAL_ALIGNMENT_LEFT,-1,20).x,F.face().get_string_size(game.info.text,HORIZONTAL_ALIGNMENT_LEFT,-1,15).x)
		span=minf(span,maxf(width+8,288))
		var height:=clampf(F.face().get_multiline_string_size(game.info.text,HORIZONTAL_ALIGNMENT_LEFT,span,15).y+5,25,66)
		item_bounds=Rect2(20,size.y-71-height,span+46,53+height)
		game.hud.position=item_bounds.position+Vector2(29,10)
		game.hud.size=Vector2(span,29)
		game.info.position=item_bounds.position+Vector2(29,41)
		game.info.size=Vector2(span,height)
		queue_redraw()
	toast.visible=not quiet and until>game.elapsed
	if toast.visible: toast.modulate.a=clampf((until-game.elapsed)*3,0,1)

func _ribbon(rect:Rect2)->void:
	draw_style_box(F.plate(VEIL,F.BRONZE,0,6),rect)
	draw_line(rect.position+Vector2(12,1),rect.position+Vector2(rect.size.x*0.56,1),F.BRASS,1)
	F.diamond(self,rect.position+Vector2(12,1),3,F.LIGHT)

func _draw()->void:
	if game==null or game.desktop_help_panel==null: return
	if game.desktop_help_panel.visible:
		draw_rect(Rect2(Vector2.ZERO,size),F.SHADE)
		var corner:Vector2=game.desktop_help_panel.position
		draw_string(F.face(),corner+Vector2(0,536),"F1   /   Esc     Close handbook",HORIZONTAL_ALIGNMENT_CENTER,798,16,F.IVORY)
		return
	if quiet: return
	var p:=size/2
	F.diamond(self,p,4,Color("1f1614c0"))
	F.diamond(self,p,2.5,F.IVORY)
	for dir in [Vector2.UP,Vector2.LEFT,Vector2.RIGHT,Vector2.DOWN]:
		draw_line(p+dir*7,p+dir*11,Color("301f12cc"),3,true)
		draw_line(p+dir*7,p+dir*11,F.LIGHT,1,true)
	_ribbon(Rect2(48,17,254,71))
	p=Vector2(53,53)
	for r in [34,30,26]:
		draw_circle(p,r,F.INK,true,-1,true)
		draw_circle(p,r,F.BRASS if r!=30 else F.BRONZE,false,1.5,true)
	draw_circle(p,25,Color("912e38") if hp>25 else Color("c92e1c"),true,-1,true)
	draw_colored_polygon(PackedVector2Array([p+Vector2(-12,-4),p+Vector2(-9,-11),p+Vector2(-4,-11),p+Vector2(0,-7),p+Vector2(5,-12),p+Vector2(11,-9),p+Vector2(12,-3),p+Vector2(0,12)]),F.IVORY)
	for i in 10:
		var x:=95+i*19
		draw_rect(Rect2(x,49,17,7),Color("503133"))
		draw_rect(Rect2(x,49,17*clampf(hp/10.0-i,0,1),7),Color("ff7156" if hp<=25 else "d95553"))
	draw_rect(Rect2(95,85,188*clampf(ratio,0,1),2),F.MINT)
	_ribbon(Rect2(size.x-375,17,355,71))
	p=Vector2(size.x-333,53)
	draw_circle(p,25,F.BRONZE,false,1.5,true)
	for i in 8:
		var dir:=Vector2.UP.rotated(i*PI/4)
		draw_line(p+dir*21,p+dir*25,F.BRASS,2,true)
	var d:=Vector2.UP.rotated(deg_to_rad(heading))
	for dir in [d,-d]:
		draw_colored_polygon(PackedVector2Array([p+dir*21,p+dir.orthogonal()*7,p-dir.orthogonal()*7]),F.MINT if dir==d else F.BRONZE)
	F.diamond(self,p,4,F.LIGHT)
	_ribbon(item_bounds)
	draw_line(Vector2(34,item_bounds.position.y+23),Vector2(34,size.y-35),F.BRONZE,1)
	F.diamond(self,Vector2(34,item_bounds.position.y+23),5,F.BRASS)
