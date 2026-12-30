extends Node
## Start-up, menus and settings.

const LOOKS := ["cat", "croc", "hare", "crow", "bear", "toad"]

var room := Room.new()
var cam := Camera3D.new()
var game: Game
var ui := CanvasLayer.new()
var page: Control
var shade := ColorRect.new()
var idle: Array[Puppet] = []
var cfg := ConfigFile.new()
var who := "cat"
var foes := 3
var every := 8
var short := false
var _t := 0.0
var net                    # OnlineGame while in a room
var lobby := {}
var invite := {}
var _room_page := Callable()
var _entering := false
var finder                 # RoomFinder while the public lobby is open
var _found := {}
var _home := Callable()    # the page to go back to from a room
var _live := []            # parts of the room page that change by themselves
var _open := 0             # who can come in: 0 invited, 1 anyone, 2 password
var _pass := ""
var _listing := "off"

func _ready() -> void:
	cfg.load("user://settings.cfg")
	Lang.zh = cfg.get_value("ui", "zh", OS.get_locale_language() == "zh")
	who = cfg.get_value("game", "who", "cat")
	foes = cfg.get_value("game", "foes", 3)
	every = cfg.get_value("game", "every", 8)
	short = cfg.get_value("game", "short", false)
	room.quality = cfg.get_value("ui", "quality", 2)
	if RenderingServer.get_current_rendering_method() == "gl_compatibility": room.quality = mini(room.quality, 1)
	add_child(room)
	room.set_quality(room.quality)
	add_child(cam)
	cam.current = true
	add_child(Audio.new())
	Table.tempo = cfg.get_value("game", "tempo", 1.7)
	_levels()
	ui.layer = 5
	add_child(ui)
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	shade.color = Color.BLACK
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var top := CanvasLayer.new()
	top.layer = 9
	top.add_child(shade)
	add_child(top)
	if cfg.get_value("ui", "fullscreen", false): _fullscreen(true)
	var a := OS.get_cmdline_user_args()
	if a.has("--tour"):
		add_child(load("res://tools/tour.gd").new())
		return
	title()

func save(sec: String, k: String, v) -> void:
	cfg.set_value(sec, k, v)
	cfg.save("user://settings.cfg")

func _levels() -> void:
	Audio.it.set_levels(cfg.get_value("ui", "music", 0.7), cfg.get_value("ui", "sfx", 0.9), cfg.get_value("ui", "voice", 1.0))

func _fullscreen(on: bool) -> void:
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if on else DisplayServer.WINDOW_MODE_WINDOWED)

func fade(to: float, d := 0.5) -> void:
	await create_tween().tween_property(shade, "color:a", to, d).finished

func _process(dt: float) -> void:
	_t += dt
	# In your chair the mouse turns your head; menus get the pointer back.
	var seated: bool = game != null and page == null and game.hud.root.visible
	var mode := Input.MOUSE_MODE_CAPTURED if seated else Input.MOUSE_MODE_VISIBLE
	if game: game.hud.paused = page != null
	if Input.mouse_mode != mode: Input.mouse_mode = mode
	if net and game == null and not _entering: _lobby_news()
	if finder: _finder_news()
	if game == null:
		cam.fov = 46
		cam.position = Vector3(1.42 + sin(_t * 0.11) * 0.10, 1.42 + sin(_t * 0.17) * 0.02, 1.72)
		cam.look_at(Vector3(-0.98, 1.13, -0.3))

# ---------------------------------------------------------------- pages

