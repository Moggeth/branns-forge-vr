extends RefCounted
## Shared materials, type and ornament for native Adventure controls.
const INK = Color("0b1a20")
const SLATE = Color("132930")
const RAISED = Color("213b41")
const BRONZE = Color("876849")
const BRASS = Color("e5b66b")
const LIGHT = Color("ffdf9e")
const IVORY = Color("fff2d7")
const FADED = Color("b7c8c7")
const MINT = Color("81dfc9")
const SEAL = Color("164d4d")
const RED = Color("ffab87")
const SHADE = Color("060f16b5")
static var typefaces := {}
static var shared: Theme

static func face(book:=false, bold:=false) -> Font:
	var key := int(book)*2 + int(bold)
	if not typefaces.has(key):
		var f := SystemFont.new()
		f.font_names=PackedStringArray(["Georgia","Cambria","DejaVu Serif"] if book else ["Segoe UI","Noto Sans","DejaVu Sans"])
		f.font_weight=700 if bold else 400
		f.antialiasing=TextServer.FONT_ANTIALIASING_GRAY
		typefaces[key]=f
	return typefaces[key]

static func plate(fill:Color=SLATE,edge:Color=BRONZE,pad:=8,radius:=5,line:=1) -> StyleBoxFlat:
	var b:=StyleBoxFlat.new()
	b.bg_color=fill
	b.border_color=edge
	b.set_border_width_all(line)
	b.set_corner_radius_all(radius)
	b.set_content_margin_all(pad)
	return b

static func cover(pad:=16) -> StyleBoxFlat:
	var b:=plate(INK,BRASS,pad,9,2)
	b.shadow_size=14
	b.shadow_color=Color("030a0cb8")
	b.shadow_offset=Vector2(0,5)
	return b

static func theme() -> Theme:
	if shared: return shared
	shared=Theme.new()
	shared.default_font=face()
	shared.default_font_size=16
	for kind in ["Button","OptionButton","CheckBox","CheckButton"]:
		for state in ["normal","hover","pressed","disabled","hover_pressed","focus"]:
			var active:bool=state in ["pressed","hover_pressed"]
			var hover:bool=state=="hover"
			var style:=plate((SEAL if active else (RAISED if hover else SLATE)),MINT if active else (LIGHT if hover else BRONZE),4,5)
			style.content_margin_left=9
			style.content_margin_right=9
			if state=="disabled":
				style.bg_color=INK
				style.border_color=RAISED
			if state=="focus":
				style=plate(Color.TRANSPARENT,LIGHT,0,5,2)
				style.draw_center=false
			shared.set_stylebox(state,kind,style)
		for prop in ["font_color","font_hover_color","font_focus_color","font_pressed_color","font_hover_pressed_color"]:
			shared.set_color(prop,kind,IVORY if prop=="font_color" else LIGHT)
		shared.set_color("font_disabled_color",kind,Color("9eaaad"))
		shared.set_font("font",kind,face(false,true))
	for kind in ["Panel","PanelContainer","PopupMenu","Window","AcceptDialog","LineEdit","ItemList","TooltipPanel"]:
		shared.set_stylebox("panel",kind,plate(INK,BRONZE,8))
		shared.set_color("font_color",kind,IVORY)
		shared.set_color("font_selected_color",kind,LIGHT)
		shared.set_color("font_hover_color",kind,LIGHT)
	shared.set_stylebox("hover","PopupMenu",plate(RAISED,BRASS,4))
	shared.set_stylebox("normal","LineEdit",plate(SLATE,BRONZE,8))
	shared.set_stylebox("focus","LineEdit",plate(Color.TRANSPARENT,MINT,0))
	shared.set_color("caret_color","LineEdit",LIGHT)
	shared.set_color("font_placeholder_color","LineEdit",FADED)
	shared.set_color("font_color","Label",IVORY)
	shared.set_color("font_color","TooltipLabel",IVORY)
	shared.set_color("title_color","Window",LIGHT)
	shared.set_stylebox("embedded_border","Window",plate(SLATE,BRONZE,10))
	for state in ["selected","selected_focus","hovered","hovered_selected","hovered_selected_focus"]:
		shared.set_stylebox(state,"ItemList",plate(RAISED if state=="hovered" else SEAL,BRASS,4))
	for axis in ["VScrollBar","HScrollBar"]:
		shared.set_stylebox("scroll",axis,plate(INK,RAISED,5))
		for state in ["grabber","grabber_highlight","grabber_pressed"]:
			shared.set_stylebox(state,axis,plate(BRONZE if state=="grabber" else BRASS,INK,6,5,2))
	shared.set_stylebox("background","ProgressBar",plate(INK,BRONZE,1))
	shared.set_stylebox("fill","ProgressBar",plate(SEAL,MINT,0))
	return shared

static func gild(button:Button) -> void:
	for state in ["normal","hover","pressed","hover_pressed"]:
		var b:=plate(BRASS if state=="pressed" else (Color("ffc266") if state=="normal" else LIGHT),Color("ffdd91"),6,6)
		b.border_width_bottom=3
		b.shadow_color=Color("401a0d90")
		b.shadow_offset=Vector2(0,2)
		b.shadow_size=1
		button.add_theme_stylebox_override(state,b)
	for key in ["font_color","font_hover_color","font_pressed_color","font_focus_color","font_hover_pressed_color"]:
		button.add_theme_color_override(key,Color("35200d"))
	button.add_theme_font_override("font",face(true,true))

static func heading(label:Label) -> void:
	label.add_theme_font_override("font",face(true,true))
	label.add_theme_color_override("font_color",LIGHT)

static func diamond(c:CanvasItem,p:Vector2,r:float,tint:Color) -> void:
	c.draw_colored_polygon(PackedVector2Array([p+Vector2.UP*r,p+Vector2.RIGHT*r,p+Vector2.DOWN*r,p+Vector2.LEFT*r]),tint)

static func trim(c:CanvasItem,r:Rect2,s:float) -> void:
	c.draw_rect(r,BRONZE,false,maxf(1.0,s))
	for ix in [-1,1]:
		for iy in [-1,1]:
			var dir:=Vector2(ix,iy)
			var p:=r.get_center()-dir*r.size*0.5
			var a:=Vector2(ix*19*s,0)
			var b:=Vector2(0,iy*19*s)
			c.draw_colored_polygon(PackedVector2Array([p,p+a,p+b]),INK)
			c.draw_polyline(PackedVector2Array([p+a,p,p+b,p+a]),BRASS,1.45*s,true)
			diamond(c,p+dir*5.5*s,2.8*s,LIGHT)

# A quick wash of colour on opening. Child geometry and hit areas stay fixed.
static func reveal(node:CanvasItem) -> void:
	if DisplayServer.get_name()=="headless": return
	node.modulate.a=.35
	node.create_tween().set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT).tween_property(node,"modulate:a",1.0,.15)
