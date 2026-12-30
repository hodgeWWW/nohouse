extends Node3D
## Close look at hands and cards. Args: OUT KIND...
func _ready() -> void:
	RenderingServer.render_loop_enabled = false
	var a := OS.get_cmdline_user_args()
	var room := Room.new()
	add_child(room); room.set_quality(int(OS.get_environment("Q")) if OS.has_environment("Q") else 1)
	var cam := Camera3D.new(); add_child(cam); cam.current = true; cam.fov = 59
	for k in a.slice(1):
		var t := Table.new(); add_child(t)
		t.setup(room, [k, "bear", "crow", "hare"] if k != "bear" else [k, "cat", "crow", "hare"], cam)
		cam.position = Vector3(0, 1.55, Room.SEAT_R + 0.02)
		cam.rotation_degrees = Vector3(-25.5, 0, 0)
		Table.tempo = 0.2
		await t.deal([0, 1, 2, 3])
		await t.pick_up(["As", "Kd"])
		for f in 40: await get_tree().process_frame
		RenderingServer.render_loop_enabled = true
		for f in 5: await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg(a[0] + "_" + k + ".jpg", 0.92)
		if OS.has_environment("CLOSE"):
			cam.fov = 24
			var j := 0
			for at in [t.holes[0][1].global_position]:
				j += 1
				cam.look_at(at)
				for f in 5: await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_jpg(a[0] + "_%s%d.jpg" % [k, j], 0.92)
			cam.fov = 59
		RenderingServer.render_loop_enabled = false
		t.free()
	get_tree().quit()
