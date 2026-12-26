extends RefCounted

# The fallback handling yard is retained for legacy physics tests.
const LEGACY_YARD_SLOTS := [
	Vector2(-48, -15), Vector2(-40, -15), Vector2(-32, -15),
	Vector2(-24, -15), Vector2(-16, -15), Vector2(-8, -15),
	Vector2(-48, -24), Vector2(-40, -24), Vector2(-24, -24),
	Vector2(-16, -24), Vector2(-8, -24), Vector2(-47, -33),
	Vector2(-40, -33), Vector2(-20, -33)
]
const LEGACY_YARD_COUNT := 9
const ROADSIDE_COUNT := 4
const BEST_BAY_COUNT := 3
const V1_LAYOUT := "res://world/areas/ranwar_v1/parking.json"


static func load_v1_layout() -> Dictionary:
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(V1_LAYOUT))
	if not data is Dictionary:
		return {}
	var roadside: Variant = data.get("roadside")
	if not roadside is Array or roadside.size() < ROADSIDE_COUNT:
		return {}
	for position: Variant in roadside + [data.get("recovery"), data.get("job_board")]:
		if not position is Array or position.size() != 3:
			return {}
		if not position.all(func(value: Variant) -> bool: return (value is float or value is int) and is_finite(float(value))):
			return {}
	var curbside: Variant = data.get("curbside", [])
	if not curbside is Array:
		return {}
	for bay: Variant in curbside:
		if not bay is Array or bay.size() != 4 or not bay[0] is String or bay[0].is_empty():
			return {}
		if not bay.slice(1).all(func(value: Variant) -> bool: return (value is float or value is int) and is_finite(float(value))):
			return {}
	return data


static func anchor(layout: Dictionary, name: String) -> Vector3:
	var point: Array = layout[name]
	return Vector3(float(point[0]), float(point[2]), float(point[1]))


static func plan(arrival: Vector3, yaw: float, rng: RandomNumberGenerator, layout: Dictionary = {}) -> Array[Transform3D]:
	var use_v1 := not layout.is_empty()
	var result: Array[Transform3D] = []
	if use_v1:
		var roadside: Array = layout["roadside"]
		var choices := _indices(roadside.size(), rng)
		for index in ROADSIDE_COUNT:
			var spot: Array = roadside[choices[index]]
			result.append(Transform3D(Basis(Vector3.UP, deg_to_rad(float(spot[2]))),
				Vector3(float(spot[0]), 0.55, float(spot[1]))))
	else:
		var lot_indices := _indices(LEGACY_YARD_SLOTS.size(), rng)
		for index in LEGACY_YARD_COUNT:
			var lot: Vector2 = LEGACY_YARD_SLOTS[lot_indices[index]]
			var heading := 0.0 if rng.randi_range(0, 1) == 0 else PI
			result.append(Transform3D(Basis(Vector3.UP, heading), Vector3(lot.x, 0.55, lot.y)))
	var west := Vector3.FORWARD.rotated(Vector3.UP, yaw)
	var church_side := Vector3(west.z, 0.0, -west.x)
	for bay_index in _indices(BEST_BAY_COUNT, rng):
		# The third v1 bay needs the wider setback to clear the compound wall.
		var setback := 3.80 if use_v1 and bay_index == 2 else 2.85
		var spot := arrival + west * (13.0 + 7.0 * bay_index) + church_side * setback
		spot.y = 0.55
		result.append(Transform3D(Basis(Vector3.UP, yaw), spot))
	return result


static func _indices(count: int, rng: RandomNumberGenerator) -> Array[int]:
	var order: Array[int] = []
	for index in count:
		order.append(index)
	for index in range(count - 1, 0, -1):
		var other := rng.randi_range(0, index)
		var previous := order[index]
		order[index] = order[other]
		order[other] = previous
	return order
