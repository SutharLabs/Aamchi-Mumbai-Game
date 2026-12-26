extends "res://vehicle/licensed_two_wheeler.gd"
## A freewheel separates rolling speed from pedal cadence when the rider eases off.

# The humanoid foot rest pose places the ankle 80 mm above its sole and
# 111 mm behind the ball of the foot. The ball meets the pedal deck.
const ANKLE_FROM_DECK := Vector3(0.0, 0.080, 0.111)
const RideDynamics := preload("res://vehicle/bicycle_road_dynamics.gd")

var _crank: Node3D
var _pedals: Array[Node3D]
var _crank_rest := Basis.IDENTITY
var _pedal_rest: Array[Basis]
var _leg_joints: Array[Vector3i]
var _deck_offset := Vector3.ZERO
var _gear_ratio := 1.0
var _crank_phase := 0.0
var bicycle_ride: RideDynamics
var _front_road := Vector3.INF
var _rear_road := Vector3.INF
var _front_locked := false
var _rear_locked := false
var _rider_rest_height := 0.0


func _init(prepared: LicensedVehicleVisual) -> void:
	super(prepared)
	var drive := prepared.bicycle_drive
	if drive.is_empty():
		return
	_crank = prepared.road_instrument_mount().get_node("Crank") as Node3D
	_pedals = [_crank.get_node("PedalLeft") as Node3D, _crank.get_node("PedalRight") as Node3D]
	_crank_rest = _crank.basis
	for pedal: Node3D in _pedals:
		_pedal_rest.append(pedal.basis)
	var deck: Array = drive["pedal_contact_offset_gltf_m"]
	_deck_offset = Vector3(deck[0], deck[1], deck[2])
	_gear_ratio = float(drive["chainring_teeth"]) / float(drive["rear_sprocket_teeth"])
	if prepared.bicycle_dynamics.is_empty():
		return
	var dynamics := RideDynamics.new()
	var front_z := prepared.road_wheel_position(prepared._front[0]).z
	var rear_z := prepared.road_wheel_position(prepared._rear[0]).z
	if dynamics.configure(prepared.bicycle_dynamics, front_z, rear_z):
		bicycle_ride = dynamics
		var calibration := dynamics.profile
		prepared.wheelbase = dynamics.axle_span
		chassis_mass = dynamics.mass_kg
		max_forward_speed = float(calibration["speed_limit_kph"]) / 3.6
		max_reverse_speed = float(calibration["reverse_limit_kph"]) / 3.6
		acceleration = calibration["launch_acceleration_mps2"]
		brake_deceleration = calibration["brake_deceleration_mps2"]
		_profile_grip = calibration["dry_grip"]
		max_curb_rise = calibration["max_curb_rise_m"]
		max_lean_radians = deg_to_rad(24.0)
		_rider_rest_height = rider.position.y


func _ready() -> void:
	super._ready()
	if _crank == null:
		return
	var rig: Skeleton3D = _rider_model.skeleton
	for label: String in ["Left", "Right"]:
		_leg_joints.append(Vector3i(
			rig.find_bone(label + "UpperLeg"),
			rig.find_bone(label + "LowerLeg"),
			rig.find_bone(label + "Foot")
		))
	_pose_pedal_feet()


func set_driver_active(active: bool) -> void:
	super.set_driver_active(active)
	if bicycle_ride == null:
		return
	bicycle_ride.set_rider(active)
	chassis_mass = bicycle_ride.mass_kg
	_front_road = Vector3.INF
	_rear_road = Vector3.INF


func _apply_stationary_pose(pose: Transform3D) -> bool:
	if not super._apply_stationary_pose(pose):
		return false
	if bicycle_ride != null:
		bicycle_ride.reset_compliance()
		_front_road = Vector3.INF
		_rear_road = Vector3.INF
		lean_visual.position.y = 0.0
		lean_visual.rotation.x = 0.0
		_set_saddle_height(_rider_rest_height)
	return true


func _update_longitudinal_speed(throttle: float, braking: bool, delta: float) -> void:
	if bicycle_ride == null or braking or throttle < -0.05 or (_signed_speed < -0.10 and throttle > 0.05):
		super._update_longitudinal_speed(throttle, braking, delta)
		return
	var speed := absf(_signed_speed)
	var resistance := bicycle_ride.resistance_accel(speed)
	var next_speed := move_toward(_signed_speed, 0.0, resistance * delta)
	if throttle > 0.05:
		var drive_scale := 1.0 - _damage * 0.56
		next_speed += bicycle_ride.forward_drive_accel(speed, throttle * drive_scale) * delta
		next_speed = minf(next_speed, max_forward_speed * drive_scale)
	_signed_speed = next_speed


func _profile_contact_acceleration(grip: float, demanded: float, speed_before: float,
		throttle_intent: float, braking: bool) -> Vector2:
	if bicycle_ride == null:
		return super._profile_contact_acceleration(grip, demanded, speed_before, throttle_intent, braking)
	var propulsion := not braking and absf(throttle_intent) > 0.05 and demanded * throttle_intent > 0.0
	var patch := bicycle_ride.contact_patch(grip, demanded, braking, propulsion)
	_front_locked = bool(patch.z) and absf(speed_before) >= 0.6
	_rear_locked = bool(patch.w) and absf(speed_before) >= 0.6
	return Vector2(patch.x, patch.y)


