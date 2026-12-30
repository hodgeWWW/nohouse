class_name Room extends Node3D
## The bar. Everything that does not depend on the game being played.

const TABLE_Y := 0.76
## A casino oval: two half circles of TABLE_R joined by straights of 2 * TABLE_L.
const TABLE_R := 0.82
const TABLE_L := 0.68
const SEAT_R := 1.09

var floor_mat: ShaderMaterial
var lamp: SpotLight3D
var bulb: StandardMaterial3D
var neon_mat: StandardMaterial3D
var neon_light: OmniLight3D
var shade := Node3D.new()
var env: Environment
var seats := {}          # seat -> {root, chair, doors, puppet_slot}
var _t := 0.0
var _flicker := 0.0
var bump := 0.0           # somebody hit the table
var quality := 2
var brass := Build.mat(Color(0.62, 0.42, 0.17), 0.28, 1.0)
var dark_wood := Build.surface(3, Color(0.17, 0.075, 0.035), Color(0.055, 0.022, 0.012), 0.62)
var leather := Build.surface(4, Color(0.13, 0.045, 0.03), Color(0.05, 0.016, 0.012), 0.6)

func _ready() -> void:
	_environment()
	_shell()
	_table()
	_lamp()
	_back_bar()
	_dressing()
	var probe := ReflectionProbe.new()
	probe.size = Vector3(7.4, 3.4, 7.4)
	probe.position = Vector3(0, 1.4, 0)
	probe.interior = true
	probe.box_projection = true
	probe.ambient_mode = ReflectionProbe.AMBIENT_DISABLED
	probe.intensity = 0.7
	add_child(probe)

func _environment() -> void:
	env = Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.008, 0.007, 0.009)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.55, 0.42, 0.38)
	env.ambient_light_energy = 0.17
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.15
	env.glow_enabled = true
	env.glow_intensity = 0.55
	env.glow_bloom = 0.06
	env.glow_hdr_threshold = 1.1
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SOFTLIGHT
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.06
	env.adjustment_saturation = 1.08
	var w := WorldEnvironment.new()
	w.environment = env
	add_child(w)
	set_quality(quality)

func set_quality(q: int) -> void:
	quality = q
	env.ssao_enabled = q >= 1
	env.ssao_radius = 0.35
	env.ssao_intensity = 2.2
	env.ssil_enabled = q >= 2
	env.ssil_radius = 1.2
	env.ssil_intensity = 0.8
	Puppet.set_fur([0, 5, 10][q], get_tree())
	env.volumetric_fog_enabled = q >= 1
	env.volumetric_fog_density = 0.022
	env.volumetric_fog_albedo = Color(0.9, 0.85, 0.8)
	env.volumetric_fog_length = 8.0
	env.volumetric_fog_ambient_inject = 0.0
	env.volumetric_fog_anisotropy = 0.35
	if is_inside_tree():
		get_viewport().msaa_3d = [Viewport.MSAA_DISABLED, Viewport.MSAA_2X, Viewport.MSAA_4X][q]
		get_viewport().scaling_3d_scale = [0.67, 1.0, 1.0][q]

