extends RefCounted
## Fuel, rider load and estimated center of mass in the kinematic tire model.

const GRAVITY := 9.81
const FUEL_ZERO_TOLERANCE_L := 1.0e-8

var capacity_l := 0.0
var density_kg_per_l := 0.0
var front_brake_share := 0.0
var front_drive_share := 0.0
var front_abs := false
var rear_abs := false
var axle_midpoint_m := 0.0
var axle_span_m := 0.0
var low_fuel_l := 0.0
var _city_metres_per_l := 0.0
var _idle_l_per_second := 0.0
var dry_mass_kg := 0.0
var rider_mass_kg := 0.0
var dry_center := Vector3.ZERO
var fuel_center_empty := Vector3.ZERO
var fuel_center_full := Vector3.ZERO
var rider_center := Vector3.ZERO

var fuel_l := 0.0
var odometer_m := 0.0
var mass_kg := 0.0
var center := Vector3.ZERO
var _rider_active := false


func configure(data: Dictionary, bullet_legacy := false, road_vehicle := false) -> bool:
	dry_mass_kg = _number(data.get("dry_mass_kg"), 400.0 if road_vehicle else 55.0, 3000.0 if road_vehicle else 260.0)
	rider_mass_kg = _number(data.get("rider_mass_kg"), 40.0, 120.0)
	capacity_l = _number(data.get("fuel_capacity_l"), 2.0, 120.0 if road_vehicle else 28.0)
	density_kg_per_l = _number(data.get("fuel_density_kg_per_l"), 0.72, 0.87 if road_vehicle else 0.775)
	front_brake_share = _number(data.get("front_brake_share", 0.65 if road_vehicle else null), 0.5, 0.95)
	front_drive_share = _number(data.get("front_drive_share", 0.0), 0.0, 1.0)
	front_abs = bool(data.get("has_front_abs", bullet_legacy))
	rear_abs = bool(data.get("has_rear_abs", false))
	low_fuel_l = _number(data.get("low_fuel_l", 4.0 if bullet_legacy else 0.0), 0.0, capacity_l)
	_city_metres_per_l = _number(data.get("city_km_per_l", 35.0 if bullet_legacy else null),
		5.0 if road_vehicle else 15.0, 110.0) * 1000.0
	_idle_l_per_second = _number(data.get("idle_l_per_hour", 0.35 if bullet_legacy else null),
		0.02, 3.0 if road_vehicle else 1.2) / 3600.0
	dry_center = _center_from_unreal(data.get("dry_center_unreal_cm"), road_vehicle)
	fuel_center_empty = _center_from_unreal(data.get("fuel_center_empty_unreal_cm"), road_vehicle)
	fuel_center_full = _center_from_unreal(data.get("fuel_center_full_unreal_cm"), road_vehicle)
	rider_center = _center_from_unreal(data.get("rider_center_unreal_cm"), road_vehicle)
	if (not is_finite(dry_mass_kg + rider_mass_kg + capacity_l + density_kg_per_l + front_brake_share + front_drive_share
			+ low_fuel_l + _city_metres_per_l + _idle_l_per_second)
			or not (dry_center + fuel_center_empty + fuel_center_full + rider_center).is_finite()):
		return false
	set_fuel_l(capacity_l)
	return true


func set_rider_active(active: bool) -> void:
	_rider_active = active
	_update_load()


func set_fuel_l(litres: float) -> void:
	if is_finite(litres):
		fuel_l = 0.0 if litres <= FUEL_ZERO_TOLERANCE_L else minf(litres, capacity_l)
		_update_load()


func update_travel(front_metres: float, forward_powered: bool, delta: float, engine_running := true) -> void:
	odometer_m += absf(front_metres)
	if _rider_active and engine_running and fuel_l > 0.0:
		# Forward travel under power consumes the distance allowance. Time at
		# idle and short coasting sections use only the idle rate.
		var engine_metres := maxf(front_metres, 0.0) if forward_powered else 0.0
		set_fuel_l(fuel_l - maxf(engine_metres / _city_metres_per_l, _idle_l_per_second * delta))


func fuel_fraction() -> float:
	return fuel_l / capacity_l


func is_low_fuel() -> bool:
	return fuel_l <= low_fuel_l


func contact_patch(grip: float, requested: float, braking: bool, wheelbase: float,
		driving := true) -> Vector4:
	var front_grip := front_load_share(clampf(requested, -grip, grip), wheelbase) * grip
	var rear_grip := grip - front_grip
	var front_share := front_brake_share if braking else front_drive_share
	if not braking and not driving:
		front_share = front_grip / grip if grip > 0.0 else 0.5
	var front_demand := absf(requested) * front_share
	var rear_demand := absf(requested) - front_demand
	var front := minf(front_grip, front_demand)
	var rear := minf(rear_grip, rear_demand)
	var lateral := sqrt(maxf(0.0, front_grip * front_grip - front * front)) \
		+ sqrt(maxf(0.0, rear_grip * rear_grip - rear * rear))
	var front_locked := braking and not front_abs and front_demand > front_grip + 0.2
	var rear_locked := braking and not rear_abs and rear_demand > rear_grip + 0.2
	return Vector4(signf(requested) * (front + rear), lateral, float(front_locked), float(rear_locked))


func front_load_share(accel: float, wheelbase: float) -> float:
	# CG and axle positions share the art origin. Y is height and Z points aft.
	# Forward acceleration unloads the front. Braking transfers load back to it.
	var span := axle_span_m if axle_span_m > 0.0 else wheelbase
	var load_transfer := accel * center.y / (GRAVITY * span)
	return clampf(0.5 - (center.z + axle_midpoint_m) / span - load_transfer, 0.04, 0.96)


func _update_load() -> void:
	var fuel_mass := fuel_l * density_kg_per_l
	var rider_mass := rider_mass_kg if _rider_active else 0.0
	mass_kg = dry_mass_kg + fuel_mass + rider_mass
	var fuel_center := fuel_center_empty.lerp(fuel_center_full, fuel_l / capacity_l)
	center = (dry_center * dry_mass_kg + fuel_center * fuel_mass + rider_center * rider_mass) / mass_kg


static func _center_from_unreal(value: Variant, road_vehicle := false) -> Vector3:
	if value is Array and value.size() == 3:
		var side := 130.0 if road_vehicle else 45.0
		var length := 300.0 if road_vehicle else 100.0
		return Vector3(_number(value[1], -side, side), _number(value[2], 0.0, 180.0 if road_vehicle else 140.0),
			-_number(value[0], -length, length)) / 100.0
	return Vector3.INF


static func _number(value: Variant, low: float, high: float) -> float:
	if (value is int or value is float) and is_finite(float(value)) and float(value) >= low and float(value) <= high:
		return float(value)
	return INF
