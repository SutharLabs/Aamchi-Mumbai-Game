extends SceneTree
## Check bicycle load transfer, human-powered speed and actual road contacts.

const Fleet := preload("res://vehicle/ranwar_fleet.gd")
const Bicycle := preload("res://vehicle/licensed_bicycle.gd")

var _checks := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var terrain := Node3D.new()
	root.add_child(terrain)
	_box(terrain, Vector3(0.0, -0.5, -200.0), Vector3(30.0, 1.0, 900.0))
	var bike := Fleet.create_curbside(&"indian-bicycle") as Bicycle
	if not _check(bike != null and bike.bicycle_ride != null, "Ranwar bike uses the shared bicycle dynamics profile"):
		quit(1)
		return
	bike.position.y = 0.56
	terrain.add_child(bike)
	await _ticks(15)
	var load := bike.bicycle_ride
	_check(bike.is_on_floor() and absf(bike.chassis_mass - 18.2) < 0.001
		and load.center.distance_to(Vector3(0.002967, 0.495064, 0.057618)) < 0.001,
		"Unoccupied bicycle weighs %.1f kg and uses the measured-part center estimate" % bike.chassis_mass)

	bike.set_driver_active(true)
	var front_static := load.front_load_share(0.0)
	var front_launch := load.front_load_share(1.15)
	var front_braking := load.front_load_share(-3.9)
	_check(absf(bike.chassis_mass - 90.2) < 0.001
		and load.center.distance_to(Vector3(0.000599, 0.930046, 0.131360)) < 0.001
		and absf(front_static - 0.38286) < 0.001 and front_launch < front_static and front_braking > front_static,
		"Mounted load %.1f kg, front tire share %.1f%% at rest, %.1f%% launching and %.1f%% braking"
		% [bike.chassis_mass, front_static * 100.0, front_launch * 100.0, front_braking * 100.0])

	bike.set_controls(1.0, 0.0, false)
	var peak_speed := 0.0
	for frame in 3400:
		await physics_frame
		peak_speed = maxf(peak_speed, bike.get_speed_mps())
	_check(peak_speed * 3.6 > 25.9 and peak_speed * 3.6 <= 26.01,
		"190 W flat-road run peaks at %.3f km/h against the 26 km/h cap" % [peak_speed * 3.6])
	var brake_start := bike.get_speed_mps()
	bike.set_controls(0.0, 0.0, true)
	await _ticks(30)
	var brake_rate := (brake_start - bike.get_speed_mps()) * 2.0
	await _ticks(120)
	_check(brake_rate > 3.8 and brake_rate < 4.05 and bike.get_speed_mps() < 0.1,
		"Dry-road brake test averages %.3f m/s² before a stable stop" % brake_rate)

	_box(terrain, Vector3(0.0, 0.025, -2.4), Vector3(4.0, 0.050, 0.85))
	bike.reset_to(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.56, 0.0)))
	await _ticks(15)
	var floor_y := bike.global_position.y
	bike.set_controls(1.0, 0.0, false)
	var chassis_rise := 0.0
	var tire := 0.0
	var saddle := 0.0
	var cg_drop := 0.0
	var bounce_ankle_error := 0.0
	var rig: Skeleton3D = bike._rider_model.skeleton
	for frame in 280:
		await physics_frame
		chassis_rise = maxf(chassis_rise, bike.global_position.y - floor_y)
		tire = maxf(tire, maxf(absf(load.front_tire.x), absf(load.rear_tire.x)))
		saddle = maxf(saddle, bike._rider_rest_height - bike.rider.position.y)
		cg_drop = maxf(cg_drop, 0.930046 - load.center.y)
		for index in 2:
			var ankle := rig.get_bone_global_pose(bike._leg_joints[index].z).origin
			bounce_ankle_error = maxf(bounce_ankle_error, ankle.distance_to(bike._pedal_ankle_target(index)))
	_check(bike.global_position.z < -5.0 and bike.is_on_floor() and chassis_rise > 0.035 and chassis_rise <= 0.075,
		"50 mm road bump is crossed with %.1f mm chassis rise and grounded recovery" % [chassis_rise * 1000.0])
	_check(tire > 0.001 and tire <= 0.0141 and saddle > 0.001 and saddle <= 0.0241
		and absf(cg_drop - saddle * 72.0 / 90.2) < 0.001 and absf(load.saddle.x) < 0.002
		and bounce_ankle_error < 0.003 and absf(bike.rotation.z) < 0.01,
		"Bump peaks are %.1f mm tire, %.1f mm saddle, %.1f mm center drop and %.3f mm maximum ankle error"
		% [tire * 1000.0, saddle * 1000.0, cg_drop * 1000.0, bounce_ankle_error * 1000.0])

	bike.reset_to(Transform3D(Basis.IDENTITY, Vector3(-6.0, 0.92, 0.0)))
	bike.set_controls(0.0, 0.0, false)
	var was_airborne := false
	var airborne_heave := 0.0
	var landing_saddle := 0.0
	for frame in 70:
		await physics_frame
		if bike.is_on_floor():
			landing_saddle = maxf(landing_saddle, load.saddle.x)
		else:
			was_airborne = true
			airborne_heave = maxf(airborne_heave, absf(bike.lean_visual.position.y))
	_check(was_airborne and airborne_heave < 0.002 and landing_saddle > 0.004 and landing_saddle <= 0.0241
		and bike.is_on_floor() and absf(load.saddle.x) < 0.002,
		"Drop test keeps the frame with the airborne chassis and damps a %.1f mm saddle landing" % [landing_saddle * 1000.0])

	_box(terrain, Vector3(6.0, 0.0475, -2.4), Vector3(4.0, 0.095, 0.85))
	bike.reset_to(Transform3D(Basis.IDENTITY, Vector3(6.0, 0.56, 0.0)))
	await _ticks(15)
	bike.set_controls(1.0, 0.0, false)
	await _ticks(180)
	_check(bike.global_position.z > -1.98 and bike.get_speed_mps() < 0.1,
		"95 mm square curb blocks the bicycle at the 75 mm climb limit")
	bike.set_driver_active(false)
	_check(absf(bike.chassis_mass - 18.2) < 0.001 and not bike.rider.visible,
		"Dismount removes the rider mass and hides the rider")
	terrain.queue_free()
	print("BICYCLE_HANDLING %d checks, %d failures" % [_checks, _failures])
	await process_frame
	quit(1 if _failures else 0)


func _box(parent: Node3D, center: Vector3, size: Vector3) -> void:
	var shape := BoxShape3D.new()
	shape.size = size
	var collision := CollisionShape3D.new()
	collision.shape = shape
	var body := StaticBody3D.new()
	body.position = center
	body.add_child(collision)
	parent.add_child(body)


func _ticks(count: int) -> void:
	for frame in count:
		await physics_frame


func _check(passed: bool, description: String) -> bool:
	_checks += 1
	if not passed:
		_failures += 1
	print("%s %s" % ["PASS" if passed else "FAIL", description])
	return passed
