extends SceneTree
## Exercise the deployed scooter through fleet spawn, normal controls, and a real collision world.

const Fleet := preload("res://vehicle/ranwar_fleet.gd")
const Activa := preload("res://vehicle/activa_6g.gd")
const Spec := preload("res://vehicle/activa_6g_dynamics.gd")

var _yard := Node3D.new()
var _scooter: Activa
var _checks := 0
var _failures := 0
var _wall_impact_mps := 0.0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.add_child(_yard)
	_solid(Vector3(0.0, -0.20, -120.0), Vector3(240.0, 0.40, 760.0))
	_scooter = Fleet.create(&"scooter") as Activa
	if not _check(_scooter != null, "fleet scooter spawns the Activa controller"):
		await _finish()
		return
	_yard.add_child(_scooter)
	await _place(Vector3.ZERO)
	var skeleton := _scooter.find_children("*", "Skeleton3D", true, false).filter(
		func(node: Node) -> bool: return (node as Skeleton3D).find_bone("Steer") >= 0)
	if not _check(skeleton.size() == 1 and _scooter.vehicle_label == "Honda Activa 6G",
			"fleet scooter mounts the Honda visual skeleton"):
		await _finish()
		return
	var rig := skeleton[0] as Skeleton3D
	await _steering_locks(rig)
	await _turning_circle(rig, -1.0)
	await _turning_circle(rig, 1.0)
	await _place(Vector3.ZERO)
	await _drive_and_brake(rig)
	await _corner_and_slide()
	await _curb_pass()
	await _glancing_contact()
	await _head_on_contact()
	await _vehicle_bump()
	await _place(Vector3.ZERO)
	_check(_scooter.condition_percent() == 100 and not _scooter.downed
		and is_zero_approx(_scooter.front_roll_radians) and is_zero_approx(_scooter.rear_roll_radians)
		and is_zero_approx(_scooter.lean_visual.rotation.z), "reset restores upright handling, wheels and condition")
	await _finish()


func _finish() -> void:
	print("ACTIVA_GAMEPLAY %d checks, %d failures" % [_checks, _failures])
	_yard.queue_free()
	await process_frame
	quit(1 if _failures else 0)


func _steering_locks(rig: Skeleton3D) -> void:
	var steer := rig.find_bone("Steer")
	var front := rig.find_bone("FrontWheel")
	_scooter.set_controls(0.0, 1.0, true)
	await _ticks(35)
	var right_lock := _scooter.steering_radians
	var right_heading := _scooter.global_basis.inverse() * _front_heading(rig)
	_scooter.set_controls(0.0, -1.0, true)
	var previous := right_lock
	var monotonic := true
	var crossed_centre := false
	for tick in range(52):
		await physics_frame
		var shaft := _scooter.steering_radians
		monotonic = monotonic and shaft <= previous + 0.00001
		crossed_centre = crossed_centre or (previous >= 0.0 and shaft < 0.0)
		previous = shaft
	var left_heading := _scooter.global_basis.inverse() * _front_heading(rig)
	_check(monotonic and crossed_centre and absf(rad_to_deg(right_lock) - 44.939558) < 0.01
		and absf(rad_to_deg(previous) + 44.939558) < 0.01,
		"normal controls sweep from %.4f to %.4f degrees through centre" % [rad_to_deg(right_lock), rad_to_deg(previous)])
	_check(absf(rad_to_deg(atan2(right_heading.x, -right_heading.z)) - 41.513371) < 0.02
		and absf(rad_to_deg(atan2(left_heading.x, -left_heading.z)) + 41.513371) < 0.02,
		"the imported wheel reaches both 41.513-degree road headings")
	var steer_rest := rig.get_bone_global_rest(steer)
	var steer_delta := rig.get_bone_global_pose(steer).basis * steer_rest.basis.inverse()
	var axis := steer_delta.get_rotation_quaternion().get_axis()
	var caster := rad_to_deg(atan2(-axis.x, axis.y))
	var trail := steer_rest.origin.x - steer_rest.origin.y * axis.x / axis.y - rig.get_bone_global_rest(front).origin.x
	_check(absf(caster - 27.5) < 0.01 and absf(trail - 0.072) < 0.0002,
		"imported steering pivot retains %.3f degrees caster and %.2fmm trail" % [caster, trail * 1000.0])
	_scooter.set_controls(0.0, 1.0, true)
	await _ticks(52)
	_check(absf(_scooter.steering_radians - right_lock) < 0.0001,
		"normal controls return from left to right lock at a standstill")


