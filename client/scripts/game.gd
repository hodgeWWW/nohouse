class_name Game extends Node3D
## Runs one match: pulls events from the rules core and plays them in order.

signal finished(place: int)
signal champion(who: String)          # someone else won
signal trouble(why: String, detail: String)
signal again(e: Dictionary, rest: Array)   # the room starts another match

var core                              # PracticeGame or OnlineGame
var online := false
var me := 0                           # my seat number in the core; on screen I am always 0
var names := []
var room: Room
var table := Table.new()
var hud := Hud.new()
var cam: Camera3D
var kinds := []
var raise_every := 8
var short := false         # dealt without the 2s to 5s
var bots := []             # seats played by a computer
var demo := false          # the player's seat plays itself; used for testing

var _queue: Array = []
var _bb := 10
var _pot := 0
var _level := 0
var _mine := 0            # what I have in front of me this round
var _stacks := []
var _out := []
var _look := Vector2.ZERO
var _look_to := Vector2.ZERO
var _t := 0.0
var _falling := false
var _best := []
var over := false
var _next := true
var _shuffles := 0
var _in_hand := false
var _leaving := []
var _late := ""
var sens := 1.0
var _asked_at := 0.0
var watching := false
var _done := false
var _answered := false
var _said := {}            # seat -> when they last spoke
var _due := -1.0           # when the turn on screen runs out
var _told := Vector2.INF   # the last direction I showed the others
var _told_at := 0.0
var fov := 59.0
const TURN := 45.0

func _ready() -> void:
	add_child(table)
	table.setup(room, kinds, cam)
	if online:
		for i in range(1, kinds.size()):
			if i not in bots: table.looks[i] = Vector2(0, -0.35)
	add_child(hud)
	if names.is_empty(): names = kinds.map(func(k): return Lang.t(k))
	for i in kinds.size(): hud.add_plate(Lang.t("you") if i == 0 else names[i])
	for i in kinds.size():
		hud.set_stack(i, 1000)
		table.stacks[i].set_amount(1000)
	hud.chose.connect(func(kind, to):
		if kind != "raise": table.take_back(_stacks[0])
		core.act(kind, to)
		_answered = true)
	hud.counted.connect(func(to): table.count_out(to - _mine, _stacks[0]))
	hud.kind = kinds[0]
	hud.talk.connect(func(what):
		if not table.live[0] or _t - _said.get(0, -9.0) < 2.5: return
		var id: int = what + 8 * (randi() % 3)
		if online: core.emote(id)
		_shout(0, id)
		if not online: _banter(0, 0.35, [4, 5, 6, 7]))
	cam.position = Vector3(0, 1.55, Room.SEAT_R + 0.02)
	if not online:
		core = PracticeGame.new()
		core.start(kinds.size(), 1000, 10, raise_every, short, demo)
	_run()

func _run() -> void:
	await table.wait(0.6)
	while not over and is_inside_tree():
		if not _queue.is_empty():
			var e: Dictionary = _queue.pop_front()
			await call("_on_" + e.ev, e)
		elif _next:
			_next = false
			await table.wait(0.25)
			core.next_hand()
		else:
			await get_tree().process_frame

## Fetches news from the core. Seats are renumbered so that mine is 0.
func feed(events: Array) -> void:
	for k in events.size():
		var e: Dictionary = events[k]
		if e.ev == "begin":
			# What follows belongs to the next match.
			over = true
			_done = true
			again.emit(e, events.slice(k + 1))
			return
		if online: e = _turned(e)
		match e.ev:
			"late": _on_late(e)
			"emote": _shout(e.seat, int(e.id))
			"look": table.looks[e.seat] = Vector2(e.yaw, e.pitch)
			"lobby", "invite", "listing": pass
			_: _queue.append(e)

func seat(i) -> int:
	return posmod(int(i) - me, kinds.size())

