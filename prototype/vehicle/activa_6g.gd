extends "res://vehicle/phase1_two_wheeler.gd"
## 2020 Activa 6G DLX. Metres, seconds and radians inside the controller.

const Drive := preload("res://vehicle/activa_6g_dynamics.gd")
const Visual := preload("res://vehicle/activa_6g_visual.gd")
const Impact := preload("res://vehicle/activa_6g_impact.gd")
const Scuffs := preload("res://vehicle/activa_6g_scuffs.gd")
const ROAD_GRAVITY := 9.81
const REAR_CONTACT := Drive.WHEELBASE_M * 0.5
const STEERING_RATE := deg_to_rad(125.0)
const ROAD_GRIP := 0.79
const LEAN_ACCEL := 5.8
const RIDE_PROFILE := "res://vehicle/models/activa_6g_instruments.json"

# Surface authors may set tire_grip on a floor collider. 1 is dry paved road.
var tire_grip := 1.0
var side_slip_mps := 0.0
var steering_radians := 0.0
var front_roll_radians := 0.0
var rear_roll_radians := 0.0
var front_wheel_speed_mps := 0.0
var rear_wheel_speed_mps := 0.0
var downed := false

var _model: Visual
var _impact := Impact.new()
var _scuffs := Scuffs.new()
var _lateral_speed := 0.0
var _roll_front := 0.0
var _roll_rear := 0.0
var _fall_side := 1.0
var _fall_hold := 0.0
var _bump_pitch := 0.0
var _impact_roll := 0.0
var _impact_yaw := 0.0
var _surface_grip := 1.0
var _posed_steering := NAN
var _turn_contact := KinematicCollision3D.new()


func _init() -> void:
	super()
	name = "HondaActiva6G"
	vehicle_label = "Honda Activa 6G"
	chassis_mass = Drive.KERB_MASS_KG
	exit_side_offset = 1.0
	follow_distance = 5.6
	max_forward_speed = Drive.MAX_SPEED_MPS
	max_reverse_speed = Drive.PADDLE_SPEED_MPS
	max_curb_rise = 0.175
	safe_margin = 0.012
	visual_steering_angle = Drive.STEERING_LOCK
	wheel_radius = Drive.FRONT_RADIUS_M
	max_lean_radians = deg_to_rad(31.0)
	_build_collision(Vector3(0.697, 1.63, 1.83), Vector3(0, 0.315, 0.033))
	# Tilt around the wheel contact line and place the authored model at ground height.
	lean_visual.position.y = -0.50
	var profile := _read_ride_profile()
	var physics: Variant = profile.get("physics")
	if physics is Dictionary:
		_configure_ride_load(physics)
	var instruments: Variant = profile.get("instruments", {})
	_model = Visual.new(instruments if instruments is Dictionary else {},
		profile.get("right_grip_center_gltf_m"), profile.get("right_grip_inward_gltf"))
	lean_visual.add_child(_model)
	# Center the sandal soles on the flat step, behind the molded front cover.
	_build_rider(Vector3(0, 0.880, 0.195), Vector3(0.121, 0.367, -0.047), true)


func _ready() -> void:
	super._ready()
	ride_instruments = _model.ride_instruments
	_update_ride_readout(0.0, 0.0)
	_sync_rig()


static func _read_ride_profile() -> Dictionary:
	var file := FileAccess.open(RIDE_PROFILE, FileAccess.READ)
	if file == null or file.get_length() > 32 * 1024:
		return {}
	var profile: Variant = JSON.parse_string(file.get_as_text())
	return profile if profile is Dictionary else {}


func can_refuel() -> bool:
	return not downed and super.can_refuel()


func set_driver_active(active: bool) -> void:
	super.set_driver_active(active)
	if ride_load == null:
		chassis_mass = Drive.KERB_MASS_KG + (Drive.DEFAULT_RIDER_MASS_KG if active else 0.0)
	if not active:
		_lateral_speed = 0.0
		side_slip_mps = 0.0


