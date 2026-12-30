extends Node
## Automated play-through that takes screenshots. main.tscn -- --tour OUT MODE
var out: String
var shots := 0
func _ready() -> void:
	# Drawing is off between shots; needs --fixed-fps.
	RenderingServer.render_loop_enabled = false
	var a := OS.get_cmdline_user_args()
	out = a[1]
	run(a[2], a[3] if a.size() > 3 else "")
func snap(n: String) -> void:
	if DisplayServer.get_name() == "headless": return
	RenderingServer.render_loop_enabled = true
	await frames(1)
	for k in 5: await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_jpg(out.path_join(n + ".jpg"), 0.92)
	RenderingServer.render_loop_enabled = false
	_rest()
	shots += 1
func frames(n: int) -> void:
	_rest()
	for k in n: await get_tree().process_frame
	_rest()

## Particles send their buffers to the graphics card every frame; with drawing
## off these pile up, so they rest between pictures.
func _rest() -> void:
	if DisplayServer.get_name() != "headless":
		for p in get_parent().find_children("*", "CPUParticles3D", true, false): p.process_mode = PROCESS_MODE_INHERIT if RenderingServer.render_loop_enabled else PROCESS_MODE_DISABLED
func run(mode: String, extra: String) -> void:
	var m = get_parent()
	if mode == "menu":
		m.title()
		await frames(90); await snap("title")
		m.setup(); await frames(20); await snap("setup")
		get_tree().quit(); return
	if mode in ["host", "guest"]:
		await online(m, mode, extra)
		get_tree().quit(); return
	if mode in ["open", "browse"]:
		await strangers(m, mode, extra)
		get_tree().quit(); return
	if mode == "deal":
		# One seat count, a few moments: my turn, counting out a raise, looking aside.
		Lang.zh = true
		Table.tempo = 1.0
		m.foes = int(extra)
		m.play(); await frames(30)
		var g: Game = m.game
		Engine.time_scale = 6.0
		while not g.hud.bar.visible: await get_tree().process_frame
		Engine.time_scale = 1.0
		g.hud._unhandled_input(wheel()); g.hud._unhandled_input(wheel()); g.hud.preset("pot")
		if extra != "4": await frames(30); await snap("deal%s_turn" % extra)
		if extra == "4":
			g._due = g._t + 5.0
			for i in [0, 2]:
				g.table.trays[i].light(45)
				g.table.trays[i].left = 5.0
			await frames(6); await snap("fuse")
		if extra == "3":
			# The wheel, what comes of it, and the clock running out.
			var t := InputEventKey.new()
			t.keycode = KEY_T
			t.pressed = true
			g.hud._unhandled_input(t)
			g.hud.wheel.push(Vector2(90, 90))
			await frames(12); await snap("wheel")
			var u := t.duplicate()
			u.pressed = false
			g.hud._unhandled_input(u)
			for i in [1, 2]: g._shout(i, 8)
			await frames(75); await snap("said")
		if extra == "5":
			g._look_to = Vector2(0.62, 0.12); await frames(40); await snap("deal5_left")
			g._look_to = Vector2.ZERO
			g.hud.choose("call")
			for f in 20000:
				await frames(1)
				if g.hud.bar.visible and g.table.board.size() < 3: g.hud.choose("call")
				if g.hud.bar.visible and g.table.board.size() >= 3: break
			await frames(30); await snap("deal5_flop")
			m.pause(); await frames(5); await snap("deal5_pause")
		get_tree().quit(); return
	if mode == "rooms":
		Lang.zh = extra == "zh"
		m.title()
		await frames(60)
		m.friends(); await frames(20); await snap("friends")
		m.settings(m.title); await frames(5); await snap("settings")
		m.short = true
		m.setup(); await frames(5); await snap("setup")
		m.open_room(1); await frames(30)
		m._add_bot(); m._add_bot()
		while m.lobby.get("players", []).size() < 3: await frames(1)
		await frames(10); await snap("room_bots")
		m._hang_up(true)
		get_tree().quit(); return
	if mode == "flow":
		# Everything a person can click, in awkward orders.
		Engine.time_scale = 10.0
		m.title(); await frames(20)
		for round_ in 6:
			m.setup(); await frames(5)
			m.foes = 1 + round_ % 5
			await m.play(); await frames(60 + round_ * 97)
			var gg: Game = m.game
			for f in 2500:
				await get_tree().process_frame
				if gg.over: break
				if gg.hud.bar.visible:
					if round_ % 2: gg.hud.preset("max"); gg.hud.choose("raise")
					gg.hud.choose(["fold", "call", "raise"][randi() % 3])
			print("round ", round_, " over=", gg.over, " page=", m.page != null)
			if not gg.over: m.pause()
			await frames(5)
			m.settings(m.title); await frames(3)
			await m.to_title(); await frames(30)
		get_tree().quit(); return
	m.foes = int(extra) if extra else 3
	m.play(mode != "human")
	await frames(40)
	var g: Game = m.game
	var want := {"hole": 1, "turn": 3, "board": 1, "reveal": 1, "pot": 1, "bust": 1}
	if mode == "shots":
		var last := ""
		for f in 40000:
			await get_tree().process_frame
			if g.over: break
			var k := ""
			if g.table.board.size() == 3 and g.table.active > 0: k = "flop"
			elif g.get_meta("showing", false) and g.table.board.size() == 5: k = "showdown"
			elif g.table.board.is_empty() and g.table.active >= 0 and g.table.active != 0: k = "preflop"
			if k != "" and not want.has(k):
				want[k] = 1
				await frames(50)
				await snap(k)
			if want.has("flop") and want.has("showdown") and want.has("preflop"): break
	elif mode == "human":
		var turns := 0
		for f in 40000:
			await get_tree().process_frame
			if g.hud.bar.visible:
				turns += 1
				await frames(30)
				if turns <= 2: await snap("human%d" % turns)
				if turns == 1: g.hud.preset("half_pot"); g.hud.choose("raise")
				else: g.hud.choose("call")
			if g.hud.banner.modulate.a > 0.9 and turns > 0:
				await frames(20); await snap("result"); break
	elif mode == "bust":
		await frames(60)
		g.table.bust(2)
		for k in 5:
			await frames(24); await snap("bust%d" % k)
	elif mode == "watch":
		await frames(500)
		g._queue = [{ev = "bust", seat = 0, place = 3}]
		while m.page == null: await frames(1)
		await frames(90); await snap("fell")
		m._clear_page(); g.watch()
		await frames(400); await snap("watch")
	elif mode == "soak":
		Engine.time_scale = 12.0
		m.game.finished.connect(func(p): print("FINISHED place ", p))
		for f in 60000:
			await get_tree().process_frame
			if g.over: break
		print("SOAK over=", g.over, " hand=", g.hud.info.text.replace("\n", " "))
	get_tree().quit()

