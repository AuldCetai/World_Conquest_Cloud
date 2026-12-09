extends RefCounted

const SLICE_USEC := 6000
var cancelled := false
var paced := true
var paused_usec := 0
var _deadline := 0

func yield_if_needed(tree: SceneTree) -> void:
	var now := Time.get_ticks_usec()
	if not cancelled and paced and now >= _deadline:
		await tree.process_frame
		var resumed := Time.get_ticks_usec()
		paused_usec += resumed - now
		_deadline = resumed + SLICE_USEC