func _apply_stationary_pose(pose: Transform3D) -> bool:
	if not super._apply_stationary_pose(pose):
		return false
	_lateral_speed = 0.0
	side_slip_mps = 0.0
	steering_radians = 0.0
	front_roll_radians = 0.0
	rear_roll_radians = 0.0
	front_wheel_speed_mps = 0.0
	rear_wheel_speed_mps = 0.0
	_roll_front = 0.0
	_roll_rear = 0.0
	_bump_pitch = 0.0
	_impact_roll = 0.0
	_impact_yaw = 0.0
	_surface_grip = 1.0
	downed = false
	_fall_hold = 0.0
	lean_visual.rotation = Vector3.ZERO
	if is_node_ready():
		_sync_rig()
	return true


func _physics_process(delta: float) -> void:
	if not global_position.is_finite() or global_position.y < FALL_RESET_Y:
		recover_to(_home_transform)
		return
	_impact.advance(delta)
	var grounded := is_on_floor()
	var powered := driver_active and not downed
	var braking := _braking or not powered
	var throttle := _fueled_throttle(_throttle) if powered else 0.0
	var old_speed := _signed_speed
	var old_forward := -global_basis.z
	var old_right := global_basis.x
	var velocity_in_plane := old_forward * old_speed + old_right * _lateral_speed
	var road_accel := ROAD_GRIP * ROAD_GRAVITY * clampf(tire_grip * _surface_grip, 0.18, 1.20)
	if downed:
		road_accel *= 0.49 # Sliding plastic and metal after a tip-over.
	var speed := absf(old_speed)
	var max_steer := Drive.steering_limit(speed, LEAN_ACCEL) if powered else 0.0
	var target := clampf(_steering + _damage_steering_pull(), -1.0, 1.0) * max_steer if powered else 0.0
	steering_radians = move_toward(steering_radians, target, delta * STEERING_RATE)
	var front_contact := Drive.front_contact(steering_radians)
	var yaw_request := old_speed * Drive.turn_curvature(steering_radians, front_contact) if powered and grounded else 0.0
	var turn_demand := speed * absf(yaw_request)
	# Under speed and braking, share the available tyre force between cornering and stopping.
	var normal := get_floor_normal() if grounded else Vector3.UP
	var grade := -old_forward.dot(normal) / maxf(0.3, normal.y)
	# The drivetrain supplies the dry demand. The contact patch caps actual force below.
	var drive_target := Drive.step_longitudinal_speed(old_speed, throttle, braking, chassis_mass, 1.0 - _damage, 1.0, delta)
	var drive_accel := (drive_target - old_speed) / delta
	var driven_accel := clampf(drive_accel, -road_accel, road_accel) if grounded else 0.0
	# The CVT stays rear-driven. Estimate available launch grip at the rear
	# contact from the rider and fuel load while retaining the linked brakes.
	if ride_load != null and grounded and throttle > 0.05 and driven_accel > 0.0:
		var rear_share := 1.0 - ride_load.front_load_share(driven_accel, Drive.WHEELBASE_M)
		driven_accel = minf(driven_accel, road_accel * rear_share)
	var grip := sqrt(maxf(0.0, road_accel * road_accel - driven_accel * driven_accel))
	var yaw_rate := yaw_request
	if turn_demand > grip and speed > 0.25:
		# Less tyre force changes course while momentum carries the scooter wide.
		yaw_rate = lerpf(yaw_request, signf(yaw_request) * grip / speed, 0.82)
	var arc_weight := (1.0 - smoothstep(1.7, 3.0, speed)) * smoothstep(0.0, 1.0, grip - turn_demand) \
		if powered and grounded and is_zero_approx(_impact_yaw) and _impact_drift.is_zero_approx() else 0.0
	yaw_rate += _impact_yaw
	_impact_yaw = move_toward(_impact_yaw, 0.0, 2.8 * delta)
	if grounded and not is_zero_approx(yaw_rate):
		var applied_yaw := -yaw_rate * delta
		var steered := global_transform.rotated_local(Vector3.UP, applied_yaw)
		if not _turn_blocked(steered):
			rotate_y(applied_yaw)
		else:
			yaw_rate = 0.0
	var forward := -global_basis.z
	var right := global_basis.x
	var neutral_side := yaw_rate * REAR_CONTACT
	var side_input := velocity_in_plane.dot(right)
	if grounded:
		if downed:
			var sliding := velocity_in_plane.move_toward(Vector3.ZERO, road_accel * delta)
			_lateral_speed = sliding.dot(right)
			_signed_speed = sliding.dot(forward)
		else:
			var lateral_rate := minf(grip, 8.5 * absf(side_input - neutral_side))
			_lateral_speed = lerpf(move_toward(side_input, neutral_side, lateral_rate * delta), neutral_side, arc_weight)
			if braking and absf(old_speed) < 0.15:
				_lateral_speed = move_toward(_lateral_speed, 0.0, road_accel * delta)
			_signed_speed = old_speed + driven_accel * delta
			if speed > 0.15 or not is_zero_approx(throttle):
				_signed_speed -= ROAD_GRAVITY * grade * delta
			if braking and old_speed * _signed_speed <= 0.0:
				_signed_speed = 0.0
		velocity.y = 0.0
	else:
		velocity.y = maxf(velocity.y - ROAD_GRAVITY * delta, -TERMINAL_FALL_SPEED)
	_impact_drift = _impact_drift.move_toward(Vector3.ZERO, road_accel * delta)
	var carried_impact := _impact_drift
	var motion_correction := Vector3.ZERO
	if arc_weight > 0.0 and not is_zero_approx(yaw_rate):
		# Drive the rear contact along the arc between headings. Move the chassis
		# centre with it by accounting for the displacement of the rear axle.
		var half_turn := yaw_rate * delta * 0.5
		var rear_chord := (old_forward + forward).normalized() * (_signed_speed * sin(half_turn) / half_turn)
		var centre_chord := rear_chord + (forward - old_forward) * (REAR_CONTACT / delta)
		motion_correction = (centre_chord - forward * _signed_speed - right * neutral_side) * arc_weight
	var approach := forward * _signed_speed + right * _lateral_speed + motion_correction + carried_impact
	velocity.x = approach.x
	velocity.z = approach.z
	var before := global_position
	var vertical_in := velocity.y
	var stepped := grounded and _try_step(velocity * delta)
	if not stepped:
		move_and_slide()
		if approach.length_squared() >= 0.01:
			_handle_slide_impacts(approach)
		_read_road_grip()
	var displacement := global_position - before
	var residual := velocity - carried_impact
	if not stepped and not is_on_wall():
		residual -= motion_correction
	_signed_speed = clampf(residual.dot(forward), -max_reverse_speed, max_forward_speed)
	_lateral_speed = residual.dot(right)
	side_slip_mps = _lateral_speed - neutral_side
	var wheel_locked := downed or (braking and absf(drive_accel) > road_accel + 0.2 and speed > 0.8)
	var support_normal := get_floor_normal() if is_on_floor() and not stepped else Vector3.UP
	var wheel_grounded := grounded or is_on_floor()
	_update_activa_wheels(displacement, forward, right, front_contact, yaw_rate, delta, wheel_locked, wheel_grounded, support_normal)
	_advance_ride(front_wheel_speed_mps * delta if wheel_grounded else 0.0,
		throttle > 0.05 and not braking, delta, powered)
	if stepped or (not grounded and is_on_floor() and vertical_in < -1.4):
		_bump_pitch = clampf(displacement.y * 0.36 - vertical_in * 0.012, -0.065, 0.085)
	if not grounded and is_on_floor() and vertical_in < -6.0:
		_resolve_activa_contact(Vector3(0, vertical_in, 0), global_position + forward * front_contact.x + right * front_contact.y,
			Vector3.UP, INF, -1)
	_update_balance(delta, yaw_rate, grip, drive_accel, atan(grade) if grounded else 0.0)