func wait(what: String, f: Callable) -> bool:
	var t := Time.get_ticks_msec()
	while Time.get_ticks_msec() - t < 90000:
		if f.call():
			print(what, " after ", (Time.get_ticks_msec() - t) / 1000.0)
			return true
		await frames(1)
	print("NO ", what)
	return false

func press(root: Node, text: String) -> void:
	for b in root.find_children("*", "Button", true, false):
		if b.text == text and not b.disabled: b.pressed.emit(); return
	print("NO BUTTON ", text)

## Public rooms, with `cargo run --example lab` as the internet. EXTRA is
## "title" or "title,password" for a host.
func strangers(m, mode: String, extra: String) -> void:
	Lang.zh = true
	m.title(); await frames(30)
	if mode == "open":
		var a := extra.split(",")
		m.cfg.set_value("game", "room", a[0]); m.cfg.set_value("game", "name", a[0].left(2))
		m.who = "bear" if a.size() > 1 else "toad"
		m.lobby_page(); await frames(5)
		press(m.page, Lang.t("open_public")); await frames(5)
		if a.size() > 1:
			press(m.page, Lang.t("door2")); await frames(2)
			for e in m.page.find_children("*", "LineEdit", true, false):
				if e.placeholder_text == Lang.t("password"): e.text = a[1]; e.text_changed.emit(a[1])
		await wait("listed", func(): return m._listing == "on")
		await wait("a guest", func(): return m.lobby.get("players", []).size() > 1)
		await frames(5); await snap("room_open" if a.size() == 1 else "room_locked")
		if a.size() == 1: press(m.page, Lang.t("kick"))
		else: press(m.page, Lang.t("deal_me_in"))
		await wait("table", func(): return m.game != null or a.size() == 1)
		await frames(600 if a.size() == 1 else 200)
		m._hang_up(true)
		return
	m.cfg.set_value("game", "name", "路人")
	m.lobby_page(); await frames(5); await snap("lobby_searching")
	if not await wait("two rooms", func(): return m._found.rooms.size() == 2): return
	await frames(5); await snap("lobby")
	m._enter(m._found.rooms[0])
	await wait("in the open room", func(): return m.lobby.get("players", []).size() == 2)
	await wait("sent away", func(): return m.net == null)
	await frames(5); await snap("lobby_kicked")
	await wait("locked room", func(): return m._found.rooms.any(func(r): return r.locked))
	var r: Dictionary = m._found.rooms.filter(func(r): return r.locked)[0]
	m._enter(r); m._knock(r, "nope")
	await wait("refusal", func(): return m._found.note.text == Lang.t("wrong_password"))
	await frames(5); await snap("lobby_password")
	m._knock(r, "fish")
	await wait("in the locked room", func(): return m.lobby.get("players", []).size() == 2)
	await wait("table", func(): return m.game != null)
	await frames(200); m._hang_up(true)