func _page(x := 0.0) -> VBoxContainer:
	finder = null
	_live = []
	if page: page.queue_free()
	page = Control.new()
	page.theme = Hud.theme()
	page.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.add_child(page)
	var g := TextureRect.new()
	var gt := GradientTexture2D.new()
	gt.gradient = Gradient.new()
	gt.gradient.set_color(0, Color(0.01, 0.006, 0.005, 0.94))
	gt.gradient.set_color(1, Color(0.01, 0.006, 0.005, x))
	gt.fill_to = Vector2(0.72, 0)
	g.texture = gt
	g.set_anchors_preset(Control.PRESET_FULL_RECT)
	g.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	g.mouse_filter = Control.MOUSE_FILTER_IGNORE
	page.add_child(g)
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_LEFT_WIDE)
	v.offset_left = 96
	v.offset_top = 40
	v.offset_bottom = -40
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 12)
	page.add_child(v)
	return v

func _label(v: Node, text: String, size: int, c := Hud.CREAM, f := "") -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", c)
	if f: l.add_theme_font_override("font", load("res://assets/fonts/%s.ttf" % f))
	v.add_child(l)
	return l

func _btn(v: Node, text: String, f: Callable, size := 30, w := 360) -> Button:
	var b := Hud.button(text, size, w)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	b.pressed.connect(f)
	v.add_child(b)
	return b

func _gap(v: Node, h: int) -> void:
	var c := Control.new()
	c.custom_minimum_size.y = h
	v.add_child(c)

func _extras() -> void:
	if not idle.is_empty(): return
	room.setup_seats(4)
	var a := ["bear", "croc", "hare", "toad"]
	for i in range(1, 4):
		var p := Puppet.new(a[i])
		room.seats[i].drop.add_child(p)
		p.look_at_point = Vector3(0.0, 1.0, 0.1)
		if a[i] == "croc": p.smoke_at.add_child(Room.smoke(Vector3.ZERO, 0.7))
		idle.append(p)

func title() -> void:
	_extras()
	var v := _page()
	var t := _label(v, "NO HOUSE", 92, Color(1.0, 0.24, 0.18), "Monoton-Regular")
	t.add_theme_color_override("font_shadow_color", Color(1, 0.1, 0.05, 0.22))
	t.add_theme_constant_override("shadow_outline_size", 26)
	t.add_theme_constant_override("shadow_offset_x", 0)
	t.add_theme_constant_override("shadow_offset_y", 0)
	_label(v, Lang.t("tagline"), 26, Hud.DIM)
	_gap(v, 26)
	_btn(v, Lang.t("practice"), setup)
	_btn(v, Lang.t("lobby"), lobby_page)
	_btn(v, Lang.t("friends"), friends)
	_btn(v, Lang.t("settings"), settings.bind(title))
	_btn(v, Lang.t("quit"), get_tree().quit)
	if shade.color.a > 0: fade(0.0, 0.9)

func setup() -> void:
	var v := _page(0.35)
	_label(v, Lang.t("who"), 44, Hud.BRASS, "" if Lang.zh else "Limelight-Regular")
	_faces(v)
	_gap(v, 14)
	_choice(v, Lang.t("opponents"), [1, 2, 3, 4, 5], foes, func(x): return str(x), func(x):
		foes = x
		save("game", "foes", x))
	_choice(v, Lang.t("blinds_up"), [4, 8, 15, 0], every, func(x): return Lang.t("hands_n") % x if x else Lang.t("never"), func(x):
		every = x
		save("game", "every", x))
	_deck(v, func(): pass)
	_gap(v, 18)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	v.add_child(row)
	_red(_btn(row, Lang.t("deal_me_in"), play, 36, 300))
	_btn(row, Lang.t("back"), title, 30, 0)

## Which deck to play with, and what that changes.
func _deck(v: Node, changed: Callable) -> void:
	var note := Label.new()
	var say := func(): note.text = Lang.t("short_note") if short else Lang.t("full_note")
	_choice(v, Lang.t("deck"), [false, true], short, func(x): return Lang.t("short_deck" if x else "full_deck"), func(x):
		short = x
		save("game", "short", x)
		say.call()
		changed.call())
	note.add_theme_font_size_override("font_size", 20)
	note.add_theme_color_override("font_color", Hud.DIM)
	v.add_child(note)
	say.call()

