extends RefCounted
## Activa kinematic contact response. Speeds are m/s, masses kg and roll angles radians.
## Bodywork and loss-of-balance thresholds are gameplay calibration.

enum Zone { FRONT, REAR, LEFT, RIGHT }

const BODYWORK_DELTA_V := 2.5
const CONTACT_DEADBAND := 0.22
const HIT_HOLDOFF := 0.18
const MAX_DAMAGE := 0.92

var damage := 0.0
var zone_damage := PackedFloat32Array([0.0, 0.0, 0.0, 0.0])

var _elapsed := 0.0
var _last_source: Array[int] = [0, 0, 0, 0]
var _next_hit: Array[float] = [0.0, 0.0, 0.0, 0.0]


func advance(delta: float) -> void:
	_elapsed += delta


func reset() -> void:
	damage = 0.0
	zone_damage.fill(0.0)
	_last_source.fill(0)
	_next_hit.fill(0.0)
	_elapsed = 0.0


func register_hit(relative_velocity: Vector3, normal: Vector3, local_point: Vector3,
		local_normal: Vector3, total_mass_kg: float, other_mass_kg: float = INF,
		source_id: int = 0) -> Dictionary:
	var hit := {"closing_speed": 0.0, "delta_v": 0.0, "recoil": Vector3.ZERO,
		"knock_velocity": Vector3.ZERO, "severity": 0.0, "zone": -1, "falls": false,
		"roll_kick": 0.0, "partner_fraction": 0.0, "condition": damage}
	if not relative_velocity.is_finite() or not normal.is_finite() or not local_point.is_finite() \
			or not local_normal.is_finite() or not is_finite(total_mass_kg) or total_mass_kg <= 0.0 \
			or is_nan(other_mass_kg) or other_mass_kg <= 0.0:
		return hit

	var unit_normal := normal.normalized()
	var contact_normal := local_normal.normalized()
	var closing_speed := -relative_velocity.dot(unit_normal)
	if closing_speed <= CONTACT_DEADBAND:
		return hit

	# The mass ratio gives the scooter's share of the normal speed change in
	# an inelastic impact. The kinematic movement handles the blocked travel.
	var normal_share := other_mass_kg / (total_mass_kg + other_mass_kg) if is_finite(other_mass_kg) else 1.0
	var delta_v := closing_speed * normal_share
	var zone := _hit_zone(local_point, contact_normal)
	hit["closing_speed"] = closing_speed
	hit["delta_v"] = delta_v
	hit["zone"] = zone
	hit["partner_fraction"] = 1.0 - normal_share
	if source_id == _last_source[zone] and _elapsed < _next_hit[zone]:
		return hit

	# Maximum recoil is bounded for a character controller. Incoming contacts
	# from other vehicles can also transfer the returned normal motion.
	var away := Vector3(unit_normal.x, 0.0, unit_normal.z)
	hit["recoil"] = away * clampf((delta_v - 1.0) * 0.13, 0.0, 1.55)
	hit["knock_velocity"] = away * minf(delta_v * 0.48, 3.8)
	var lateral := absf(contact_normal.x) * delta_v
	var fore_aft := absf(contact_normal.z) * delta_v
	var lateral_sign := -signf(contact_normal.x) if lateral > 0.35 else signf(local_point.x)
	var lateral_kick := lateral * 5.2 + minf(absf(local_point.x) * fore_aft * 7.5, 9.0)
	hit["roll_kick"] = lateral_sign * deg_to_rad(minf(lateral_kick, 34.0))
	hit["falls"] = lateral >= 3.1 or fore_aft >= (7.4 if zone == Zone.FRONT else 8.5)

	# Impact severity rises with the square of the normal speed change.
	# Landing loads get a separate threshold from a cosmetic bodywork hit.
	var onset := 6.0 if absf(contact_normal.y) > 0.65 else BODYWORK_DELTA_V
	var severity := clampf((delta_v * delta_v - onset * onset) / 120.0, 0.0, 0.9)
	if severity < 0.01 and not hit["falls"]:
		return hit
	_last_source[zone] = source_id
	_next_hit[zone] = _elapsed + HIT_HOLDOFF
	if severity >= 0.01:
		zone_damage[zone] = minf(1.0, zone_damage[zone] + severity)
		damage = minf(MAX_DAMAGE, damage + severity * 0.70)
		hit["severity"] = severity
		hit["condition"] = damage
	return hit


func _hit_zone(point: Vector3, inward: Vector3) -> Zone:
	if absf(inward.x) > 0.64:
		return Zone.LEFT if inward.x > 0.0 else Zone.RIGHT
	if absf(inward.z) > 0.45:
		return Zone.FRONT if inward.z > 0.0 else Zone.REAR
	if absf(point.z) > 0.32:
		return Zone.FRONT if point.z < 0.0 else Zone.REAR
	return Zone.LEFT if point.x < 0.0 else Zone.RIGHT
