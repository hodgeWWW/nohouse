extends SceneTree
## Turns the sculpting output (.nhm) into compressed Godot meshes with LODs.
## godot --headless --path client -s tools/convert.gd -- IN_DIR OUT_DIR

func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var n := 0
	for f in DirAccess.get_files_at(a[0]):
		if f.ends_with(".nhm"):
			convert_file(a[0].path_join(f), a[1].path_join(f.get_basename() + ".res"))
			n += 1
	print("converted ", n)
	quit()

func convert_file(src: String, dst: String) -> void:
	var b := FileAccess.get_file_as_bytes(src)
	assert(b.slice(0, 4).get_string_from_ascii() == "NHM1")
	var im := ImporterMesh.new()
	var o := 8
	for k in b.decode_u32(4):
		var l := b.decode_u32(o)
		var part := b.slice(o + 4, o + 4 + l).get_string_from_utf8()
		o += 4 + l
		var nv := b.decode_u32(o)
		var ni := b.decode_u32(o + 4)
		o += 8
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = b.slice(o, o + nv * 12).to_vector3_array(); o += nv * 12
		arr[Mesh.ARRAY_NORMAL] = b.slice(o, o + nv * 12).to_vector3_array(); o += nv * 12
		arr[Mesh.ARRAY_COLOR] = b.slice(o, o + nv * 16).to_color_array(); o += nv * 16
		arr[Mesh.ARRAY_TEX_UV] = b.slice(o, o + nv * 8).to_vector2_array(); o += nv * 8
		arr[Mesh.ARRAY_INDEX] = b.slice(o, o + ni * 4).to_int32_array(); o += ni * 4
		im.add_surface(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, null, part)
	im.generate_lods(25, 60, [])
	ResourceSaver.save(im.get_mesh(), dst, ResourceSaver.FLAG_COMPRESS)