func _turned(e: Dictionary) -> Dictionary:
	for k in ["seat", "button", "winner", "quitter"]:
		if e.has(k): e[k] = seat(e[k])
	for k in ["order", "leaders", "seats"]:
		if e.has(k): e[k] = e[k].map(seat)
	for k in ["ranks", "winners"]:
		if e.has(k): e[k] = e[k].map(func(p): return [seat(p[0]), p[1]])
	if e.has("stacks"):
		var s: Array = e.stacks
		e.stacks = range(s.size()).map(func(i): return s[(i + me) % s.size()])
	return e

func _name(i: int) -> String:
	return Lang.t("you") if i == 0 else names[i].to_upper()

func _shout(i: int, id: int) -> void:
	if id < 1 or id > 24 or not table.live[i] or _t - _said.get(i, -9.0) < 1.5: return
	var what: String = Hud.WHAT[(id - 1) % 8]
	_speak(i, what, (id - 1) / 8)
	table.gesture(i, what)

func _speak(i: int, what: String, n: int) -> void:
	_said[i] = _t
	var line: Array = Audio.lines(kinds[i], what)[n]
	var secs := Audio.voice("%s_%s%d" % [kinds[i], what, n], null, 0.0, table.people[i].head if i else null)
	table.people[i].speaking = secs
	hud.quote(i, line[1] if Lang.zh else line[0], secs + 1.0)

## In practice the regulars talk among themselves. Online every bot does so
## from the host's computer, so that all hear the same.
func _banter(from: int, chance: float, what: Array) -> void:
	if online or randf() > chance: return
	var who := range(1, kinds.size()).filter(func(k): return k != from and table.live[k] and _t - _said.get(k, -20.0) > 9.0)
	if who.is_empty(): return
	var i: int = who.pick_random()
	await get_tree().create_timer(randf_range(1.2, 3.0)).timeout
	if not over and table.live[i]: _shout(i, what.pick_random() + 8 * (randi() % 3))

func _on_late(e: Dictionary) -> void:
	var who: Array = e.seats.map(func(i): return names[i])
	_late = Lang.t("waiting") % [", ".join(who), int(e.secs)] if not who.is_empty() else ""

func _activate(i: int) -> void:
	table.active = i
	_due = -1.0
	for t in table.trays: t.stub()
	for k in kinds.size(): hud.set_state(k, _out[k], k == i)

func _on_shuffling(e: Dictionary) -> void:
	if _shuffles == 0:
		table.clear()
		hud.set_hand("")
	_shuffles += 1
	hud.say(int(e.seat), Lang.t("shuffles"), Hud.DIM, 0.4)
	await table.shuffle(int(e.seat))

func _on_hand_start(e: Dictionary) -> void:
	hud.set_hand("")
	if _shuffles == 0: table.clear()
	_shuffles = 0
	_in_hand = true
	_bb = int(e.bb)
	_level = 0
	_pot = 0
	_stacks = e.stacks.map(func(x): return int(x))
	_out = _stacks.map(func(x): return x == 0)
	for i in kinds.size():
		hud.set_bet(i, 0)
		hud.set_stack(i, _stacks[i])
		table.stacks[i].set_amount(_stacks[i])
	_activate(-1)
	table.set_button(int(e.button))
	hud.info.text = "%s %d / %d" % [Lang.t("blinds"), e.sb, e.bb]
	if short: hud.info.text += "   ·   " + Lang.t("short_deck")
	if e.hands_to_raise > 0: hud.info.text += "   ·   " + Lang.t("next_up") % e.hands_to_raise
	hud.info.text += "\n%s %d%s" % [Lang.t("hand"), e.hand, " 手" if Lang.zh else ""]
	await table.cut()
	set_meta("order", e.order.map(func(x): return int(x)))

