class_name Puppet extends Node3D
## One seated character: assembled from sculpted parts, posed entirely in code.
## Faces +Z. The chair's floor point is the origin.

const NECK := Vector3(0, 1.135, 0.01)
const HEAD := 1.2
const L_UPPER := 0.27
const L_FORE := 0.27
static var _meta := {}
static var _mat: ShaderMaterial
static var _hair := {}       # short coat or not -> material
const MOST := 10
static var _fur := 0

var kind := "croc"
var head := Node3D.new()
var body := Node3D.new()
var jaw: Node3D
var ears: Array[Node3D] = []
var eyes: Array[MeshInstance3D] = []
var lids: Array[Node3D] = []
var arms := []            # [{upper, fore, hand, rest, hold, fist}] left then right
var smoke_at := Node3D.new()

## Targets, all in the puppet's own space. The controller moves these.
var hand_pos := [Vector3(0.24, 0.79, 0.40), Vector3(-0.24, 0.79, 0.40)]
var hand_rot := [Vector3(90, 180, 0), Vector3(90, 180, 0)]
var look_at_point := Vector3(0, 0.8, 1.2)   # global
var lean := 0.0            # + towards the table
var slump := 0.0
var mood := 0.0            # -1 sour .. +1 pleased
var talk := 0.0
var tense := 0.0
var steered := false      # a real person is turning this head
var speaking := 0.0       # seconds left of what is being said
var shake := 0.0          # seconds of laughter
var nod := 0.0
var _droop := 0.3
var _tilt := 0.0
var _t := randf() * 50.0
var _blink := 2.0
var _head_dir := Vector3(0, 0, 1)
var _gaze := Vector3(0, 0, 1)
var _saccade := Vector2.ZERO
var _next_saccade := 0.0

static func info(k: String) -> Dictionary:
	if _meta.is_empty():
		_meta = JSON.parse_string(FileAccess.get_file_as_string("res://assets/chars/meta.json"))
	return _meta[k]

static func part(k: String, p: String) -> MeshInstance3D:
	if _mat == null:
		_mat = ShaderMaterial.new()
		_mat.shader = load("res://shaders/puppet.gdshader")
	var m := MeshInstance3D.new()
	m.mesh = load("res://assets/chars/%s.%s.res" % [k, p])
	m.material_override = _mat
	var fur := "res://assets/chars/%s.%s.fur.res" % [k, p]
	if ResourceLoader.exists(fur): m.add_child(_coat(load(fur), p.begins_with("hand")))
	return m

## Layers of hair over one part: the same thin mesh, drawn once per layer.
static func _coat(mesh: Mesh, short: bool) -> MultiMeshInstance3D:
	if not _hair.has(short):
		_hair[short] = ShaderMaterial.new()
		_hair[short].shader = load("res://shaders/fur.gdshader")
		_hair[short].set_shader_parameter("len", 0.0035 if short else 0.010)
		_hair[short].set_shader_parameter("cell", 0.0014 if short else 0.0030)
		_hair[short].set_shader_parameter("layers", float(maxi(1, _fur)))
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = MOST
	for i in MOST: mm.set_instance_transform(i, Transform3D.IDENTITY)
	mm.visible_instance_count = _fur
	var c := MultiMeshInstance3D.new()
	c.multimesh = mm
	c.material_override = _hair[short]
	c.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	c.add_to_group("fur")
	return c

## How many layers of hair to draw. 0 leaves the plain surface.
static func set_fur(layers: int, tree: SceneTree) -> void:
	_fur = layers
	for m in _hair.values(): m.set_shader_parameter("layers", float(maxi(1, layers)))
	for c in tree.get_nodes_in_group("fur"): c.multimesh.visible_instance_count = layers

static func v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])

func _init(k := "croc") -> void:
	kind = k
	var i := info(k)
	add_child(body)
	body.add_child(part(k, "body"))
	body.add_child(head)
	head.position = NECK
	head.scale = Vector3.ONE * HEAD
	head.add_child(part(k, "head"))
	if i.jaw != null:
		jaw = Node3D.new()
		jaw.position = v3(i.jaw)
		var m := part(k, "jaw")
		m.position = -jaw.position
		jaw.add_child(m)
		head.add_child(jaw)
	for e in i.ears:
		var n := part(k, e)
		n.position = v3(i.ears[e])
		n.rotation_degrees = Vector3(-8, 0, -9 if n.position.x > 0 else 14)
		n.set_meta("rest", n.rotation)
		head.add_child(n)
		ears.append(n)
	if i.smoke != null:
		smoke_at.position = v3(i.smoke) - (v3(i.jaw) if jaw else Vector3.ZERO)
		(jaw if jaw else head).add_child(smoke_at)
	_build_eyes(i.eyes)
	for side in 2:
		_build_arm(k, side, i)
	_blink = randf_range(1, 5)
	_head_dir = Vector3(0, 0, 1)

