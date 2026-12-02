extends "./export_ranwar_arrival.gd"
## Bake the classic BEST double-decker and its separate running gear.

const DoubleDecker := preload("res://world/best_double_decker.gd")
const COACH := "BestDoubleDecker"
const FINISHES := "BestDoubleDecker_Classic"
const MOVING := ["WheelFrontLeft", "WheelFrontRight", "WheelRearLeft", "WheelRearRight", "WiperLeft", "WiperRight"]


func _export() -> void:
	var arguments := OS.get_cmdline_user_args()
	if arguments.size() != 1 or not arguments[0].is_absolute_path():
		printerr("Pass one absolute double-decker output directory after --.")
		quit(ERR_INVALID_PARAMETER)
		return
	var output := arguments[0]
	var result := DirAccess.make_dir_recursive_absolute(output)
	if result == OK:
		var coach := DoubleDecker.new()
		root.add_child(coach)
		result = _write_double_decker(coach, output)
		coach.free()
	if result != OK:
		printerr("BEST double-decker export failed: ", error_string(result))
	quit(result)


func _write_double_decker(coach: Node3D, output: String) -> Error:
	var assembly: Array[Dictionary] = []
	_collect_visible_parts(coach, Transform3D(UNREAL_AXES, Vector3.ZERO), assembly)
	var result := _write_mesh(_combine_parts(FINISHES, assembly, 0.0), COACH, output)
	if result != OK:
		return result
	var finishes: Dictionary[Material, int] = {}
	for part: Dictionary in assembly:
		var material: Material = part.material
		if not finishes.has(material):
			finishes[material] = finishes.size()
	var pivots := {}
	var wiper_sweep := {}
	for name: String in MOVING:
		var part := coach.get_node_or_null(name) as Node3D
		if part == null:
			push_error("Missing BEST double-decker moving part: " + name)
			return ERR_INVALID_DATA
		var pivot := UNREAL_AXES * part.position
		pivots[COACH + name] = [snappedf(pivot.x * 100.0, 0.01), snappedf(pivot.z * 100.0, 0.01), snappedf(pivot.y * 100.0, 0.01)]
		if name.begins_with("Wiper"):
			wiper_sweep[COACH + name] = [part.get_meta("ue_outer_sweep_degrees"), part.get_meta("ue_inner_sweep_degrees")]
		var pieces: Array[Dictionary] = []
		_collect_visible_parts(part, Transform3D(UNREAL_AXES, -pivot), pieces)
		result = _write_mesh(_share_bus_finishes(pieces, finishes, FINISHES), COACH + name, output)
		if result != OK:
			return result
		part.hide()
	var body: Array[Dictionary] = []
	_collect_visible_parts(coach, Transform3D(UNREAL_AXES, Vector3.ZERO), body)
	result = _write_mesh(_share_bus_finishes(body, finishes, FINISHES), COACH + "Body", output)
	if result != OK:
		return result
	var manifest := FileAccess.open(output.path_join(COACH + "-pivots.json"), FileAccess.WRITE)
	if manifest == null:
		return FileAccess.get_open_error()
	manifest.store_string(JSON.stringify({
		"axes": "Unreal local centimeters: +X forward, -Y curb/left, +Z up",
		"pivots_cm": pivots,
		"wheel_radius_cm": 46.0,
		"wiper_sweep_degrees_from_park": wiper_sweep,
		"deck_heights_cm": {"lower": 78, "upper": 277},
		"boarding_platform": "Open rear curb-side entrance",
	}, "  ") + "\n")
	return OK