func _red(b: Button) -> Button:
	b.alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.add_theme_stylebox_override("normal", Hud.sb(Color(0.40, 0.075, 0.05, 0.95), Hud.BRASS, 1, 18))
	b.add_theme_stylebox_override("hover", Hud.sb(Color(0.56, 0.11, 0.07, 1), Hud.BRASS, 2, 18))
	return b

func _faces(v: Node, cell := Vector2(156, 176)) -> void:
	var g := GridContainer.new()
	g.columns = 6
	g.add_theme_constant_override("h_separation", 10)
	v.add_child(g)
	var bio := _label(v, "", 25)
	var cells := {}
	var pick := func(k: String):
		who = k
		save("game", "who", k)
		bio.text = "%s.  %s" % [Lang.t(k), Lang.t(k + "_bio")]
		for c in cells:
			cells[c].add_theme_stylebox_override("normal", Hud.sb(Color(0.24, 0.10, 0.05, 0.9) if c == k else Color(0.04, 0.03, 0.025, 0.75), Hud.BRASS if c == k else Color(Hud.BRASS, 0.2), 2 if c == k else 1, 4))
	for k in LOOKS:
		var b := Hud.button("", 10)
		b.custom_minimum_size = cell
		b.icon = load("res://assets/prints/%s.png" % k)
		b.expand_icon = true
		b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
		b.pressed.connect(pick.bind(k))
		g.add_child(b)
		cells[k] = b
	pick.call(who)

# ---------------------------------------------------------------- friends

func friends(problem := "") -> void:
	var v := _page(0.35)
	_label(v, Lang.t("friends"), 44, Hud.BRASS, "" if Lang.zh else "Limelight-Regular")
	_label(v, Lang.t("friends_sub"), 22, Hud.DIM)
	_faces(v)
	_gap(v, 6)
	_name_row(v)
	_gap(v, 10)
	_red(_btn(v, Lang.t("open_room"), open_room.bind(0), 34, 360))
	_gap(v, 10)
	_label(v, Lang.t("have_code"), 24, Hud.DIM)
	var row2 := HBoxContainer.new()
	row2.add_theme_constant_override("separation", 12)
	v.add_child(row2)
	var code := _entry(row2, "", Lang.t("paste"), 560)
	var err := Label.new()
	var join := func():
		if not join_room(code.text, friends): err.text = Lang.t("bad_code")
	code.text_submitted.connect(func(_x): join.call())
	_btn(row2, Lang.t("join_room"), join, 30, 0)
	err.text = problem
	err.add_theme_color_override("font_color", Color(1, 0.42, 0.3))
	v.add_child(err)
	_btn(v, Lang.t("back"), title)

func _row(v: Node) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	v.add_child(row)
	return row

func _name_row(v: Node) -> void:
	var row := _row(v)
	_label(row, Lang.t("your_name"), 24, Hud.DIM).custom_minimum_size.x = 260
	var e := _entry(row, cfg.get_value("game", "name", ""), Lang.t(who), 300)
	e.max_length = 16
	e.text_changed.connect(func(x): save("game", "name", x))

func my_name() -> String:
	var n: String = cfg.get_value("game", "name", "").strip_edges()
	return n if n else Lang.t(who)

func open_room(open: int) -> void:
	_home = lobby_page if open else friends
	_open = open
	_pass = ""
	_listing = "off"
	net = OnlineGame.new()
	lobby = {}
	invite = {}
	net.host(my_name(), LOOKS.find(who), 1000, 10, every, short)
	_room_page = host_page
	host_page()
	_doors()

## False if the text is not an invite.
func join_room(code: String, home: Callable) -> bool:
	var n := OnlineGame.new()
	if not n.join(code, my_name(), LOOKS.find(who)): return false
	net = n
	lobby = {}
	_home = home
	_room_page = guest_page
	guest_page()
	return true

