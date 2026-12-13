extends CanvasLayer
## Desktop preferences have no save-game or bridge dependencies.
const F=preload("res://interface/forge.gd")
const Chart=preload("res://interface/atlas.gd")
const PATH="user://hero-controls.cfg"

var game
var panel:PanelContainer
var picture:TextureRect
var heading:Label
var place:Label
var layout_note:Label
var modern:Button
var classic:Button
var response:HSlider
var meter:Label
var invert:CheckButton
var resume:Button
var uses_classic:=false
var owns_pause:=false
var ready_to_save:=false

func _text(parent:Control,words:String,px:int,color:Color)->Label:
	var l:=Label.new()
	l.text=words
	l.add_theme_color_override("font_color",color)
	l.add_theme_font_size_override("font_size",px)
	parent.add_child(l)
	return l

func _key(parent:Control,words:String,call:Callable)->Button:
	var btn:=Button.new()
	parent.add_child(btn)
	btn.text=words
	btn.custom_minimum_size.y=42
	btn.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	btn.mouse_default_cursor_shape=Control.CURSOR_POINTING_HAND
	btn.pressed.connect(call)
	return btn

func setup(owner_game):
	game=owner_game
	process_mode=PROCESS_MODE_ALWAYS
	layer=94
	hide()
	var shade:=ColorRect.new()
	add_child(shade)
	shade.color=Color("040f18bf")
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	panel=PanelContainer.new()
	shade.add_child(panel)
	panel.theme=F.theme()
	panel.add_theme_stylebox_override("panel",F.cover(18))
	var spread:=HBoxContainer.new()
	panel.add_child(spread)
	spread.add_theme_constant_override("separation",24)
	var left:=VBoxContainer.new()
	spread.add_child(left)
	left.custom_minimum_size.x=252
	left.add_theme_constant_override("separation",10)
	picture=TextureRect.new()
	picture.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
	picture.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED
	picture.size_flags_vertical=Control.SIZE_EXPAND_FILL
	left.add_child(picture)
	place=_text(left,"",21,F.LIGHT)
	F.heading(place)
	place.clip_text=true
	resume=_key(left,"Resume    Esc",close)
	F.gild(resume)
	_key(left,"Open atlas    M",_folio.bind("map"))
	_key(left,"Supplies    I",_folio.bind("supplies"))
	_key(left,"Handbook    F1",_guide)
	var right:=VBoxContainer.new()
	right.custom_minimum_size.x=407
	right.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	right.add_theme_constant_override("separation",10)
	spread.add_child(right)
	heading=_text(right,"Adventure paused",26,F.LIGHT)
	F.heading(heading)
	_text(right,"KEYBOARD  &  MOUSE",14,F.BRASS)
	var presets:=HBoxContainer.new()
	right.add_child(presets)
	modern=_key(presets,"Standard",select.bind(false))
	classic=_key(presets,"Classic",select.bind(true))
	modern.toggle_mode=true
	classic.toggle_mode=true
	layout_note=_text(right,"",16,F.IVORY)
	layout_note.custom_minimum_size.y=100
	layout_note.add_theme_constant_override("line_spacing",4)
	var sense:=HBoxContainer.new()
	right.add_child(sense)
	_text(sense,"Mouse sensitivity",16,F.LIGHT).size_flags_horizontal=Control.SIZE_EXPAND_FILL
	meter=_text(sense,"100%",16,F.MINT)
	response=HSlider.new()
	response.min_value=25
	response.max_value=250
	response.step=5
	response.custom_minimum_size.y=28
	response.value_changed.connect(func(_v): _apply())
	right.add_child(response)
	invert=CheckButton.new()
	invert.text="Invert vertical look"
	invert.toggled.connect(func(_on): _apply())
	right.add_child(invert)
	var footer:=HBoxContainer.new()
	footer.size_flags_vertical=Control.SIZE_SHRINK_END|Control.SIZE_EXPAND
	right.add_child(footer)
	_key(footer,"Restore defaults",_defaults)
	var saved:=ConfigFile.new()
	if not game.diagnostic_offline and not game.smoke and FileAccess.file_exists(PATH):
		var err:=saved.load(PATH)
		if err!=OK: push_warning("Cannot read Hero controls, using defaults. "+error_string(err))
	_restore(saved)
	ready_to_save=not game.diagnostic_offline and not game.smoke
	shade.resized.connect(_fit)
	_fit()

