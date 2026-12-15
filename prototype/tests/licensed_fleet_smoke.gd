extends SceneTree
## Run with Godot --headless --path prototype --script res://tests/licensed_fleet_smoke.gd.
## Pass -- --impacts-only for the isolated fixture without loading the full district.

const Fleet := preload("res://vehicle/ranwar_fleet.gd")
const Game := preload("res://phase1.gd")
const Vehicle := preload("res://vehicle/phase1_vehicle.gd")
const APPROVED := [&"hindustan-ambassador", &"tata-nano", &"bhushan-rickshaw", &"pulsar-135-ls-2", &"royal-enfield-classic-350"]

var _stage := Node3D.new()
var _checks := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.add_child(_stage)
	_floor()
	if "--impacts-only" in OS.get_cmdline_user_args():
		await _licensed_impacts()
		_stage.queue_free()
		await process_frame
		print("LICENSED_IMPACTS %d checks, %d failures" % [_checks, _failures])
		quit(1 if _failures else 0)
		return
	for name: StringName in APPROVED:
		var vehicle := Fleet.create_licensed(name)
		if not _check(vehicle != null, "%s has imported driveable art" % name):
			continue
		await _drive_and_brake(vehicle)
		vehicle.queue_free()
		await physics_frame
	_stage.queue_free()
	await process_frame
	await _parking_and_entry()
	print("LICENSED_FLEET %d checks, %d failures" % [_checks, _failures])
	quit(1 if _failures else 0)


func _drive_and_brake(vehicle: Vehicle) -> void:
	_stage.add_child(vehicle)
	vehicle.reset_to(Transform3D(Basis.IDENTITY, Vector3(0, 0.56, 3)))
	await _ticks(15)
	var label := vehicle.vehicle_label
	_check(vehicle.is_on_floor() and vehicle.licensed_visual != null, "%s settles on the test road" % label)
	var visual := vehicle.licensed_visual
	var front := visual._front[0]
	var rest := front.basis
	vehicle.set_driver_active(true)
	vehicle.set_controls(1.0, 0.0, false)
	await _ticks(165)
	var brake_start := vehicle.get_speed_mps()
	_check(brake_start > 3.6 and vehicle.position.z < -1.0 and not front.basis.is_equal_approx(rest),
		"%s accelerates and rotates its actual wheel at %.2f m/s" % [label, brake_start])
	vehicle.set_controls(0.0, 1.0, true)
	await _ticks(180)
	_check(vehicle.get_speed_mps() < 0.12 and vehicle.is_on_floor(), "%s comes to a grounded stop" % label)
	_check(vehicle.condition_percent() == 100, "%s steering and braking preserve condition" % label)


func _licensed_impacts() -> void:
	var wall := _solid(Vector3(0, 0.75, -5), Vector3(7, 1.50, 0.80))
	for id: StringName in [&"hindustan-ambassador", &"pulsar-135-ls-2"]:
		var vehicle := Fleet.create_licensed(id)
		if not _check(vehicle != null, "%s is available in the prepared fleet" % id):
			continue
		_stage.add_child(vehicle)
		await _wall_contacts(vehicle, wall)
		vehicle.queue_free()
		await process_frame
	wall.queue_free()
	await process_frame
	var heavy := Fleet.create_licensed(&"hindustan-ambassador")
	var light := Fleet.create_licensed(&"pulsar-135-ls-2")
	if not _check(heavy != null and light != null, "both prepared rigs are available for the transfer test"):
		if heavy != null:
			heavy.free()
		if light != null:
			light.free()
		return
	_stage.add_child(heavy)
	_stage.add_child(light)
	heavy.reset_to(Transform3D(Basis.IDENTITY, Vector3(0, 0.56, 0)))
	light.reset_to(Transform3D(Basis.IDENTITY, Vector3(0, 0.56, -18)))
	await _ticks(12)
	heavy.set_driver_active(true)
	heavy.set_controls(1.0, 0.0, false)
	var closing := await _contact_speed(heavy, light)
	heavy.set_controls(0.0, 0.0, true)
	await _ticks(20)
	var knock := -18.0 - light.position.z
	_check(closing > 7.0 and knock > 0.05 and knock < 1.8 and light.condition_percent() < 100,
		"Ambassador transfers a %.2f m/s contact to the parked Pulsar with %.2f m motion and %d%% condition"
		% [closing, knock, light.condition_percent()])