func _entry(v: Node, text: String, hint: String, w: int) -> LineEdit:
	var e := LineEdit.new()
	e.text = text
	e.placeholder_text = hint
	e.custom_minimum_size.x = w
	e.add_theme_font_size_override("font_size", 26)
	e.add_theme_color_override("font_color", Hud.CREAM)
	e.add_theme_color_override("font_placeholder_color", Color(Hud.CREAM, 0.35))
	e.add_theme_stylebox_override("normal", Hud.sb(Color(0, 0, 0, 0.55), Color(Hud.BRASS, 0.35), 1, 14))
	e.add_theme_stylebox_override("focus", Hud.sb(Color(0, 0, 0, 0), Hud.BRASS, 1, 14))
	v.add_child(e)
	return e

func _seats(v: Node, mine := false) -> void:
	var g := HBoxContainer.new()
	g.add_theme_constant_override("separation", 10)
	v.add_child(g)
	var all: Array = lobby.get("players", [])
	for i in 6:
		var box := PanelContainer.new()
		box.custom_minimum_size = Vector2(156, 176)
		g.add_child(box)
		var c := VBoxContainer.new()
		c.alignment = BoxContainer.ALIGNMENT_CENTER
		box.add_child(c)
		if i < all.size():
			var t := TextureRect.new()
			t.texture = load("res://assets/prints/%s.png" % _look(all[i]))
			t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			t.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			t.custom_minimum_size = Vector2(112, 104)
			c.add_child(t)
		var l := _label(c, (all[i].name + (" · " + Lang.t("bot") if all[i].bot else "")) if i < all.size() else Lang.t("empty_seat"), 22, Hud.BRASS if i < all.size() and i == int(lobby.me) else Hud.CREAM if i < all.size() else Color(Hud.CREAM, 0.25))
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		if mine and i > 0 and i < all.size():
			var b := Hud.button(Lang.t("kick"), 18)
			b.pressed.connect(func(): net.kick(i))
			c.add_child(b)
		elif mine and i == all.size():
			var b := Hud.button(Lang.t("add_bot"), 18)
			b.pressed.connect(_add_bot)
			c.add_child(b)
	if all.any(func(p): return p.bot): _label(v, Lang.t("bots_note"), 20, Hud.DIM)

## Takes a chair for one of the regulars who is not here yet.
func _add_bot() -> void:
	var here: Array = lobby.get("players", []).map(func(p): return _look(p))
	var free := LOOKS.filter(func(k): return k not in here)
	var k: String = (free if free else LOOKS).pick_random()
	net.add_bot(Lang.t(k), LOOKS.find(k))

func _look(p: Dictionary) -> String:
	return LOOKS[clampi(int(p.look), 0, 5)]

## Rebuilds only the parts that change, so nobody loses what they are typing.
func host_page() -> void:
	if not _live.is_empty():
		for part in _live:
			for c in part[0].get_children(): c.free()
			part[1].call(part[0])
		return
	var v := _page(0.45)
	_label(v, Lang.t("room_title"), 44, Hud.BRASS, "" if Lang.zh else "Limelight-Regular")
	_part(v, _seats.bind(true))
	_part(v, _invite)
	_gap(v, 4)
	var more := VBoxContainer.new()
	more.add_theme_constant_override("separation", 12)
	var fill := func():
		for c in more.get_children(): c.free()
		if _open == 0: return
		var row := _row(more)
		_label(row, Lang.t("room_name"), 24, Hud.DIM).custom_minimum_size.x = 260
		var e := _entry(row, cfg.get_value("game", "room", ""), Lang.t("room_of") % my_name(), 360)
		e.max_length = 24
		e.text_changed.connect(func(x):
			save("game", "room", x)
			_doors())
		if _open == 2:
			var p := _entry(row, _pass, Lang.t("password"), 260)
			p.max_length = 32
			p.text_changed.connect(func(x):
				_pass = x
				_doors())
	_choice(v, Lang.t("who_comes"), [0, 1, 2], _open, func(x): return Lang.t("door%d" % x), func(x):
		_open = x
		fill.call()
		_doors())
	v.add_child(more)
	fill.call()
	_part(v, func(p): if _open: _label(p, _listing_text(), 20, Hud.DIM if _listing != "blocked" else Color(1, 0.42, 0.3)))
	_choice(v, Lang.t("blinds_up"), [4, 8, 15, 0], every, func(x): return Lang.t("hands_n") % x if x else Lang.t("never"), func(x):
		every = x
		save("game", "every", x)
		_rules())
	_deck(v, _rules)
	_gap(v, 4)
	var row := _row(v)
	var go := _red(_btn(row, Lang.t("deal_me_in"), func(): net.begin(), 36, 300))
	_btn(row, Lang.t("leave"), leave_room, 30, 0)
	_part(row, func(p):
		go.disabled = lobby.get("players", []).size() < 2
		if go.disabled: _label(p, Lang.t("need_two"), 22, Hud.DIM))