func _shell() -> void:
	floor_mat = Build.surface(0, Color(0.20, 0.105, 0.05), Color(0.075, 0.035, 0.02), 0.62)
	floor_mat.set_shader_parameter("traps", [Vector4(99, 99, 1, 0), Vector4(99, 99, 1, 0), Vector4(99, 99, 1, 0), Vector4(99, 99, 1, 0), Vector4(99, 99, 1, 0), Vector4(99, 99, 1, 0)])
	floor_mat.set_shader_parameter("trap_open", PackedFloat32Array([0, 0, 0, 0, 0, 0]))
	var pl := PlaneMesh.new()
	pl.size = Vector2(7.2, 7.2)
	Build.node(self, pl, floor_mat)
	var brick := Build.surface(1, Color(0.30, 0.10, 0.06), Color(0.15, 0.055, 0.04))
	var plaster := Build.surface(2, Color(0.075, 0.12, 0.10), Color(0.13, 0.055, 0.028))
	Build.box(self, Vector3(7.2, 3.2, 0.2), brick, Vector3(0, 1.6, -3.5))
	Build.box(self, Vector3(0.2, 3.2, 7.2), brick, Vector3(-3.5, 1.6, 0))
	Build.box(self, Vector3(0.2, 3.2, 7.2), plaster, Vector3(3.5, 1.6, 0))
	Build.box(self, Vector3(7.2, 3.2, 0.2), plaster, Vector3(0, 1.6, 3.5))
	Build.box(self, Vector3(7.2, 0.1, 7.2), Build.mat(Color(0.03, 0.024, 0.02), 0.95), Vector3(0, 3.2, 0))
	for i in 5:
		Build.box(self, Vector3(0.16, 0.20, 7.0), dark_wood, Vector3(-2.8 + i * 1.4, 3.06, 0))
	# Pipes along the brick
	var iron := Build.mat(Color(0.10, 0.075, 0.06), 0.5, 0.8)
	Build.tube(self, Vector3(-3.32, 2.72, -3.4), Vector3(-3.32, 2.72, 3.4), 0.045, iron)
	Build.tube(self, Vector3(-3.30, 2.58, -3.4), Vector3(-3.30, 2.58, 3.4), 0.025, iron)
	Build.tube(self, Vector3(-3.31, 0, 1.9), Vector3(-3.31, 2.72, 1.9), 0.04, iron)

func _table() -> void:
	var felt := ShaderMaterial.new()
	felt.shader = load("res://shaders/felt.gdshader")
	felt.set_shader_parameter("print_tex", load("res://assets/prints/felt.png"))
	var y := TABLE_Y
	var r := TABLE_R
	var l := TABLE_L
	Build.node(self, Build.lathe(Build.pts([r - 0.07, 0, 0, 0]), 96, l), felt, Vector3(0, y, 0))
	# Wood trim, then the padded rail
	Build.node(self, Build.lathe(Build.pts([r - 0.115, 0.001, r - 0.11, 0.005, r - 0.078, 0.005, r - 0.07, 0.0]), 96, l), brass, Vector3(0, y, 0))
	var rail := []
	for k in 15:
		var a := PI - PI * 1.25 * k / 14.0
		rail.append_array([r - 0.015 + cos(a) * 0.062, 0.010 + sin(a) * 0.036])
	rail.reverse()
	var pr := []
	for i in range(0, rail.size(), 2):
		pr.append_array([rail[i + 1], rail[i]])
	Build.node(self, Build.lathe(Build.pts(pr), 96, l), leather, Vector3(0, y, 0))
	Build.node(self, Build.lathe(Build.pts([0.10, -0.12, r - 0.06, -0.11, r + 0.028, -0.085, r + 0.034, -0.03, r + 0.02, 0.0]), 96, l), dark_wood, Vector3(0, y, 0))
	# Two turned columns on one long foot
	for x in [-0.62, 0.62]:
		Build.node(self, Build.lathe(Build.pts([0.36, 0.03, 0.33, 0.055, 0.20, 0.09, 0.13, 0.16, 0.09, 0.26, 0.12, 0.38, 0.14, 0.46, 0.11, 0.54, 0.14, 0.60, 0.26, 0.65]), 48), dark_wood, Vector3(x, 0, 0))
	Build.node(self, Build.lathe(Build.pts([0.40, 0, 0.40, 0.03, 0.36, 0.045, 0.001, 0.045]), 64, 0.62), dark_wood)
	# Brass studs under the rail
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	var s := SphereMesh.new()
	s.radius = 0.0065
	s.height = 0.013
	s.radial_segments = 10
	s.rings = 5
	mm.mesh = s
	mm.instance_count = 132
	var round_ := TAU * (r + 0.036)
	var way := round_ + 4 * l
	for i in 132:
		# Walk along the edge at an even pace.
		var u := way * i / 132
		var p: Vector2
		if u < 2 * l: p = Vector2(-l + u, r + 0.036)
		elif u < 2 * l + round_ / 2: p = Vector2(l, 0) + Vector2(0, r + 0.036).rotated(-(u - 2 * l) / (r + 0.036))
		elif u < 4 * l + round_ / 2: p = Vector2(l - (u - 2 * l - round_ / 2), -r - 0.036)
		else: p = Vector2(-l, 0) + Vector2(0, -r - 0.036).rotated(-(u - 4 * l - round_ / 2) / (r + 0.036))
		mm.set_instance_transform(i, Transform3D(Basis(), Vector3(p.x, y - 0.028, p.y)))
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = brass
	add_child(mi)

