extends SceneTree
## Cuts the hairy parts out of every character mesh and thins them down, for
## the layers of fur. Run after convert.gd:
## godot --headless --path client -s tools/coats.gd

const DIR := "res://assets/chars"

func _init() -> void:
	for f in DirAccess.get_files_at(DIR):
		if f.ends_with(".fur.res"): DirAccess.remove_absolute(DIR.path_join(f))
	for f in DirAccess.get_files_at(DIR):
		# Reptiles and sleeves only cross "fur" where one material blends into another.
		if f.ends_with(".res") and not f.begins_with("croc") and not f.begins_with("toad") and ".fore" not in f and ".body" not in f: cut(DIR.path_join(f))
	quit()

func cut(path: String) -> void:
	var src: Array = load(path).surface_get_arrays(0)
	var im := ImporterMesh.new()
	im.add_surface(Mesh.PRIMITIVE_TRIANGLES, src, [], {}, null, "")
	im.generate_lods(120, 120, [])
	var uv: PackedVector2Array = src[Mesh.ARRAY_TEX_UV]
	var hairy := func(i: int) -> bool: return absf(uv[i].y - 0.5) < 0.09
	var budget := 3000 if ".hand" in path else 12000
	var best := PackedInt32Array()
	for l in range(-1, im.get_surface_lod_count(0)):
		var all: PackedInt32Array = src[Mesh.ARRAY_INDEX] if l < 0 else im.get_surface_lod_indices(0, l)
		var some := PackedInt32Array()
		for t in range(0, all.size(), 3):
			if hairy.call(all[t]) and hairy.call(all[t + 1]) and hairy.call(all[t + 2]): some.append_array([all[t], all[t + 1], all[t + 2]])
		best = some
		if some.size() / 3 <= budget: break
	if best.size() < 300: return
	if best.size() / 3 > budget * 2: best = lump(best, src[Mesh.ARRAY_VERTEX], 0.005)
	var names := {}
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var c := PackedColorArray()
	var u := PackedVector2Array()
	var idx := PackedInt32Array()
	for i in best:
		if not names.has(i):
			names[i] = v.size()
			v.append(src[Mesh.ARRAY_VERTEX][i])
			n.append(src[Mesh.ARRAY_NORMAL][i])
			c.append(src[Mesh.ARRAY_COLOR][i])
			u.append(uv[i])
		idx.append(names[i])
	out[Mesh.ARRAY_VERTEX] = v
	out[Mesh.ARRAY_NORMAL] = n
	out[Mesh.ARRAY_COLOR] = c
	out[Mesh.ARRAY_TEX_UV] = u
	out[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, out)
	ResourceSaver.save(m, path.get_basename() + ".fur.res", ResourceSaver.FLAG_COMPRESS)
	print(path.get_file(), " ", src[Mesh.ARRAY_INDEX].size() / 3, " -> ", best.size() / 3)

## For what the simplifier cannot thin: one corner stands in for all others in
## the same small cube.
func lump(tris: PackedInt32Array, v: PackedVector3Array, size: float) -> PackedInt32Array:
	var first := {}
	var out := PackedInt32Array()
	for t in range(0, tris.size(), 3):
		var k := []
		for j in 3:
			var i := tris[t + j]
			var cube := Vector3i((v[i] / size).floor())
			if not first.has(cube): first[cube] = i
			k.append(first[cube])
		if k[0] != k[1] and k[1] != k[2] and k[0] != k[2]: out.append_array(k)
	return out