func _on_bet(e: Dictionary) -> void:
	var i := int(e.seat)
	_pot = int(e.pot)
	_stacks[i] = int(e.stack)
	_level = maxi(_level, int(e.bet))
	match e.kind:
		"fold":
			_out[i] = true
			if i == 0: hud.set_hand("")
			hud.set_state(i, true, false)
			hud.say(i, Lang.t("fold"), Hud.DIM)
			await table.fold(i)
		"check":
			hud.say(i, Lang.t("check"))
			await table.check(i)
		_:
			var blind: bool = e.kind in ["sb", "bb"]
			var text := Lang.t(e.kind) if blind else "%s %d" % [Lang.t(e.kind), e.paid if e.kind == "call" else e.bet]
			hud.say(i, Lang.t("all_in") + "  %d" % e.bet if e.all_in else text, Color(1.0, 0.36, 0.24) if e.all_in else Hud.BRASS if e.kind in ["raise", "bet"] else Hud.CREAM, 2.0 if e.all_in else 1.3)
			hud.set_stack(i, _stacks[i])
			if not blind and e.kind != "call": table.people[i].talk = 0.6
			await table.pay(i, e.kind, int(e.paid), int(e.bet), int(e.stack), e.all_in)
			hud.set_bet(i, int(e.bet))
			if e.all_in:
				Audio.play("heart", null, -2)
				if not blind and randf() < 0.6 and _t - _said.get(i, -9.0) > 4.0: _speak(i, "allin", int(e.paid) % 2)
				_banter(i, 0.4, [1, 5, 6])
			elif e.kind == "raise": _banter(i, 0.12, [1, 1, 3, 5])
	# Cards come out once both blinds are in.
	if e.kind == "bb":
		await table.deal(get_meta("order"))
	elif e.kind not in ["sb"]:
		await table.wait(0.15)

func _on_hole(e: Dictionary) -> void:
	await table.pick_up(e.cards)
	_read_hand()

## Names the best hand in the cards I can see.
func _read_hand() -> void:
	var c := PackedStringArray()
	if not table.holes[0].is_empty() and not _out[0]:
		for x in table.holes[0] + table.board:
			if x.code != "": c.append(x.code)
	var h = JSON.parse_string(PracticeGame.best_hand(c, short)) if c.size() >= 2 else null
	hud.set_hand(Lang.hand(h.rank, h.of) if h else "")

func _on_turn(e: Dictionary) -> void:
	var i := int(e.seat)
	_activate(i)
	if online:
		# Everybody has the same time. The others see it burn down.
		_due = _t + TURN
		table.trays[i].light(TURN)
	if i == 0 and not demo:
		Audio.play("turn", null, -8)
		var l := e.duplicate()
		l.level = _level
		_answered = false
		_asked_at = _t
		_mine = _level - int(e.to_call)
		hud.ask(l, _pot, _bb)
		# The game goes on without me if I take too long.
		while not _answered and _queue.is_empty() and not over: await get_tree().process_frame
		hud.bar.visible = false
		if not _answered: table.take_back(_stacks[0])
	elif online:
		table.people[i].tense = clampf(float(e.to_call) / maxf(1.0, _stacks[i]) * 1.5, 0.0, 1.0)
	else:
		# Harder decisions take longer.
		var think := randf_range(0.7, 1.5) + minf(1.6, float(e.to_call) / maxf(1.0, _pot) * randf_range(0.5, 2.2))
		table.people[i].tense = clampf(float(e.to_call) / maxf(1.0, _stacks[i]) * 1.5, 0.0, 1.0)
		await get_tree().create_timer(think * lerpf(1.0, Table.tempo, 0.4)).timeout
		core.bot_act()

func _bets_in() -> void:
	_activate(-1)
	for i in kinds.size(): hud.set_bet(i, 0)
	await table.collect(_pot)

func _on_board(e: Dictionary) -> void:
	await _bets_in()
	_level = 0
	table.active = -1
	await table.wait(0.15)
	if e.all.size() > 3 and _showing(): 
		Audio.play("heart", null, 0)
		await table.wait(0.9)
	await table.open_board(e.cards)
	_read_hand()

func _showing() -> bool:
	return get_meta("showing", false)

