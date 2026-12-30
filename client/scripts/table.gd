class_name Table extends Node3D
## Everything that moves on the table: people, cards, chips. Told what happened,
## it shows it; it never decides anything about the game.

const Y := Room.TABLE_Y + 0.0015
const REST := [Vector3(0.21, Y + 0.022, 0.40), Vector3(-0.21, Y + 0.022, 0.40)]
const FLAT := Vector3(90, 180, 0)
const BOARD_SCALE := 1.72
const POT := Vector3(0, Y, -0.13)

## How long every movement takes, compared to the quickest setting.
static var tempo := 1.7

var room: Room
var cam: Camera3D
var n := 0
var kinds := []
var people: Array[Puppet] = []
var stacks: Array[Chips] = []
var bets: Array[Chips] = []
var holes := []
var board: Array[Card] = []
var pot := Chips.new()
var offer := Chips.new()     # chips you are counting out for a raise
var button := MeshInstance3D.new()
var deck := Node3D.new()
var live := []
var active := -1
var holding := []           # whose left hand is busy with their cards
var looks := {}             # seat -> where a real person is looking (turn, tilt)
var trays: Array[Ashtray] = []
var glasses: Array[Node3D] = []
var _hands := {}            # the movement each hand is making
var _turn_of := []          # counts what each person does; a gesture stops when it changes

func setup(p_room: Room, p_kinds: Array, p_cam: Camera3D) -> void:
	room = p_room
	cam = p_cam
	kinds = p_kinds
	n = kinds.size()
	room.setup_seats(n, 0)
	for i in n:
		var p := Puppet.new(kinds[i])
		room.seats[i].drop.add_child(p)
		people.append(p)
		live.append(true)
		holding.append(false)
		_turn_of.append(0)
		p.hand_pos = REST.duplicate()
		if i == 0:
			# Only your own arms are drawn.
			p.head.visible = false
			p.body.get_child(0).visible = false
		if p.kind == "croc" and i > 0:
			p.smoke_at.add_child(Room.smoke(Vector3.ZERO, 0.7))
		var s := Chips.new()
		var b := Chips.new()
		add_child(s)
		add_child(b)
		s.global_transform = Transform3D(room.seats[i].root.global_basis, spot(i, -0.27 if i else -0.15, 0.52 if i else 0.61))
		b.global_transform = Transform3D(room.seats[i].root.global_basis, bet_spot(i))
		stacks.append(s)
		bets.append(b)
		holes.append([])
		var ash := Ashtray.new()
		add_child(ash)
		ash.global_transform = Transform3D(room.seats[i].root.global_basis, spot(i, 0.29 if i else -0.36, 0.50 if i else 0.79))
		trays.append(ash)
		var g := Room.drink(kinds[i])
		add_child(g)
		g.global_transform = Transform3D(room.seats[i].root.global_basis, spot(i, -0.375 if i else -0.54, 0.585 if i else 0.76))
		glasses.append(g)
	add_child(pot)
	pot.position = POT
	add_child(offer)
	offer.global_transform = Transform3D(room.seats[0].root.global_basis, spot(0, -0.16, 0.80))
	button.mesh = Build.lathe(Build.pts([0.001, 0, 0.026, 0, 0.028, 0.002, 0.028, 0.007, 0.026, 0.009, 0.001, 0.009]), 32)
	button.material_override = Build.mat(Color(0.50, 0.46, 0.37), 0.35)
	add_child(button)
	var d := Label3D.new()
	d.text = "D"
	d.font = load("res://assets/fonts/AbrilFatface-Regular.ttf")
	d.font_size = 64
	d.pixel_size = 0.0005
	d.modulate = Color(0.1, 0.07, 0.05)
	d.outline_size = 0
	d.rotation_degrees.x = -90
	d.position.y = 0.0096
	d.shaded = true
	button.add_child(d)
	button.position = Vector3(0, Y, 0)
	var box := BoxMesh.new()
	box.size = Vector3(0.073, 0.016, 0.103)
	var pile := MeshInstance3D.new()
	pile.mesh = box
	pile.position.y = 0.008
	pile.material_override = Build.mat(Color(0.52, 0.49, 0.43), 0.7)
	deck.add_child(pile)
	var top := Card.new()
	top.position.y = 0.0175
	deck.add_child(top)
	deck.visible = false
	add_child(deck)