func _lamp() -> void:
	add_child(shade)
	shade.position = Vector3(0, 3.1, 0)
	var enamel := Build.mat(Color(0.03, 0.10, 0.07), 0.25)
	enamel.cull_mode = BaseMaterial3D.CULL_BACK
	var y := -1.12
	for x in [-0.30, 0.30]: Build.tube(shade, Vector3(x, 0, 0), Vector3(x, y + 0.18, 0), 0.006, Build.mat(Color(0.02, 0.02, 0.02)))
	Build.node(shade, Build.lathe(Build.pts([0.33, 0.0, 0.325, 0.012, 0.20, 0.085, 0.075, 0.125, 0.055, 0.17, 0.028, 0.185, 0.001, 0.19]), 64, 0.30), enamel, Vector3(0, y, 0))
	bulb = Build.glow(Color(1.0, 0.72, 0.40), 2.6)
	Build.node(shade, Build.lathe(Build.pts([0.001, 0.115, 0.07, 0.112, 0.195, 0.075, 0.322, 0.004, 0.33, 0.0]), 64, 0.30), bulb, Vector3(0, y, 0))
	Build.node(shade, Build.lathe(Build.pts([0.326, -0.004, 0.336, -0.002, 0.337, 0.008, 0.328, 0.012]), 64, 0.30), brass, Vector3(0, y, 0))
	lamp = SpotLight3D.new()
	lamp.position = Vector3(0, y - 0.02, 0)
	lamp.rotation_degrees.x = -90
	lamp.light_color = Color(1.0, 0.76, 0.49)
	lamp.light_energy = 6.2
	lamp.light_size = 0.10
	lamp.spot_range = 5.0
	lamp.spot_angle = 64
	lamp.spot_angle_attenuation = 0.55
	lamp.spot_attenuation = 0.9
	lamp.shadow_enabled = true
	lamp.shadow_bias = 0.02
	lamp.shadow_blur = 1.6
	lamp.light_volumetric_fog_energy = 1.3
	shade.add_child(lamp)
	# Light thrown back up by the table, so faces under the shade stay readable.
	var bounce := OmniLight3D.new()
	bounce.position = Vector3(0, 1.02, 0)
	bounce.light_color = Color(1.0, 0.70, 0.46)
	bounce.light_energy = 0.75
	bounce.omni_range = 2.6
	bounce.omni_attenuation = 1.1
	bounce.light_specular = 0.25
	bounce.light_volumetric_fog_energy = 0.0
	add_child(bounce)

func _light(pos: Vector3, c: Color, e: float, r: float, fog := 0.6) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = c
	l.light_energy = e
	l.omni_range = r
	l.light_volumetric_fog_energy = fog
	add_child(l)
	return l

const BOTTLES := [
	[0.001, 0, 0.036, 0, 0.038, 0.006, 0.038, 0.15, 0.030, 0.18, 0.013, 0.205, 0.012, 0.27, 0.015, 0.272, 0.015, 0.285, 0.001, 0.287],
	[0.001, 0, 0.046, 0, 0.049, 0.01, 0.050, 0.11, 0.040, 0.15, 0.015, 0.175, 0.013, 0.22, 0.017, 0.222, 0.017, 0.245, 0.001, 0.247],
	[0.001, 0, 0.032, 0, 0.034, 0.008, 0.034, 0.19, 0.024, 0.23, 0.012, 0.26, 0.011, 0.32, 0.014, 0.322, 0.014, 0.335, 0.001, 0.337],
	[0.001, 0, 0.040, 0, 0.050, 0.04, 0.052, 0.08, 0.040, 0.13, 0.016, 0.16, 0.014, 0.20, 0.024, 0.205, 0.024, 0.235, 0.001, 0.24]]