func _wall_contacts(vehicle: Vehicle, wall: StaticBody3D) -> void:
	var start := Transform3D(Basis.IDENTITY, Vector3(0, 0.56, 0))
	wall.position.z = -5.0
	vehicle.reset_to(start)
	await _ticks(12)
	vehicle.set_driver_active(true)
	vehicle.set_controls(2.0 / vehicle.max_forward_speed, 0.0, false)
	var gentle := await _contact_speed(vehicle, wall)
	_check(gentle > 1.0 and gentle < Vehicle.DAMAGE_SPEED and vehicle.condition_percent() == 100,
		"%s parks against the wall at %.2f m/s with %d%% condition"
		% [vehicle.vehicle_label, gentle, vehicle.condition_percent()])

	wall.position.z = -18.0
	vehicle.reset_to(start)
	await _ticks(12)
	vehicle.set_controls(1.0, 0.0, false)
	var hard := await _contact_speed(vehicle, wall)
	vehicle.set_controls(0.0, 0.0, true)
	await _ticks(4)
	var chassis := vehicle.get_node("ChassisCollision") as CollisionShape3D
	var box := chassis.shape as BoxShape3D
	var forward_edge := vehicle.position.z + chassis.position.z - box.size.z * 0.5
	_check(hard > 7.0 and forward_edge > -17.75 and vehicle.condition_percent() < 95,
		"%s stays outside the wall after a %.2f m/s impact and drops to %d%% condition"
		% [vehicle.vehicle_label, hard, vehicle.condition_percent()])
	vehicle.reset_to(start)
	_check(vehicle.condition_percent() == 100, "%s resets to full condition" % vehicle.vehicle_label)


func _contact_speed(vehicle: Vehicle, target: CollisionObject3D) -> float:
	for tick in 420:
		var approach := vehicle.get_speed_mps()
		await physics_frame
		for index in vehicle.get_slide_collision_count():
			if vehicle.get_slide_collision(index).get_collider() == target:
				return approach
	return 0.0


func _parking_and_entry() -> void:
	var game := Game.new()
	game.ambient_traffic_enabled = false
	root.add_child(game)
	await _ticks(12)
	var original: Vehicle = game.car
	var bay: Transform3D = game._parking_poses[original]
	var right := bay.basis.x
	game.player.position = bay.origin + right * 1.97
	game.player.position.y = 0.02
	await _ticks(5)
	game._cycle_parked_vehicle()
	if _check(game.car != original and game.car.vehicle_label == "Hindustan Ambassador", "normal Ranwar car bay switches to the Ambassador"):
		_check(game.car.licensed_visual != null and game.car.get_node_or_null("FareMeter") == null,
			"parked sedan has imported art and no taxi fare meter")
		await _ticks(4)
		game._try_interact()
		_check(game.active_vehicle == game.car and game.car.driver_active, "normal interaction enters the selected car")
	game.queue_free()
	await process_frame


func _floor() -> void:
	_solid(Vector3(0, -0.15, -40), Vector3(100.0, 0.30, 350.0))


func _solid(center: Vector3, size: Vector3) -> StaticBody3D:
	var solid := StaticBody3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	var collider := CollisionShape3D.new()
	collider.shape = shape
	solid.position = center
	solid.add_child(collider)
	_stage.add_child(solid)
	return solid


func _ticks(count: int) -> void:
	for tick in count:
		await physics_frame


func _check(passed: bool, label: String) -> bool:
	_checks += 1
	if passed:
		print("PASS ", label)
	else:
		_failures += 1
		push_error(label)
	return passed
