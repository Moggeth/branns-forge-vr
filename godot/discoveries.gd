extends Node
## A view over existing destinations. No duplicate activity or progression state.
var game
var fairy
var opened=false
var confirming=false
var ids=[]
var layer:CanvasLayer
var sheet:PanelContainer
var places:ItemList
var detail:Label
var go:Button
var reset_button:Button
var back:Button
var home:Button
var selected=0
var action_index=0
const F=preload("res://interface/forge.gd")
const Chart=preload("res://interface/atlas.gd")
var portrait:TextureRect
var heading:Label
var notes:ScrollContainer
var shade:ColorRect
const HINTS={
 "forge_yard":"Brann, common goods and your collection. Rest on a friendly hand; H / D-pad down + A perches on a shoulder.",
 "glowroot_grotto":"Your glow wakes sleeping mushroom caps. Fly close and watch the cave blossom.",
 "starlace_archive":"Find three hidden seals. Stay close and reveal with R / middle mouse / Y to open the archive.",
 "moonwater_causeway":"Illuminate the stepping stones. They remember your light briefly, guiding your friend across.",
 "ember_creek":"Pour oil, light it, quench it, use the bellows, then relight. Carry a flame beyond the gate. Aim at a valve and click / RT.",
 "ember_gallery":"Pour oil, light the lamps and experiment with water. Carry matches and bottles with E / back mouse / X."
}
func setup(g,target,f=null):
 game=g; fairy=f
 layer=CanvasLayer.new(); layer.layer=70; target.add_child(layer)
 if fairy!=null:
  var shortcut=Button.new(); layer.add_child(shortcut); shortcut.text="M   Atlas"; shortcut.position=Vector2(18,200); shortcut.theme=preload("res://interface/forge.gd").theme()
  shortcut.pressed.connect(func(): game.travel_navigation.show_for(target,"map",fairy))
 shade=ColorRect.new()
 layer.add_child(shade)
 shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
 shade.color=F.SHADE
 sheet=PanelContainer.new()
 shade.add_child(sheet)
 sheet.theme=F.theme()
 sheet.add_theme_stylebox_override("panel",F.cover(22))
 var column=VBoxContainer.new()
 sheet.add_child(column)
 column.add_theme_constant_override("separation",16)
 var title=Label.new()
 title.text="Little Wing’s travels" if fairy!=null else "Field journal"
 F.heading(title)
 title.add_theme_font_size_override("font_size",29)
 column.add_child(title)
 var row=HBoxContainer.new()
 row.size_flags_vertical=Control.SIZE_EXPAND_FILL
 row.add_theme_constant_override("separation",22)
 column.add_child(row)
 places=ItemList.new()
 places.custom_minimum_size=Vector2(300,100)
 places.fixed_icon_size=Vector2i(54,38)
 places.add_theme_constant_override("v_separation",10)
 places.add_theme_constant_override("icon_margin",13)
 places.item_selected.connect(select_place)
 row.add_child(places)
 var entry=VBoxContainer.new()
 entry.size_flags_horizontal=Control.SIZE_EXPAND_FILL
 entry.add_theme_constant_override("separation",12)
 row.add_child(entry)
 portrait=TextureRect.new()
 portrait.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
 portrait.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED
 entry.add_child(portrait)
 heading=Label.new()
 F.heading(heading)
 heading.add_theme_font_size_override("font_size",23)
 entry.add_child(heading)
 notes=ScrollContainer.new()
 notes.size_flags_vertical=Control.SIZE_EXPAND_FILL
 notes.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED
 entry.add_child(notes)
 detail=Label.new()
 detail.size_flags_horizontal=Control.SIZE_EXPAND_FILL
 detail.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
 detail.add_theme_font_size_override("font_size",18)
 notes.add_child(detail)
 var help=Label.new()
 help.text="↑ ↓  Choose a place      ·      ← →  Actions      ·      Enter / A  Confirm      ·      Esc / B  Back"
 help.add_theme_color_override("font_color",F.FADED)
 column.add_child(help)
 var actions=HBoxContainer.new()
 actions.add_theme_constant_override("separation",10)
 column.add_child(actions)
 go=make_button(actions,"Visit",visit_selected)
 F.gild(go)
 reset_button=make_button(actions,"Reset activity…",request_reset)
 home=make_button(actions,"Return to Brann",return_home)
 back=make_button(actions,"Close",close_menu)
 shade.resized.connect(_fit)
 _fit()
 shade.hide()
func _fit():
 var s=maxf(.1,minf(shade.size.x/840,minf(shade.size.y/545,maxf(1,shade.size.y/850))))
 var bounds=(shade.size/s-Vector2(36,36)).min(Vector2(1040,744))
 sheet.scale=Vector2.ONE*s
 sheet.size=bounds
 sheet.position=(shade.size-bounds*s)/2
 portrait.custom_minimum_size.y=clampf(bounds.y*.31,110,230)
