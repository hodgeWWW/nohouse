extends Node3D
## Head shots on a transparent background, used to print the court cards and menu.
func _ready() -> void:
	RenderingServer.render_loop_enabled = false
	var out := OS.get_cmdline_user_args()[0]
	get_viewport().transparent_bg = true
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_CLEAR_COLOR
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color.WHITE
	env.environment.ambient_light_energy = 0.45
	add_child(env)
	var s := DirectionalLight3D.new()
	s.rotation_degrees = Vector3(-38, 42, 0)
	s.light_energy = 1.7
	s.shadow_enabled = true
	add_child(s)
	var c := Camera3D.new()
	c.projection = Camera3D.PROJECTION_ORTHOGONAL
	c.size = 0.98
	c.position = Vector3(0, 1.36, 3)
	add_child(c)
	for n in ["croc", "crow", "hare", "bear", "toad", "cat"]:
		var p := Puppet.new(n)
		add_child(p)
		p.look_at_point = Vector3(-1.6, 1.45, 2.4)
		p.hand_pos = [Vector3(0.3, 0.6, 0.2), Vector3(-0.3, 0.6, 0.2)]
		for k in 60: await get_tree().process_frame
		p._blink = 3.0
		RenderingServer.render_loop_enabled = true
		for k in 3: await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(out.path_join(n + ".png"))
		RenderingServer.render_loop_enabled = false
		p.free()
	get_tree().quit()
