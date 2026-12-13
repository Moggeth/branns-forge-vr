extends Control
## Illustrated ledger marks. Shape + colour identify materials even at small sizes.
const F=preload("res://interface/forge.gd")
var kind:String
func _init(title:String):
	kind=title.to_lower()
	mouse_filter=MOUSE_FILTER_IGNORE
	size_flags_vertical=SIZE_SHRINK_CENTER

func _disc(x:float,y:float,r:float,tint:Color):
	draw_circle(Vector2(x,y),r,tint,true,-1,true)

func _shape(points:Array,tint:Color):
	var polygon:=PackedVector2Array()
	for i in range(0,points.size(),2): polygon.append(Vector2(points[i],points[i+1]))
	draw_colored_polygon(polygon,tint)

func _draw():
	draw_set_transform(size*.5,0,Vector2.ONE*size.x/25)
	_disc(0,0,12,F.INK)
	match kind:
		"rat tails":
			draw_arc(Vector2(-2,2),5,-PI,PI*.76,18,Color("ed9d90"),2,true)
			draw_line(Vector2(-7,2),Vector2(6,-7),Color("ffb99b"),3,true)
		"lumber","stockpile lumber":
			_shape([-8,1,2,-8,7,-7,9,-1,-1,8],Color("ae6640"))
			_disc(-4,4,5,Color("efbc75"))
			draw_circle(Vector2(-4,4),2.5,F.BRONZE,false,1,true)
			draw_line(Vector2(-2,-1),Vector2(5,-7),F.LIGHT,1,true)
		"iron","star iron":
			_shape([-9,-1,3,-7,8,-4,10,2,-3,8,-10,5],Color("8399ab"))
			_shape([-9,-1,3,-7,8,-4,-4,2],Color("daefff"))
			_shape([-9,-1,-4,2,-3,8,-10,5],Color("576279"))
		"stone":
			_shape([-9,2,-5,-6,3,-8,9,2,6,6,-4,8],Color("819197"))
			_shape([-9,2,-5,-6,3,-8,0,1],Color("c9d7cc"))
		"apples":
			for i in [-1,1]: _disc(i*3,2,5.5,Color("e76344"))
			_shape([0,-3,1,-8,7,-8,5,-4],Color("a2ce6e"))
			_disc(-4,0,1.4,F.IVORY)
		"spores":
			_shape([-2,-1,2,-1,4,8,-4,8],F.LIGHT)
			_shape([-9,0,-6,-5,-2,-8,3,-8,8,-3,9,0],Color("d689f1"))
			_disc(-3,-4,1.7,F.IVORY)
			_disc(3,-3,1.2,F.IVORY)
		"haunted bones":
			for i in [-1,1]:
				_disc(6*i,-3*i,3,F.IVORY)
				_disc(3*i,-6*i,3,F.IVORY)
			draw_line(Vector2(-5,5),Vector2(5,-5),F.IVORY,5,true)
		"sky blooms":
			for i in 6: draw_circle(Vector2.UP.rotated(i*PI/3)*5,3.5,Color("99cde9"),true,-1,true)
			_disc(0,0,3,F.BRASS)
		"ember cores":
			_shape([-7,5,-7,-3,-4,0,1,-10,6,-4,8,3,4,8,-3,8],Color("fb6335"))
			_shape([-4,6,0,-2,4,5,1,8],F.LIGHT)
		"crystals","mana","star gems":
			var tint=Color("bb9cff") if kind=="crystals" else F.MINT
			_shape([-6,-3,1,-10,7,-3,5,5,-2,10,-6,3],tint.darkened(.28))
			_shape([-6,-3,1,-10,0,1,-2,10],tint)
			_shape([0,1,1,-10,7,-3],F.IVORY)
		_:
			F.diamond(self,Vector2.ZERO,8,F.BRONZE)
			F.diamond(self,Vector2.ZERO,4,F.LIGHT)
