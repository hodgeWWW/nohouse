class_name Audio extends Node
## Plays positional and flat sounds, plus the music and room loops.

static var it: Audio
var music := AudioStreamPlayer.new()
var room := AudioStreamPlayer.new()
var sfx_db := 0.0
var voice_db := 0.0
static var _lines := {}
var _cache := {}

func _ready() -> void:
	it = self
	for p in [[music, "music", -13.0], [room, "room", -17.0]]:
		var s: AudioStreamOggVorbis = load("res://assets/sfx/%s.ogg" % p[1])
		s.loop = true
		p[0].stream = s
		p[0].volume_db = p[2]
		add_child(p[0])
		p[0].play()

func set_levels(m: float, s: float, v := 1.0) -> void:
	voice_db = linear_to_db(maxf(v, 0.0001))
	music.volume_db = -13.0 + linear_to_db(maxf(m, 0.0001))
	sfx_db = linear_to_db(maxf(s, 0.0001))
	room.volume_db = -17.0 + sfx_db

static func play(sound: String, at = null, db := 0.0, pitch := 1.0) -> void:
	if it == null: return
	if not it._cache.has(sound): it._cache[sound] = load("res://assets/sfx/%s.ogg" % sound)
	var p: Node
	if at == null:
		p = AudioStreamPlayer.new()
	else:
		p = AudioStreamPlayer3D.new()
		p.unit_size = 2.2
		p.position = at
	p.stream = it._cache[sound]
	p.volume_db = db + it.sfx_db
	p.pitch_scale = pitch * randf_range(0.96, 1.04)
	it.add_child(p)
	p.finished.connect(p.queue_free)
	p.play()

## What a character can say: [English, Chinese] for each variant.
static func lines(kind: String, what: String) -> Array:
	if _lines.is_empty(): _lines = JSON.parse_string(FileAccess.get_file_as_string("res://assets/voice/lines.json"))
	return _lines[kind][what]

## Plays a spoken line and returns how long it lasts.
static func voice(clip: String, at = null, db := 0.0, on: Node3D = null) -> float:
	if it == null: return 1.0
	var s: AudioStream = load("res://assets/voice/%s.ogg" % clip)
	var p: Node = AudioStreamPlayer.new() if at == null and on == null else AudioStreamPlayer3D.new()
	p.stream = s
	p.volume_db = db + it.voice_db
	if p is AudioStreamPlayer3D:
		p.unit_size = 3.5
		if at != null: p.position = at
	(on if on else it).add_child(p)
	p.finished.connect(p.queue_free)
	p.play()
	return s.get_length()
