class_name Hud extends CanvasLayer
## Buttons and labels over the table.

signal chose(kind: String, to: int)
signal talk(what: int)        # 1-8, clockwise from the top of the wheel
signal counted(to: int)      # the wheel moved: this is the raise so far

const BRASS := Color(0.86, 0.66, 0.34)
const CREAM := Color(0.93, 0.88, 0.76)
const DIM := Color(0.93, 0.88, 0.76, 0.55)
const WHAT := ["bluff", "nice", "hurry", "laugh", "ouch", "trust", "cheers", "self"]
static var _theme: Theme

var root := Control.new()
var bar := PanelContainer.new()
var b_fold: Label
var b_call: Label
var b_raise: Label
var raise_box: Control
var quick: Control
var hand_box := PanelContainer.new()
var hand_label := Label.new()
var offer_label := Label.new()
var _touched := false
var paused := false
var info := Label.new()
var pot_label := Label.new()
var banner := Label.new()
var sub := Label.new()
var keys := Label.new()
var clock := Label.new()
var wait_label := Label.new()
var plates := []
var wheel := TalkWheel.new()
var kind := "cat"
var legal := {}
var to := 0
var bb := 10
var pot := 0

static func font(bold := true) -> Font:
	return load("res://assets/fonts/BarlowCondensed-%s.ttf" % ("SemiBold" if bold else "Medium"))

static func sb(bg: Color, border := Color.TRANSPARENT, w := 0, pad := 12) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(w)
	s.set_corner_radius_all(3)
	s.content_margin_left = pad
	s.content_margin_right = pad
	s.content_margin_top = pad * 0.5
	s.content_margin_bottom = pad * 0.5
	return s

static func theme() -> Theme:
	if _theme: return _theme
	var t := Theme.new()
	t.default_font = font()
	t.default_font_size = 24
	t.set_color("font_color", "Label", CREAM)
	t.set_color("font_color", "Button", CREAM)
	t.set_color("font_hover_color", "Button", Color.WHITE)
	t.set_color("font_pressed_color", "Button", BRASS)
	t.set_color("font_focus_color", "Button", CREAM)
	t.set_color("font_disabled_color", "Button", Color(CREAM, 0.3))
	t.set_stylebox("normal", "Button", sb(Color(0.05, 0.035, 0.028, 0.82), Color(BRASS, 0.35), 1, 18))
	t.set_stylebox("hover", "Button", sb(Color(0.16, 0.09, 0.05, 0.92), BRASS, 1, 18))
	t.set_stylebox("pressed", "Button", sb(Color(0.02, 0.015, 0.012, 0.95), BRASS, 1, 18))
	t.set_stylebox("disabled", "Button", sb(Color(0.05, 0.035, 0.028, 0.5), Color(BRASS, 0.12), 1, 18))
	t.set_stylebox("focus", "Button", StyleBoxEmpty.new())
	t.set_stylebox("panel", "PanelContainer", sb(Color(0.035, 0.024, 0.02, 0.80), Color(BRASS, 0.25), 1, 16))
	t.set_stylebox("slider", "HSlider", sb(Color(0, 0, 0, 0.6), Color(BRASS, 0.35), 1, 0))
	t.set_stylebox("grabber_area", "HSlider", sb(Color(BRASS, 0.75), Color.TRANSPARENT, 0, 0))
	t.set_stylebox("grabber_area_highlight", "HSlider", sb(BRASS, Color.TRANSPARENT, 0, 0))
	for k in ["slider", "grabber_area", "grabber_area_highlight"]:
		var b: StyleBoxFlat = t.get_stylebox(k, "HSlider")
		b.content_margin_top = 4
		b.content_margin_bottom = 4
	_theme = t
	return t

static func button(text: String, size := 26, min_w := 0) -> Button:
	var b := Button.new()
	b.text = text
	b.add_theme_font_size_override("font_size", size)
	b.custom_minimum_size.x = min_w
	b.focus_mode = Control.FOCUS_NONE
	b.mouse_entered.connect(func(): if not b.disabled: Audio.play("hover", null, -6))
	b.pressed.connect(func(): Audio.play("click", null, -4))
	return b

