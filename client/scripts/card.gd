class_name Card extends Node3D
## A playing card lying in the XZ plane. Face up when `up` is true.

const SIZE := Vector2(0.075, 0.105)
static var _mats := {}
static var _mesh: PlaneMesh
var code := ""
var face := MeshInstance3D.new()
var spin := Node3D.new()

static func mat(tex: String) -> StandardMaterial3D:
	if not _mats.has(tex):
		var m := StandardMaterial3D.new()
		m.albedo_texture = load("res://assets/cards/%s.png" % tex)
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		m.alpha_scissor_threshold = 0.5
		m.albedo_color = Color(0.50, 0.485, 0.46)
		m.roughness = 0.55
		m.metallic_specular = 0.25
		_mats[tex] = m
	return _mats[tex]

func _init() -> void:
	if _mesh == null:
		_mesh = PlaneMesh.new()
		_mesh.size = SIZE
	add_child(spin)
	face.mesh = _mesh
	face.position.y = 0.0004
	spin.add_child(face)
	var back := MeshInstance3D.new()
	back.mesh = _mesh
	back.material_override = mat("back")
	back.rotation.z = PI
	back.position.y = -0.0004
	spin.add_child(back)
	spin.rotation.z = PI
	set_code("")

func set_code(c: String) -> void:
	code = c
	# An unknown card has no face at all. There is nothing here to peek at.
	face.visible = c != ""
	if c != "": face.material_override = mat(c)

func flip(d := 0.32) -> void:
	var t := create_tween()
	t.tween_property(spin, "position:y", 0.05 / scale.x, d * 0.5).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	t.parallel().tween_property(spin, "rotation:z", 0.0, d).set_trans(Tween.TRANS_SINE)
	t.tween_property(spin, "position:y", 0.0, d * 0.4).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)

## Cards in your own hand catch a little extra light so they are always readable.
func lit() -> void:
	var m: StandardMaterial3D = mat(code).duplicate()
	m.emission_enabled = true
	m.emission_texture = m.albedo_texture
	m.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
	m.emission = Color(0.42, 0.40, 0.38)
	face.material_override = m

func tint(c: Color) -> void:
	if code == "": return
	var m: StandardMaterial3D = mat(code).duplicate()
	m.albedo_color = c
	face.material_override = m
