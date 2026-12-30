extends Node3D
## Everybody gestures at once. Args: OUT WHAT...  Pictures taken at a few moments each.
func _ready() -> void:
	RenderingServer.render_loop_enabled = false    # drawn only for pictures; needs --fixed-fps
	var a := OS.get_cmdline_user_args()
	var room := Room.new()
	add_child(room); room.set_quality(0)
	var cam := Camera3D.new(); add_child(cam); cam.current = true; cam.fov = 62
	add_child(Audio.new())
	var t := Table.new(); add_child(t)
	t.setup(room, ["cat", "croc", "hare", "crow", "bear", "toad"], cam)
	t.people[0].head.visible = true
	t.people[0].body.get_child(0).visible = true
	Table.tempo = 1.7
	cam.position = Vector3(0, 1.62, 1.0)
	cam.look_at(Vector3(0, 0.98, -0.6))
	for i in 6: t.stacks[i].set_amount(1000)
	for w in a.slice(1):
		for i in range(6): t.gesture(i, w)
		var f := 0
		var k := 0
		for at in [35, 62, 90, 125]:
			while f < at:
				await get_tree().process_frame
				f += 1
			RenderingServer.render_loop_enabled = true
			for j in 3: await RenderingServer.frame_post_draw; f += 1
			get_viewport().get_texture().get_image().save_jpg("%s_%s%d.jpg" % [a[0], w, k], 0.9)
			RenderingServer.render_loop_enabled = false
			k += 1
		for j in 150: await get_tree().process_frame
	get_tree().quit()