func _wheel_frame(rig: Skeleton3D) -> Transform3D:
	# Measure the imported rig on the physics chassis, with display-only lean and pitch removed.
	var lean := _scooter.lean_visual
	return _scooter.global_transform * Transform3D(Basis.IDENTITY, lean.position) \
		* lean.global_transform.affine_inverse() * rig.global_transform


func _front_axle(rig: Skeleton3D) -> Vector3:
	var front := rig.find_bone("FrontWheel")
	var local_axle := rig.get_bone_global_rest(front).basis.inverse() * Vector3.FORWARD
	return (_wheel_frame(rig).basis * rig.get_bone_global_pose(front).basis * local_axle).normalized()


func _front_heading(rig: Skeleton3D) -> Vector3:
	var direction := Vector3.UP.cross(_front_axle(rig)).normalized()
	return direction if direction.dot(-_scooter.global_basis.z) > 0.0 else -direction


func _front_contact_xz(rig: Skeleton3D) -> Vector2:
	var hub := _wheel_frame(rig) * rig.get_bone_global_pose(rig.find_bone("FrontWheel")).origin
	var patch := hub - Vector3.UP.slide(_front_axle(rig)).normalized() * Spec.FRONT_RADIUS_M
	return Vector2(patch.x, patch.z)


func _turning_circle(rig: Skeleton3D, direction: float) -> void:
	await _place(Vector3(18.0 * direction, 0.0, 10.0))
	var points := PackedVector2Array()
	var sweep := 0.0
	var last_yaw := 0.0
	var heading_samples := PackedVector2Array()
	var peak_slip := 0.0
	var peak_speed := 0.0
	for tick in range(900):
		# Feed ordinary analogue throttle and hold 4.5 km/h on level dry ground.
		var speed := _scooter.get_speed_mps()
		_scooter.set_controls(clampf(0.09 + 0.7 * (1.25 - speed), 0.02, 0.65), direction, false)
		await physics_frame
		if tick < 120:
			last_yaw = _scooter.rotation.y
			continue
		sweep -= direction * angle_difference(last_yaw, _scooter.rotation.y)
		last_yaw = _scooter.rotation.y
		var patch := _front_contact_xz(rig)
		if sweep >= heading_samples.size() * TAU / 3.0 and heading_samples.size() < 3:
			heading_samples.append(patch)
		points.append(patch)
		peak_slip = maxf(peak_slip, absf(_scooter.side_slip_mps))
		peak_speed = maxf(peak_speed, speed)
		if sweep >= TAU:
			break
	var side := "right" if direction > 0.0 else "left"
	if not _check(sweep >= TAU and heading_samples.size() == 3, "%s lock completes a driven 360-degree turn" % side):
		return
	var a := heading_samples[0]
	var b := heading_samples[1] - a
	var c := heading_samples[2] - a
	var det := 2.0 * b.cross(c)
	if absf(det) < 0.001:
		_check(false, "%s lock contact samples form a circle" % side)
		return
	var centre := a + Vector2(b.length_squared() * c.y - c.length_squared() * b.y,
		b.x * c.length_squared() - c.x * b.length_squared()) / det
	var radius := centre.distance_to(a)
	var residual := 0.0
	for point in points:
		residual = maxf(residual, absf(point.distance_to(centre) - radius))
	_check(absf(radius - 1.96) < 0.015 and residual < 0.01 and peak_slip < 0.02
		and _scooter.front_wheel_speed_mps > _scooter.rear_wheel_speed_mps and _scooter.condition_percent() == 100,
		"%s lock follows %.4fm radius at %.2fkm/h (%.1fmm max fit error, %.3fm/s rear slip)"
		% [side, radius, peak_speed * 3.6, residual * 1000.0, peak_slip])


