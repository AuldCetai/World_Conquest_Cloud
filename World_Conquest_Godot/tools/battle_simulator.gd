extends SceneTree
func _initialize() -> void:
	var simulator := preload("res://ui/battle_simulator.gd").new()
	root.add_child.call_deferred(simulator)
