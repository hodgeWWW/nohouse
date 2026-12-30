extends SceneTree
func _init():
	var out := {}
	for f in DirAccess.get_files_at("res://assets/chars"):
		if not f.ends_with(".res"): continue
		var m: ArrayMesh = load("res://assets/chars/" + f)
		var a := m.surface_get_arrays(0)
		var fa := FileAccess.open("/tmp/chars/" + f.trim_suffix(".res") + ".bin", FileAccess.WRITE)
		var v: PackedVector3Array = a[0]; var n: PackedVector3Array = a[1]; var c: PackedColorArray = a[3]; var u: PackedVector2Array = a[4]; var ix: PackedInt32Array = a[12]
		fa.store_32(v.size()); fa.store_32(ix.size())
		fa.store_buffer(v.to_byte_array()); fa.store_buffer(n.to_byte_array()); fa.store_buffer(c.to_byte_array()); fa.store_buffer(u.to_byte_array()); fa.store_buffer(ix.to_byte_array())
		print(f, " ", m.get_surface_count(), " ", v.size(), " ", ix.size()/3, " ", m.get_aabb())
	quit()