func _physics_process(delta: float) -> void:
	_front_locked = false
	_rear_locked = false
	var vertical_in := velocity.y
	var grounded_before := is_on_floor()
	super._physics_process(delta)
	if bicycle_ride != null and driver_active:
		_step_road_response(delta, vertical_in if not grounded_before and is_on_floor() else 0.0)


func _update_profile_wheel_motion(travel: Vector3, axle_travel: Vector3, speed_before: float,
		throttle_intent: float, braking: bool, delta: float) -> void:
	if _crank == null:
		super._update_profile_wheel_motion(travel, axle_travel, speed_before, throttle_intent, braking, delta)
		return
	var wheel_travel := _rolling_travel(travel, axle_travel)
	if bicycle_ride == null:
		var locked := braking and absf(speed_before) >= 0.6 and _profile_grip * _profile_surface * 9.81 < brake_deceleration
		if locked:
			wheel_travel = Vector2.ZERO
	else:
		if _front_locked:
			wheel_travel.x = 0.0
		if _rear_locked:
			wheel_travel.y = 0.0
	licensed_visual.set_motion(wheel_travel.x, _profile_steering, wheel_travel.y)
	var rear_travel := wheel_travel.y
	if throttle_intent > 0.05 and not braking and rear_travel > 0.0:
		_crank_phase = fposmod(_crank_phase + rear_travel / (licensed_visual.rear_radius * _gear_ratio), TAU)
		_crank.basis = _crank_rest * Basis(Vector3.BACK, -_crank_phase)
		var counterturn := Basis(Vector3.BACK, _crank_phase)
		for index in _pedals.size():
			_pedals[index].basis = counterturn * _pedal_rest[index]
		_pose_pedal_feet()


func _step_road_response(delta: float, landing_velocity: float) -> void:
	var grounded := is_on_floor()
	var front_contact := _probe_road(bicycle_ride.front_axle_z) if grounded else {}
	var rear_contact := _probe_road(bicycle_ride.rear_axle_z) if grounded else {}
	var rises := Vector2(_step_rise(front_contact, _front_road), _step_rise(rear_contact, _rear_road))
	_front_road = front_contact.get("position", Vector3.INF)
	_rear_road = rear_contact.get("position", Vector3.INF)
	var shock_speed := absf(_signed_speed)
	if landing_velocity < -0.8:
		var landing_rise := minf(-landing_velocity * 0.025, max_curb_rise)
		rises = Vector2(maxf(landing_rise, rises.x), maxf(landing_rise, rises.y))
		shock_speed = maxf(shock_speed, -landing_velocity)
	bicycle_ride.step_compliance(rises, shock_speed, delta)
	var front_deflection := bicycle_ride.front_tire.x
	var rear_deflection := bicycle_ride.rear_tire.x
	var visual_heave := -(front_deflection + rear_deflection) * 0.5
	var axle_height_bias := rear_deflection - front_deflection
	if _front_road.is_finite() and _rear_road.is_finite():
		visual_heave += clampf((_front_road.y + _rear_road.y) * 0.5 + 0.50 - global_position.y,
			-max_curb_rise, max_curb_rise)
		axle_height_bias += _front_road.y - _rear_road.y
	var ground_pitch := clampf(atan2(axle_height_bias, bicycle_ride.axle_span), -0.34, 0.34)
	var smoothing := 1.0 - exp(-20.0 * delta)
	lean_visual.position.y = lerpf(lean_visual.position.y, visual_heave, smoothing)
	lean_visual.rotation.x = lerpf(lean_visual.rotation.x, ground_pitch, smoothing)
	_set_saddle_height(_rider_rest_height - bicycle_ride.saddle.x)


func _probe_road(axle_z: float) -> Dictionary:
	var center := to_global(Vector3(0.0, 0.0, axle_z))
	var query := PhysicsRayQueryParameters3D.create(center + Vector3.UP * 0.20, center - Vector3.UP * 0.88, WORLD_LAYER)
	var result := get_world_3d().direct_space_state.intersect_ray(query)
	if not result.is_empty() and result["normal"].y < cos(floor_max_angle):
		return {}
	return result


static func _step_rise(contact: Dictionary, previous: Vector3) -> float:
	if contact.is_empty() or not previous.is_finite():
		return 0.0
	var point: Vector3 = contact["position"]
	var normal: Vector3 = contact["normal"]
	# Project away the expected grade so a smooth ramp does not re-excite either spring.
	return (point - previous).dot(normal) / normal.y


func _set_saddle_height(height: float) -> void:
	if not is_equal_approx(height, rider.position.y):
		rider.position.y = height
		if is_node_ready():
			_pose_pedal_feet()
			_pose_grip()


func _pedal_ankle_target(index: int) -> Vector3:
	var rig: Skeleton3D = _rider_model.skeleton
	return rig.to_local(_pedals[index].to_global(_deck_offset)) + ANKLE_FROM_DECK


func _pose_pedal_feet() -> void:
	var rig: Skeleton3D = _rider_model.skeleton
	for index in _leg_joints.size():
		var side := -1.0 if index == 0 else 1.0
		var knee := Vector3(side * 0.12, 0.05, -1.0)
		LimbPose.aim(rig, _leg_joints[index], _pedal_ankle_target(index), knee, Quaternion.IDENTITY)
