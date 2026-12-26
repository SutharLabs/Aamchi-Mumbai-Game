extends "res://vehicle/phase1_two_wheeler.gd"
## Prepared motorcycle or scooter with the shared seated rider and measured wheel pivots.

var _front_brake_locked := false
var _rear_brake_locked := false


func _init(prepared: LicensedVehicleVisual) -> void:
	super()
	_mount_licensed_visual(prepared, lean_visual)
	name = "LicensedTwoWheeler"
	exit_side_offset = 1.02
	follow_distance = 5.6
	max_curb_rise = 0.175
	max_lean_radians = deg_to_rad(29.0)
	var dimensions := prepared.dimensions
	var width := minf(dimensions.x, 0.77)
	_build_collision(Vector3(width, dimensions.y + 0.30, dimensions.z),
		Vector3.UP * (dimensions.y * 0.5 - 0.35))
	var step_through: bool = prepared.profile.get("family") == "Scooter"
	var pedal: bool = prepared.profile.get("pedal", false)
	_cockpit.position = Vector3(0.0, dimensions.y - 0.53, -prepared.wheelbase * 0.33)
	_grip_half_width = width * 0.42
	var hips := prepared.driver_hips
	if not hips.is_finite():
		hips = Vector3(0, dimensions.y * 0.73 - 0.50, prepared.wheelbase * 0.10)
	var ankles := Vector3(width * 0.24, -0.18, -0.12 if step_through else 0.07)
	if prepared.model_id == LicensedVehicleVisual.BULLET_350_ID:
		_cockpit.position = Vector3(0.0, 0.589, -0.372)
		_grip_half_width = 0.338
		ankles = Vector3(0.265, -0.156, 0.124)
	if not prepared.ride_physics.is_empty():
		_configure_ride_load(prepared.ride_physics, prepared.model_id == LicensedVehicleVisual.BULLET_350_ID)
		if ride_load != null:
			ride_load.axle_midpoint_m = prepared.axle_midpoint_m
			ride_load.axle_span_m = prepared.axle_span_m
	ride_instruments = prepared.ride_instruments
	_build_rider(hips, ankles, step_through)
	if pedal:
		max_curb_rise = 0.12


func _rider_grip(side: float) -> Transform3D:
	if licensed_visual.has_authored_grips():
		return lean_visual.global_transform.affine_inverse() * licensed_visual.rider_grip_world(side)
	return super._rider_grip(side)


func _rider_spine_pitch() -> float:
	if licensed_visual.model_id == LicensedVehicleVisual.BULLET_350_ID and licensed_visual.has_authored_grips():
		return -0.16
	return super._rider_spine_pitch()


func set_driver_active(active: bool) -> void:
	super.set_driver_active(active)
	if ride_load == null:
		chassis_mass = float(licensed_visual.profile["mass_kg"]) + (72.0 if active else 0.0)
	if licensed_visual.bullet_mirrors != null:
		licensed_visual.bullet_mirrors.set_rider(active, _rider_model.skeleton)


func _update_longitudinal_speed(throttle: float, braking: bool, delta: float) -> void:
	super._update_longitudinal_speed(_fueled_throttle(throttle), braking, delta)


func _drive_acceleration(throttle_intent: float) -> float:
	if ride_load == null:
		return super._drive_acceleration(throttle_intent)
	var reference_mass := float(licensed_visual.profile["mass_kg"]) + ride_load.rider_mass_kg
	return acceleration * reference_mass / ride_load.mass_kg


func _profile_contact_acceleration(grip: float, demanded: float, speed_before: float,
		throttle_intent: float, braking_intent: bool) -> Vector2:
	_front_brake_locked = false
	_rear_brake_locked = false
	var powered := _fueled_throttle(throttle_intent) > 0.05 and speed_before >= -0.1
	if ride_load == null or not (powered or braking_intent):
		return super._profile_contact_acceleration(grip, demanded, speed_before, throttle_intent, braking_intent)
	var contact := ride_load.contact_patch(grip, demanded, braking_intent, licensed_visual.wheelbase)
	_front_brake_locked = contact.z > 0.0
	_rear_brake_locked = contact.w > 0.0
	return Vector2(contact.x, contact.y)


func _update_profile_wheel_motion(travel: Vector3, axle_travel: Vector3, speed_before: float, throttle_intent: float,
		braking: bool, delta: float) -> void:
	if ride_load == null:
		super._update_profile_wheel_motion(travel, axle_travel, speed_before, throttle_intent, braking, delta)
		return
	var wheel_travel := _rolling_travel(travel, axle_travel)
	if braking and absf(speed_before) >= 0.6:
		if _front_brake_locked:
			wheel_travel.x = 0.0
		if _rear_brake_locked:
			wheel_travel.y = 0.0
	licensed_visual.set_motion(wheel_travel.x, _profile_steering, wheel_travel.y)
	_advance_ride(wheel_travel.x, _fueled_throttle(throttle_intent) > 0.05 and not braking, delta)


func _rolling_travel(travel: Vector3, axle_travel: Vector3) -> Vector2:
	# The front follows its steered heading while the rear follows the frame.
	var floor_normal := get_floor_normal() if is_on_floor() else Vector3.UP
	var forward := -global_basis.z.slide(floor_normal).normalized()
	var steered := forward.rotated(floor_normal, -licensed_visual.road_steering_angle(_profile_steering))
	return Vector2((travel + axle_travel).dot(steered), (travel - axle_travel).dot(forward))