func _rules() -> void:
	net.set_rules(1000, 10, every, short)

func _part(v: Node, fill: Callable) -> void:
	var box := VBoxContainer.new()
	box.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	v.add_child(box)
	_live.append([box, fill])
	fill.call(box)

func _invite(v: Node) -> void:
	if invite.is_empty():
		_label(v, Lang.t("code_wait"), 24, Hud.DIM)
		return
	var row := _row(v)
	var b := _btn(row, Lang.t("copy"), func(): DisplayServer.clipboard_set(invite.code), 30, 460)
	b.pressed.connect(func(): b.text = Lang.t("copied"))
	_label(row, Lang.t("code_ip") if invite.online else Lang.t("code_lan"), 20, Hud.DIM)

func _listing_text() -> String:
	return Lang.t("need_pass") if _open == 2 and _pass.strip_edges() == "" else Lang.t("listing_" + _listing)

## Tells the room who may come in.
func _doors() -> void:
	var title_: String = cfg.get_value("game", "room", "").strip_edges()
	if _open == 0 or _open == 2 and _pass.strip_edges() == "": net.set_private()
	else: net.set_public(title_ if title_ else Lang.t("room_of") % my_name(), _pass if _open == 2 else "")
	host_page()

# ---------------------------------------------------------------- the public lobby

func lobby_page(problem := "") -> void:
	var v := _page(0.5)
	_label(v, Lang.t("lobby"), 44, Hud.BRASS, "" if Lang.zh else "Limelight-Regular")
	_label(v, Lang.t("lobby_sub"), 22, Hud.DIM)
	_faces(v, Vector2(100, 112))
	_name_row(v)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(1080, 280)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(scroll)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 8)
	scroll.add_child(list)
	var ask := _row(v)
	var note := _label(v, problem, 22, Color(1, 0.42, 0.3))
	var row := _row(v)
	_red(_btn(row, Lang.t("open_public"), open_room.bind(1), 32, 300))
	_btn(row, Lang.t("back"), title, 30, 0)
	_found = {list = list, ask = ask, note = note, rooms = [], state = "searching"}
	finder = RoomFinder.new()
	_show_rooms()

