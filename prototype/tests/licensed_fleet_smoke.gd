extends SceneTree
## Run with Godot --headless --path prototype --script res://tests/licensed_fleet_smoke.gd.
## Pass -- --impacts-only for the isolated fixture without loading the full district.
## Pass -- --four-wheelers-only to exercise the six road models and stock taxi.

const Fleet := preload("res://vehicle/ranwar_fleet.gd")
const Game := preload("res://phase1.gd")
const Vehicle := preload("res://vehicle/phase1_vehicle.gd")
const Car := preload("res://vehicle/phase1_car.gd")
const RIGGED_BIKES := [&"pulsar-135-ls-2", &"royal-enfield-classic-350", &"yamaha-rx100"]
const APPROVED := [&"hindustan-ambassador", &"tata-nano", &"bhushan-rickshaw", \
	&"pulsar-135-ls-2", &"royal-enfield-classic-350", &"yamaha-rx100"]
const ROAD_TANKS := {&"hatch": 32.0, &"hindustan-ambassador": 54.0, &"tata-nano": 15.0,
	&"mahindra-thar": 57.0, &"premier-padmini-taxi": 38.0, &"ertiga-tour-m": 45.0, &"tata-ace-gold": 30.0}

var _stage := Node3D.new()
var _checks := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.add_child(_stage)
	_floor()
	if "--four-wheelers-only" in OS.get_cmdline_user_args():
		await _road_fleet()
		_stage.queue_free()
		await process_frame
		await _parking_and_entry(true)
		print("FOUR_WHEELER_FLEET %d checks, %d failures" % [_checks, _failures])
		quit(1 if _failures else 0)
		return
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
		await _drive_and_brake(vehicle, name in RIGGED_BIKES)
		vehicle.queue_free()
		await physics_frame
	_stage.queue_free()
	await process_frame
	await _parking_and_entry()
	print("LICENSED_FLEET %d checks, %d failures" % [_checks, _failures])
	quit(1 if _failures else 0)


func _drive_and_brake(vehicle: Vehicle, check_fork: bool) -> void:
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
	if check_fork and _check(visual._fork != null and front.get_parent() == visual._fork,
			"%s attaches its independently rolling front wheel to the fork" % label):
		var before_steering := visual._fork.basis
		vehicle.set_controls(0.75, 0.65, false)
		await _ticks(18)
		_check(not visual._fork.basis.is_equal_approx(before_steering), "%s steers its modeled front assembly" % label)
	vehicle.set_controls(0.0, 1.0, true)
	await _ticks(180)
	_check(vehicle.get_speed_mps() < 0.12 and vehicle.is_on_floor(), "%s comes to a grounded stop" % label)
	_check(vehicle.condition_percent() == 100, "%s steering and braking preserve condition" % label)


func _road_fleet() -> void:
	for id: StringName in ROAD_TANKS:
		var car := (Fleet.create(id) if id == &"hatch" else Fleet.create_licensed(id)) as Car
		if not _check(car != null, "%s loads from the playable fleet" % id):
			continue
		_stage.add_child(car)
		await _road_trip(car, ROAD_TANKS[id])
		car.queue_free()
		await process_frame