func spot(i: int, x: float, z: float, y := Y) -> Vector3:
	return room.seats[i].root.to_global(Vector3(x, y, z))

func bet_spot(i: int) -> Vector3:
	return spot(i, 0.0 if i else -0.04, 0.71 if i else 0.80)

func head_pos(i: int) -> Vector3:
	return spot(i, 0, 0.1, 1.42) if i == 0 else people[i].head.global_position + Vector3(0, 0.22, 0)

func wait(s: float) -> void:
	await get_tree().create_timer(s * tempo).timeout

func _process(_dt: float) -> void:
	# Attention: people watch whoever is acting; whoever is acting watches the pot or their cards.
	for i in n:
		if people[i].has_meta("busy_look"): continue
		if looks.has(i):
			var d: Vector2 = looks[i]
			var dir := Vector3(sin(d.x) * cos(d.y), sin(d.y), cos(d.x) * cos(d.y))
			people[i].steered = true
			people[i].look_at_point = room.seats[i].root.global_transform * (Vector3(0, 1.36, 0.05) + dir * 1.6)
			continue
		if i == active:
			var phase := fmod(Time.get_ticks_msec() * 0.001 + i * 1.7, 4.4)
			people[i].look_at_point = (holes[i][0].global_position if holding[i] and not holes[i].is_empty() else spot(i, 0, 0.55)) if phase < 1.3 else (Vector3(0, 0.8, 0.05) if phase < 2.8 else head_pos(0))
		elif active >= 0:
			people[i].look_at_point = head_pos(active)

# ---------------------------------------------------------------- hands

func reach(i: int, side: int, to: Vector3, rot := FLAT, d := 0.28) -> Tween:
	if side == 0 and holding[i]:
		var idle := create_tween()
		idle.tween_interval(d * tempo)
		return idle
	var p := people[i]
	var a: Vector3 = p.hand_pos[side]
	var qa := Quaternion.from_euler(p.hand_rot[side] * PI / 180.0)
	var qb := Quaternion.from_euler(rot * PI / 180.0)
	var key := i * 2 + side
	if _hands.has(key) and _hands[key].is_valid(): _hands[key].kill()
	var t := create_tween()
	_hands[key] = t
	t.tween_method(func(k: float):
		p.hand_pos[side] = a.lerp(to, k) + Vector3(0, sin(k * PI) * 0.035, 0)
		p.hand_rot[side] = qa.slerp(qb, k).get_euler() * 180.0 / PI, 0.0, 1.0, d * tempo).set_trans(Tween.TRANS_SINE)
	return t

func rest(i: int, d := 0.4) -> void:
	people[i].lean = 0.0
	for s in 2:
		if s == 0 and holding[i]: continue
		people[i].grip(s, "rest")
		reach(i, s, REST[s], FLAT, d)

func fly(node: Node3D, to: Transform3D, d: float, lift := 0.05) -> Tween:
	var a := node.global_transform
	var t := create_tween()
	t.tween_method(func(k: float):
		if is_instance_valid(node):
			var x := a.interpolate_with(to, k)
			x.origin.y += sin(k * PI) * lift
			node.global_transform = x, 0.0, 1.0, d * tempo).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	return t

func move_chips(amount: int, from: Transform3D, to: Transform3D, d := 0.35, delay := 0.0) -> void:
	if amount <= 0: return
	var c := Chips.new()
	c.set_amount(amount)
	add_child(c)
	c.global_transform = from
	if delay > 0: await wait(delay)
	await fly(c, to, d, 0.035).finished
	c.queue_free()

# ---------------------------------------------------------------- cards

func lay(i: int, k: int) -> Transform3D:
	var b: Basis = room.seats[i].root.global_basis * Basis(Vector3.UP, PI + (-0.10 if k else 0.09))
	return Transform3D(b, spot(i, 0.034 - k * 0.068, 0.54 if i else 0.52) + Vector3(0, 0.0012 * (k + 1), 0))

func clear() -> void:
	for i in n:
		holding[i] = false
		trays[i].stub()
	for h in holes:
		for c in h: c.queue_free()
		h.clear()
	for c in board: c.queue_free()
	board.clear()
	offer.set_amount(0)
	pot.set_amount(0)
	for i in n:
		bets[i].set_amount(0)
		people[i].mood = 0.0
		people[i].slump = 0.0
		people[i].tense = 0.0
		if live[i]: rest(i)