func _turn_blocked(pose: Transform3D) -> bool:
	if not test_move(pose, Vector3.ZERO, _turn_contact, safe_margin * 0.5, true, 4):
		return false
	for index in range(_turn_contact.get_collision_count()):
		if _turn_contact.get_normal(index).y < cos(floor_max_angle):
			return true
	return false


func _handle_slide_impacts(approach: Vector3) -> void:
	var strongest: KinematicCollision3D
	var slot := 0
	var closing := 0.35
	for index in range(get_slide_collision_count()):
		var contact := get_slide_collision(index)
		for body_index in range(contact.get_collision_count()):
			var up_normal := contact.get_normal(body_index)
			if absf(up_normal.y) >= 0.60 or approach.dot(up_normal) >= -0.1:
				continue
			var relative := approach - contact.get_collider_velocity(body_index)
			var normal_speed := -relative.slide(Vector3.UP).dot(up_normal.slide(Vector3.UP).normalized())
			if normal_speed > closing:
				strongest = contact
				slot = body_index
				closing = normal_speed
	if strongest == null:
		return
	var collider := strongest.get_collider(slot) as CollisionObject3D
	if not is_instance_valid(collider):
		return
	var normal := strongest.get_normal(slot)
	var point := strongest.get_position(slot)
	_emit_impact(approach, collider, closing, point, normal)
	if (collider.collision_layer & PERSON_LAYER) != 0:
		return
	var mass := INF
	if collider is RigidBody3D:
		mass = collider.mass
	elif collider.has_method("_receive_vehicle_hit"):
		mass = float(collider.get("chassis_mass"))
	_resolve_activa_contact(approach - strongest.get_collider_velocity(slot), point, normal, mass,
		collider.get_instance_id())
	if closing > 1.0 and collider.has_method("_receive_vehicle_hit"):
		collider._receive_vehicle_hit(closing, point, -normal.slide(Vector3.UP).normalized(), chassis_mass, get_instance_id())