func _drive_and_brake(rig: Skeleton3D) -> void:
	var front := rig.find_bone("FrontWheel")
	var rear := rig.find_bone("RearWheel")
	if not _check(front >= 0 and rear >= 0 and rig.get_bone_count() == 6, "the optical and two wheel pivots are present"):
		return
	var front_rest := rig.get_bone_pose_rotation(front)
	var rear_rest := rig.get_bone_pose_rotation(rear)
	var start := _scooter.position
	var t := await _accelerate_to(60.0 / 3.6)
	var path := start.z - _scooter.position.z
	var front_path := _scooter.front_roll_radians * Spec.FRONT_RADIUS_M
	var rear_path := _scooter.rear_roll_radians * Spec.REAR_RADIUS_M
	_check(t > 9.7 and t < 10.9, "0–60 km/h took %.3fs" % t)
	_check(absf(front_path - path) < 0.03 and absf(rear_path - path) < 0.03
		and _scooter.rear_roll_radians > _scooter.front_roll_radians,
		"both wheel angles match %.3fm of real travel using the separate radii" % path)
	_check(front_rest.angle_to(rig.get_bone_pose_rotation(front)) > 0.04
		and rear_rest.angle_to(rig.get_bone_pose_rotation(rear)) > 0.04,
		"both imported bones are driven through the gameplay rig")
	_scooter.set_controls(0.0, 0.0, true)
	start = _scooter.position
	for tick in range(300):
		if _scooter.get_speed_mps() < 0.02:
			break
		await physics_frame
	path = start.z - _scooter.position.z
	_check(path > 24.0 and path < 28.0 and _scooter.get_speed_mps() < 0.02,
		"60–0 km/h took %.3fm on level dry ground" % path)
	start = _scooter.position
	var forward_roll := _scooter.front_roll_radians
	_scooter.set_controls(-1.0, 0.0, false)
	await _ticks(110)
	_check(_scooter.position.z - start.z > 0.9 and _scooter.front_roll_radians < forward_roll
		and absf(_scooter.get_speed_mps() - Spec.PADDLE_SPEED_MPS) < 0.02,
		"parking paddle backs slowly and turns the wheel in reverse")


func _corner_and_slide() -> void:
	var dry := await _corner(Vector3(-30.0, 0.0, 45.0), 1.0)
	var slick := await _corner(Vector3(30.0, 0.0, 45.0), 0.25)
	_check(dry.y > 2.0 and dry.z < -0.10, "normal steering turns right and leans the rider and chassis into the turn")
	_check(slick.x > dry.x * 1.25 and absf(slick.z) < absf(dry.z) * 0.75,
		"slick corner carries more lateral slip (%.2f vs %.2f m/s) with less supported lean" % [slick.x, dry.x])
	_scooter.tire_grip = 1.0


func _corner(origin: Vector3, grip: float) -> Vector3:
	await _place(origin)
	await _accelerate_to(11.0)
	_scooter.tire_grip = grip
	_scooter.set_controls(0.0, 1.0, true)
	var peak_slip := 0.0
	var lean := 0.0
	for tick in range(110):
		await physics_frame
		peak_slip = maxf(peak_slip, absf(_scooter.side_slip_mps))
		lean = minf(lean, _scooter.lean_visual.rotation.z)
	return Vector3(peak_slip, _scooter.position.x - origin.x, lean)


func _curb_pass() -> void:
	var curb := _solid(Vector3(-60.0, 0.04, -9.5), Vector3(4.0, 0.08, 3.0))
	await _place(Vector3(-60.0, 0.0, 0.0))
	var floor_height := _scooter.position.y
	var rise := 0.0
	_scooter.set_controls(0.55, 0.0, false)
	for tick in range(480):
		await physics_frame
		rise = maxf(rise, _scooter.position.y - floor_height)
		if _scooter.position.z < -13.0:
			break
	_check(_scooter.position.z < -13.0 and rise > 0.055 and rise < 0.19
		and _scooter.condition_percent() == 100,
		"an ordinary 8cm curb gives a bump and clears without damage (z %.3fm, rise %.3fm, %d%% condition)"
		% [_scooter.position.z, rise, _scooter.condition_percent()])
	curb.queue_free()


