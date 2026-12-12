extends Node
## Own the title's players. Never change OS volume or global mixer state.
const SONG := "res://assets/audio/reeds_at_dawn.wav"
const HOVER := "res://assets/audio/menu_hover.wav"
const CONFIRM := "res://assets/audio/menu_confirm.wav"
var _music := AudioStreamPlayer.new()
var _hover := AudioStreamPlayer.new()
var _confirm := AudioStreamPlayer.new()
var _music_level := 0.5
var _effects_level := 0.5
var _fade_level := 0.0
var _fade: Tween
var _active := false
var _last_hover := -150
var _cooldown_until := 0

func _ready() -> void:
	for player in [_music, _hover, _confirm]:
		add_child(player)
	# Let a short release finish instead of truncating it on rapid mouse movement.
	_hover.max_polyphony = 3
	_confirm.max_polyphony = 2
	_hover.stream = _read_cue(HOVER)
	_confirm.stream = _read_cue(CONFIRM)
	_apply_levels()
	if ResourceLoader.exists(SONG) and ResourceLoader.load_threaded_request(SONG) == OK:
		while ResourceLoader.load_threaded_get_status(SONG) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			await get_tree().process_frame
		if ResourceLoader.load_threaded_get_status(SONG) == ResourceLoader.THREAD_LOAD_LOADED:
			_music.stream = ResourceLoader.load_threaded_get(SONG)
	elif FileAccess.file_exists(SONG):
		# Direct checkout before the first Godot editor import.
		_music.stream = AudioStreamWAV.load_from_file(SONG)
	if _music.stream is AudioStreamWAV:
		var track := _music.stream as AudioStreamWAV
		track.loop_begin = 0
		track.loop_end = roundi(track.get_length() * track.mix_rate)
		track.loop_mode = AudioStreamWAV.LOOP_FORWARD
		if _active: _transition()

func _read_cue(path: String) -> AudioStream:
	if ResourceLoader.exists(path): return load(path)
	if FileAccess.file_exists(path): return AudioStreamWAV.load_from_file(path)
	return null

func _apply_levels() -> void:
	_music.volume_linear = _music_level * _fade_level
	_hover.volume_linear = _effects_level
	_confirm.volume_linear = _effects_level

func set_levels(master: float, music: float, effects: float, muted: bool) -> void:
	var gain := 0.0 if muted else clampf(master * .01, 0., 1.)
	_music_level = gain * clampf(music * .01, 0., 1.)
	_effects_level = gain * clampf(effects * .01, 0., 1.)
	_apply_levels()

func set_menu_active(active: bool) -> void:
	if active == _active: return
	_active = active
	if _music.stream != null: _transition()

func _transition() -> void:
	if _fade != null: _fade.kill()
	if _active and not _music.playing: _music.play()
	_fade = create_tween().set_trans(Tween.TRANS_SINE)
	_fade.tween_method(_apply_fade, _fade_level, 1.0 if _active else 0.0, .7 if _active else .38)
	if not _active: _fade.tween_callback(_music.stop)

func _apply_fade(level: float) -> void:
	_fade_level = level
	_music.volume_linear = _music_level * _fade_level

func play_hover() -> void:
	var now := Time.get_ticks_msec()
	if _effects_level <= 0.0 or _hover.stream == null or now < _cooldown_until or now - _last_hover < 150: return
	_last_hover = now
	_hover.play()

func play_confirm() -> void:
	if _effects_level <= 0.0 or _confirm.stream == null or Time.get_ticks_msec() < _cooldown_until: return
	_cooldown_until = Time.get_ticks_msec() + 300
	_confirm.play()