func _road_trip(car: Car, capacity: float) -> void:
	var name := car.vehicle_label
	var start := Transform3D(Basis.IDENTITY, Vector3(0, 0.70, 10.0))
	car.reset_to(start)
	await _ticks(15)
	var load := car.road_load
	var gauge := car.road_instruments
	var rig := car.road_wheel_rig
	if not _check(load != null and gauge != null and rig != null and car.is_on_floor(),
			"%s settles on the road and loads the four-wheel rig and dashboard" % name):
		return
	var fuel_needle := gauge._fuel_needle
	_check(is_equal_approx(load.capacity_l, capacity) and rig.wheelbase > 2.0 and rig._radii.size() == 4
		and (gauge._needle != null or gauge._speed_marker != null or gauge._speed_segments.size() == 21)
		and (fuel_needle != null or not gauge._generated_fuel_bars.is_empty()) and gauge._digits.size() == 6,
		"%s binds four wheel radii, speed, fuel and odometer with a %.0f L tank" % [name, capacity])
	var parked_full_mass := load.mass_kg
	var parked_full_center := load.center
	var fuel_full_pose := fuel_needle.basis if fuel_needle != null else Basis.IDENTITY
	load.set_fuel_l(0.0)
	car.set_driver_active(true)
	car.set_controls(1.0, 0.0, false)
	await _ticks(18)
	var fuel_empty_pose := fuel_needle.basis if fuel_needle != null else Basis.IDENTITY
	_check(load.is_low_fuel() and car.get_speed_mps() < 0.05 and
		(not fuel_empty_pose.is_equal_approx(fuel_full_pose) if fuel_needle != null else gauge._shown_fuel_bars == 0),
		"%s reads empty and cuts engine torque" % name)
	_check(absf(car.chassis_mass - parked_full_mass - load.rider_mass_kg + capacity * load.density_kg_per_l) < 0.002
		and load.center.distance_to(parked_full_center) > 0.004,
		"%s updates mass and center of gravity with the driver and empty tank" % name)
	_check(car.refuel() and is_equal_approx(load.fuel_l, capacity) and
		(fuel_needle.basis.is_equal_approx(fuel_full_pose) if fuel_needle != null else
			gauge._shown_fuel_bars == gauge._generated_fuel_bars.size()), "%s refills and shows full at rest" % name)
	var needle_before := gauge._needle.basis if gauge._needle != null else Basis.IDENTITY
	var marker_before := gauge._speed_marker.position if gauge._speed_marker != null else Vector3.ZERO
	# Begin just below the trim's first displayed unit and drive across it.
	load.odometer_m = 1000.0 / gauge._odometer_units_per_km - 0.15
	var odometer_before := load.odometer_m
	car.set_controls(1.0, 0.0, false)
	await _ticks(150)
	var road_kph := car.get_speed_mps() * 3.6
	var moving_display := (not gauge._needle.basis.is_equal_approx(needle_before) if gauge._needle != null
		else not gauge._speed_marker.position.is_equal_approx(marker_before) if gauge._speed_marker != null
		else gauge._shown_speed == roundi(road_kph))
	_check(road_kph > 14.0 and absf(gauge._speed_kph - road_kph) < 0.05 and moving_display
		and load.odometer_m > odometer_before + 3.0 and gauge._shown_tenths == 1 and load.fuel_l < capacity
		and absf(rig._roll[0]) + absf(rig._roll[1]) > 0.01 and absf(rig._roll[2]) + absf(rig._roll[3]) > 0.01,
		"%s drives at %.1f km/h with moving instruments and front and rear wheels" % [name, road_kph])
	_check(not car.refuel(), "%s refuses to refill in motion" % name)
	var previous_yaw := car.rotation.y
	car.set_controls(0.6, 0.8, false)
	await _ticks(30)
	var left_axle := rig._pivots[0].basis * (Vector3.BACK if rig._art_axes else Vector3.RIGHT)
	var right_axle := rig._pivots[1].basis * (Vector3.BACK if rig._art_axes else Vector3.RIGHT)
	var rear_axle := rig._pivots[2].basis * (Vector3.BACK if rig._art_axes else Vector3.RIGHT)
	_check(absf(car.rotation.y - previous_yaw) > 0.03 and left_axle.distance_to(right_axle) > 0.01
		and left_axle.distance_to(rear_axle) > 0.08 and not is_equal_approx(rig._roll[0], rig._roll[1]),
		"%s uses different inner and outer steering angles and wheel travel" % name)
	car.set_controls(0.0, 0.0, true)
	await _ticks(140)
	_check(car.get_speed_mps() < 0.1 and gauge._speed_kph < 0.4 and car.condition_percent() == 100,
		"%s brakes to zero and returns its dashboard to rest" % name)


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


func _parking_and_entry(check_all_road_models := false) -> void:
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
		if check_all_road_models:
			for id: StringName in Fleet.PARKED_VARIANTS[&"hatch"].slice(1):
				await _ticks(4)
				game._cycle_parked_vehicle()
				_check(game.car.licensed_visual != null and game.car.licensed_visual.model_id == id,
					"normal Ranwar car bay switches to %s" % id)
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