## Two or more copies of the game on one machine. The host leaves the invite in
## OUT/code. Everyone plays at random until the match is over.
func online(m, mode: String, extra: String) -> void:
	var tag := mode + extra
	m.title(); await frames(5)
	m.who = {"host1": "bear", "host3": "bear", "guest1": "hare", "guest2": "toad", "guest3": "crow"}.get(tag, "cat")
	m.net = OnlineGame.new()
	if mode == "host":
		m._room_page = m.host_page
		m.net.host("Hostess", m.LOOKS.find(m.who), 1000, 100, 1, false)
		while m.invite.is_empty(): await get_tree().process_frame
		var f := FileAccess.open(out.path_join("code.tmp"), FileAccess.WRITE)
		f.store_string(m.invite.code); f.close()
		DirAccess.rename_absolute(out.path_join("code.tmp"), out.path_join("code"))
		var bots := int(OS.get_environment("BOTS"))
		for k in bots: m._add_bot()
		while m.lobby.get("players", []).size() < int(extra) + bots + 1: await get_tree().process_frame
		await frames(5); await snap("room_host")
		m.net.begin()
	else:
		m._room_page = m.guest_page
		while not FileAccess.file_exists(out.path_join("code")): OS.delay_msec(50)
		print(tag, " joined: ", m.net.join(FileAccess.get_file_as_string(out.path_join("code")), tag, m.LOOKS.find(m.who)))
		while m.lobby.is_empty(): await get_tree().process_frame
		if extra == "1": await frames(5); await snap("room_guest")
	while m.game == null: await get_tree().process_frame
	await match_(m, mode, extra, 2 if OS.has_environment("TWICE") else 1)

func match_(m, mode: String, extra: String, left: int) -> void:
	var tag := mode + extra
	print(tag, " seat ", m.game.me, " ", m.game.names)
	var g: Game = m.game
	var t0 := Time.get_ticks_msec()
	var done := {}
	var watch := false
	g.finished.connect(func(p): print(tag, " FINISHED ", p))
	g.champion.connect(func(w): print(tag, " sees winner ", w))
	g.trouble.connect(func(w, d): print(tag, " TROUBLE ", w, " ", d))
	var beat := 0
	g.sens = 1.0
	while Time.get_ticks_msec() - t0 < 60000 and not g.over:
		await get_tree().process_frame
		if Time.get_ticks_msec() - t0 > beat * 8000:
			beat += 1
			if not g._late.is_empty() or beat > 4: print(tag, " t", beat * 8, " frame ", Engine.get_process_frames(), " ", g.hud.info.text.replace("\n", " "), " queue ", g._queue.map(func(e): return e.ev), " next ", g._next, " bar ", g.hud.bar.visible, " active ", g.table.active, " ", g._late)
		if g.table.deck.visible and not done.has("shuffle") and g._shuffles == 2:
			done.shuffle = 1; await snap("shuffle_" + tag)
		# Everybody looks round the table; the others must see it.
		g._look_to.x = sin(Time.get_ticks_msec() * 0.0007 + g.me) * 1.2
		if beat == 2 and not done.has("looks"):
			done.looks = 1
			print(tag, " others look ", g.table.looks.keys().map(func(i): return "%d %.2f>%.2f" % [i, g.table.looks[i].x, g.table.people[i].head.rotation.y + g.table.people[i].body.rotation.y]), " clock ", g.table.active, " ", g.table.trays[maxi(0, g.table.active)].left)
			g.hud.talk.emit(1 + g.me)
		if g.hud.bar.visible:
			if not done.has("turn"): done.turn = 1; await frames(20); await snap("turn_" + tag)
			if tag == "guest2" and not done.has("quit"):
				done.quit = 1
				print(tag, " walks out")
				if OS.has_environment("HARD"): OS.kill(OS.get_process_id())
				await m.to_title(); await frames(30); return
			g.hud.preset(["min", "half_pot", "max"].pick_random())
			g.hud.choose(["call", "call", "raise", "fold"].pick_random())
		if m.page and not g.table.live[0] and not watch:
			watch = true
			await frames(90); await snap("fell_" + tag)
			m._clear_page(); g.watch(); await frames(40); await snap("watch_" + tag)
	await frames(120)
	await snap("end_" + tag)
	print(tag, " stacks ", g._stacks, " over ", g.over, " ", g.hud.info.text.replace("\n", " "))
	if left > 1:
		var old := g.get_instance_id()
		if mode == "host": await frames(200); m.net.begin()
		var t1 := Time.get_ticks_msec()
		while (m.game == null or m.game.get_instance_id() == old) and Time.get_ticks_msec() - t1 < 15000: await get_tree().process_frame
		if m.game == null or m.game.get_instance_id() == old: print(tag, " NO SECOND ROUND")
		else: await match_(m, mode, extra, left - 1)
		return
	m._hang_up(true)

func wheel() -> InputEventMouseButton:
	var e := InputEventMouseButton.new()
	e.button_index = MOUSE_BUTTON_WHEEL_UP
	e.pressed = true
	return e