func _ready() -> void:
	root.theme = theme()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	# Top left: blinds
	info.position = Vector2(28, 20)
	info.add_theme_font_size_override("font_size", 22)
	info.modulate = Color(1, 1, 1, 0.8)
	root.add_child(info)
	var esc := key("Esc", Lang.t("menu"), 18)
	esc.box.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	esc.box.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	esc.box.offset_right = -28
	esc.box.offset_top = 22
	esc.box.modulate.a = 0.6
	root.add_child(esc.box)
	# What you are holding
	hand_box.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	hand_box.grow_vertical = Control.GROW_DIRECTION_BEGIN
	hand_box.offset_left = 28
	hand_box.offset_bottom = -138
	hand_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var hv := VBoxContainer.new()
	hv.add_theme_constant_override("separation", -4)
	hand_box.add_child(hv)
	var ht := Label.new()
	ht.text = Lang.t("your_hand")
	ht.add_theme_font_size_override("font_size", 19)
	ht.modulate = DIM
	hv.add_child(ht)
	hand_label.add_theme_font_size_override("font_size", 32)
	hand_label.add_theme_color_override("font_color", BRASS)
	hv.add_child(hand_label)
	hand_box.visible = false
	root.add_child(hand_box)
	_outlined(offer_label)
	offer_label.add_theme_font_size_override("font_size", 28)
	offer_label.add_theme_color_override("font_color", BRASS)
	root.add_child(offer_label)
	# Pot, floating over the chips
	pot_label.add_theme_font_size_override("font_size", 28)
	_outlined(pot_label)
	root.add_child(pot_label)
	# Result
	for l in [banner, sub]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.set_anchors_preset(Control.PRESET_TOP_WIDE)
		l.modulate.a = 0
		_outlined(l, 10)
		root.add_child(l)
	banner.offset_top = 96
	banner.add_theme_font_override("font", load("res://assets/fonts/Limelight-Regular.ttf"))
	banner.add_theme_font_size_override("font_size", 58)
	banner.add_theme_color_override("font_color", BRASS)
	sub.offset_top = 166
	sub.add_theme_font_size_override("font_size", 28)
	wait_label.set_anchors_preset(Control.PRESET_TOP_WIDE)
	wait_label.offset_top = 24
	wait_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	wait_label.modulate = Color(1.0, 0.62, 0.35)
	_outlined(wait_label)
	root.add_child(wait_label)
	var t := key("T", Lang.t("talk"), 18)
	t.box.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	t.box.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	t.box.offset_right = -28
	t.box.offset_top = 56
	t.box.modulate.a = 0.6
	root.add_child(t.box)
	_build_bar()
	wheel.set_anchors_preset(Control.PRESET_FULL_RECT)
	wheel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	wheel.visible = false
	root.add_child(wheel)

func _outlined(l: Label, w := 8) -> void:
	l.add_theme_constant_override("outline_size", w)
	l.add_theme_color_override("font_outline_color", Color(0.02, 0.012, 0.01, 0.75))

func _build_bar() -> void:
	bar.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	bar.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	bar.grow_vertical = Control.GROW_DIRECTION_BEGIN
	bar.offset_right = -28
	bar.offset_bottom = -28
	root.add_child(bar)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	bar.add_child(v)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 30)
	v.add_child(row)
	var f := key("F", "", 32)
	var c := key(Lang.t("space"), "", 32)
	var r := key("R", "", 32)
	b_fold = f.label
	b_call = c.label
	b_raise = r.label
	raise_box = r.box
	b_raise.add_theme_color_override("font_color", BRASS)
	for k in [f, c, r]: row.add_child(k.box)
	clock.add_theme_font_size_override("font_size", 34)
	clock.add_theme_color_override("font_color", Color(1.0, 0.36, 0.24))
	clock.custom_minimum_size.x = 38
	row.add_child(clock)
	quick = HBoxContainer.new()
	quick.add_theme_constant_override("separation", 18)
	quick.modulate.a = 0.75
	v.add_child(quick)
	for k in [[Lang.t("wheel"), "chips"], ["Z", "min"], ["X", "half_pot"], ["C", "pot"], ["V", "max"]]:
		quick.add_child(key(k[0], Lang.t(k[1]), 19).box)
	bar.visible = false

## A key cap with what it does.
static func key(cap: String, text: String, size: int) -> Dictionary:
	var box := HBoxContainer.new()
	box.add_theme_constant_override("separation", int(size * 0.35))
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var p := PanelContainer.new()
	var st := sb(Color(CREAM, 0.92), Color(0, 0, 0, 0.4), 0, int(size * 0.36))
	st.set_corner_radius_all(4)
	st.content_margin_top = 0
	st.content_margin_bottom = 1
	st.border_width_bottom = 3
	st.border_color = Color(0.55, 0.47, 0.34)
	p.add_theme_stylebox_override("panel", st)
	p.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_child(p)
	var c := Label.new()
	c.text = cap
	c.add_theme_font_size_override("font_size", int(size * 0.8))
	c.add_theme_color_override("font_color", Color(0.09, 0.06, 0.04))
	c.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	p.add_child(c)
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	box.add_child(l)
	return {box = box, label = l}

func set_hand(text: String) -> void:
	hand_label.text = text
	hand_box.visible = text != ""
	hand_box.reset_size()