func _receive_vehicle_hit(speed: float, point: Vector3, away: Vector3, other_mass: float, source_id: int = 0) -> float:
	var result := _resolve_activa_contact(-away * speed, point, away, other_mass, source_id, true)
	return float(result.get("partner_fraction", 0.0))


func _resolve_activa_contact(relative: Vector3, point: Vector3, normal: Vector3, mass: float, source_id: int,
		being_struck := false) -> Dictionary:
	var local_point := to_local(point)
	var result := _impact.register_hit(relative, normal, local_point, global_basis.inverse() * normal,
		chassis_mass, mass, source_id)
	_damage = _impact.damage
	var recoil: Vector3 = result["knock_velocity"] if being_struck else result["recoil"]
	_add_impact_drift(recoil)
	var local_impulse: Vector3 = global_basis.inverse() * recoil
	_impact_yaw = clampf(_impact_yaw - local_point.cross(local_impulse).y * 0.80, -1.3, 1.3)
	_impact_roll = clampf(_impact_roll + float(result["roll_kick"]), -0.33, 0.33)
	if float(result["severity"]) > 0.04 and is_node_ready():
		_scuffs.mark(_model, point, normal, float(result["severity"]))
	if bool(result["falls"]) and not downed:
		downed = true
		var direction := signf(float(result["roll_kick"]))
		_fall_side = direction if not is_zero_approx(direction) else (1.0 if steering_radians <= 0.0 else -1.0)
		_fall_hold = 0.9
		set_controls(0.0, 0.0, true)
	return result


func _restore_bodywork() -> void:
	_impact.reset()
	_scuffs.clear()


func _damage_steering_pull() -> float:
	return (_impact.zone_damage[Impact.Zone.RIGHT] - _impact.zone_damage[Impact.Zone.LEFT]) * 0.13


