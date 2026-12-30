class_name Build
## Small mesh helpers, so furniture can be described in a few lines.

static func lathe(profile: PackedVector2Array, segs := 48, half := 0.0) -> ArrayMesh:
	## Spins (radius, height) points around Y. Corners sharper than ~35° stay crisp.
	## With `half` the round is pulled apart along X by that much each way: an oval.
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := profile.size()
	var turns := []           # [angle, x offset]
	for s in segs / 2 + 1: turns.append([TAU * s / segs, half])
	for s in range(segs / 2, segs + 1): turns.append([TAU * s / segs, -half])
	if half > 0: turns.append([TAU, half])
	else: turns.remove_at(segs / 2)
	for i in n - 1:
		var p := profile[i]
		var q := profile[i + 1]
		var d := (q - p).normalized()
		var nn := Vector2(d.y, -d.x)
		var n0 := nn
		var n1 := nn
		if i > 0:
			var e := (p - profile[i - 1]).normalized()
			if e.dot(d) > 0.8: n0 = (nn + Vector2(e.y, -e.x)).normalized()
		if i < n - 2:
			var e := (profile[i + 2] - q).normalized()
			if e.dot(d) > 0.8: n1 = (nn + Vector2(e.y, -e.x)).normalized()
		for s in turns.size() - 1:
			var t0: Array = turns[s]
			var t1: Array = turns[s + 1]
			if t0 == t1: continue
			var v := func(r: Vector2, a: float) -> Vector3: return Vector3(r.x * sin(a), r.y, r.x * cos(a))
			for c in [[p, t0, n0], [q, t0, n1], [q, t1, n1], [p, t0, n0], [q, t1, n1], [p, t1, n0]]:
				st.set_normal(v.call(c[2], c[1][0]).normalized())
				st.set_uv(Vector2(c[1][0] / TAU, float(i) / n))
				st.add_vertex(v.call(c[0], c[1][0]) + Vector3(c[1][1], 0, 0))
	st.index()
	return st.commit()

static func pts(a: Array) -> PackedVector2Array:
	var o := PackedVector2Array()
	for i in range(0, a.size(), 2):
		o.append(Vector2(a[i], a[i + 1]))
	return o

static func node(parent: Node, mesh: Mesh, mat: Material, pos := Vector3.ZERO, rot := Vector3.ZERO) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.material_override = mat
	m.position = pos
	m.rotation_degrees = rot
	parent.add_child(m)
	return m

static func box(parent: Node, size: Vector3, mat: Material, pos := Vector3.ZERO, rot := Vector3.ZERO) -> MeshInstance3D:
	var b := BoxMesh.new()
	b.size = size
	return node(parent, b, mat, pos, rot)

static func tube(parent: Node, a: Vector3, b: Vector3, r: float, mat: Material) -> MeshInstance3D:
	var c := CylinderMesh.new()
	c.top_radius = r
	c.bottom_radius = r
	c.height = a.distance_to(b)
	c.radial_segments = 16
	var m := node(parent, c, mat, (a + b) / 2)
	var y := (b - a).normalized()
	var x := y.cross(Vector3(0.3, 0.1, 0.9)).normalized()
	m.basis = Basis(x, y, x.cross(y))
	return m

static func mat(c: Color, rough := 0.6, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	m.metallic = metal
	return m

static func glow(c: Color, energy := 2.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c * 0.2
	m.emission_enabled = true
	m.emission = c
	m.emission_energy_multiplier = energy
	return m

static func surface(kind: int, a: Color, b: Color, gloss := 0.5) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/surface.gdshader")
	m.set_shader_parameter("kind", kind)
	m.set_shader_parameter("a", a)
	m.set_shader_parameter("b", b)
	m.set_shader_parameter("gloss", gloss)
	return m

static func glass(c: Color, alpha := 0.25) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(c, alpha)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.roughness = 0.04
	m.metallic_specular = 0.9
	m.rim_enabled = true
	m.rim = 0.6
	return m