func _show_rooms() -> void:
	for c in _found.list.get_children(): c.free()
	if _found.rooms.is_empty(): _label(_found.list, Lang.t("lobby_" + _found.state), 26, Hud.DIM)
	for r in _found.rooms:
		var box := PanelContainer.new()
		_found.list.add_child(box)
		var row := _row(box)
		var t := TextureRect.new()
		t.texture = load("res://assets/prints/%s.png" % _look(r))
		t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		t.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		t.custom_minimum_size = Vector2(52, 56)
		row.add_child(t)
		var names := VBoxContainer.new()
		names.add_theme_constant_override("separation", 0)
		names.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(names)
		for x in [[r.title, 26, Hud.CREAM], [r.host, 19, Hud.DIM]]:
			_label(names, x[0], x[1], x[2]).text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		for x in [[Lang.t("locked") if r.locked else Lang.t("unlocked"), 120, Hud.BRASS if r.locked else Hud.DIM], [Lang.t("short_deck") if r.short else "", 110, Hud.BRASS], [Lang.t("blinds_n") % [r.bb / 2, r.bb], 160, Hud.DIM], [Lang.t("bots_n") % r.bots if r.bots else "", 90, Hud.DIM], ["%d / %d" % [r.players, r.seats], 64, Hud.CREAM]]:
			_label(row, x[0], 22, x[2]).custom_minimum_size.x = x[1]
		var b := _btn(row, Lang.t("join_room") if not r.other_version else Lang.t("other_version"), _enter.bind(r), 24, 130)
		b.alignment = HORIZONTAL_ALIGNMENT_CENTER
		b.disabled = r.other_version
		b.size_flags_vertical = Control.SIZE_SHRINK_CENTER

func _enter(r: Dictionary) -> void:
	for c in _found.ask.get_children(): c.free()
	_found.note.text = ""
	if not r.locked: return _knock(r, "")
	_label(_found.ask, Lang.t("password_for") % r.title, 24, Hud.BRASS)
	var e := _entry(_found.ask, "", Lang.t("password"), 260)
	e.max_length = 32
	e.secret = true
	e.text_submitted.connect(func(x): _knock(r, x))
	_btn(_found.ask, Lang.t("join_room"), func(): _knock(r, e.text), 24, 0)
	e.grab_focus()

func _knock(r: Dictionary, password: String) -> void:
	_found.note.text = Lang.t("connecting")
	finder.knock(r.id, password)

func _finder_news() -> void:
	for e in JSON.parse_string(finder.poll()):
		match e.ev:
			"rooms":
				_found.rooms = e.rooms
				_found.state = "empty" if e.searched else "searching"
				_show_rooms()
			"blocked":
				_found.state = "blocked"
				_show_rooms()
			"shut": _found.note.text = Lang.t("wrong_password" if e.why == "password" else e.why)
			"open":
				join_room(e.code, lobby_page)
				return

func guest_page() -> void:
	var v := _page(0.45)
	_label(v, Lang.t("room_guest"), 44, Hud.BRASS, "" if Lang.zh else "Limelight-Regular")
	if lobby.is_empty():
		_label(v, Lang.t("connecting"), 28, Hud.DIM)
	else:
		_seats(v)
		var r: Dictionary = lobby.rules
		_label(v, "%s    %s" % [Lang.t("short_deck" if r.short else "full_deck"), Lang.t("blinds_n") % [r.bb / 2, r.bb]], 24, Hud.BRASS)
		if r.short: _label(v, Lang.t("short_note"), 20, Hud.DIM)
		_label(v, Lang.t("host_starts"), 26, Hud.DIM)
	_gap(v, 10)
	_btn(v, Lang.t("leave"), leave_room)

func leave_room() -> void:
	_hang_up()
	_home.call()

func _hang_up(wait := false) -> void:
	if net: net.leave(wait)
	net = null
	lobby = {}

func _lobby_news() -> void:
	var news: Array = JSON.parse_string(net.poll())
	for i in news.size():
		var e: Dictionary = news[i]
		match e.ev:
			"invite":
				invite = e
				if _room_page == host_page: host_page()
			"listing":
				_listing = e.state
				host_page()
			"lobby":
				lobby = e
				Audio.play("chip1", null, -6)
				if _room_page.is_valid(): _room_page.call()
			"failed":
				var why := _why(e.why, e.detail)
				_hang_up()
				_home.call(why)
				return
			"begin":
				play_online(e, news.slice(i + 1))
				return

func _why(why: String, detail: String) -> String:
	return Lang.t(why) % detail if Lang.t(why).contains("%s") else "%s  %s" % [Lang.t(why), detail]

