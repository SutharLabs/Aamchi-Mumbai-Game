class_name LicensedVehicleVisual
extends Node3D
## Optional assembled CC vehicle. Art uses +X forward; the gameplay chassis uses -Z.

const MODEL_ROOT := "res://vehicle/models/licensed/"
const INDEX_PATH := MODEL_ROOT + "fleet.json"
const MAX_INDEX_BYTES := 256 * 1024
const BULLET_350_ID := &"royal-enfield-bullet-350"
const BICYCLE_ID := &"indian-bicycle"
const BulletMirrors := preload("res://vehicle/bullet_mirror_reflections.gd")
const TwoWheelerInstruments := preload("res://vehicle/two_wheeler_instruments.gd")
const IDS := [
	&"hindustan-ambassador", &"tata-nano", &"mahindra-thar", &"tvs-jupiter-grande",
	&"premier-padmini-taxi", &"ertiga-tour-m", &"tata-ace-gold",
	&"yamaha-rx100", &"pulsar-135-ls-2", &"royal-enfield-classic-350", BICYCLE_ID,
	&"sai-rickshaw", &"bhushan-rickshaw", &"bajaj-re-v2", &"best-electric-ac-bus", BULLET_350_ID,
]
const FRONT_NAMES := [&"FrontWheel", &"FrontLeftWheel", &"FrontRightWheel"]
const REAR_NAMES := [&"RearWheel", &"RearLeftWheel", &"RearRightWheel"]
const K7_DOOR_NAMES := [&"FrontDoorForwardLeaf", &"FrontDoorRearLeaf", &"CenterDoorForwardLeaf", &"CenterDoorRearLeaf"]

static var _records: Dictionary
static var _records_loaded := false

var profile: Dictionary
var model_id: StringName
var dimensions := Vector3.ZERO
var wheelbase := 0.0
var axle_midpoint_m := 0.0
var axle_span_m := 0.0
var steer_limit := 0.0
var front_radius := 0.0
var rear_radius := 0.0
var driver_hips := Vector3.INF
var bullet_mirrors: BulletMirrors
var ride_instruments: TwoWheelerInstruments
var ride_physics: Dictionary
var bicycle_drive: Dictionary
var bicycle_dynamics: Dictionary
var road_load: Dictionary
var road_instruments: Dictionary
var road_wheel_radii := PackedFloat32Array()
var _front: Array[Node3D] = []
var _rear: Array[Node3D] = []
var _art: Node3D
var _fork: Node3D
var _driver_right_grip := Vector3.INF
var _driver_right_grip_inward := Vector3.ZERO
var _fork_from_art_rest := Transform3D.IDENTITY
var _steering_axis := Vector3.UP
var _rest: Dictionary
var _front_roll := 0.0
var _rear_roll := 0.0


static func exists_for(id: StringName) -> bool:
	if id not in IDS:
		return false
	if not _records_loaded:
		_load_records()
	var record: Variant = _records.get(String(id))
	if not record is Dictionary or not _valid_spec(record.get("spec")):
		return false
	var parts: Variant = record.get("model_parts")
	if parts == null:
		return ResourceLoader.exists("%s%s/Vehicle.glb" % [MODEL_ROOT, id], "PackedScene")
	if not parts is Array:
		return false
	var names := [&"Body", &"Fork"] + FRONT_NAMES + REAR_NAMES
	var articulated_bus: bool = id == &"best-electric-ac-bus" and parts.size() == 9
	if articulated_bus:
		names += K7_DOOR_NAMES
	elif parts.size() != 5:
		return false
	for part: Variant in parts:
		if not part is Dictionary or StringName(str(part.get("name"))) not in names \
				or not ResourceLoader.exists("%s%s/%s.glb" % [MODEL_ROOT, id, part["name"]], "PackedScene"):
			return false
	return true


static func try_create(id: StringName) -> LicensedVehicleVisual:
	if not exists_for(id):
		return null
	var record: Dictionary = _records[String(id)]
	var parts: Variant = record.get("model_parts")
	var art := _split_art(id, parts) if parts is Array else _import_art(id, "Vehicle")
	if art == null:
		return null
	var visual := LicensedVehicleVisual.new()
	visual.model_id = id
	if not visual._configure(art, record["spec"], record):
		visual.free()
		return null
	return visual


static func _import_art(id: StringName, part_name: String) -> Node3D:
	var scene := ResourceLoader.load("%s%s/%s.glb" % [MODEL_ROOT, id, part_name], "PackedScene") as PackedScene
	return scene.instantiate() as Node3D if scene != null else null


