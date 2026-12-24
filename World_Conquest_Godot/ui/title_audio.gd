extends Node
## One transport shared by the title and the Japan campaign.
signal playback_changed
const SONG := "res://Assets/audio/reeds_at_dawn.wav"
const TRACKS := [
	["Reeds at Dawn", SONG],
	["Lanterns on Lake Biwa", "res://Assets/audio/lanterns_on_lake_biwa.ogg"],
	["The Iron Court", "res://Assets/audio/the_iron_court.ogg"],
	# Temporary instrumental covers for playtesting.
	["Troublemaker", "res://Assets/audio/troublemaker_iron_court.ogg"],
	["Glorious Morning", "res://Assets/audio/glorious_morning_iron_court.ogg"],
]
const HOVER := "res://Assets/audio/menu_hover.wav"
const CONFIRM := "res://Assets/audio/menu_confirm.wav"
var _music := AudioStreamPlayer.new()
var _end := Timer.new()
var _tracks: Dictionary = {}
var selected := 0
var paused := false
var _cue := -1.0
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
	add_child(_end)
	_end.one_shot = true
	_end.timeout.connect(_check_end)
	_music.finished.connect(_check_end)
	# Let a short release finish instead of truncating it on rapid mouse movement.
	_hover.max_polyphony = 3
	_confirm.max_polyphony = 2
	_hover.stream = _read_cue(HOVER)
	_confirm.stream = _read_cue(CONFIRM)
	_apply_levels()
	var track: AudioStreamWAV
	if ResourceLoader.exists(SONG) and ResourceLoader.load_threaded_request(SONG) == OK:
		while ResourceLoader.load_threaded_get_status(SONG) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			await get_tree().process_frame
		if ResourceLoader.load_threaded_get_status(SONG) == ResourceLoader.THREAD_LOAD_LOADED:
			track = ResourceLoader.load_threaded_get(SONG)
	if track == null and FileAccess.file_exists(SONG):
		# Direct checkout before the first Godot editor import.
		track = AudioStreamWAV.load_from_file(SONG)
	if track != null:
		track.loop_begin = 0
		track.loop_end = roundi(track.get_length() * track.mix_rate)
		track.loop_mode = AudioStreamWAV.LOOP_FORWARD
		_tracks[0] = track
		if selected == 0:
			playback_changed.emit()
			_transition()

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

func set_music_active(active: bool) -> void:
	if active == _active: return
	_active = active
	_transition()

func skip(direction: int) -> void:
	selected = posmod(selected + direction, TRACKS.size())
	_cue = 0.
	# Resolve the length even when the new selection is paused.
	if selected != 0 and not _tracks.has(selected):
		var path: String = TRACKS[selected][1]
		var song: AudioStreamOggVorbis
		if ResourceLoader.exists(path): song = load(path)
		if song == null and FileAccess.file_exists(path):
			song = AudioStreamOggVorbis.load_from_file(path)
		if song != null:
			song.loop = false
			_tracks[selected] = song
	playback_changed.emit()
	_transition()

func duration() -> float:
	return _tracks[selected].get_length() if _tracks.has(selected) else 0.

func playhead() -> float:
	if _cue >= 0.: return _cue
	return _music.get_playback_position() if _music.stream != null else 0.

func seek_to(seconds: float) -> void:
	var length := duration()
	if length <= 0.: return
	# Defer seeking while paused or fading between songs. Starting a new
	# stream just to seek could otherwise unpause it or move the old one.
	_cue = clampf(seconds, 0., maxf(0., length - .35))
	if paused or not _active or _music.stream != _tracks[selected]: return
	if _music.playing:
		_music.seek(_cue)
		_end.start(maxf(.01, length - _cue - .28))
		_cue = -1.
	else:
		_play_selected()

func toggle_pause() -> void:
	paused = not paused
	playback_changed.emit()
	_transition()

func _check_end() -> void:
	if not _active or paused or _music.stream == null or _music.stream != _tracks.get(selected): return
	# Check the actual playhead after loading screens. The original WAV
	# keeps its clean loop points as a fallback for long frame stalls.
	var remaining := _music.stream.get_length() - _music.get_playback_position()
	if _music.playing and remaining > .32:
		_end.start(remaining - .28)
	else:
		skip(1)

func _transition() -> void:
	_end.stop()
	if _fade != null: _fade.kill()
	if _fade_level > 0. and _music.playing and (not _active or paused or _music.stream != _tracks.get(selected)):
		_fade = create_tween().set_trans(Tween.TRANS_SINE)
		_fade.tween_method(_apply_fade, _fade_level, 0., .18)
		_fade.tween_callback(_play_selected)
	else:
		_play_selected()

func _play_selected() -> void:
	if not _active or paused:
		if _music.stream != _tracks.get(selected): _music.stop()
		else: _music.stream_paused = true
		return
	if not _tracks.has(selected): return # Original WAV may still be loading.
	var start := _cue
	_cue = -1.
	if start < 0. and _music.stream == _tracks[selected] and _music.stream_paused:
		_music.stream_paused = false
	elif start >= 0. or _music.stream != _tracks[selected] or not _music.playing:
		_apply_fade(0.)
		_music.stream = _tracks[selected]
		_music.play(maxf(start, 0.))
	_fade = create_tween().set_trans(Tween.TRANS_SINE)
	_fade.tween_method(_apply_fade, _fade_level, 1., .48)
	if start >= 0.: _end.start(maxf(.01, duration() - start - .28))
	else: _check_end()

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