func set_button(i: int) -> void:
	fly(button, Transform3D(Basis(), spot(i, 0.19, 0.60)), 0.5, 0.03)

## The deck goes round and everybody shuffles it: in the encrypted deal that is
## exactly what happens.
func shuffle(i: int) -> void:
	if not deck.visible:
		deck.visible = true
		deck.scale = Vector3.ONE
		deck.global_transform = Transform3D(Basis(), Vector3(0, Y, -0.12))
	var there := Transform3D(room.seats[i].root.global_basis, spot(i, 0.0, 0.55 if i else 0.60))
	fly(deck, there, 0.24, 0.02)
	for s in 2: reach(i, s, Vector3(0.075 if s == 0 else -0.075, Y + 0.035, 0.52 if i else 0.57), FLAT, 0.22)
	people[i].look_at_point = there.origin
	await wait(0.24)
	Audio.play("shuffle", there.origin, -5, 1.15)
	var t := create_tween().set_speed_scale(1.0 / tempo)
	for k in 3:
		t.tween_property(deck, "rotation:y", deck.rotation.y + (0.35 if k % 2 else -0.35), 0.07)
	t.tween_property(deck, "rotation:y", deck.rotation.y, 0.05)
	await wait(0.26)
	rest(i, 0.3)

func cut() -> void:
	if deck.visible: await fly(deck, Transform3D(Basis(), Vector3(0, Y, -0.12)), 0.3, 0.02).finished
	else: Audio.play("shuffle", Vector3(0, 0.8, -0.1), -3)
	await wait(0.2)

func deal(order: Array) -> void:
	var from := Transform3D(Basis(), Vector3(0, Y + 0.02, -0.12))
	for k in 2:
		for i in order:
			var c := Card.new()
			add_child(c)
			c.global_transform = from
			c.scale = Vector3.ONE * 1.05
			holes[i].append(c)
			fly(c, lay(i, k).scaled_local(Vector3.ONE * 1.05), 0.34, 0.06)
			Audio.play("card%d" % (randi() % 3), spot(i, 0, 0.5), -5)
			await wait(0.16)
	deck.visible = false
	await wait(0.28)
	for i in order:
		if i != 0: lift(i, 0.1 + randf() * 0.9)

## Pick your own cards up. This is the only place a hidden face is ever set,
## because these are the only hidden cards this computer can read.
func pick_up(cards: Array) -> void:
	for k in 2: holes[0][k].set_code(cards[k])
	_take(0)
	for k in 2:
		holes[0][k].lit()
		fly(holes[0][k], held(0, k), 0.45, 0.02)
		create_tween().tween_property(holes[0][k].spin, "rotation:z", 0.0, 0.4 * tempo)
	Audio.play("flip", null, -6)
	await wait(0.45)

## Everybody else picks theirs up too. You see the backs.
func lift(i: int, delay: float) -> void:
	await wait(delay)
	if holes[i].size() < 2 or holding[i] or not live[i]: return
	_take(i)
	for k in 2:
		fly(holes[i][k], held(i, k), 0.45, 0.02)
		create_tween().tween_property(holes[i][k].spin, "rotation:z", 0.0, 0.4 * tempo)

## The left hand closes round the cards: fingers behind, thumb in front.
func _take(i: int) -> void:
	var c := held(i, 0.5)
	var s := c.basis.get_scale().x
	var b := c.basis.orthonormalized()
	var hand := Basis(-b.x, b.z, b.y)
	var wrist := c.origin - hand * Vector3(-0.002, -0.054 - 0.0525 * s, 0.031)
	var to := people[i].global_transform.affine_inverse() * Transform3D(hand, wrist)
	people[i].grip(0, "hold")
	reach(i, 0, to.origin, to.basis.get_euler() * 180.0 / PI, 0.45)
	holding[i] = true

func _let_go(i: int) -> void:
	_turn_of[i] += 1
	holding[i] = false
	people[i].grip(0, "rest")

