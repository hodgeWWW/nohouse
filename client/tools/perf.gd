extends Node3D
## Milliseconds per frame at each quality, six at the table. Only worth comparing with itself.
func _ready() -> void:
	var room := Room.new()
	add_child(room)
	var cam := Camera3D.new(); add_child(cam); cam.current = true; cam.fov = 59
	add_child(Audio.new())
	var t := Table.new(); add_child(t)
	t.setup(room, ["cat", "croc", "hare", "crow", "bear", "toad"], cam)
	cam.position = Vector3(0, 1.55, Room.SEAT_R + 0.02)
	cam.rotation_degrees = Vector3(-25.5, 0, 0)
	for q in 3:
		room.set_quality(q)
		for k in 3: await get_tree().process_frame
		var t0 := Time.get_ticks_msec()
		for k in 4: await get_tree().process_frame
		print("Q", q, " ", (Time.get_ticks_msec() - t0) / 4)
	get_tree().quit()