func play_online(e: Dictionary, rest: Array) -> void:
	_entering = true
	await fade(1.0, 0.35)
	_clear_page()
	_leave_table()
	idle.clear()
	lobby = {me = e.me, players = e.players}
	var g := Game.new()
	g.online = true
	g.core = net
	g.me = int(e.me)
	g.short = e.rules.short
	var n: int = e.players.size()
	for i in n:
		var p: Dictionary = e.players[(i + g.me) % n]
		g.kinds.append(_look(p))
		g.names.append(p.name)
		if p.bot: g.bots.append(i)
	_seat(g)
	_entering = false
	g.feed(rest)

func _seat(g: Game) -> void:
	game = g
	g.room = room
	g.cam = cam
	g.sens = cfg.get_value("ui", "sens", 1.0)
	g.fov = cfg.get_value("ui", "fov", 59.0)
	add_child(g)
	g.finished.connect(done)
	g.champion.connect(func(who_): ending(Lang.t("winner_is") % who_, "", false))
	g.trouble.connect(func(why, detail): ending(Lang.t("oops"), _why(why, detail), false))
	g.again.connect(play_online)
	fade(0.0, 0.8)

func _clear_page() -> void:
	if page: page.queue_free()
	page = null

func _choice(v: Node, label: String, vals: Array, cur, show: Callable, done: Callable) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	v.add_child(row)
	var l := _label(row, label, 24, Hud.DIM)
	l.custom_minimum_size.x = 260
	var all := []
	for x in vals:
		var b := Hud.button(show.call(x), 24, 64)
		b.toggle_mode = true
		b.button_pressed = x == cur
		b.add_theme_stylebox_override("pressed", Hud.sb(Color(0.30, 0.18, 0.07, 0.95), Hud.BRASS, 1, 18))
		b.add_theme_color_override("font_pressed_color", Color.WHITE)
		b.pressed.connect(func():
			for o in all: o.button_pressed = o == b
			done.call(x))
		row.add_child(b)
		all.append(b)

func _slide(v: Node, label: String, from: float, to: float, step: float, cur: float, show: Callable, done: Callable) -> void:
	var row := _row(v)
	_label(row, label, 24, Hud.DIM).custom_minimum_size.x = 260
	var s := HSlider.new()
	s.min_value = from
	s.max_value = to
	s.step = step
	s.value = cur
	s.custom_minimum_size = Vector2(420, 30)
	s.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(s)
	var n := _label(row, show.call(cur), 24)
	s.value_changed.connect(func(x):
		n.text = show.call(x)
		done.call(x))

func settings(back: Callable) -> void:
	var v := _page(0.5)
	_label(v, Lang.t("settings"), 44, Hud.BRASS, "" if Lang.zh else "Limelight-Regular")
	_gap(v, 10)
	_choice(v, Lang.t("quality"), [0, 1, 2], room.quality, func(x): return Lang.t("q%d" % x), func(x):
		room.set_quality(x)
		save("ui", "quality", x))
	var percent := func(x): return "%d%%" % roundi(x * 100) if x > 0 else Lang.t("off")
	_slide(v, Lang.t("sens"), 0.1, 3.0, 0.05, cfg.get_value("ui", "sens", 1.0), func(x): return "%.2f" % x, func(x):
		save("ui", "sens", x)
		if game: game.sens = x)
	_slide(v, Lang.t("fov"), 45, 80, 1, cfg.get_value("ui", "fov", 59.0), func(x): return "%d°" % x, func(x):
		save("ui", "fov", x)
		if game: game.fov = x)
	for k in [["music", "music", 0.7], ["sfx", "sounds", 0.9], ["voice", "voices", 1.0]]:
		_slide(v, Lang.t(k[1]), 0.0, 1.5, 0.05, cfg.get_value("ui", k[0], k[2]), percent, func(x):
			save("ui", k[0], x)
			_levels()
			if k[0] == "sfx": Audio.play("chip1")
			elif k[0] == "voice": _try_voice())
	# Table.tempo is how slow things are; people think in how fast.
	_slide(v, Lang.t("tempo"), 0.5, 2.0, 0.05, clampf(1.7 / Table.tempo, 0.5, 2.0), func(x): return "×%.2f" % x, func(x):
		Table.tempo = 1.7 / x
		save("game", "tempo", Table.tempo))
	_choice(v, Lang.t("fullscreen"), [false, true], cfg.get_value("ui", "fullscreen", false), func(x): return Lang.t("on") if x else Lang.t("off"), func(x):
		save("ui", "fullscreen", x)
		_fullscreen(x))
	_choice(v, Lang.t("language"), [false, true], Lang.zh, func(x): return "中文" if x else "English", func(x):
		save("ui", "zh", x)
		Lang.zh = x
		settings(back))
	_gap(v, 18)
	_btn(v, Lang.t("back"), back)

