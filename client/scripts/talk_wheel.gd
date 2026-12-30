class_name TalkWheel extends Control
## Hold T, push the mouse towards what you want to say, let go.

const OUTER := 250.0
const INNER := 92.0
var pick := -1
var kind := "cat"
var _at := Vector2.ZERO
var _face: Texture2D     # kept, or it is gone before it is drawn

func open() -> void:
	_face = load("res://assets/prints/%s.png" % kind)
	_at = Vector2.ZERO
	pick = -1
	visible = true
	scale = Vector2.ONE * 0.9
	pivot_offset = size / 2
	create_tween().tween_property(self, "scale", Vector2.ONE, 0.10).set_ease(Tween.EASE_OUT)
	queue_redraw()

func push(by: Vector2) -> void:
	_at = (_at + by).limit_length(130)
	var was := pick
	pick = -1 if _at.length() < 38 else posmod(roundi((_at.angle() + PI / 2) / (TAU / 8)), 8)
	if pick != was: Audio.play("hover", null, -4)
	queue_redraw()

func _draw() -> void:
	var c := size / 2
	var f := Hud.font()
	for k in 8:
		var mid := TAU * k / 8 - PI / 2
		var on := k == pick
		var pts := PackedVector2Array()
		var out := OUTER + (12 if on else 0)
		for s in 13: pts.append(c + Vector2.from_angle(mid + (s / 12.0 - 0.5) * (TAU / 8 - 0.03)) * out)
		for s in 13: pts.append(c + Vector2.from_angle(mid + (0.5 - s / 12.0) * (TAU / 8 - 0.07)) * INNER)
		draw_colored_polygon(pts, Color(0.40, 0.09, 0.05, 0.97) if on else Color(0.05, 0.035, 0.028, 0.95))
		pts.append(pts[0])
		draw_polyline(pts, Hud.BRASS if on else Color(Hud.BRASS, 0.3), 2.0 if on else 1.0, true)
		var text := Lang.t("w_" + (kind if k == 7 else Hud.WHAT[k]))
		var px := 27 if on else 24
		var wide := f.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
		draw_string(f, c + Vector2.from_angle(mid) * 174 + Vector2(-wide / 2, 8), text, HORIZONTAL_ALIGNMENT_LEFT, -1, px, Color.WHITE if on else Hud.CREAM)
		draw_string(f, c + Vector2.from_angle(mid) * 112 + Vector2(-4, 6), str(k + 1), HORIZONTAL_ALIGNMENT_LEFT, -1, 17, Color(Hud.CREAM, 0.4))
	var r := 74.0
	draw_circle(c, r + 6, Color(0.03, 0.02, 0.017, 0.9), true, -1, true)
	if _face: draw_texture_rect(_face, Rect2(c - Vector2(r * 0.86, r * 0.95), Vector2(r * 1.72, r * 1.94)), false)
	draw_circle(c + _at * 0.55, 6, Hud.BRASS, true, -1, true)
