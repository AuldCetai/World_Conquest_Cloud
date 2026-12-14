extends SceneTree

const Native = preload("res://ui/native_campaign.gd")
var output := ""
var failures := 0
var checks := 0

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):
			output = arg.trim_prefix("--qa-output=")
			DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", message)

func settle() -> void:
	for i in 8: await process_frame

func capture(filename: String) -> void:
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(output.path_join(filename + ".png")) == OK, "Save " + filename)

func click(button: Button) -> void:
	check(button.is_visible_in_tree() and root.get_visible_rect().encloses(button.get_global_rect()), str(button.name) + " on screen")
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		event.position = button.get_global_rect().get_center()
		root.push_input(event, true)
	await process_frame

func resize_window(width: int, height: int) -> void:
	root.content_scale_size = Vector2i(width, height)
	root.size = root.content_scale_size
	await settle()

func seek(bar, ratio: float, drag := false) -> void:
	var slider: HSlider = bar.seek_bar
	var rect := slider.get_global_rect()
	check(slider.name == "Seek" and slider.is_visible_in_tree() and root.get_visible_rect().encloses(rect), "Seek control on screen")
	var thumb := slider.get_theme_icon("grabber")
	# A centered grabber travels the full width, including half a thumb
	# outside each rail end. Respect the active theme's geometry.
	var span := rect.size.x
	if slider.get_theme_constant("center_grabber") == 0 and thumb != null:
		span -= thumb.get_width()
	var target := rect.get_center() + Vector2((ratio - .5) * span, 0)
	var start := rect.get_center() + Vector2((slider.ratio - .5) * span, 0) if drag else target
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		event.pressed = down
		event.position = start if down else target
		root.push_input(event, true)
		if down and drag:
			for i in range(1, 5):
				var motion := InputEventMouseMotion.new()
				motion.button_mask = MOUSE_BUTTON_MASK_LEFT
				motion.position = start.lerp(target, i / 4.)
				motion.relative = (target - start) / 4.
				root.push_input(motion, true)
				await process_frame
	await create_timer(.24).timeout
	check(absf(slider.ratio - ratio) < .065, "Seek thumb follows mouse")

func check_position(bar, player, fraction: float, message: String) -> void:
	var length: float = player._music.stream.get_length()
	check(absf(bar.seek_bar.max_value - length) < 1., "Slider duration tracks the song")
	check(absf(player._music.get_playback_position() / length - fraction) < .065, message)
	for id in ["Elapsed", "Duration"]:
		var caption: Label = bar.find_child(id, true, false)
		check(is_instance_valid(caption) and caption.is_visible_in_tree() and not caption.text.is_empty(), id + " label")

func seek_to_end(bar, player) -> void:
	await seek(bar, 1. - 1.4 / bar.seek_bar.max_value)
	var remaining: float = player._music.stream.get_length() - player._music.get_playback_position()
	check(remaining < 4., "Seek near end of track, %.2f seconds left" % remaining)
	await create_timer(clampf(remaining + .75, .85, 5.)).timeout

