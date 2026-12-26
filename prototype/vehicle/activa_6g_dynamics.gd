extends RefCounted
## Level-road longitudinal model. The vehicle controller owns ground contact, slopes and lateral grip.
## Honda India launch DLX brochure, p. 9: mass, wheelbase, tyres and engine maxima.
## https://deccanhonda.in/wp-content/uploads/2021/01/573-Activa-6G.pdf#page=9
## Honda SCV110 II ID owner's manual, p. 95: primary and final reduction.
## https://s3-ap-southeast-1.amazonaws.com/assetsin.izmocars.com/userfiles/104202/Manual/Manual%20pdf/Activa_6G__K0PA__English.pdf#page=98
## ZigWheels DLX road test, 2022: 10.31 s at 0–60 km/h and 25.99 m at 60–0 km/h.
## https://www.zigwheels.com/reviews-advice/reviews/honda-activa-6g-road-test-review-fuel-efficiency-comfort-features-and-more/45996/

const KERB_MASS_KG := 107.0
const DEFAULT_RIDER_MASS_KG := 75.0
const WHEELBASE_M := 1.260
const FRONT_RADIUS_M := 0.2334 # 90/90-12
const REAR_RADIUS_M := 0.217 # 90/100-10
const CASTER := deg_to_rad(27.5)
const TRAIL_M := 0.072
const STEERING_LOCK := deg_to_rad(44.939558)
const PEAK_TORQUE_NM := 8.79
const PEAK_TORQUE_RPM := 5250.0
const PEAK_POWER_W := 5730.0
const PEAK_POWER_RPM := 8000.0
const PRIMARY_LOW_RATIO := 2.551
const FINAL_REDUCTION := 10.208
const MAX_SPEED_MPS := 85.0 / 3.6 # Gameplay cap consistent with published road-test listings.
const PADDLE_SPEED_MPS := 1.25 # On-foot backing manoeuvre at the controls.

const _GRAVITY := 9.80665
const _REFERENCE_MASS_KG := KERB_MASS_KG + DEFAULT_RIDER_MASS_KG
const _TRANSMISSION_EFFICIENCY := 0.78
const _ROLLING_RESISTANCE := 0.014
const _ROAD_GRIP := 0.86
const _WHEEL_POWER_W := PEAK_POWER_W * _TRANSMISSION_EFFICIENCY
const _LOW_GEAR_FORCE_N := PEAK_TORQUE_NM * PRIMARY_LOW_RATIO * FINAL_REDUCTION * _TRANSMISSION_EFFICIENCY / REAR_RADIUS_M
# Use the rated wheel-power equilibrium to tune the combined rider/scooter drag coefficient.
const _AIR_DRAG := (_WHEEL_POWER_W / MAX_SPEED_MPS - _REFERENCE_MASS_KG * _GRAVITY * _ROLLING_RESISTANCE) / (MAX_SPEED_MPS * MAX_SPEED_MPS)
const _BRAKE_FORCE_N := _REFERENCE_MASS_KG * 4.97
const _COAST_DRAG_N := 14.0
const _PADDLE_ACCEL_MPS2 := 1.15
const _CASTER_SIN := sin(CASTER)
const _CASTER_COS := cos(CASTER)


static func wheel_road_angle(shaft: float) -> float:
	# The wheel plane meets the road perpendicular to the projected axle.
	return atan2(_CASTER_COS * sin(shaft), cos(shaft))


static func front_contact(shaft: float) -> Vector2:
	# Coordinates forward and right of the chassis midpoint. Rotate the hub
	# around the caster axis, then find the lowest point of the tilted tyre.
	var sweep := sin(shaft)
	var axle := Vector3(-_CASTER_COS * sweep, cos(shaft), -_CASTER_SIN * sweep)
	var hub_offset := FRONT_RADIUS_M * _CASTER_SIN - TRAIL_M * _CASTER_COS
	var tyre_offset := FRONT_RADIUS_M * axle.z / Vector2(axle.x, axle.y).length()
	return Vector2(
		WHEELBASE_M * 0.5 + hub_offset * _CASTER_COS * (axle.y - 1.0) + tyre_offset * axle.x,
		hub_offset * sweep + tyre_offset * axle.y)


static func turn_curvature(shaft: float, contact: Vector2) -> float:
	# The instantaneous centre lies on the rear axle and the front tyre normal.
	var heading := wheel_road_angle(shaft)
	return sin(heading) / ((contact.x + WHEELBASE_M * 0.5) * cos(heading) + contact.y * sin(heading))


static func steering_limit(speed: float, lean_accel: float) -> float:
	var speed_squared := speed * speed
	if speed_squared * turn_curvature(STEERING_LOCK, front_contact(STEERING_LOCK)) <= lean_accel:
		return STEERING_LOCK
	var low := 0.0
	var high := STEERING_LOCK
	for step in range(14):
		var shaft := (low + high) * 0.5
		if speed_squared * turn_curvature(shaft, front_contact(shaft)) > lean_accel:
			high = shaft
		else:
			low = shaft
	return low


static func step_longitudinal_speed(
		speed_mps: float, throttle: float, braking: bool, mass_kg: float,
		condition: float, grip: float, delta: float) -> float:
	# Grip is the fraction of dry-road traction left after the controller allocates cornering grip.
	var speed := absf(speed_mps)
	var state := clampf(condition, 0.0, 1.0)
	var traction := clampf(grip, 0.0, 1.0)
	var mass := maxf(mass_kg, KERB_MASS_KG)
	var tyre_force_limit := mass * _GRAVITY * _ROAD_GRIP * traction
	var road_load := mass * _GRAVITY * _ROLLING_RESISTANCE + _AIR_DRAG * speed * speed

	# Opposite input slows the scooter to a stop before forward drive or backing can begin.
	if braking or speed_mps * throttle < 0.0:
		var brake_force := minf(_BRAKE_FORCE_N * lerpf(0.75, 1.0, state), tyre_force_limit)
		return move_toward(speed_mps, 0.0, (brake_force + road_load) / mass * delta)
	if throttle < 0.0:
		return move_toward(speed_mps, PADDLE_SPEED_MPS * throttle, _PADDLE_ACCEL_MPS2 * traction * delta)
	if is_zero_approx(throttle):
		var engine_drag := _COAST_DRAG_N * smoothstep(1.3, 3.5, speed)
		return move_toward(speed_mps, 0.0, (road_load + engine_drag) / mass * delta)

	# The launch clutch limits torque transfer. The CVT then pulls against available wheel power.
	var coupling := lerpf(0.21, 0.53, smoothstep(0.0, 3.0, speed))
	var available_force := minf(_LOW_GEAR_FORCE_N * coupling, _WHEEL_POWER_W / maxf(speed, 1.0))
	var drive_force := minf(available_force * throttle * lerpf(0.42, 1.0, state), tyre_force_limit)
	var next_speed := maxf(0.0, speed + (drive_force - road_load) / mass * delta)
	return minf(next_speed, maxf(speed, MAX_SPEED_MPS))