func held(i: int, k: float) -> Transform3D:
	# Fanned in one plane, square to the eye; the second card lies on the first.
	var mid := spot(0, 0.199, 0.416, 1.107) if i == 0 else spot(i, 0.152, 0.386, 1.031)
	var eye := spot(i, 0.0, 0.05 if i == 0 else 0.0, 1.52 if i == 0 else 1.22)
	var up := (eye - mid).normalized()
	var right: Vector3 = room.seats[i].root.global_basis * Vector3.LEFT
	right = (right - up * right.dot(up)).normalized()
	var flat := Basis(right, up, right.cross(up))
	var s := 1.32 if i == 0 else 1.05
	# They turn about a point near the thumb.
	var b := flat.rotated(up, 0.16 - k * 0.32)
	var pivot := mid + flat.z * 0.050 * s
	return Transform3D(b, pivot - b.z * 0.050 * s + b.x * (k - 0.5) * 0.034 * s + up * (k - 0.5) * 0.0024).scaled_local(Vector3.ONE * s)

func board_at(k: int) -> Transform3D:
	var b := Basis(Vector3.RIGHT, deg_to_rad(27))
	return Transform3D(b, Vector3((k - 2) * 0.139, Y + 0.043, 0.09)).scaled_local(Vector3.ONE * BOARD_SCALE)

func open_board(cards: Array) -> void:
	var fresh := []
	for code in cards:
		var c := Card.new()
		add_child(c)
		c.global_transform = Transform3D(Basis(), Vector3(0, Y + 0.02, -0.14))
		c.set_code(code)
		fly(c, board_at(board.size()), 0.30, 0.04)
		board.append(c)
		fresh.append(c)
		Audio.play("card%d" % (randi() % 3), Vector3(0, 0.8, 0), -4)
		await wait(0.12)
	await wait(0.28)
	for i in range(1, n):
		if live[i] and not holes[i].is_empty(): people[i].look_at_point = Vector3(0, 0.8, 0.05)
	for c in fresh:
		c.flip(0.32 * tempo)
		Audio.play("flip", Vector3(0, 0.8, 0), -2)
		await wait(0.22 if fresh.size() > 1 else 0.40)
	await wait(0.25)

func reveal(i: int, cards: Array) -> void:
	if holes[i].is_empty(): return
	_let_go(i)
	if i == 0:
		for k in 2:
			holes[0][k].set_code(cards[k])
			fly(holes[0][k], Transform3D(Basis(Vector3.RIGHT, 0.25), spot(0, 0.045 - k * 0.09, 0.62) + Vector3(0, 0.02, 0)).scaled_local(Vector3.ONE * 1.15), 0.4)
		reach(0, 0, REST[0], FLAT, 0.5)
		Audio.play("flip", null, -4)
		await wait(0.4)
		return
	people[i].lean = 0.6
	for s in 2: reach(i, s, Vector3(0.09 if s == 0 else -0.09, Y + 0.03, 0.50))
	await wait(0.28)
	# Turned towards the player who has to read them.
	var at := spot(i, 0, 0.60)
	var to_cam := (spot(0, 0, 0.0, 1.5) - at)
	var yaw := atan2(to_cam.x, to_cam.z)
	for k in 2:
		var c: Card = holes[i][k]
		c.set_code(cards[k])
		var b := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, deg_to_rad(32))
		var p := at + Basis(Vector3.UP, yaw) * Vector3(-0.052 + k * 0.104, 0.042, 0.0)
		fly(c, Transform3D(b, p).scaled_local(Vector3.ONE * 1.32), 0.35)
		create_tween().tween_property(c.spin, "rotation:z", 0.0, 0.33 * tempo)
	Audio.play("flip", at)
	await wait(0.35)
	for s in 2: reach(i, s, REST[s])