func place_offer(at: Vector2, vis: bool) -> void:
	offer_label.visible = vis
	offer_label.text = str(to)
	offer_label.position = (at - offer_label.size / 2).round()

func add_plate(name_: String) -> void:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", sb(Color(0.03, 0.02, 0.017, 0.72), Color(BRASS, 0.2), 1, 12))
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", -6)
	p.add_child(v)
	var a := Label.new()
	var b := Label.new()
	a.text = name_
	a.add_theme_font_size_override("font_size", 19)
	a.modulate = DIM
	b.add_theme_font_size_override("font_size", 28)
	for l in [a, b]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(l)
	var say := Label.new()
	_outlined(say, 10)
	say.add_theme_font_size_override("font_size", 30)
	say.modulate.a = 0
	var bet := Label.new()
	_outlined(bet)
	bet.add_theme_font_size_override("font_size", 24)
	# A spoken line, wrapped, above the plate.
	var said := PanelContainer.new()
	said.add_theme_stylebox_override("panel", sb(Color(0.93, 0.88, 0.76, 0.94), Color(0, 0, 0, 0.5), 0, 12))
	said.mouse_filter = Control.MOUSE_FILTER_IGNORE
	said.modulate.a = 0
	var words := Label.new()
	words.add_theme_font_size_override("font_size", 21)
	words.add_theme_color_override("font_color", Color(0.10, 0.06, 0.04))
	words.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	words.custom_minimum_size.x = 270
	words.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	said.add_child(words)
	# How much of the turn is left.
	var time := ProgressBar.new()
	time.show_percentage = false
	time.custom_minimum_size.y = 6
	time.max_value = 1.0
	time.step = 0.0
	time.visible = false
	time.mouse_filter = Control.MOUSE_FILTER_IGNORE
	time.add_theme_stylebox_override("background", sb(Color(0, 0, 0, 0.5), Color.TRANSPARENT, 0, 0))
	time.add_theme_stylebox_override("fill", sb(BRASS, Color.TRANSPARENT, 0, 0))
	for x in [p, say, bet, said, time]: root.add_child(x)
	root.move_child(p, 0)
	plates.append({panel = p, name = a, stack = b, say = say, bet = bet, said = said, words = words, time = time, amount = 0, shown = 0.0})

func set_stack(i: int, v: int) -> void:
	plates[i].amount = v

func set_bet(i: int, v: int) -> void:
	plates[i].bet.text = str(v) if v > 0 else ""

func say(i: int, text: String, c := CREAM, hold := 1.3) -> void:
	var l: Label = plates[i].say
	l.text = text
	l.modulate = Color(c, 1)
	if plates[i].has("tw") and plates[i].tw: plates[i].tw.kill()
	var t := create_tween()
	plates[i].tw = t
	t.tween_interval(hold)
	t.tween_property(l, "modulate:a", 0.0, 0.5)

func quote(i: int, text: String, hold: float) -> void:
	var p = plates[i]
	p.words.text = text
	p.said.reset_size()
	if p.has("tq") and p.tq: p.tq.kill()
	var t := create_tween()
	p.tq = t
	t.tween_property(p.said, "modulate:a", 1.0, 0.1)
	t.tween_interval(hold)
	t.tween_property(p.said, "modulate:a", 0.0, 0.4)

## The clock of whoever has to act. `i` is -1 when nobody is on the clock.
func show_time(i: int, left: float, total: float) -> void:
	for k in plates.size():
		var b: ProgressBar = plates[k].time
		b.visible = k == i and plates[k].panel.visible
		if not b.visible: continue
		b.value = left / total
		b.modulate = Color(1, 1, 1) if left > 10 else Color(1.0, 0.35, 0.2).lerp(Color(1.6, 0.9, 0.5), 0.5 + 0.5 * sin(left * 12.0))
	clock.text = str(ceili(left)) if i == 0 else ""
	clock.modulate.a = 1.0 if left <= 10 else 0.6

func set_state(i: int, out: bool, active: bool) -> void:
	plates[i].panel.modulate = Color(1, 1, 1, 0.45 if out else 1.0)
	plates[i].panel.add_theme_stylebox_override("panel", sb(Color(0.10, 0.055, 0.02, 0.88) if active else Color(0.03, 0.02, 0.017, 0.72), BRASS if active else Color(BRASS, 0.2), 2 if active else 1, 12))