func _back_bar() -> void:
	var z := -3.18
	Build.box(self, Vector3(4.3, 0.06, 0.36), dark_wood, Vector3(0, 0.98, z))
	Build.box(self, Vector3(4.3, 0.96, 0.32), dark_wood, Vector3(0, 0.48, z))
	for x in [-2.12, -0.72, 0.72, 2.12]:
		Build.box(self, Vector3(0.10, 1.10, 0.28), dark_wood, Vector3(x, 1.52, z))
	Build.box(self, Vector3(4.46, 0.10, 0.36), dark_wood, Vector3(0, 2.10, z))
	Build.box(self, Vector3(4.56, 0.05, 0.40), brass, Vector3(0, 2.16, z))
	var strip := Build.glow(Color(1.0, 0.50, 0.16), 2.2)
	var panel := Build.glow(Color(1.0, 0.42, 0.12), 0.07)
	Build.box(self, Vector3(4.2, 1.06, 0.01), panel, Vector3(0, 1.52, z - 0.14))
	var rng := RandomNumberGenerator.new()
	rng.seed = 21
	var tints := [Color(0.55, 0.20, 0.03), Color(0.06, 0.26, 0.10), Color(0.62, 0.42, 0.12), Color(0.35, 0.05, 0.05), Color(0.12, 0.22, 0.36), Color(0.55, 0.50, 0.40), Color(0.28, 0.10, 0.03)]
	var meshes := []
	for b in BOTTLES: meshes.append(Build.lathe(Build.pts(b), 20))
	var mats := []
	for c in tints:
		var m := Build.mat(c * 0.35, 0.06)
		m.metallic_specular = 0.9
		m.emission_enabled = true
		m.emission = c
		m.emission_energy_multiplier = 0.30
		m.rim_enabled = true
		m.rim = 1.0
		mats.append(m)
	var label := [Build.mat(Color(0.55, 0.48, 0.34), 0.9), Build.mat(Color(0.07, 0.06, 0.055), 0.9), Build.mat(Color(0.35, 0.06, 0.05), 0.9)]
	var places := {}
	for row in 2:
		var y := 1.02 + row * 0.54
		if row > 0: Build.box(self, Vector3(4.2, 0.025, 0.24), dark_wood, Vector3(0, y - 0.013, z))
		Build.box(self, Vector3(4.1, 0.012, 0.012), strip, Vector3(0, y + 0.006, z - 0.11))
		var x := -2.0
		while x < 2.0:
			if absf(absf(x) - 0.72) > 0.10 and rng.randf() > 0.07:
				var k := rng.randi_range(0, 3)
				var key := Vector2i(k, rng.randi_range(0, mats.size() - 1))
				if not places.has(key): places[key] = []
				places[key].append(Transform3D(Basis.from_scale(Vector3.ONE * rng.randf_range(0.95, 1.2)), Vector3(x, y, z + rng.randf_range(-0.03, 0.05))))
				if rng.randf() < 0.65:
					var r: float = [0.0388, 0.0505, 0.0348, 0.053][k] * 1.12
					var c := CylinderMesh.new()
					c.top_radius = r; c.bottom_radius = r; c.height = 0.06; c.radial_segments = 20; c.cap_top = false; c.cap_bottom = false
					Build.node(self, c, label[rng.randi_range(0, 2)], places[key][-1].origin + Vector3(0, 0.075, 0))
			x += rng.randf_range(0.098, 0.135)
	for key in places:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = meshes[key.x]
		mm.instance_count = places[key].size()
		for i in places[key].size(): mm.set_instance_transform(i, places[key][i])
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.material_override = mats[key.y]
		add_child(mi)
	_light(Vector3(-1.2, 1.35, -2.75), Color(1.0, 0.50, 0.18), 0.8, 2.2, 0.15)
	_light(Vector3(1.2, 1.35, -2.75), Color(1.0, 0.50, 0.18), 0.8, 2.2, 0.15)
	# The counter in front, with a foot rail and stools
	Build.box(self, Vector3(4.6, 0.07, 0.52), dark_wood, Vector3(0, 1.08, -2.38))
	Build.box(self, Vector3(4.4, 1.04, 0.34), dark_wood, Vector3(0, 0.52, -2.42))
	for i in 8:
		Build.box(self, Vector3(0.44, 0.66, 0.02), leather, Vector3(-1.92 + i * 0.548, 0.60, -2.245))
	Build.tube(self, Vector3(-2.25, 0.20, -2.12), Vector3(2.25, 0.20, -2.12), 0.018, brass)
	for x in [-1.75, -0.95, 0.95, 1.75]:
		var st := Node3D.new()
		st.position = Vector3(x, 0, -1.93)
		add_child(st)
		Build.node(st, Build.lathe(Build.pts([0.001, 0, 0.16, 0, 0.16, 0.015, 0.03, 0.035, 0.022, 0.05, 0.022, 0.66, 0.05, 0.70]), 24), brass)
		Build.node(st, Build.lathe(Build.pts([0.05, 0.70, 0.165, 0.70, 0.18, 0.72, 0.18, 0.75, 0.15, 0.775, 0.001, 0.78]), 32), leather)
	# Neon
	var tm := TextMesh.new()
	tm.font = load("res://assets/fonts/Monoton-Regular.ttf")
	tm.text = "NO HOUSE"
	tm.font_size = 64
	tm.pixel_size = 0.0066
	tm.depth = 0.012
	neon_mat = Build.glow(Color(1.0, 0.10, 0.09), 3.6)
	Build.node(self, tm, neon_mat, Vector3(0, 2.56, -3.36))
	neon_light = _light(Vector3(0, 2.5, -3.0), Color(1.0, 0.13, 0.10), 2.6, 3.8, 0.9)