func highlight(best: Array) -> void:
	var win := {}
	for h in best:
		for c in h: win[c] = true
	var all := board.duplicate()
	for h in holes: all.append_array(h)
	for c in all:
		if c.code == "": continue
		if win.has(c.code):
			var t := create_tween()
			t.tween_property(c, "position", c.position + c.basis.y.normalized() * 0.022, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			c.tint(Color(0.60, 0.585, 0.55))
		else:
			c.tint(Color(0.15, 0.14, 0.135))

# ---------------------------------------------------------------- actions

func pay(i: int, kind: String, paid: int, bet: int, stack: int, all_in: bool) -> void:
	var blind := kind in ["sb", "bb"]
	var p := people[i]
	_turn_of[i] += 1
	var from := stacks[i].global_transform
	var to := bets[i].global_transform
	if i == 0 and offer.amount > 0:
		# Already counted out: just push them in.
		from = offer.global_transform
		reach(0, 1, Vector3(-0.16, Y + 0.05, 0.72), FLAT, 0.25)
		await wait(0.25)
		offer.set_amount(0)
		stacks[0].set_amount(stack)
		if all_in: room.flicker(0.5)
		reach(0, 1, Vector3(-0.05, Y + 0.05, 0.72), FLAT, 0.35)
		Audio.play("chips_allin" if all_in else "chips_push", to.origin)
		await move_chips(paid, from, to, 0.35)
		bets[0].set_amount(bet)
	elif all_in:
		p.lean = 1.0
		p.tense = 1.0
		for s in 2: reach(i, s, Vector3((-0.27 if i else -0.15) + (0.09 if s == 0 else -0.05), Y + 0.045, 0.45), FLAT, 0.25)
		await wait(0.25)
		stacks[i].set_amount(0)
		move_chips(paid, from, to, 0.45)
		for s in 2: reach(i, s, Vector3(0.07 if s == 0 else -0.09, Y + 0.04, 0.62), FLAT, 0.45)
		Audio.play("chips_allin", to.origin, 1)
		room.flicker(0.5)
		await wait(0.45)
		bets[i].set_amount(bet)
		await wait(0.25)
	else:
		p.lean = 0.35
		reach(i, 1, Vector3(-0.27 if i else -0.15, Y + 0.055, 0.46 if i else 0.52), FLAT, 0.20 if blind else 0.28)
		await wait(0.18 if blind else 0.27)
		stacks[i].set_amount(stack)
		move_chips(paid, from, to, 0.30)
		reach(i, 1, Vector3(-0.06, Y + 0.05, 0.60), FLAT, 0.30)
		Audio.play("chips_push" if paid >= 100 else "chip%d" % (randi() % 4), to.origin)
		await wait(0.30)
		bets[i].set_amount(bet)
	rest(i)

## Counts chips off your stack, or back onto it.
func count_out(amount: int, stack: int) -> void:
	if amount == offer.amount: return
	Audio.play("chip%d" % (randi() % 4), offer.global_position, -7, 1.0 if amount > offer.amount else 0.85)
	offer.set_amount(amount)
	stacks[0].set_amount(stack - amount)

## Not raising after all.
func take_back(stack: int) -> void:
	if offer.amount == 0: return
	move_chips(offer.amount, offer.global_transform, stacks[0].global_transform, 0.2)
	offer.set_amount(0)
	stacks[0].set_amount(stack)

func check(i: int) -> void:
	_turn_of[i] += 1
	people[i].grip(1, "fist")
	reach(i, 1, Vector3(-0.13, Y + 0.075, 0.44), Vector3(75, 180, 0), 0.18)
	await wait(0.18)
	Audio.play("check", spot(i, -0.13, 0.5))
	for k in 2:
		reach(i, 1, Vector3(-0.13, Y + 0.03, 0.45), Vector3(80, 180, 0), 0.07)
		await wait(0.07)
		reach(i, 1, Vector3(-0.13, Y + 0.07, 0.44), Vector3(75, 180, 0), 0.08)
		await wait(0.08)
	rest(i)

func fold(i: int) -> void:
	var p := people[i]
	_let_go(i)
	if i > 0:
		for s in 2: reach(i, s, Vector3(0.05 if s == 0 else -0.05, Y + 0.03, 0.47), FLAT, 0.2)
		await wait(0.2)
	Audio.play("fold", spot(i, 0, 0.6))
	var cards: Array = holes[i].duplicate()
	holes[i].clear()
	for k in cards.size():
		var c: Card = cards[k]
		c.set_code("")
		create_tween().tween_property(c.spin, "rotation:z", PI, 0.2 * tempo)
		var to := Transform3D(Basis(Vector3.UP, randf() * TAU), Vector3(-0.36 + randf_range(-0.04, 0.04), Y + 0.002 + randf() * 0.004, -0.20 + randf_range(-0.03, 0.03)))
		fly(c, to, 0.45, 0.07).finished.connect(func(): fade(c))
	if i > 0:
		for s in 2: reach(i, s, Vector3(0.08 if s == 0 else -0.08, Y + 0.03, 0.62), FLAT, 0.18)
	await wait(0.25)
	p.lean = -0.5
	p.slump = 0.35
	rest(i)

func fade(c: Card) -> void:
	await wait(0.5)
	if is_instance_valid(c):
		var t := create_tween()
		t.tween_property(c, "scale", Vector3.ONE * 0.001, 0.25)
		t.tween_callback(c.queue_free)

func collect(total: int) -> void:
	var any := false
	for i in n:
		if bets[i].amount > 0:
			any = true
			move_chips(bets[i].amount, bets[i].global_transform, pot.global_transform, 0.38)
			bets[i].set_amount(0)
	if any:
		Audio.play("chips_push", POT, -3)
		await wait(0.38)
	pot.set_amount(total)

func give_back(i: int, amount: int, stack: int) -> void:
	bets[i].set_amount(bets[i].amount - amount)
	Audio.play("chip2", stacks[i].global_position)
	await move_chips(amount, bets[i].global_transform, stacks[i].global_transform, 0.35)
	stacks[i].set_amount(stack)

func win(winners: Array, left_in_pot: int, new_stacks: Dictionary) -> void:
	pot.set_amount(left_in_pot)
	for w in winners:
		var i := int(w[0])
		var p := people[i]
		_let_go(i)
		p.mood = 1.0
		p.talk = 1.0
		p.lean = 0.9
		for s in 2: reach(i, s, Vector3(0.13 if s == 0 else -0.13, Y + 0.05, 0.68), FLAT, 0.35)
		move_chips(int(w[1]), pot.global_transform, stacks[i].global_transform, 0.7, 0.25)
	Audio.play("chips_win", POT)
	await wait(0.4)
	for w in winners:
		for s in 2: reach(int(w[0]), s, Vector3(0.10 if s == 0 else -0.22, Y + 0.05, 0.42), FLAT, 0.55)
	await wait(0.55)
	for w in winners:
		stacks[int(w[0])].set_amount(new_stacks[int(w[0])])
		rest(int(w[0]))

func bust(i: int) -> void:
	live[i] = false
	_let_go(i)
	trays[i].visible = false
	glasses[i].visible = false
	var p := people[i]
	p.tense = 1.0
	p.slump = 0.0
	p.set_meta("busy_look", true)
	p.look_at_point = spot(i, 0, 0.4, 0.2)
	for h in holes[i]: h.queue_free()
	holes[i].clear()
	await wait(0.7)
	p.look_at_point = cam.global_position
	room.flicker(1.0)
	Audio.play("trapdoor", spot(i, 0, 0, 0.3), 3)
	Audio.voice("%s_fall%d" % [kinds[i], randi() % 2], spot(i, 0, 0, 0.6) if i else null, 2)
	await wait(0.25)
	# Arms go up as the chair goes down.
	for s in 2: reach(i, s, Vector3(0.34 if s == 0 else -0.34, 1.50, 0.12), Vector3(180, 0, 0), 0.45)
	for o in n:
		if o != i and live[o]:
			people[o].tense = 0.6
			people[o].look_at_point = spot(i, 0, 0, 0.7)
	if i == 0:
		var t := create_tween()
		t.tween_property(cam, "position:y", -2.2, 0.85).set_delay(0.28).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	await room.open_trap(i)

# ---------------------------------------------------------------- personality

## Right hand: [seconds, wrist, turn, grip]. Everyone has a way of saying things.
const PALM_OUT := Vector3(180, 180, 0)
const PALM_IN := Vector3(180, 0, 0)
const THUMB_UP := Vector3(0, 90, -90)
const ACROSS := Vector3(0, 180, -100)
const MOVES := {
	bluff = [[0.25, Vector3(-0.16, 1.02, 0.46), FLAT, "fist"], [0.12, Vector3(-0.14, 1.04, 0.54), FLAT, "fist"], [0.12, Vector3(-0.16, 1.02, 0.46), FLAT, "fist"], [0.12, Vector3(-0.14, 1.04, 0.54), FLAT, "fist"], [0.6, Vector3(-0.14, 1.04, 0.53), FLAT, "fist"]],
	nice = [[0.3, Vector3(-0.22, 1.10, 0.36), PALM_OUT, "rest"], [0.7, Vector3(-0.23, 1.12, 0.38), Vector3(172, 180, 10), "rest"]],
	hurry = [[0.2, Vector3(-0.13, Y + 0.05, 0.47), Vector3(75, 180, 0), "rest"], [0.1, Vector3(-0.13, Y + 0.028, 0.47), Vector3(95, 180, 0), "rest"], [0.1, Vector3(-0.13, Y + 0.05, 0.47), Vector3(75, 180, 0), "rest"], [0.1, Vector3(-0.13, Y + 0.028, 0.47), Vector3(95, 180, 0), "rest"], [0.1, Vector3(-0.13, Y + 0.05, 0.47), Vector3(75, 180, 0), "rest"], [0.1, Vector3(-0.13, Y + 0.028, 0.47), Vector3(95, 180, 0), "rest"], [0.4, Vector3(-0.13, Y + 0.05, 0.47), Vector3(75, 180, 0), "rest"]],
	laugh = [[0.25, Vector3(-0.10, 0.93, 0.31), ACROSS, "rest"], [1.2, Vector3(-0.09, 0.92, 0.29), ACROSS, "rest"]],
	ouch = [[0.25, Vector3(-0.08, 1.06, 0.38), PALM_IN, "rest"], [0.9, Vector3(-0.05, 1.07, 0.35), Vector3(170, 0, 14), "rest"]],
	trust = [[0.3, Vector3(-0.07, 1.00, 0.29), Vector3(0, 180, -115), "rest"], [1.1, Vector3(-0.05, 1.01, 0.26), Vector3(0, 180, -115), "rest"]],
	cheers = [[0.35, Vector3(-0.20, 1.04, 0.40), THUMB_UP, "fist"], [0.7, Vector3(-0.17, 1.13, 0.48), THUMB_UP, "fist"], [0.3, Vector3(-0.13, 1.16, 0.33), Vector3(0, 90, -115), "fist"], [0.6, Vector3(-0.11, 1.20, 0.31), Vector3(0, 90, -145), "fist"]],
	croc = [[0.35, Vector3(-0.10, 1.12, 0.36), PALM_IN, "rest"], [0.5, Vector3(-0.10, 1.13, 0.35), PALM_IN, "rest"], [0.8, Vector3(-0.26, 1.05, 0.40), Vector3(150, 180, 30), "rest"]],
	crow = [[0.35, Vector3(-0.15, 1.22, 0.20), PALM_IN, "rest"], [0.5, Vector3(-0.14, 1.24, 0.21), PALM_IN, "rest"], [0.4, Vector3(-0.24, 1.17, 0.36), PALM_OUT, "rest"]],
	hare = [[0.35, Vector3(-0.05, 1.10, 0.27), PALM_IN, "rest"], [0.35, Vector3(-0.05, 1.10, 0.26), PALM_IN, "rest"], [0.8, Vector3(-0.17, 1.10, 0.48), Vector3(120, 0, 0), "rest"]],
	bear = [[0.3, Vector3(-0.20, 1.16, 0.38), FLAT, "fist"], [0.12, Vector3(-0.17, Y + 0.035, 0.47), FLAT, "fist"], [0.7, Vector3(-0.17, Y + 0.035, 0.47), FLAT, "fist"]],
	toad = [[0.3, Vector3(-0.17, 1.12, 0.32), Vector3(180, 0, 20), "rest"], [0.14, Vector3(-0.14, 1.12, 0.30), Vector3(180, 0, -20), "rest"], [0.14, Vector3(-0.18, 1.12, 0.32), Vector3(180, 0, 25), "rest"], [0.14, Vector3(-0.14, 1.12, 0.30), Vector3(180, 0, -20), "rest"], [0.14, Vector3(-0.18, 1.12, 0.32), Vector3(180, 0, 25), "rest"], [0.14, Vector3(-0.14, 1.12, 0.30), Vector3(180, 0, -20), "rest"], [0.14, Vector3(-0.18, 1.12, 0.32), Vector3(180, 0, 25), "rest"]],
	cat = [[0.3, Vector3(-0.20, 0.98, 0.42), Vector3(270, 180, 0), "rest"], [1.3, Vector3(-0.20, 1.00, 0.42), Vector3(270, 180, 0), "rest"]],
	allin = [],
}

## Shows a feeling with the whole body. Dealing with chips and cards comes first.
func gesture(i: int, what: String) -> void:
	var p := people[i]
	_turn_of[i] += 1
	var mine: int = _turn_of[i]
	var kind: String = kinds[i] if what == "self" else what
	match what:
		"laugh": p.shake = 1.6; p.mood = 1.0; p.lean = -0.6
		"nice": p.mood = 0.8; p.nod = 1.0
		"ouch": p.slump = 0.8; p.mood = -1.0
		"bluff": p.tense = 0.9; p.lean = 0.7
		"hurry": p.tense = 0.4; p.mood = -0.5
		"trust": p.mood = 0.7; p.nod = 0.7
		"cheers": p.mood = 0.8
		"allin": p.tense = 1.0
	var props: Array[Node3D] = []
	if what == "cheers":
		glasses[i].visible = false
		var g := Room.drink(kinds[i])
		p.hand_node(1).add_child(g)
		# Upright in the fist.
		g.rotation_degrees = Vector3(0, 0, 90)
		g.position = Vector3(0.045, -0.075, 0.035)
		props.append(g)
	var step := 0
	for m in MOVES[kind]:
		if _turn_of[i] != mine or not live[i]: break
		p.grip(1, m[3])
		reach(i, 1, m[1], m[2], m[0] / tempo)
		await get_tree().create_timer(m[0]).timeout
		step += 1
		if _turn_of[i] != mine: break
		var hand := p.hand_node(1).global_position
		if what == "cheers" and step == 2: Audio.play("clink", hand, -2)
		if what == "hurry" and step % 2 == 0: Audio.play("tap", hand, 0)
		if what == "self": _flourish(i, step, hand, props)
	for x in props: x.queue_free()
	if what == "cheers": glasses[i].visible = true
	if _turn_of[i] != mine: return
	p.slump = 0.0
	p.tense = 0.0
	rest(i, 0.35 / tempo)
	p.lean = 0.0

func _flourish(i: int, step: int, hand: Vector3, props: Array) -> void:
	match [kinds[i], step]:
		["croc", 3]:
			var puff := Room.smoke(Vector3.ZERO, 1.6)
			puff.one_shot = true
			puff.explosiveness = 0.75
			puff.preprocess = 0
			puff.lifetime = 2.6
			add_child(puff)
			puff.global_position = people[i].head.global_position + people[i].head.global_basis.z * 0.30
			puff.direction = people[i].head.global_basis.z
			puff.initial_velocity_max = 0.5
			props.append(puff)
		["crow", 2]: people[i].nod = 1.4
		["hare", 3]:
			Audio.play("kiss", hand, 0)
			for k in 5: _heart(hand, spot(i, randf_range(-0.3, 0.3), 1.2, 1.35 + randf() * 0.2), k * 0.08)
		["bear", 2]:
			Audio.play("slam", hand, 3)
			room.flicker(0.4)
			room.bump = 1.0
			for s in stacks + bets: hop(s)
			for k in trays + glasses: hop(k)
		["cat", 1]:
			var c := Chips.new()
			add_child(c)
			c.set_amount(5)
			var up := hand + Vector3(0, 0.035, 0)
			var t := create_tween()
			c.global_position = up
			for k in 2:
				t.tween_property(c, "position:y", up.y + 0.30, 0.26).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
				t.parallel().tween_property(c, "rotation:x", TAU * 2 * (k + 1), 0.52)
				t.tween_property(c, "position:y", up.y, 0.26).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
				t.tween_callback(func(): Audio.play("chip1", up, -2))
			props.append(c)

func hop(s: Node3D) -> void:
	var y := s.position.y
	if s.has_meta("hop"): return
	s.set_meta("hop", true)
	var t := create_tween()
	t.tween_property(s, "position:y", y + randf_range(0.012, 0.03), 0.09).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	t.tween_property(s, "position:y", y, 0.11).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	t.tween_callback(func():
		s.remove_meta("hop")
		Audio.play("chip%d" % (randi() % 4), s.global_position, -9))

func _heart(from: Vector3, to: Vector3, delay: float) -> void:
	await get_tree().create_timer(delay).timeout
	var l := Label3D.new()
	l.text = "\u2665"
	l.font_size = 96
	l.pixel_size = 0.0007
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.modulate = Color(1.0, 0.18, 0.25)
	l.outline_size = 0
	add_child(l)
	l.global_position = from
	var t := create_tween().set_parallel()
	t.tween_property(l, "global_position", to, 1.3).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	t.tween_property(l, "modulate:a", 0.0, 0.5).set_delay(0.8)
	t.chain().tween_callback(l.queue_free)
