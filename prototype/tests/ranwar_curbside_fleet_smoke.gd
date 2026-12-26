extends SceneTree

const Game := preload("res://phase1.gd")
const World := preload("res://world/phase1_world.gd")
const Vehicle := preload("res://vehicle/phase1_vehicle.gd")
const Activa := preload("res://vehicle/activa_6g.gd")

var _checks := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var game := Game.new()
	game.ambient_traffic_enabled = false
	root.add_child(game)
	await _ticks(6)
	if not _check(game.world.uses_v1_area(), "Loaded the actual Ranwar v1 source map"):
		quit(1)
		return
	var expected_models := {}
	var expected_bays := 0
	for bay: Array in game.world.v1_parking_layout["curbside"]:
		if World.V1_EXTENT.has_point(Vector2(float(bay[1]), float(bay[2]))):
			expected_bays += 1
			expected_models[bay[0]] = int(expected_models.get(bay[0], 0)) + 1
	_check(game._curbside_bays.size() == expected_bays,
		"All %d mapped Godot curbside bays have staged gameplay assets" % expected_bays)
	var visited_models := {}
	for index in game._curbside_bays.size():
		var bay := game._curbside_bays[index]
		game.player.global_position = Vector3(float(bay[1]) + 8.0, 1.2, float(bay[2]))
		game._curbside_clock = 0.0
		await _ticks(3)
		var vehicle := game._curbside_vehicles.get(index) as Vehicle
		var bay_label := "%s at %.1f, %.1f" % [bay[0], bay[1], bay[2]]
		if not _check(vehicle != null, "Ground and clearance at " + bay_label):
			continue
		var model_matches := false
		match bay[0]:
			"activa-6g":
				model_matches = vehicle is Activa and vehicle.get_node_or_null("LeanVisual/Activa6GVisual") != null
			"wagonr-taxi":
				model_matches = vehicle.get("_has_taxi_body") == true
			_:
				model_matches = vehicle.licensed_visual != null and String(vehicle.licensed_visual.model_id) == bay[0]
		var collision := vehicle.get_node("ChassisCollision") as CollisionShape3D
		var origin := collision.global_position
		var ray := PhysicsRayQueryParameters3D.create(origin + vehicle.global_basis.x * 3.2, origin, 4)
		var hit := vehicle.get_world_3d().direct_space_state.intersect_ray(ray)
		if _check(model_matches and hit.get("collider") == vehicle, "Correct model and solid body at " + bay_label):
			visited_models[bay[0]] = int(visited_models.get(bay[0], 0)) + 1
	_check(visited_models == expected_models, "All %d reviewed models appeared in the mapped bays" % expected_models.size())
	_check(visited_models.get("activa-6g", 0) >= 5, "Activa is present in five separated mapped bays")
	var active_bays := 0
	for vehicle in game._curbside_vehicles.values():
		if vehicle != null:
			active_bays += 1
	_check(active_bays < game._curbside_bays.size(), "Distant unused vehicles leave the active Godot scene")
	for index in game._curbside_bays.size():
		var bay := game._curbside_bays[index]
		if bay[0] != "activa-6g" or float(bay[1]) not in [15.2, 356.1]:
			continue
		game.player.global_position = Vector3(float(bay[1]) + 8.0, 1.2, float(bay[2]))
		game._curbside_clock = 0.0
		await _ticks(6)
		var vehicle := game._curbside_vehicles.get(index) as Vehicle
		var mounting_bay := "Activa at %.1f, %.1f" % [bay[1], bay[2]]
		if _check(vehicle != null, "The vehicle is available on return to " + mounting_bay):
			await _check_mount(game, vehicle, mounting_bay)
	await _check_parking_retry(game)
	print("Ranwar curbside roster ", JSON.stringify(visited_models))
	print("Ranwar curbside smoke: %d checks, %d failures." % [_checks, _failures])
	game.queue_free()
	await process_frame
	quit(1 if _failures else 0)


func _check_mount(game: Game, vehicle: Vehicle, bay_label: String) -> void:
	for side: float in [1.0, -1.0]:
		game.player.global_position = vehicle.global_position + vehicle.global_basis.x * side * 1.1
		game.player.global_position.y = vehicle.global_position.y - 0.52
		await _ticks(5)
		if game._nearby_vehicle() == vehicle and game._can_reach(vehicle, Vector3.UP * 0.3):
			break
	game.hud.interact_pressed.emit()
	await _ticks(4)
	if not _check(game.active_vehicle == vehicle and vehicle.driver_active, "Normal Interact mounts " + bay_label):
		return
	game.hud.interact_pressed.emit()
	await _ticks(4)
	_check(game.active_vehicle == null and game.player.active, "Normal Interact dismounts " + bay_label)


func _check_parking_retry(game: Game) -> void:
	var index := -1
	for bay_index in game._curbside_bays.size():
		var bay := game._curbside_bays[bay_index]
		if bay[0] == "activa-6g" and float(bay[1]) == 39.3:
			index = bay_index
			break
	if not _check(index >= 0, "Waroda has an Activa bay for the temporary obstruction check"):
		return
	var bay := game._curbside_bays[index]
	var center := Vector3(float(bay[1]), 1.0, float(bay[2]))
	var obstruction := StaticBody3D.new()
	var collider := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(4.0, 2.0, 4.0)
	collider.shape = box
	obstruction.collision_layer = 4
	obstruction.position = center
	obstruction.add_child(collider)
	game.add_child(obstruction)
	await _ticks(2)
	game.player.global_position = center + Vector3.RIGHT * 8.0
	game._curbside_clock = 0.0
	await _ticks(3)
	_check(not game._curbside_vehicles.has(index) and game._curbside_retry_at.has(index),
		"A blocked curbside bay waits without spawning overlapping vehicles")
	obstruction.queue_free()
	await _ticks(ceili((Game.CURBSIDE_RETRY_SECONDS + 1.0) * Engine.physics_ticks_per_second))
	_check(game._curbside_vehicles.get(index) is Activa, "Waroda repopulates the bay after the obstruction clears")


func _ticks(count: int) -> void:
	for tick in count:
		await physics_frame


func _check(condition: bool, message: String) -> bool:
	_checks += 1
	if condition:
		print("PASS ", message)
	else:
		_failures += 1
		printerr("FAIL ", message)
	return condition