func make_button(parent,text,callback):
 var b=Button.new(); b.text=text; b.size_flags_horizontal=Control.SIZE_EXPAND_FILL; b.custom_minimum_size.y=48; b.pressed.connect(callback); parent.add_child(b); return b
func show_menu():
 ids.clear(); places.clear()
 for id in game.scene.zones:
  ids.append(id); places.add_item(str(game.scene.zones[id].get("name",id.capitalize())),Chart.portrait(id))
 opened=true; confirming=false; shade.show(); action_index=0
 F.reveal(shade)
 if fairy!=null: fairy._focus_lost(); fairy.focused=true
 Input.mouse_mode=Input.MOUSE_MODE_VISIBLE
 select_place(maxi(0,ids.find(game.adventure.zone)))
func select_place(index):
 selected=index; confirming=false; places.select(index); places.ensure_current_is_visible()
 var id=ids[selected]
 portrait.texture=Chart.portrait(id)
 heading.text=str(game.scene.zones[id].get("name",id))
 notes.scroll_vertical=0
 var region=preload("res://travel_navigation.gd").REGIONS.get(id,["Explore, gather and try your inventions."])
 detail.text=HINTS.get(id,region[0])
 if id=="forge_yard": detail.text+="\n\n"+game.adventure._requirements()
 if fairy!=null or (game.fairy!=null and game.fairy.active):
  detail.text+="\n\nBoth companions travel together. Little Wing’s cargo stays safely behind."
 elif region.size()>1: detail.text+="\n\n"+region[1]
 go.text="Visit"
 reset_button.text="Reset activity…"
 back.text="Close"
 reset_button.disabled=id!="ember_creek" or game.adventure.zone!=id
 reset_button.visible=not reset_button.disabled
 action_index=0
func close_menu():
 if confirming: select_place(selected); return
 opened=false; shade.hide()
 if fairy!=null:
  fairy.keys.clear(); fairy.pad_buttons.clear(); fairy.buttons={"dart":true,"ping":true}; fairy._capture_mouse()
func visit_selected():
 if confirming:
  game.ember_creek.reset(); select_place(selected); return
 var id=ids[selected]
 close_menu()
 if id=="ember_creek": game.ember_creek.visit()
 elif id=="ember_gallery": game.ember_gallery.act("visit")
 else: game.adventure.travel(id)
func return_home():
 confirming=false; close_menu(); game.adventure.travel("forge_yard")
func request_reset():
 if reset_button.disabled: return
 heading.text="Reset Ember Creek?"
 notes.scroll_vertical=0
 confirming=true; go.text="Confirm reset"; back.text="Cancel reset"; reset_button.disabled=true
 detail.text="Clear its spilled fuel and close its puzzle gate. You and your companion return to the creek entrance. Held items, inventory, progression and every other area remain unchanged."
 action_index=3; back.grab_focus()
func input_event(event):
 if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode==(KEY_N if fairy!=null else KEY_J):
  if opened: close_menu()
  else: show_menu()
  return true
 if not opened: return false
 if event is InputEventKey or event is InputEventJoypadButton: layer.get_viewport().set_input_as_handled()
 var code=-1
 if event is InputEventJoypadButton and event.pressed: code=event.button_index
 if event is InputEventKey and event.pressed and not event.echo:
  code={KEY_UP:JOY_BUTTON_DPAD_UP,KEY_DOWN:JOY_BUTTON_DPAD_DOWN,KEY_LEFT:JOY_BUTTON_DPAD_LEFT,KEY_RIGHT:JOY_BUTTON_DPAD_RIGHT,KEY_ENTER:JOY_BUTTON_A,KEY_ESCAPE:JOY_BUTTON_B}.get(event.physical_keycode,-1)
 if code==JOY_BUTTON_B: close_menu()
 elif code in [JOY_BUTTON_DPAD_UP,JOY_BUTTON_DPAD_DOWN] and not confirming: select_place(posmod(selected+(-1 if code==JOY_BUTTON_DPAD_UP else 1),ids.size()))
 elif code in [JOY_BUTTON_DPAD_LEFT,JOY_BUTTON_DPAD_RIGHT]:
  var step=-1 if code==JOY_BUTTON_DPAD_LEFT else 1
  action_index=posmod(action_index+step,4)
  if action_index==1 and reset_button.disabled: action_index+=step
  [go,reset_button,home,back][action_index].grab_focus()
 elif code==JOY_BUTTON_A:
  var button=[go,reset_button,home,back][action_index]
  if not button.disabled: button.pressed.emit()
 return true