static func _split_art(id: StringName, parts: Array) -> Node3D:
	var assembly := Node3D.new()
	assembly.name = "VehicleAssembly"
	var nodes: Dictionary[String, Node3D] = {}
	var pivots: Dictionary[String, Vector3] = {}
	for part: Dictionary in parts:
		var name: String = part["name"]
		var parent_name := String(part["parent"]) if part.get("parent") is String else ""
		var parent: Node3D = assembly if name == "Body" and parent_name.is_empty() else nodes.get(parent_name)
		var values: Variant = part.get("pivot")
		if name in nodes or parent == null or not values is Array or values.size() != 3 \
				or not _bounded(values[0], -12, 12) or not _bounded(values[1], -12, 12) \
				or not _bounded(values[2], -12, 12):
			assembly.free()
			return null
		var art := _import_art(id, name)
		if art == null:
			assembly.free()
			return null
		# Published pivots are absolute +X forward, +Y up, +Z right coordinates.
		# These wrappers preserve part mesh transforms and expose their actual joint axes.
		var pivot := Vector3(values[0], values[1], values[2])
		var joint := Node3D.new()
		joint.name = name
		joint.position = pivot - pivots.get(parent_name, Vector3.ZERO)
		parent.add_child(joint)
		joint.add_child(art)
		nodes[name] = joint
		pivots[name] = pivot
	return assembly


static func _load_records() -> void:
	_records_loaded = true
	if not FileAccess.file_exists(INDEX_PATH):
		return
	var file := FileAccess.open(INDEX_PATH, FileAccess.READ)
	if file == null or file.get_length() > MAX_INDEX_BYTES:
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if parsed is Dictionary and parsed.get("schema") == 1 and parsed.get("vehicles") is Dictionary:
		_records = parsed["vehicles"]


static func _bounded(value: Variant, low: float, high: float) -> bool:
	return (value is int or value is float) and is_finite(float(value)) and float(value) >= low and float(value) <= high


static func _unreal_to_art_axis(values: Variant, limit: float) -> Vector3:
	if values is Array and values.size() == 3 and _bounded(values[0], -limit, limit) \
			and _bounded(values[1], -limit, limit) and _bounded(values[2], -limit, limit):
		return Vector3(values[0], values[2], values[1])
	return Vector3.INF


static func _valid_spec(spec: Variant) -> bool:
	if not spec is Dictionary or not spec.get("label") is String or String(spec["label"]).length() > 50:
		return false
	var measures: Variant = spec.get("dimensions_m")
	var radii: Variant = spec.get("wheel_radii_m")
	var full_size_bus: bool = spec.get("family") == "BestBus"
	return measures is Array and measures.size() == 3 and _bounded(measures[0], 1.0, 11.0 if full_size_bus else 6.0) \
		and _bounded(measures[1], 0.35, 2.7 if full_size_bus else 2.5) \
		and _bounded(measures[2], 0.65, 3.7 if full_size_bus else 2.5) \
		and radii is Array and radii.size() == 2 and _bounded(radii[0], 0.12, 0.55) and _bounded(radii[1], 0.12, 0.55) \
		and _bounded(spec.get("wheelbase_m"), 0.9, float(measures[0])) \
		and _bounded(spec.get("mass_kg"), 12.0, 14000.0 if full_size_bus else 3000.0) \
		and _bounded(spec.get("speed_kph"), 8.0, 180.0) and _bounded(spec.get("reverse_kph"), 2.0, 25.0) \
		and _bounded(spec.get("launch_mps2"), 0.5, 6.0) and _bounded(spec.get("brake_mps2"), 1.5, 12.0) \
		and _bounded(spec.get("grip"), 0.30, 1.2) and _bounded(spec.get("steer_degrees"), 15.0, 48.0)