var _tried := -9.0
func _try_voice() -> void:
	if _t - _tried < 1.6: return
	_tried = _t
	Audio.voice("%s_nice%d" % [who, randi() % 3])

# ---------------------------------------------------------------- playing

func play(demo := false) -> void:
	await fade(1.0, 0.35)
	if page: page.queue_free()
	page = null
	_leave_table()
	idle.clear()
	var others := ["croc", "hare", "bear", "toad", "crow", "cat"]
	others.erase(who)
	others.shuffle()
	var g := Game.new()
	g.kinds = [who] + others.slice(0, foes)
	g.raise_every = every
	g.short = short
	g.demo = demo
	_seat(g)

func _leave_table() -> void:
	if game:
		game.over = true
		game.free()
		game = null

func pause() -> void:
	if page:
		page.queue_free()
		page = null
		return
	var v := _page(0.4)
	_btn(v, Lang.t("resume"), pause)
	_label(v, Lang.t("controls"), 21, Hud.DIM)
	_btn(v, Lang.t("settings"), settings.bind(func():
		page.queue_free()
		page = null
		pause()))
	_btn(v, Lang.t("leave"), to_title)

func to_title() -> void:
	await fade(1.0, 0.35)
	_leave_table()
	_hang_up()
	title()

func done(place: int) -> void:
	if place > 1: await fade(1.0, 0.5)
	ending(Lang.t("champion") if place == 1 else Lang.t("busted") % Lang.place(place), Lang.t("champion_sub" if place == 1 else "busted_sub"), place > 1)
	if place > 1:
		# Look back up at the lamp from under the floor.
		fade(0.0, 1.2)

func ending(head: String, small: String, can_watch: bool) -> void:
	if game == null: return
	var v := _page(0.6)
	var red: bool = can_watch or small != "" and game.online and not game.table.live[0]
	_label(v, head, 72, Color(1, 0.3, 0.22) if red else Hud.BRASS, "" if Lang.zh else "Limelight-Regular")
	if small: _label(v, small, 28, Hud.DIM)
	_gap(v, 24)
	if can_watch and not game.over:
		_btn(v, Lang.t("watch"), func():
			_clear_page()
			game.watch())
	if not game.online: _btn(v, Lang.t("again"), play)
	elif game.over and int(lobby.me) == 0: _btn(v, Lang.t("again"), func(): net.begin())
	elif game.over: _label(v, Lang.t("host_starts"), 26, Hud.DIM)
	_btn(v, Lang.t("leave"), to_title)

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST: _hang_up(true)

func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo:
		if e.keycode == KEY_ESCAPE and game and not game.over and game.hud.root.visible: pause()
		elif e.keycode == KEY_F11:
			var on := DisplayServer.window_get_mode() != DisplayServer.WINDOW_MODE_FULLSCREEN
			save("ui", "fullscreen", on)
			_fullscreen(on)