func _dressing() -> void:
	# A basement window: street light and rain, high on the left wall
	var q := QuadMesh.new()
	q.size = Vector2(1.5, 0.52)
	var wm := ShaderMaterial.new()
	wm.shader = load("res://shaders/window.gdshader")
	Build.node(self, q, wm, Vector3(-3.385, 2.12, -0.7), Vector3(0, 90, 0))
	var frame := Build.mat(Color(0.035, 0.03, 0.028), 0.7)
	for z in [-0.75, -0.25, 0.25, 0.75]: Build.box(self, Vector3(0.05, 0.60, 0.04), frame, Vector3(-3.37, 2.12, -0.7 + z))
	for y in [-0.28, 0.28]: Build.box(self, Vector3(0.06, 0.05, 1.56), frame, Vector3(-3.37, 2.12 + y, -0.7))
	var moon := SpotLight3D.new()
	moon.position = Vector3(-3.3, 2.35, -0.8)
	add_child(moon)
	moon.look_at(Vector3(-0.2, 0.5, 0.1))
	moon.light_color = Color(0.40, 0.58, 1.0)
	moon.light_energy = 3.2
	moon.spot_range = 5.5
	moon.spot_angle = 30
	moon.light_volumetric_fog_energy = 1.6
	# Jukebox against the right wall
	var j := Node3D.new()
	j.position = Vector3(3.12, 0, -1.15)
	j.rotation_degrees.y = -90
	add_child(j)
	Build.box(j, Vector3(0.84, 1.0, 0.46), dark_wood, Vector3(0, 0.5, 0))
	var arch := CylinderMesh.new()
	arch.top_radius = 0.42; arch.bottom_radius = 0.42; arch.height = 0.46
	Build.node(j, arch, dark_wood, Vector3(0, 1.0, 0), Vector3(90, 0, 0))
	for k in 3:
		var t := TorusMesh.new()
		var r: float = [0.375, 0.335, 0.298][k]
		t.inner_radius = r - 0.011
		t.outer_radius = r + 0.011
		var g := Build.glow([Color(1, 0.45, 0.08), Color(0.1, 0.8, 0.65), Color(1, 0.16, 0.22)][k], 2.2)
		Build.node(j, t, g, Vector3(0, 1.0, 0.235), Vector3(90, 0, 0))
		for sx in [-1, 1]:
			Build.tube(j, Vector3(sx * r, 0.22, 0.235), Vector3(sx * r, 1.0, 0.235), 0.011, g)
	Build.box(j, Vector3(0.54, 0.52, 0.03), Build.glow(Color(1.0, 0.62, 0.25), 0.35), Vector3(0, 0.98, 0.225))
	Build.box(j, Vector3(0.52, 0.40, 0.03), brass, Vector3(0, 0.42, 0.225))
	for k in 9: Build.box(j, Vector3(0.02, 0.36, 0.02), Build.mat(Color(0.03, 0.02, 0.02)), Vector3(-0.22 + k * 0.055, 0.42, 0.24))
	_light(Vector3(2.72, 1.05, -1.15), Color(1.0, 0.45, 0.18), 1.1, 2.6, 0.3)
	# House regulars, framed
	var frames := [["Kc", Vector3(-3.37, 1.75, -2.3), 90], ["Qh", Vector3(-3.37, 1.62, 1.1), 90], ["Kh", Vector3(3.38, 1.75, 0.55), -90], ["Js", Vector3(3.38, 1.70, 1.25), -90], ["Qs", Vector3(3.38, 1.72, -2.35), -90]]
	for f in frames:
		var n := Node3D.new()
		n.position = f[1]
		n.rotation_degrees = Vector3(0, f[2], randf_range(-2, 2))
		add_child(n)
		Build.box(n, Vector3(0.44, 0.60, 0.03), brass if f[0] == "Kc" else dark_wood)
		var pic := QuadMesh.new()
		pic.size = Vector2(0.38, 0.532)
		var pm := StandardMaterial3D.new()
		pm.albedo_texture = load("res://assets/cards/%s.png" % f[0])
		pm.albedo_color = Color(0.8, 0.75, 0.68)
		pm.roughness = 0.35
		Build.node(n, pic, pm, Vector3(0, 0, 0.017))
	_light(Vector3(2.7, 2.3, 0.9), Color(1.0, 0.62, 0.34), 0.7, 2.0, 0.2)
	_light(Vector3(-2.7, 2.2, -2.3), Color(1.0, 0.62, 0.34), 0.5, 1.8, 0.2)
	# On the table: a forgotten whiskey
	var g := Build.glass(Color(0.85, 0.88, 0.9), 0.16)
	whiskey(self, Vector3(1.04, TABLE_Y + 0.001, 0.36), g)
	# Dust in the lamp cone
	var d := CPUParticles3D.new()
	d.amount = 60
	d.lifetime = 14
	d.preprocess = 14
	d.position = Vector3(0, 1.4, -0.25)
	d.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	d.emission_box_extents = Vector3(1.0, 0.42, 0.45)
	d.gravity = Vector3(0, -0.004, 0)
	d.initial_velocity_max = 0.02
	d.spread = 180
	var qm := QuadMesh.new()
	qm.size = Vector2(0.0024, 0.0024)
	var dm := StandardMaterial3D.new()
	dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	dm.albedo_color = Color(1, 0.85, 0.6, 0.35)
	dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	qm.material = dm
	d.mesh = qm
	add_child(d)