func _configure(art: Node3D, spec: Dictionary, record: Dictionary) -> bool:
	name = "LicensedVehicleMesh"
	profile = spec
	var measures: Array = spec["dimensions_m"]
	dimensions = Vector3(float(measures[1]), float(measures[2]), float(measures[0]))
	var body: Variant = record.get("model_body_m")
	if spec["family"] == "BestBus" and body is Array and body.size() == 3 \
			and _bounded(body[0], 1.9, 2.7) and _bounded(body[1], 2.6, 3.7) and _bounded(body[2], 5.0, 11.0):
		dimensions = Vector3(body[0], body[1], body[2])
	wheelbase = spec["wheelbase_m"]
	steer_limit = deg_to_rad(float(spec["steer_degrees"]))
	front_radius = spec["wheel_radii_m"][0]
	rear_radius = spec["wheel_radii_m"][1]
	var model_radii: Variant = record.get("model_wheel_radii_m")
	if model_radii is Array and model_radii.size() == 2 \
			and _bounded(model_radii[0], 0.12, 0.55) and _bounded(model_radii[1], 0.12, 0.55):
		front_radius = float(model_radii[0])
		rear_radius = float(model_radii[1])
	var driver_anchor: Variant = record.get("driver_hip_unreal_cm")
	var minimum_side := -12.0 if spec["family"] in ["Motorcycle", "Scooter", "Bicycle", "Rickshaw"] else 15.0
	var front_limit := dimensions.z * 50.0 if spec["family"] == "BestBus" else 150.0
	var seat_height_limit := 160.0 if spec["family"] == "BestBus" else 125.0
	if driver_anchor is Array and driver_anchor.size() == 3 \
			and _bounded(driver_anchor[0], -front_limit, front_limit) and _bounded(driver_anchor[1], minimum_side, 85.0) \
			and _bounded(driver_anchor[2], 45.0, seat_height_limit):
		driver_hips = Vector3(float(driver_anchor[1]), float(driver_anchor[2]) - 50.0, -float(driver_anchor[0])) / 100.0
	var authored_axis: Variant = record.get("steering_axis_gltf")
	if authored_axis is Array and authored_axis.size() == 3 \
			and _bounded(authored_axis[0], -1.0, 1.0) and _bounded(authored_axis[1], -1.0, 1.0) \
			and _bounded(authored_axis[2], -1.0, 1.0):
		var axis := Vector3(authored_axis[0], authored_axis[1], authored_axis[2])
		if axis.y > 0.5 and is_equal_approx(axis.length_squared(), 1.0):
			_steering_axis = axis.normalized()
	add_child(art)
	_art = art
	art.position.y = -0.50
	art.rotation.y = PI * 0.5
	_fork = art.find_child("Fork", true, false) as Node3D
	if _fork != null:
		var grip := _unreal_to_art_axis(record.get("driver_right_grip_unreal_cm"), 200.0)
		var grip_inward := _unreal_to_art_axis(record.get("driver_right_grip_inward_unreal"), 1.0)
		if grip.is_finite() and grip.z > 0.0 and grip_inward.is_finite() and grip_inward.z < 0.0 \
				and absf(grip_inward.length_squared() - 1.0) <= 0.0001:
			_driver_right_grip = grip / 100.0
			_driver_right_grip_inward = grip_inward.normalized()
		var lenses: Variant = record.get("mirror_lenses")
		if model_id == BULLET_350_ID and _fork is MeshInstance3D and lenses is Array:
			bullet_mirrors = BulletMirrors.new(_fork, lenses)
			add_child(bullet_mirrors)
		_rest[_fork] = _fork.basis
	var physics: Variant = record.get("physics")
	if physics is Dictionary:
		ride_physics = physics
	var instruments: Variant = record.get("instruments")
	if _fork != null and instruments is Dictionary:
		ride_instruments = TwoWheelerInstruments.new(_fork, instruments)
		add_child(ride_instruments)
	_find_wheels(art, FRONT_NAMES, _front)
	_find_wheels(art, REAR_NAMES, _rear)
	if _front.is_empty() or _rear.is_empty():
		return false
	if model_id == BICYCLE_ID and record.has("bicycle_drive") and not _configure_bicycle_drive(record["bicycle_drive"]):
		return false
	var bicycle_profile: Variant = record.get("bicycle_dynamics")
	if model_id == BICYCLE_ID and bicycle_profile is Dictionary:
		bicycle_dynamics = bicycle_profile
	if _front.size() == 2 and _rear.size() == 2:
		var load_data: Variant = record.get("road_load")
		var instrument_data: Variant = record.get("road_instruments")
		if load_data is Dictionary:
			road_load = load_data
		if instrument_data is Dictionary:
			road_instruments = instrument_data
		var radii: Variant = record.get("road_wheel_radii_m")
		for i in 4:
			var radius: float = front_radius if i < 2 else rear_radius
			if radii is Array and radii.size() == 4 and _bounded(radii[i], 0.12, 0.55):
				radius = float(radii[i])
			road_wheel_radii.append(radius)
	if not ride_physics.is_empty() and _front.size() == 1 and _rear.size() == 1:
		var front_x := wheel_position_in_art(_front[0], art).x
		var rear_x := wheel_position_in_art(_rear[0], art).x
		if absf(front_x - rear_x - wheelbase) < wheelbase * 0.06:
			axle_span_m = front_x - rear_x
			axle_midpoint_m = (front_x + rear_x) * 0.5
	return true


