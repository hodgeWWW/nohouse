class_name Ashtray extends Node3D
## The clock of the bar: when it is your turn, your cigarette starts to burn.
## When it is gone, so is your turn.

const LONG := 0.105
const LAST := 10.0          # seconds of fuse at the end
static var _glass: Material
static var _paper: Material
static var _tan: Material
static var _grey: Material

var paper := MeshInstance3D.new()
var ash := MeshInstance3D.new()
var ember := MeshInstance3D.new()
var glow := OmniLight3D.new()
var smoke: CPUParticles3D
var sparks := CPUParticles3D.new()
var lying := Node3D.new()        # along +X, filter at the origin
var hiss := AudioStreamPlayer3D.new()
var left := -1.0                 # seconds, below 0 when nobody is waiting
var total := 45.0
var _hot: StandardMaterial3D
var _t := randf() * 9.0

func _init() -> void:
	if _glass == null:
		_glass = Build.mat(Color(0.05, 0.11, 0.09), 0.1)
		_paper = Build.mat(Color(0.80, 0.76, 0.69), 0.9)
		_tan = Build.mat(Color(0.62, 0.34, 0.12), 0.85)
		_grey = Build.mat(Color(0.30, 0.29, 0.28), 1.0)
	Build.node(self, Build.lathe(Build.pts([0.001, 0, 0.056, 0, 0.067, 0.011, 0.069, 0.028, 0.060, 0.029, 0.051, 0.011, 0.001, 0.009]), 32), _glass)
	Build.node(self, Build.lathe(Build.pts([0.045, 0.0095, 0.030, 0.0125, 0.001, 0.0135]), 20), _grey)
	add_child(lying)
	# Resting on the rim, the lit end over the middle.
	lying.position = Vector3(-0.086, 0.036, 0.028)
	lying.rotation_degrees = Vector3(0, 18, -7)
	var tip := MeshInstance3D.new()
	for m in [paper, ash, ember, tip]:
		var c := CylinderMesh.new()
		c.radial_segments = 14
		c.rings = 1
		c.top_radius = 0.0052
		c.bottom_radius = 0.0052
		c.height = 1.0
		m.mesh = c
		m.rotation_degrees.z = -90
		lying.add_child(m)
	paper.material_override = _paper
	ash.material_override = _grey
	ash.mesh.top_radius = 0.0040
	tip.material_override = _tan
	tip.scale.y = 0.026
	tip.position.x = 0.013
	_hot = Build.glow(Color(1.0, 0.30, 0.06), 2.5)
	ember.material_override = _hot
	ember.scale.y = 0.004
	glow.light_color = Color(1.0, 0.36, 0.10)
	glow.omni_range = 0.35
	glow.light_energy = 0.0
	glow.light_volumetric_fog_energy = 0.0
	lying.add_child(glow)
	smoke = Room.smoke(Vector3.ZERO, 0.55)
	lying.add_child(smoke)
	sparks.amount = 40
	sparks.lifetime = 0.35
	sparks.emitting = false
	sparks.local_coords = false
	sparks.direction = Vector3.UP
	sparks.spread = 75
	sparks.initial_velocity_min = 0.15
	sparks.initial_velocity_max = 0.55
	sparks.gravity = Vector3(0, -1.6, 0)
	var q := QuadMesh.new()
	q.size = Vector2(0.004, 0.004)
	var sm := StandardMaterial3D.new()
	sm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	sm.albedo_color = Color(3.0, 1.7, 0.6)
	q.material = sm
	sparks.mesh = q
	lying.add_child(sparks)
	add_child(hiss)
	hiss.unit_size = 2.0
	hiss.stream = load("res://assets/sfx/fuse.ogg")
	_show(1.0)

## A fresh one, burning down in `secs`.
func light(secs: float) -> void:
	total = secs
	left = secs
	_show(1.0)

## The turn is over; whatever is left goes on smouldering.
func stub() -> void:
	if left < 0: return
	left = -1.0
	hiss.stop()
	sparks.emitting = false

func _show(k: float) -> void:
	var burnt := lerpf(0.027, LONG, k)
	var tail := minf(LONG - burnt, 0.016)
	paper.scale.y = maxf(0.0005, burnt - 0.026)
	paper.position.x = 0.026 + paper.scale.y / 2
	ember.position.x = burnt + 0.002
	ash.visible = tail > 0.001
	ash.scale.y = maxf(0.0005, tail)
	ash.position.x = burnt + 0.004 + tail / 2
	for n in [glow, smoke, sparks]: n.position = Vector3(burnt + 0.004, 0.006, 0)

func _process(dt: float) -> void:
	_t += dt
	if left < 0:
		_hot.emission_energy_multiplier = 1.6 + sin(_t * 1.7) * 0.7
		glow.light_energy = 0.0
		smoke.speed_scale = 1.0
		return
	left = maxf(0.0, left - dt)
	_show(left / total)
	var hurry := clampf(1.0 - left / LAST, 0.0, 1.0)
	_hot.emission_energy_multiplier = 4.0 + sin(_t * 9.0) * 1.5 + hurry * 8.0
	glow.light_energy = 0.25 + 0.08 * sin(_t * 13.0) + hurry * (0.8 + 0.4 * sin(_t * 47.0))
	smoke.speed_scale = 1.6 + hurry
	sparks.emitting = hurry > 0 and left > 0
	if hurry > 0 and left > 0 and not hiss.playing:
		hiss.volume_db = 1.0 + Audio.it.sfx_db
		hiss.play(LAST - left)
	if left == 0 and hiss.playing:
		hiss.stop()
		Audio.play("sizzle", global_position, 2)
