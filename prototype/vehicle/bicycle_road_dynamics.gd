extends RefCounted
## Loads and compliant contacts for the rigid-frame, rear-drive utility bicycle.

const G := 9.81
const AIR_DENSITY := 1.20
const ROAD_STEP_THRESHOLD := 0.012

var profile: Dictionary
var mass_kg := 0.0
var center := Vector3.ZERO
var front_axle_z := 0.0
var rear_axle_z := 0.0
var axle_span := 0.0
var front_tire := Vector2.ZERO
var rear_tire := Vector2.ZERO
var saddle := Vector2.ZERO
var _dry_center := Vector3.ZERO
var _rider_center := Vector3.ZERO
var _rider_mass := 0.0


func configure(data: Dictionary, front_z: float, rear_z: float) -> bool:
	var limits := {
		"dry_mass_kg": Vector2(10, 40), "rider_mass_kg": Vector2(40, 130),
		"speed_limit_kph": Vector2(10, 48), "reverse_limit_kph": Vector2(2, 8),
		"launch_acceleration_mps2": Vector2(0.5, 3), "brake_deceleration_mps2": Vector2(1.5, 7),
		"dry_grip": Vector2(0.3, 1.2), "front_brake_share": Vector2(0.5, 0.9),
		"max_rider_power_w": Vector2(60, 500), "rolling_resistance": Vector2(0.002, 0.04),
		"drag_area_m2": Vector2(0.15, 1.4), "max_curb_rise_m": Vector2(0.03, 0.12),
		"saddle_frequency_hz": Vector2(2, 8), "saddle_damping_ratio": Vector2(0.3, 0.99),
		"saddle_travel_m": Vector2(0.005, 0.04), "tire_deflection_m": Vector2(0.004, 0.03),
	}
	for key: String in limits:
		var value: Variant = data.get(key)
		var span: Vector2 = limits[key]
		if not _bounded(value, span.x, span.y):
			return false
	_dry_center = _center_from_gltf(data.get("dry_center_gltf_m"))
	_rider_center = _center_from_gltf(data.get("rider_center_gltf_m"))
	axle_span = rear_z - front_z
	if not (_dry_center + _rider_center).is_finite() or axle_span < 0.8 or axle_span > 1.5:
		return false
	profile = data
	front_axle_z = front_z
	rear_axle_z = rear_z
	set_rider(false)
	return true


func set_rider(active: bool) -> void:
	var dry_mass: float = profile["dry_mass_kg"]
	_rider_mass = profile["rider_mass_kg"] if active else 0.0
	mass_kg = dry_mass + _rider_mass
	center = (_dry_center * dry_mass + _rider_center * _rider_mass) / mass_kg
	_update_saddle_center()


func forward_drive_accel(speed: float, effort: float) -> float:
	var one_rider_mass: float = float(profile["dry_mass_kg"]) + float(profile["rider_mass_kg"])
	var launch_force: float = one_rider_mass * float(profile["launch_acceleration_mps2"])
	var power_force: float = float(profile["max_rider_power_w"]) / maxf(0.5, speed)
	return minf(launch_force, power_force) * effort / mass_kg


func resistance_accel(speed: float) -> float:
	return G * float(profile["rolling_resistance"]) \
		+ 0.5 * AIR_DENSITY * float(profile["drag_area_m2"]) * speed * speed / mass_kg


func front_load_share(acceleration: float) -> float:
	return clampf((rear_axle_z - center.z) / axle_span - acceleration * center.y / (G * axle_span), 0.04, 0.96)


func contact_patch(grip: float, requested: float, braking: bool, driving: bool) -> Vector4:
	var front_share := front_load_share(clampf(requested, -grip, grip))
	var front_grip := grip * front_share
	var rear_grip := grip - front_grip
	var front_demand_share: float = profile["front_brake_share"] if braking else (0.0 if driving else front_share)
	var front_demand := absf(requested) * front_demand_share
	var rear_demand := absf(requested) - front_demand
	var front_force := minf(front_grip, front_demand)
	var rear_force := minf(rear_grip, rear_demand)
	var lateral := sqrt(maxf(0.0, front_grip * front_grip - front_force * front_force)) \
		+ sqrt(maxf(0.0, rear_grip * rear_grip - rear_force * rear_force))
	return Vector4(signf(requested) * (front_force + rear_force), lateral,
		float(braking and front_demand > front_grip + 0.2), float(braking and rear_demand > rear_grip + 0.2))


func step_compliance(road_delta: Vector2, speed: float, delta: float) -> void:
	var speed_gain := clampf(absf(speed) / 2.5, 0.0, 1.8)
	var front_rise := _road_impulse(road_delta.x) * speed_gain
	var rear_rise := _road_impulse(road_delta.y) * speed_gain
	var saddle_rate: float = TAU * float(profile["saddle_frequency_hz"])
	var tire_rate := saddle_rate * 2.0
	var damping: float = profile["saddle_damping_ratio"]
	var tire_travel: float = profile["tire_deflection_m"]
	front_tire.y += front_rise * tire_rate * 0.55
	rear_tire.y += rear_rise * tire_rate * 0.55
	saddle.y += (front_rise * 0.40 + rear_rise * 0.75) * saddle_rate
	front_tire = _advance_spring(front_tire, tire_rate, damping, tire_travel, delta)
	rear_tire = _advance_spring(rear_tire, tire_rate, damping, tire_travel, delta)
	saddle = _advance_spring(saddle, saddle_rate, damping, float(profile["saddle_travel_m"]), delta)
	_update_saddle_center()


func reset_compliance() -> void:
	front_tire = Vector2.ZERO
	rear_tire = Vector2.ZERO
	saddle = Vector2.ZERO
	_update_saddle_center()


func _update_saddle_center() -> void:
	center.y = (_dry_center.y * float(profile["dry_mass_kg"]) + (_rider_center.y - saddle.x) * _rider_mass) / mass_kg


func _road_impulse(rise: float) -> float:
	var limit: float = profile["max_curb_rise_m"]
	return clampf(rise, -limit, limit) if absf(rise) > ROAD_STEP_THRESHOLD else 0.0


static func _advance_spring(state: Vector2, rate: float, damping: float, travel: float, delta: float) -> Vector2:
	# Solve the damped oscillator over the timestep so fast tire rebound stays stable at 60 Hz.
	var frequency := rate * sqrt(1.0 - damping * damping)
	var decay := rate * damping
	var envelope := exp(-decay * delta)
	var sine := sin(frequency * delta) / frequency
	var cosine := cos(frequency * delta)
	var next_position := (state.x * cosine + (state.y + decay * state.x) * sine) * envelope
	var next_velocity := (state.y * cosine - (decay * state.y + rate * rate * state.x) * sine) * envelope
	var clamped := clampf(next_position, -0.5 * travel, travel)
	if clamped != next_position and signf(next_velocity) == signf(next_position):
		next_velocity = 0.0
	return Vector2(clamped, next_velocity)


static func _center_from_gltf(value: Variant) -> Vector3:
	if value is Array and value.size() == 3 and _bounded(value[0], -0.7, 0.7) \
			and _bounded(value[1], 0.15, 1.5) and _bounded(value[2], -0.3, 0.3):
		return Vector3(value[2], value[1], -value[0])
	return Vector3.INF


static func _bounded(value: Variant, minimum: float, maximum: float) -> bool:
	return (value is float or value is int) and is_finite(float(value)) and float(value) >= minimum and float(value) <= maximum