func _on_reveal(e: Dictionary) -> void:
	set_meta("showing", true)
	await _bets_in()
	await table.reveal(int(e.seat), e.cards)
	await table.wait(0.25)

func _on_ranks(e: Dictionary) -> void:
	if not _showing(): return
	var lead: Array = e.leaders.map(func(x): return int(x))
	for r in e.ranks:
		var i := int(r[0])
		var ahead := i in lead
		hud.say(i, Lang.t(r[1]).to_upper(), Hud.BRASS if ahead else Hud.DIM, 2.6)
		table.people[i].mood = 0.6 if ahead else -0.6
		table.people[i].tense = 0.7
	await table.wait(0.9)

func _on_refund(e: Dictionary) -> void:
	var i := int(e.seat)
	_pot -= int(e.amount)
	_stacks[i] = int(e.stack)
	hud.set_stack(i, _stacks[i])
	hud.set_bet(i, 0)
	await table.give_back(i, int(e.amount), int(e.stack))

func _on_pot(e: Dictionary) -> void:
	await _bets_in()
	var names := []
	var stacks := {}
	var total := 0
	for w in e.winners:
		var i := int(w[0])
		_stacks[i] += int(w[1])
		stacks[i] = _stacks[i]
		names.append(i)
		total += int(w[1])
	_pot -= int(e.amount)
	if not e.best.is_empty(): table.highlight(e.best)
	var head := Lang.t("split") if names.size() > 1 else (Lang.t("you_win") % total if names[0] == 0 else Lang.t("wins") % [_name(names[0]), total])
	hud.show_banner(head, Lang.t(e.rank) if e.rank else "", 2.4 if e.rank else 1.4)
	if 0 in names: Audio.play("turn", null, -4, 1.33)
	for i in names: if i != 0: _boast(i)
	for i in kinds.size():
		if i not in names and not _out[i]:
			table.people[i].mood = -1.0
			table.people[i].slump = 0.7
	if e.rank: await table.wait(0.9)
	await table.win(e.winners, _pot, stacks)
	for i in stacks: hud.set_stack(i, stacks[i])
	await table.wait(1.1 if e.rank else 0.3)

func _boast(i: int) -> void:
	if online or randf() > 0.22: return
	await get_tree().create_timer(0.8).timeout
	if not over and table.live[i]: _shout(i, [4, 8, 7, 4].pick_random() + 8 * (randi() % 3))

func _on_hand_end(_e: Dictionary) -> void:
	set_meta("showing", false)
	_activate(-1)
	_in_hand = false
	_next = true
	for i in _leaving: await _drop(i)
	_leaving.clear()

func _drop(i: int) -> void:
	if not table.live[i]: return
	hud.plates[i].panel.visible = false
	await table.bust(i)

## Somebody walked out, vanished or was thrown out.
func _on_left(e: Dictionary) -> void:
	var i := int(e.seat)
	if not table.live[i]: return
	_out[i] = true
	hud.say(i, Lang.t("left"), Color(1.0, 0.36, 0.24), 2.0)
	if _in_hand: _leaving.append(i)
	else: await _drop(i)

func _on_void(e: Dictionary) -> void:
	hud.set_hand("")
	table.clear()
	_shuffles = 0
	_pot = 0
	set_meta("showing", false)
	hud.show_banner(Lang.t("called_off"), Lang.t("called_sub") % _name(int(e.quitter)), 2.6)
	for i in kinds.size():
		_stacks[i] = int(e.stacks[i])
		hud.set_bet(i, 0)
		hud.set_stack(i, _stacks[i])
		table.stacks[i].set_amount(_stacks[i])
	await table.wait(1.8)
	await _on_hand_end({})
	await _drop(int(e.quitter))

func _on_cheat(e: Dictionary) -> void:
	hud.show_banner(Lang.t("cheat") % _name(int(e.seat)), Lang.t(e.why), 4.0)
	Audio.play("heart", null, 2)
	await table.wait(2.0)