func _read_road_grip() -> void:
	if not is_on_floor():
		return
	for index in range(get_slide_collision_count()):
		var collision := get_slide_collision(index)
		if collision.get_normal().dot(Vector3.UP) < cos(floor_max_angle):
			continue
		var floor_body := collision.get_collider()
		_surface_grip = 1.0
		if is_instance_valid(floor_body):
			var value: Variant = floor_body.get_meta(&"tire_grip", 1.0)
			if (value is float or value is int) and is_finite(float(value)):
				_surface_grip = clampf(float(value), 0.18, 1.20)
		return


func _update_activa_wheels(displacement: Vector3, forward: Vector3, right: Vector3, front_contact: Vector2, yaw: float,
		delta: float, locked: bool, touching: bool, surface_normal: Vector3) -> void:
	if touching:
		var center_speed := displacement.slide(surface_normal) / delta
		var road_forward := forward.slide(surface_normal).normalized()
		var road_right := right.slide(surface_normal).normalized()
		var road_steer := Drive.wheel_road_angle(steering_radians)
		var front_direction := (road_forward * cos(road_steer) + road_right * sin(road_steer)).normalized()
		var front_sweep := yaw * (road_right * front_contact.x - road_forward * front_contact.y)
		front_wheel_speed_mps = (center_speed + front_sweep).dot(front_direction)
		rear_wheel_speed_mps = center_speed.dot(road_forward)
		if locked:
			front_wheel_speed_mps *= 0.25
			rear_wheel_speed_mps *= 0.12
	else:
		front_wheel_speed_mps = move_toward(front_wheel_speed_mps, 0.0, 0.30 * delta)
		rear_wheel_speed_mps = move_toward(rear_wheel_speed_mps, 0.0, 0.30 * delta)
	front_roll_radians += front_wheel_speed_mps * delta / Drive.FRONT_RADIUS_M
	rear_roll_radians += rear_wheel_speed_mps * delta / Drive.REAR_RADIUS_M
	_roll_front = wrapf(front_roll_radians, -PI, PI)
	_roll_rear = wrapf(rear_roll_radians, -PI, PI)


func _update_balance(delta: float, yaw: float, grip: float, drive_accel: float, grade_pitch: float) -> void:
	var lateral_accel := clampf(_signed_speed * yaw, -grip, grip)
	var support := smoothstep(0.25, 2.0, absf(_signed_speed)) if driver_active else 0.0
	var target_roll := clampf(-atan2(lateral_accel, ROAD_GRAVITY), -max_lean_radians, max_lean_radians) * support
	target_roll += _impact_roll
	_impact_roll = move_toward(_impact_roll, 0.0, delta * 0.72)
	if downed:
		_fall_hold = maxf(0.0, _fall_hold - delta)
		target_roll = _fall_side * deg_to_rad(66.0)
		if _fall_hold <= 0.0 and get_speed_mps() < 0.32 and (not driver_active or absf(_throttle) < 0.05):
			downed = false
	_bump_pitch = move_toward(_bump_pitch, 0.0, delta * 0.26)
	var pitch := clampf(-drive_accel * 0.006, -0.030, 0.042) * support if is_on_floor() else 0.0
	var fraction := 1.0 - exp(-lean_response * delta)
	lean_visual.rotation.z = lerpf(lean_visual.rotation.z, target_roll, fraction)
	lean_visual.rotation.x = lerpf(lean_visual.rotation.x, grade_pitch + pitch + _bump_pitch, fraction)
	_sync_rig()


func _sync_rig() -> void:
	_model.set_pose(steering_radians, _roll_front, _roll_rear)
	if not is_equal_approx(_posed_steering, steering_radians):
		_posed_steering = steering_radians
		_cockpit.rotation.y = -steering_radians
		_pose_grip()


func _rider_grip(side: float) -> Transform3D:
	return _model.grip_transform(side)