static func whiskey(parent: Node3D, at: Vector3, g: Material) -> Node3D:
	var n := Node3D.new()
	n.position = at
	parent.add_child(n)
	Build.node(n, Build.lathe(Build.pts([0.001, 0, 0.034, 0, 0.036, 0.004, 0.039, 0.085, 0.036, 0.085, 0.033, 0.014, 0.001, 0.013]), 32), g)
	var w := Build.glass(Color(0.75, 0.32, 0.05), 0.82)
	Build.node(n, Build.lathe(Build.pts([0.001, 0.0135, 0.0325, 0.0135, 0.0345, 0.040, 0.001, 0.040]), 32), w)
	return n

## What each of the regulars drinks. Stands on its foot at the origin.
static func drink(kind: String) -> Node3D:
	var n := Node3D.new()
	var g := Build.glass(Color(0.85, 0.88, 0.9), 0.16)
	match kind:
		"bear":        # a pint, with a head on it
			Build.node(n, Build.lathe(Build.pts([0.001, 0, 0.034, 0, 0.036, 0.006, 0.040, 0.125, 0.037, 0.125, 0.033, 0.012, 0.001, 0.011]), 28), g)
			Build.node(n, Build.lathe(Build.pts([0.001, 0.012, 0.0325, 0.012, 0.0355, 0.098, 0.001, 0.098]), 28), Build.glass(Color(0.85, 0.48, 0.06), 0.88))
			Build.node(n, Build.lathe(Build.pts([0.001, 0.097, 0.036, 0.097, 0.0385, 0.118, 0.034, 0.131, 0.018, 0.136, 0.001, 0.135]), 28), Build.mat(Color(0.85, 0.80, 0.66), 0.9))
		"cat":         # milk
			Build.node(n, Build.lathe(Build.pts([0.001, 0, 0.028, 0, 0.030, 0.004, 0.034, 0.100, 0.031, 0.100, 0.027, 0.012, 0.001, 0.011]), 28), g)
			Build.node(n, Build.lathe(Build.pts([0.001, 0.012, 0.0265, 0.012, 0.0300, 0.078, 0.001, 0.078]), 28), Build.mat(Color(0.80, 0.78, 0.72), 0.35))
		"crow", "toad", "hare":     # something on a stem
			var bowl: Array = [0.030, 0.082, 0.038, 0.105, 0.033, 0.142] if kind == "crow" else [0.022, 0.088, 0.040, 0.108, 0.054, 0.124]
			Build.node(n, Build.lathe(Build.pts([0.001, 0, 0.032, 0, 0.031, 0.003, 0.004, 0.007, 0.0035, 0.070, 0.008, 0.074] + bowl), 28), g)
			var full: Array = [0.001, 0.076, 0.010, 0.077, 0.029, 0.084, 0.035, 0.104, 0.001, 0.104] if kind == "crow" else [0.001, 0.077, 0.010, 0.078, 0.022, 0.090, 0.043, 0.113, 0.001, 0.113]
			Build.node(n, Build.lathe(Build.pts(full), 28), Build.glass({crow = Color(0.22, 0.01, 0.03), toad = Color(0.62, 0.72, 0.30), hare = Color(0.90, 0.16, 0.24)}[kind], 0.9))
			if kind != "crow":
				var bob := SphereMesh.new()
				bob.radius = 0.009
				bob.height = 0.018
				Build.node(n, bob, Build.mat(Color(0.25, 0.34, 0.06) if kind == "toad" else Color(0.5, 0.01, 0.02), 0.25), Vector3(0.012, 0.115, 0.006))
		_: whiskey(n, Vector3.ZERO, g)
	return n