func run() -> void:
	# All mouse events are injected directly. Avoid activating the focused
	# title button when unrelated keyboard input reaches the test window.
	root.set_flag(Window.FLAG_NO_FOCUS, true)
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	app._show_title()
	var player = app._title_audio
	var top = app._title.music_bar
	var hud = app._music_bar
	await resize_window(1600, 900)
	await create_timer(.7).timeout
	check(player._music.playing and top.track.text == "Reeds at Dawn", "Original opening track")
	await seek(top, .72)
	check_position(top, player, .72, "WAV click")
	await seek(top, .38, true)
	check_position(top, player, .38, "WAV drag backwards")
	await capture("Title")
	await resize_window(1280, 720)
	await click(top.find_child("Next", true, false))
	await create_timer(.8).timeout
	check(player._music.stream is AudioStreamOggVorbis and top.track.text == "Lanterns on Lake Biwa", "Title Next")
	check(top.position.y >= app._title.buttons.ExitGame.get_rect().end.y, "No overlap with Exit")
	await seek(top, .41)
	check_position(top, player, .41, "Ogg click")
	await capture("Title1280")
	await click(top.play)
	await create_timer(.3).timeout
	var position: float = player._music.get_playback_position()
	check(player.paused and player._music.stream_paused and top.play.icon_kind == "Play", "Paused")
	await create_timer(.2).timeout
	check(is_equal_approx(position, player._music.get_playback_position()), "Paused position retained")
	await seek(top, .22, true)
	check(player.paused and player._music.stream_paused, "Seek while paused stays paused")
	await click(top.play)
	await create_timer(.6).timeout
	check_position(top, player, .22, "Resume at paused seek position")
	position = player._music.get_playback_position()
	await create_timer(.2).timeout
	check(player._music.get_playback_position() > position and not player.paused, "Resumed playback moves forward")
	var song: AudioStream = player._music.stream
	await click(app._title.buttons.NewCampaign)
	await settle()
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	for i in 18:
		if app.state.events.is_empty(): break
		if is_instance_valid(app.event_dialog): app._event_answer(0)
		else: app._render_state(Native.invoke("event", {"option": 0}))
		await settle()
	app._pause_clock()
	check(player._music.stream == song and player._music.get_playback_position() > position and hud.track.text == top.track.text, "Playback continues into Japan")
	app.world_map.focus_province(app.state.countries.JASH.capital, 3.2)
	await settle()
	check(app._borders_only_button.get_global_rect().end.x <= hud.get_global_rect().position.x and app.notice.size.x > 200., "Clear of border button and notice")
	await seek(hud, .67)
	check_position(hud, player, .67, "HUD click")
	await capture("Campaign1280")
	await click(hud.find_child("Next", true, false))
	await create_timer(.8).timeout
	check(player._music.stream is AudioStreamOggVorbis and player._music.stream != song and hud.track.text == "The Iron Court", "Campaign Next")
	await resize_window(1600, 900)
	await seek(hud, .78)
	await seek(hud, .35, true)
	check_position(hud, player, .35, "HUD drag rewinds Ogg")
	await capture("Campaign")
	await click(hud.find_child("Previous", true, false))
	await create_timer(.8).timeout
	check(player._music.stream == song and player._music.playing, "Campaign Previous")
	await click(hud.play)
	await create_timer(.3).timeout
	app._show_title()
	await settle()
	check(player.paused and top.play.icon_kind == "Play" and top.track.text == hud.track.text, "Paused state returns to title")
	await click(top.find_child("Previous", true, false))
	await click(top.find_child("Previous", true, false))
	await settle()
	check(player.paused and player.selected == 4 and top.track.text == "Glorious Morning", "Previous wraps to the fifth track")
	check(absf(player.duration() - 199.48) < .15, "Full-length Glorious Morning")
	await seek(top, .58, true)
	check(player.paused and absf(player.playhead() - player.duration() * .58) < 2., "Fifth track paused seek")
	await capture("TitleGloriousMorning")
	await click(top.find_child("Previous", true, false))
	await create_timer(.35).timeout
	check(player.paused and player.selected == 3 and top.track.text == "Troublemaker", "Previous returns to fourth track while paused")
	await seek(top, .31)
	check(player.paused and not player._music.playing, "Seeking a different track keeps it paused")
	await click(top.play)
	await create_timer(.8).timeout
	check_position(top, player, .31, "Start a different track at selected position")
	await click(app._title.buttons.Continue)
	await settle()
	check(player._music.playing and player.selected == 3 and hud.track.text == "Troublemaker", "Continue retains selection")
	await seek_to_end(hud, player)
	check(player._music.playing and player.selected == 4 and hud.track.text == "Glorious Morning", "Fourth track advances to fifth in campaign")
	await seek(hud, .46, true)
	check_position(hud, player, .46, "Campaign Glorious Morning scrub")
	await capture("CampaignGloriousMorning")
	await seek_to_end(hud, player)
	check(player._music.stream is AudioStreamWAV and player.selected == 0 and player._music.playing, "Automatic wrap")
	await seek_to_end(hud, player)
	check(player._music.stream == song and player.selected == 1, "Original WAV advances to first new track")
	player.set_levels(50., 50., 80., true)
	await click(hud.find_child("Next", true, false))
	await click(hud.find_child("Next", true, false))
	await click(hud.find_child("Previous", true, false))
	await create_timer(.8).timeout
	check(player.selected == 2 and player._music.playing and player._music.volume_linear < .001, "Rapid skip and mute")
	player.set_levels(50., 50., 80., false)
	check(is_equal_approx(player._music.volume_linear, .25), "Live levels")
	print("Japan music checks=", checks, " failures=", failures)
	quit(1 if failures else 0)