func place(i: int, at: Vector2, bet_at: Vector2, vis := true) -> void:
	var p = plates[i]
	p.panel.visible = vis
	p.panel.position = (at - p.panel.size / 2).round()
	p.say.position = (at - Vector2(p.say.size.x / 2, p.panel.size.y / 2 + 48)).round()
	p.said.visible = vis
	p.said.position = (at + Vector2(-p.said.size.x / 2, p.panel.size.y / 2 + 14)).round() if i else Vector2(28, root.size.y - p.said.size.y - 234).round()
	p.time.position = p.panel.position + Vector2(0, p.panel.size.y + 3)
	p.time.size = Vector2(p.panel.size.x, 6)
	p.bet.position = (bet_at - p.bet.size / 2).round()

func _process(dt: float) -> void:
	for p in plates:
		p.shown = lerpf(p.shown, p.amount, 1 - exp(-dt * 9))
		if absf(p.shown - p.amount) < 1: p.shown = p.amount
		p.stack.text = str(int(round(p.shown)))

func show_banner(text: String, small := "", hold := 2.2) -> void:
	banner.text = text
	sub.text = small
	var t := create_tween().set_parallel()
	for l in [banner, sub]:
		l.modulate.a = 0
		t.tween_property(l, "modulate:a", 1.0, 0.2)
		t.tween_property(l, "modulate:a", 0.0, 0.5).set_delay(hold)

# ---------------------------------------------------------------- your turn

func ask(l: Dictionary, p_pot: int, p_bb: int) -> void:
	legal = l
	pot = p_pot
	bb = p_bb
	bar.visible = true
	b_fold.text = Lang.t("fold")
	var call := int(l.to_call)
	b_call.text = Lang.t("check") if l.can_check else "%s %d" % [Lang.t("all_in") if call >= int(l.max_to) and not l.can_raise else Lang.t("call"), call]
	b_fold.get_parent().modulate.a = 0.35 if l.can_check else 1.0
	raise_box.visible = l.can_raise
	quick.visible = l.can_raise and l.max_to > l.min_to
	_touched = false
	if l.can_raise: _set_to(int(l.min_to), false)
	bar.reset_size()
	bar.modulate.a = 0
	create_tween().tween_property(bar, "modulate:a", 1.0, 0.15)

func _set_to(v: int, touched := true) -> void:
	var lo := int(legal.min_to)
	var hi := int(legal.max_to)
	var step := maxi(1, bb / 2)
	if v != lo and v != hi: v = int(round(float(v) / step)) * step
	to = clampi(v, lo, hi)
	var opening: bool = legal.can_check and int(legal.min_to) == bb
	b_raise.text = "%s %d" % [Lang.t("all_in") if to == hi else Lang.t("bet") if opening else Lang.t("raise"), to]
	if touched:
		_touched = true
		counted.emit(to)

func preset(q: String) -> void:
	var c := int(legal.to_call)
	# A pot-sized raise: call first, then raise by the whole pot.
	var base := int(legal.min_to) if q == "min" else int(legal.max_to)
	var level := int(legal.get("level", 0))
	if q == "half_pot": base = level + (pot + c) / 2
	if q == "pot": base = level + pot + c
	_set_to(base)

func choose(kind: String) -> void:
	if not bar.visible: return
	if kind == "raise" and legal.can_raise and not _touched: _set_to(to)
	if kind == "fold" and legal.can_check: return
	if kind == "raise" and not legal.can_raise: return
	bar.visible = false
	if kind == "call" and legal.can_check: kind = "check"
	chose.emit(kind, to)

func _unhandled_input(e: InputEvent) -> void:
	if paused or not root.visible:
		wheel.visible = false
		return
	if e is InputEventKey and e.keycode == KEY_T and not e.echo:
		if e.pressed:
			wheel.kind = kind
			wheel.open()
		elif wheel.visible:
			wheel.visible = false
			if wheel.pick >= 0: talk.emit(wheel.pick + 1)
		return
	if e is InputEventKey and e.pressed and not e.echo and e.keycode >= KEY_1 and e.keycode <= KEY_8:
		talk.emit(e.keycode - KEY_0)
		return
	if not bar.visible or not root.visible: return
	if e is InputEventKey and e.pressed and not e.echo:
		match e.keycode:
			KEY_F: choose("fold")
			KEY_SPACE: choose("call")
			KEY_R: choose("raise")
			KEY_Z when legal.can_raise: preset("min")
			KEY_X when legal.can_raise: preset("half_pot")
			KEY_C when legal.can_raise: preset("pot")
			KEY_V when legal.can_raise: preset("max")
			_: return
		get_viewport().set_input_as_handled()
	elif e is InputEventMouseButton and e.pressed and legal.can_raise:
		var step := bb * (5 if e.shift_pressed else 1)
		# The first turn of the wheel counts out the smallest raise.
		if e.button_index == MOUSE_BUTTON_WHEEL_UP: _set_to(to + step if _touched else to)
		elif e.button_index == MOUSE_BUTTON_WHEEL_DOWN: _set_to(to - step)