func _build_eyes(e: Dictionary) -> void:
	_droop = e.droop
	_tilt = e.tilt
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/eye.gdshader")
	mat.set_shader_parameter("iris", Color(e.iris))
	mat.set_shader_parameter("pupil", ["round", "slit", "wide"].find(e.pupil))
	var ball := SphereMesh.new()
	ball.radius = e.r
	ball.height = e.r * 2
	ball.radial_segments = 32
	ball.rings = 16
	var lid := SphereMesh.new()
	lid.radius = e.r * 1.07
	lid.height = e.r * 1.07
	lid.is_hemisphere = true
	lid.radial_segments = 32
	lid.rings = 10
	var lm := StandardMaterial3D.new()
	lm.albedo_color = Color(e.lid)
	lm.roughness = 0.6
	lm.cull_mode = BaseMaterial3D.CULL_DISABLED
	for s in [1.0, -1.0]:
		var p := Vector3(e.pos[0] * s, e.pos[1], e.pos[2])
		var b := MeshInstance3D.new()
		b.mesh = ball
		b.material_override = mat
		b.position = p
		head.add_child(b)
		eyes.append(b)
		for up in [1.0, -1.0]:
			var hold := Node3D.new()
			hold.position = p
			hold.rotation_degrees.z = -s * _tilt * (1.0 if up > 0 else 0.4)
			var l := MeshInstance3D.new()
			l.mesh = lid
			l.material_override = lm
			hold.add_child(l)
			if e.get("lash", false) and up > 0:
				_lashes(l, e.r * 1.07, s)
			head.add_child(hold)
			lids.append(l)

func _lashes(l: Node3D, r: float, s: float) -> void:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.02, 0.015, 0.02)
	for k in 6:
		var a := deg_to_rad(-35 + k * 17) * s
		var c := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.0003
		cm.bottom_radius = 0.0016
		cm.height = 0.020
		cm.radial_segments = 5
		c.mesh = cm
		c.material_override = m
		var d := Vector3(sin(a), 0.0, cos(a))
		c.position = d * (r + 0.007)
		c.basis = Basis(Quaternion(Vector3.UP, (d + Vector3(sin(a) * 0.4, 0.45, 0)).normalized()))
		l.add_child(c)

func _build_arm(k: String, side: int, i: Dictionary) -> void:
	var s := 1.0 if side == 0 else -1.0
	var a := {shoulder = Vector3(i.shoulder * s, 1.045, -0.01), s = s}
	for p in ["upper", "fore"]:
		a[p] = Node3D.new()
		var m := part(k, p)
		m.scale.x = s
		a[p].add_child(m)
		body.add_child(a[p])
	a.hand = Node3D.new()
	body.add_child(a.hand)
	for p in ["rest", "hold", "fist"]:
		var m := part(k, "hand_" + p)
		m.scale.x = s
		m.visible = p == "rest"
		a.hand.add_child(m)
		a[p] = m
	arms.append(a)

func grip(side: int, pose: String) -> void:
	for p in ["rest", "hold", "fist"]:
		arms[side][p].visible = p == pose

func hand_node(side: int) -> Node3D:
	return arms[side].hand

func _process(dt: float) -> void:
	_t += dt
	var breath := sin(_t * 1.3) * 0.5 + 0.5
	body.rotation.x = lerp_angle(body.rotation.x, deg_to_rad(lean * 14.0 - slump * -10.0 + breath * 0.5), 1 - exp(-dt * 5))
	body.rotation.z = lerp_angle(body.rotation.z, deg_to_rad(sin(_t * 0.31) * 1.2), 1 - exp(-dt * 3))
	body.scale.y = 1.0 + breath * 0.004
	shake = maxf(0.0, shake - dt)
	body.position.y = absf(sin(_t * 15.0)) * 0.012 * minf(1.0, shake)
	var turn := clampf(atan2(_head_dir.x, _head_dir.z) + body.rotation.y, -1.6, 1.6) * 0.32 if steered else 0.0
	body.rotation.y = lerp_angle(body.rotation.y, turn, 1 - exp(-dt * 5))
	speaking = maxf(0.0, speaking - dt)
	# Syllables: uneven, a few a second.
	if speaking > 0: talk = 0.35 + 0.65 * absf(sin(_t * 9.0) * sin(_t * 5.3 + 1.0))
	nod = maxf(0.0, nod - dt)
	_update_head(dt)
	_update_lids(dt)
	for side in 2:
		_solve(side)
	if jaw:
		var open := 0.02 + maxf(0.0, mood) * 0.10 + absf(sin(_t * 11.0)) * talk * 0.22
		jaw.rotation.x = lerpf(jaw.rotation.x, open, 1 - exp(-dt * 14))
	talk = maxf(0.0, talk - dt * 0.8)
	for e in ears:
		var r: Vector3 = e.get_meta("rest")
		var tw := pow(maxf(0.0, sin(_t * 0.7 + e.position.x * 40.0)), 24.0) * sin(_t * 26.0) * 0.12
		e.rotation = e.rotation.lerp(r + Vector3(-0.45 * maxf(slump, -mood * 0.6) + tw, 0, 0), 1 - exp(-dt * 6))