static func smoke(at: Vector3, size := 1.0) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.position = at
	p.amount = 26
	p.lifetime = 5.0
	p.preprocess = 5.0
	p.local_coords = false
	p.direction = Vector3.UP
	p.spread = 5
	p.gravity = Vector3(0.012, 0.018, 0.004)
	p.initial_velocity_min = 0.09
	p.initial_velocity_max = 0.13
	p.angle_max = 360
	p.angular_velocity_min = -20
	p.angular_velocity_max = 20
	var c := Curve.new()
	c.add_point(Vector2(0, 0.10)); c.add_point(Vector2(0.4, 0.45)); c.add_point(Vector2(1, 1))
	p.scale_amount_curve = c
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0, 0.08, 0.5, 1])
	g.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 0.96, 0.9, 0.16), Color(1, 0.96, 0.9, 0.055), Color(1, 1, 1, 0)])
	p.color_ramp = g
	var q := QuadMesh.new()
	q.size = Vector2(0.17, 0.17) * size
	var m := StandardMaterial3D.new()
	m.albedo_texture = load("res://assets/prints/puff.png")
	m.vertex_color_use_as_albedo = true
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(0.75, 0.66, 0.56)
	m.proximity_fade_enabled = true
	m.proximity_fade_distance = 0.08
	q.material = m
	p.mesh = q
	return p

# ---------------------------------------------------------------- seats

## Seat 0 is the camera, in the middle of a long side. The others sit across
## the table and round its ends, clockwise from the player's left.
## Returns (x, z, facing).
static func place(i: int, n: int) -> Vector3:
	if i == 0: return Vector3(0, SEAT_R, PI)
	var at: float = [[], [], [0.0], [-0.60, 0.60], [-9, 0.0, 9], [-9, -0.42, 0.42, 9], [-9, -0.68, 0.0, 0.68, 9]][n][i - 1]
	if absf(at) < 9: return Vector3(at, -SEAT_R, TAU)
	var a := PI - signf(at) * deg_to_rad(46)
	return Vector3(signf(at) * TABLE_L + sin(a) * SEAT_R, cos(a) * SEAT_R, a + PI)