func _glancing_contact() -> void:
	var barrier := _solid(Vector3(0.72, 0.72, -40.0), Vector3(0.4, 1.44, 100.0))
	await _place(Vector3(-1.4, 0.0, 2.0), -0.12)
	_scooter.set_controls(1.0, 0.0, false)
	var grazed := false
	for tick in range(500):
		await physics_frame
		for index in range(_scooter.get_slide_collision_count()):
			if _scooter.get_slide_collision(index).get_collider() == barrier:
				grazed = true
		if grazed and _scooter.position.z < -23.0:
			break
	_check(grazed and _scooter.get_speed_mps() > 4.0 and _scooter.condition_percent() == 100
		and not _scooter.downed, "shallow glancing contact retains tangential travel without a fall or damage")
	barrier.queue_free()


func _head_on_contact() -> void:
	var wall := _solid(Vector3(18.0, 0.72, -28.0), Vector3(4.0, 1.44, 0.70))
	_scooter.impacted.connect(_observe_impact)
	await _place(Vector3(18.0, 0.0, 0.0))
	_scooter.set_controls(1.0, 0.0, false)
	for tick in range(480):
		await physics_frame
		if _scooter.condition_percent() < 100:
			break
	var after_hit := _scooter.condition_percent()
	_check(_wall_impact_mps > 7.4 and after_hit < 85 and _scooter.downed and _scooter.position.z > -27.0,
		"hard wall contact stops solid travel and tips the scooter (%.2fm/s, %d%% condition)" % [_wall_impact_mps, after_hit])
	_scooter.set_controls(0.0, 0.0, true)
	await _ticks(30)
	var front_stop := _scooter.front_roll_radians
	var rear_stop := _scooter.rear_roll_radians
	await _ticks(30)
	_check(_scooter.condition_percent() == after_hit and _scooter.get_speed_mps() < 0.05
		and absf(_scooter.front_roll_radians - front_stop) < 0.025
		and absf(_scooter.rear_roll_radians - rear_stop) < 0.025,
		"contact does not repeatedly damage or spin the stopped wheels")
	wall.queue_free()
	_scooter.impacted.disconnect(_observe_impact)


func _vehicle_bump() -> void:
	await _place(Vector3(0.0, 0.0, 35.0), 0.0, false)
	var car := Fleet.create(&"hatch")
	_yard.add_child(car)
	car.reset_to(Transform3D(Basis(Vector3.UP, -PI / 2.0), Vector3(-23.0, 0.55, 35.0)))
	await _ticks(8)
	car.set_driver_active(true)
	car.set_controls(1.0, 0.0, false)
	for tick in range(360):
		await physics_frame
		if _scooter.downed:
			break
	car.set_driver_active(false)
	var after_hit := _scooter.condition_percent()
	await _ticks(20)
	_check(_scooter.position.x > 0.12 and absf(_scooter.lean_visual.rotation.z) > 0.42 and after_hit < 75
		and _scooter.condition_percent() == after_hit,
		"a heavier vehicle's side bump transfers motion, tips over the scooter and damages it once")
	car.queue_free()


func _accelerate_to(target_mps: float) -> float:
	_scooter.set_controls(1.0, 0.0, false)
	for tick in range(1200):
		if _scooter.get_speed_mps() >= target_mps:
			return float(tick) / Engine.physics_ticks_per_second
		await physics_frame
	return INF


func _place(position: Vector3, yaw: float = 0.0, active: bool = true) -> void:
	_scooter.set_driver_active(active)
	_scooter.reset_to(Transform3D(Basis(Vector3.UP, yaw), position + Vector3.UP * 0.55))
	await _ticks(9)


func _ticks(count: int) -> void:
	for tick in range(count):
		await physics_frame


func _solid(position: Vector3, size: Vector3) -> StaticBody3D:
	var body := StaticBody3D.new()
	var collider := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	collider.shape = box
	body.add_child(collider)
	body.position = position
	_yard.add_child(body)
	return body


func _observe_impact(_vehicle: CharacterBody3D, _collider: Object, closing_speed: float) -> void:
	_wall_impact_mps = maxf(_wall_impact_mps, closing_speed)


func _check(result: bool, detail: String) -> bool:
	_checks += 1
	if result:
		print("PASS ", detail)
	else:
		_failures += 1
		push_error("FAIL " + detail)
	return result
