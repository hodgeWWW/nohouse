class_name Chips extends MultiMeshInstance3D
## A pile of chips worth an exact amount.

const H := 0.0056
const KINDS := [[1, Color(0.62, 0.58, 0.50)], [5, Color(0.42, 0.035, 0.035)], [25, Color(0.03, 0.20, 0.09)], [100, Color(0.022, 0.022, 0.028)], [500, Color(0.17, 0.04, 0.26)], [2500, Color(0.50, 0.30, 0.05)]]
static var _mesh: ArrayMesh
static var _mat: ShaderMaterial
var amount := 0
var _seed := randi()

func _init() -> void:
	if _mesh == null:
		_mesh = Build.lathe(Build.pts([0.001, 0, 0.020, 0, 0.0215, 0.0010, 0.0215, 0.0045, 0.020, 0.0055, 0.001, 0.0055]), 28)
		_mat = ShaderMaterial.new()
		_mat.shader = load("res://shaders/chip.gdshader")
	material_override = _mat

func set_amount(v: int) -> void:
	if v == amount and multimesh: return
	amount = v
	var rng := RandomNumberGenerator.new()
	rng.seed = _seed
	var piles := []
	var rest := v
	for i in KINDS.size():
		var d: int = KINDS[i][0]
		if i == KINDS.size() - 1:
			piles.append([rest / d, KINDS[i][1]])
			break
		var ratio: int = KINDS[i + 1][0] / d
		var c := (rest / d) % ratio
		# Keep some small change in front of you, like a person would.
		if d > 1 and rest - c * d >= ratio * d * 2: c += ratio
		rest -= c * d
		piles.append([c, KINDS[i][1]])
	var cols := []
	for p in piles:
		var n: int = p[0]
		while n > 0:
			cols.append([mini(n, 10), p[1]])
			n -= 10
	cols.reverse()
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = _mesh
	var total := 0
	for c in cols: total += c[0]
	mm.instance_count = total
	var k := 0
	for i in cols.size():
		# Hexagonal packing, spiralling out from the first column.
		var spot: Vector2 = [Vector2(0, 0), Vector2(1, 0), Vector2(0.5, 0.87), Vector2(-0.5, 0.87), Vector2(-1, 0), Vector2(1.5, 0.87), Vector2(-1.5, 0.87), Vector2(0, 1.74), Vector2(1, 1.74), Vector2(-1, 1.74)][i % 10] * 0.046
		for j in cols[i][0]:
			var t := Transform3D(Basis(Vector3.UP, rng.randf() * TAU), Vector3(spot.x + rng.randfn(0, 0.0007), j * H, spot.y + rng.randfn(0, 0.0007)))
			mm.set_instance_transform(k, t)
			mm.set_instance_color(k, cols[i][1])
			k += 1
	multimesh = mm

func top() -> float:
	return H * 10