func setup_seats(n: int, skip_chair := -1) -> void:
	for s in seats.values(): s.root.queue_free()
	seats.clear()
	var tr := []
	for i in 6:
		if i >= n:
			tr.append(Vector4(99, 99, 1, 0))
			continue
		var a := place(i, n)
		var root := Node3D.new()
		root.position = Vector3(a.x, 0, a.y)
		root.rotation.y = a.z
		add_child(root)
		var drop := Node3D.new()
		root.add_child(drop)
		if i != skip_chair: _chair(drop)
		var doors := []
		for s in [-1, 1]:
			var hinge := Node3D.new()
			hinge.position = Vector3(s * 0.44, -0.012, 0)
			root.add_child(hinge)
			Build.box(hinge, Vector3(0.44, 0.02, 0.88), dark_wood, Vector3(-s * 0.22, 0, 0))
			hinge.visible = false
			doors.append(hinge)
		seats[i] = {root = root, drop = drop, doors = doors}
		tr.append(Vector4(root.position.x, root.position.z, cos(root.rotation.y), sin(root.rotation.y)))
	floor_mat.set_shader_parameter("traps", tr)
	floor_mat.set_shader_parameter("trap_open", PackedFloat32Array([0, 0, 0, 0, 0, 0]))

func _chair(p: Node3D) -> void:
	Build.node(p, Build.lathe(Build.pts([0.001, 0.40, 0.21, 0.40, 0.225, 0.42, 0.225, 0.45, 0.19, 0.475, 0.001, 0.48]), 32), leather)
	for x in [-0.17, 0.17]:
		Build.tube(p, Vector3(x * 1.12, 0, 0.17), Vector3(x, 0.42, 0.14), 0.018, dark_wood)
		Build.tube(p, Vector3(x * 1.15, 0, -0.22), Vector3(x, 0.42, -0.16), 0.018, dark_wood)
		Build.tube(p, Vector3(x, 0.42, -0.16), Vector3(x * 1.12, 1.06, -0.26), 0.018, dark_wood)
	for i in 5:
		var x := -0.12 + i * 0.06
		Build.tube(p, Vector3(x, 0.46, -0.17), Vector3(x * 1.2, 1.02, -0.26), 0.009, dark_wood)
	Build.box(p, Vector3(0.46, 0.09, 0.03), dark_wood, Vector3(0, 1.06, -0.265), Vector3(-9, 0, 0))

## The floor opens, the chair and whoever is in it leave.
func open_trap(i: int) -> void:
	var s = seats[i]
	var op: PackedFloat32Array = floor_mat.get_shader_parameter("trap_open")
	op[i] = 1.0
	floor_mat.set_shader_parameter("trap_open", op)
	var t := create_tween().set_parallel()
	for k in 2:
		s.doors[k].visible = true
		s.doors[k].rotation.z = 0.0
		t.tween_property(s.doors[k], "rotation:z", (1 if k == 0 else -1) * -1.62, 0.22).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	t.tween_property(s.drop, "position:y", -3.4, 0.85).set_delay(0.30).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	t.tween_property(s.drop, "rotation:x", -0.5, 0.85).set_delay(0.35)
	await t.finished
	s.drop.visible = false
	await get_tree().create_timer(0.7).timeout
	var u := create_tween().set_parallel()
	for k in 2:
		u.tween_property(s.doors[k], "rotation:z", 0.0, 0.30).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_BACK)

func flicker(amount := 1.0) -> void:
	_flicker = maxf(_flicker, amount)

func _process(dt: float) -> void:
	_t += dt
	bump = maxf(0.0, bump - dt * 0.35)
	shade.rotation = Vector3(sin(_t * 0.83) * 0.012 + sin(_t * 4.2) * 0.07 * bump, 0, cos(_t * 0.71) * 0.014 + cos(_t * 3.9) * 0.05 * bump)
	_flicker = maxf(0.0, _flicker - dt * 0.9)
	var k := 1.0 - _flicker * (0.35 + 0.45 * float(sin(_t * 71.0) * sin(_t * 43.0) > 0.0)) + sin(_t * 9.0) * 0.006
	lamp.light_energy = 6.2 * k
	bulb.emission_energy_multiplier = 2.6 * k
	var buzz := 0.25 if fmod(_t, 13.0) > 12.6 and sin(_t * 90.0) > 0.0 else 1.0
	neon_mat.emission_energy_multiplier = 3.6 * buzz
	neon_light.light_energy = 2.6 * buzz
