extends Node3D
func _ready() -> void:
	RenderingServer.render_loop_enabled = false
	var a := OS.get_cmdline_user_args()
	var r := Room.new()
	add_child(r)
	var n := int(a[1]) if a.size() > 1 else 4
	r.setup_seats(n, 0)
	var kinds := ["cat", "croc", "hare", "bear", "toad", "crow"]
	for i in range(1, n):
		var p := Puppet.new(kinds[i])
		r.seats[i].drop.add_child(p)
		p.look_at_point = Vector3(0, 1.4, 1.1) if i % 2 else Vector3(0, 0.8, 0)
		if p.kind == "croc": p.smoke_at.add_child(Room.smoke(Vector3.ZERO, 0.7))
	var c := Camera3D.new()
	c.position = Vector3(0, 1.50, 1.12)
	c.fov = 60
	add_child(c)
	c.look_at(Vector3(0, 1.0, 0))
	for k in 40: await get_tree().process_frame
	RenderingServer.render_loop_enabled = true
	for k in 14: await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(a[0])
	get_tree().quit()