func _configure_bicycle_drive(drive: Variant) -> bool:
	if not drive is Dictionary or not _bounded(drive.get("chainring_teeth"), 20, 60) \
			or not _bounded(drive.get("rear_sprocket_teeth"), 10, 32):
		return false
	var deck: Variant = drive.get("pedal_contact_offset_gltf_m")
	if not deck is Array or deck.size() != 3 or not _bounded(deck[0], -0.12, 0.12) \
			or not _bounded(deck[1], 0.0, 0.08) or not _bounded(deck[2], -0.12, 0.12):
		return false
	var body := road_instrument_mount()
	var crank := body.get_node_or_null("Crank") as Node3D
	if crank == null or crank.get_node_or_null("PedalLeft") == null or crank.get_node_or_null("PedalRight") == null:
		return false
	if _fork == null or _fork.get_parent() != body or _front.size() != 1 or _front[0].get_parent() != _fork \
			or _rear.size() != 1 or _rear[0].get_parent() != body:
		return false
	bicycle_drive = drive
	return true


static func wheel_position_in_art(wheel: Node3D, art: Node3D) -> Vector3:
	# Visual mounting can happen off-tree. Compose ancestry up to the authored art root.
	var axle := Vector3.ZERO
	var part := wheel
	while part != art:
		axle = part.transform * axle
		part = part.get_parent_node_3d()
	return axle


func road_instrument_mount() -> Node3D:
	var body := _art.get_node_or_null("Body") as Node3D
	return body if body != null else _art


func road_wheels() -> Array[Node3D]:
	return _front + _rear


func road_wheel_position(wheel: Node3D) -> Vector3:
	var model_position := wheel_position_in_art(wheel, _art)
	return _art.basis * model_position + _art.position


func _ready() -> void:
	if has_authored_grips():
		_fork_from_art_rest = _fork.global_transform.affine_inverse() * _art.global_transform


func has_authored_grips() -> bool:
	return _driver_right_grip.is_finite()


func rider_grip_world(side: float) -> Transform3D:
	var center := Vector3(_driver_right_grip.x, _driver_right_grip.y, side * _driver_right_grip.z)
	var inward := Vector3(_driver_right_grip_inward.x, _driver_right_grip_inward.y, side * _driver_right_grip_inward.z)
	var forward := (Vector3.RIGHT - inward * inward.dot(Vector3.RIGHT)).normalized()
	var wrist := center - forward * 0.042 + Vector3.UP * 0.006
	return _fork.global_transform * _fork_from_art_rest * Transform3D(Basis.looking_at(forward, Vector3.UP), wrist)


func _find_wheels(art: Node3D, names: Array, result: Array[Node3D]) -> void:
	for wheel_name: StringName in names:
		var wheel := art.find_child(String(wheel_name), true, false) as Node3D
		if wheel != null:
			_rest[wheel] = wheel.basis
			result.append(wheel)


func road_steering_angle(steering: float) -> float:
	if _fork == null:
		return steering
	var turned := Vector3.RIGHT.rotated(_steering_axis, -steering)
	return atan2(turned.z, turned.x)


func set_motion(travel: float, steering: float, rear_travel := NAN) -> void:
	_front_roll = wrapf(_front_roll - travel / front_radius, -PI, PI)
	var rear_motion := travel if is_nan(rear_travel) else rear_travel
	_rear_roll = wrapf(_rear_roll - rear_motion / rear_radius, -PI, PI)
	var turn := Basis(_steering_axis, -steering)
	var front_roll := Basis(Vector3.BACK, _front_roll)
	var rear_roll := Basis(Vector3.BACK, _rear_roll)
	if _fork != null:
		_fork.basis = _rest[_fork] * turn
	for wheel in _front:
		wheel.basis = _rest[wheel] * (front_roll if _fork != null else turn * front_roll)
	for wheel in _rear:
		wheel.basis = _rest[wheel] * rear_roll


func reset_motion() -> void:
	_front_roll = 0.0
	_rear_roll = 0.0
	set_motion(0.0, 0.0)