func _on_removed(_e: Dictionary) -> void:
	_stop("removed")

func _on_broken(e: Dictionary) -> void:
	_stop("broken", Lang.t(e.why))

func _on_failed(e: Dictionary) -> void:
	_stop(e.why, e.detail)

func _stop(why: String, detail := "") -> void:
	if over: return
	over = true
	trouble.emit(why, detail)

func _on_bust(e: Dictionary) -> void:
	var i := int(e.seat)
	if i == 0:
		_falling = true
		hud.root.visible = false
	hud.plates[i].panel.visible = false
	await table.bust(i)
	if i == 0: finished.emit(int(e.place))

## Out of chips, but still curious.
func watch() -> void:
	watching = true
	hud.root.visible = true
	hud.plates[0].panel.visible = false

func _on_match_end(e: Dictionary) -> void:
	over = true
	if not _falling:
		for i in _leaving: await _drop(i)
	table.people[int(e.winner)].mood = 1.0
	if int(e.winner) == 0:
		await table.wait(0.8)
		finished.emit(1)
	elif not _falling or watching:
		await table.wait(0.8)
		champion.emit(names[int(e.winner)])

# ---------------------------------------------------------------- camera

func _input(e: InputEvent) -> void:
	# The mouse is your head, as in a first-person game.
	if e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		if hud.wheel.visible:
			hud.wheel.push(e.screen_relative)
			return
		_look_to -= e.screen_relative * 0.0022 * sens
		_look_to = _look_to.clamp(Vector2(-1.6, -0.75), Vector2(1.6, 0.95))

## The others see my head turn.
func _show_my_head() -> void:
	var now := Vector2(_look.x, deg_to_rad(-25.5) + _look.y)
	if _t - _told_at < 0.1 or now.distance_to(_told) < 0.03 or not table.live[0]: return
	_told = now
	_told_at = _t
	core.look(now.x, now.y)

func _process(dt: float) -> void:
	_t += dt
	if not _done: feed(JSON.parse_string(core.poll()))
	hud.wait_label.text = _late
	hud.show_time(table.active if _due > 0 else -1, maxf(0.0, _due - _t), TURN)
	if online and hud.bar.visible and _t - _asked_at > TURN: hud.choose("call" if hud.legal.can_check else "fold")
	if online and not _done: _show_my_head()
	var view := get_viewport().get_visible_rect().size
	_look = _look.lerp(_look_to, 1 - exp(-dt * 32))
	if watching:
		cam.position = Vector3(sin(_t * 0.05) * 0.5, 2.15, Room.SEAT_R + 0.35)
	elif not _falling:
		cam.position = Vector3(0, 1.55 + sin(_t * 1.2) * 0.0025, Room.SEAT_R + 0.02)
	cam.rotation = Vector3(deg_to_rad(-38.0 if watching else -25.5) + _look.y, _look.x, sin(_t * 0.5) * 0.002)
	cam.fov = fov
	for i in kinds.size():
		if i == 0:
			hud.place(0, Vector2(110, view.y - 84), cam.unproject_position(table.bets[0].global_position + Vector3(0.0, 0.0, 0.055)), not watching)
			continue
		var at := table.spot(i, 0, 0.13, 0.93)
		var vis: bool = table.live[i] and not cam.is_position_behind(at)
		hud.place(i, cam.unproject_position(at), cam.unproject_position(table.bets[i].global_position + Vector3(0, 0.0, 0.055)), vis)
	hud.place_offer(cam.unproject_position(table.offer.global_position + Vector3(0, 0.075, 0)), table.offer.amount > 0 and not cam.is_position_behind(table.offer.global_position))
	hud.pot_label.text = "%s  %d" % [Lang.t("pot"), _pot] if _pot > 0 and not cam.is_position_behind(Table.POT) else ""
	hud.pot_label.position = cam.unproject_position(Table.POT + Vector3(0.05, 0.02, 0)) - Vector2(0, hud.pot_label.size.y / 2)
