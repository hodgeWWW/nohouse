extends Node3D
## Contact sheet of the characters. Not part of the game.
func _ready() -> void:
	RenderingServer.render_loop_enabled = false
	var out := OS.get_cmdline_user_args()[0]
	var only := OS.get_cmdline_user_args().slice(1)
	var names := ["croc", "crow", "hare", "bear", "toad", "cat"]
	if not only.is_empty(): names = Array(only)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.03, 0.028, 0.035)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.35, 0.4, 0.55)
	env.environment.ambient_light_energy = 0.35
	env.environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.environment.ssao_enabled = true
	add_child(env)
	for l in [[Vector3(0.3, 3.2, 1.6), Color(1, 0.78, 0.5), 9.0], [Vector3(-4, 2.4, -1.5), Color(0.4, 0.6, 1), 4.0], [Vector3(4, 2.4, -1.5), Color(1, 0.35, 0.3), 3.0]]:
		var s := SpotLight3D.new()
		s.position = l[0]; s.light_color = l[1]; s.light_energy = l[2]
		s.spot_range = 12; s.spot_angle = 60; s.shadow_enabled = true
		add_child(s)
		s.look_at(Vector3(0, 1.1, 0))
	var i := 0
	for n in names:
		var p := Puppet.new(n)
		p.position = Vector3((i - (names.size() - 1) / 2.0) * 0.78, 0, 0)
		add_child(p)
		p.look_at_point = Vector3(p.position.x * 0.4 + 0.3, 1.35, 2.5)
		if i % 2: p.grip(0, "hold")
		p.hand_pos = [Vector3(0.19, 0.95, 0.36), Vector3(-0.22, 0.80, 0.36)]
		p.hand_rot = [Vector3(180, 0, -10), Vector3(90, 180, 0)]
		i += 1
	var c := Camera3D.new()
	c.position = Vector3(0, 1.30, 3.3 if names.size() > 3 else 1.75)
	c.fov = 42 if names.size() > 3 else 34
	add_child(c)
	c.look_at(Vector3(0, 1.13 if names.size() > 3 else 1.17, 0))
	for k in 45: await get_tree().process_frame
	RenderingServer.render_loop_enabled = true
	for k in 4: await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out)
	get_tree().quit()