func _update_head(dt: float) -> void:
	var want := (body.global_transform.affine_inverse() * look_at_point - NECK - Vector3(0, 0.2, 0)).normalized()
	if want.z < 0.2:
		want = Vector3(signf(want.x) * 0.98, want.y, 0.2).normalized()
	_next_saccade -= dt
	if _next_saccade < 0:
		_next_saccade = randf_range(0.5, 2.6)
		_saccade = Vector2(randf_range(-0.09, 0.09), randf_range(-0.05, 0.05))
	_head_dir = _head_dir.slerp(want, 1 - exp(-dt * 4.0)).normalized()
	_gaze = _gaze.slerp((want + Vector3(_saccade.x, _saccade.y, 0)).normalized(), 1 - exp(-dt * 22.0)).normalized()
	var far := 1.35 if steered else 1.15
	var yaw := clampf(atan2(_head_dir.x, _head_dir.z), -far, far)
	var pitch := clampf(-asin(_head_dir.y), -0.5, 0.75)
	head.rotation = Vector3(pitch * (0.95 if steered else 0.75) + slump * 0.45 + sin(nod * 9.0) * 0.16 * minf(1.0, nod) + sin(_t * 12.0) * 0.035 * minf(1.0, talk), yaw * (1.0 if steered else 0.85), sin(_t * 0.43) * 0.035 - yaw * 0.08)
	# Those with no hinge to their jaw talk with the whole head.
	head.scale = Vector3.ONE * HEAD * (Vector3.ONE if jaw else Vector3(1.0 - talk * 0.010, 1.0 + sin(_t * 17.0) * talk * 0.022, 1.0))
	var g := head.basis.orthonormalized().inverse() * _gaze
	var gy := clampf(atan2(g.x, g.z), -0.55, 0.55)
	var gp := clampf(-asin(clampf(g.y, -1, 1)), -0.35, 0.45)
	for e in eyes:
		e.rotation = Vector3(gp, gy, 0)

func _update_lids(dt: float) -> void:
	_blink -= dt
	if _blink < -0.16:
		_blink = randf_range(1.6, 6.0) * (0.5 if tense > 0.5 else 1.0)
	var shut := clampf(1.0 - absf(_blink + 0.08) / 0.08, 0.0, 1.0)
	var droop := clampf(_droop - tense * 0.28 + slump * 0.25 + maxf(0, mood) * 0.05, 0.0, 0.9)
	# A closed upper lid sweeps to just below the middle of the eye.
	var up := deg_to_rad(lerpf(-22.0 + droop * 62.0, 70.0, shut))
	var low := deg_to_rad(lerpf(180.0 + 42.0 - (tense * 0.4 + maxf(0, mood)) * 16.0, 180.0 - 68.0 + 60.0, shut))
	for i in lids.size():
		lids[i].rotation.x = up if i % 2 == 0 else low

## Two-bone IK. Hands are placed exactly; elbows fall down and out.
func _solve(side: int) -> void:
	var a = arms[side]
	var inv := body.transform.affine_inverse()
	var hb := inv.basis.orthonormalized() * Basis.from_euler(Vector3(deg_to_rad(hand_rot[side].x), deg_to_rad(hand_rot[side].y), deg_to_rad(hand_rot[side].z)))
	var wrist: Vector3 = inv * hand_pos[side]
	var from: Vector3 = a.shoulder
	var d := wrist - from
	var dist := clampf(d.length(), 0.08, L_UPPER + L_FORE - 0.004)
	var dir := d.normalized()
	var stretch := maxf(1.0, d.length() / (L_UPPER + L_FORE - 0.004))
	var ca := (L_UPPER * L_UPPER + dist * dist - L_FORE * L_FORE) / (2 * L_UPPER * dist)
	var pole := Vector3(a.s * 0.75, -0.8, -0.35)
	pole = (pole - dir * pole.dot(dir)).normalized()
	var elbow := from + (dir * ca + pole * sqrt(maxf(0.0, 1 - ca * ca))) * L_UPPER * stretch
	_bone(a.upper, from, elbow, L_UPPER)
	_bone(a.fore, elbow, wrist, L_FORE)
	a.hand.transform = Transform3D(hb, wrist)

func _bone(n: Node3D, from: Vector3, to: Vector3, length: float) -> void:
	var y := (from - to)
	var s := y.length() / length
	y = y.normalized()
	var x := y.cross(Vector3(0, 0, 1)).normalized()
	n.transform = Transform3D(Basis(x, y * s, x.cross(y)), from)