func _restore(saved:ConfigFile):
	response.value=clampf(float(saved.get_value("look","sensitivity",100)),25,250)
	invert.button_pressed=bool(saved.get_value("look","invert",false))
	select(saved.get_value("keys","layout","standard")=="classic")

func _fit():
	var size:=get_viewport().get_visible_rect().size
	var scale:=minf(clampf(size.y/950,1,2.5),minf(size.x/800,size.y/525))
	panel.size=Vector2(748,486)
	panel.scale=Vector2.ONE*scale
	panel.position=((size-panel.size*scale)/2).floor()

func _defaults():
	response.set_value_no_signal(100)
	invert.set_pressed_no_signal(false)
	select(false)

func select(legacy:bool):
	uses_classic=legacy
	classic.set_pressed_no_signal(legacy)
	modern.set_pressed_no_signal(not legacy)
	layout_note.text="WASD   Move     ·     Shift   Sprint     ·     Space   Jump\n"
	if legacy:
		layout_note.text+="E   Take or drop     ·     X   Throw\nF   Next destination     ·     G   Travel"
	else:
		layout_note.text+="E   Interact or take     ·     G   Drop     ·     X   Throw\nM   Atlas     ·     Select a place, then Enter to travel"
	layout_note.text+="\nTab   Toolbelt     ·     J   Journal     ·     P   Pouch"
	_apply()
	if game.field_ui!=null: game.field_ui.refresh_controls(legacy)

func _apply():
	meter.text=str(roundi(response.value))+"%"
	if game.desktop_look!=null:
		game.desktop_look.sensitivity=.0026*response.value/100.0
		game.desktop_look.inverted=invert.button_pressed

func _preferences()->ConfigFile:
	var config:=ConfigFile.new()
	config.set_value("look","sensitivity",roundi(response.value))
	config.set_value("look","invert",invert.button_pressed)
	config.set_value("keys","layout","classic" if uses_classic else "standard")
	return config

func _save():
	if not ready_to_save: return
	var err:=_preferences().save(PATH)
	if err!=OK:
		push_warning("Hero control settings write failed. "+error_string(err))
		game._notice("Could not save controls. Changes last for this session.",4)

func open_menu():
	if visible: return
	game.desktop_look.release_capture()
	game._desktop_cancel_swing()
	if game.archery!=null: game.archery.cancel_draw()
	Input.mouse_mode=Input.MOUSE_MODE_VISIBLE
	var id:String=game.adventure.zone
	place.text=game.scene.zones.get(id,{}).get("name",id.capitalize())
	picture.texture=Chart.portrait(id)
	owns_pause=not get_tree().paused and not is_instance_valid(game.world_builder_view) and not is_instance_valid(game.director_local_view) and not (game.fairy!=null and game.fairy.active)
	heading.text="Adventure paused" if owns_pause else "Controls  ·  World live"
	if owns_pause: get_tree().paused=true
	game.field_ui.hide()
	show()
	_fit()
	resume.grab_focus()

func close(capture:=true):
	if not visible: return
	hide()
	if owns_pause: get_tree().paused=false
	owns_pause=false
	_save()
	game.field_ui.show()
	if capture and game.get_window().has_focus():
		game.desktop_look.set_enabled(true)
		game.desktop_look.capture()

func _guide():
	close(false)
	game.field_ui.toggle_help()

func _folio(page:String):
	close(false)
	game.travel_navigation.show_for(game,page)

func _input(event):
	if not visible or not event is InputEventKey or not event.pressed or event.echo: return
	match event.physical_keycode:
		KEY_ESCAPE: close()
		KEY_M: _folio("map")
		KEY_I: _folio("supplies")
		KEY_F1: _guide()
		_: return
	get_viewport().set_input_as_handled()
