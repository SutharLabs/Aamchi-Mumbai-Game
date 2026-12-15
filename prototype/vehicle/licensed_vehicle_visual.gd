class_name LicensedVehicleVisual
extends Node3D
## Optional assembled CC vehicle. Art uses +X forward; the gameplay chassis uses -Z.

const MODEL_ROOT := "res://vehicle/models/licensed/"
const INDEX_PATH := MODEL_ROOT + "fleet.json"
const MAX_INDEX_BYTES := 64 * 1024
const IDS := [
	&"hindustan-ambassador", &"tata-nano", &"mahindra-thar", &"tvs-jupiter-grande",
	&"yamaha-rx100", &"pulsar-135-ls-2", &"royal-enfield-classic-350", &"indian-bicycle",
	&"sai-rickshaw", &"bhushan-rickshaw",
]
const FRONT_NAMES := [&"FrontWheel", &"FrontLeftWheel", &"FrontRightWheel"]
const REAR_NAMES := [&"RearWheel", &"RearLeftWheel", &"RearRightWheel"]

static var _records: Dictionary
static var _records_loaded := false

var profile: Dictionary
var dimensions := Vector3.ZERO
var wheelbase := 0.0
var steer_limit := 0.0
var front_radius := 0.0
var rear_radius := 0.0
var driver_hips := Vector3.INF
var _front: Array[Node3D] = []
var _rear: Array[Node3D] = []
var _fork: Node3D
var _rest: Dictionary
var _front_roll := 0.0
var _rear_roll := 0.0


static func exists_for(id: StringName) -> bool:
	if id not in IDS:
		return false
	if not _records_loaded:
		_load_records()
	var record: Variant = _records.get(String(id))
	return record is Dictionary and _valid_spec(record.get("spec")) \
		and ResourceLoader.exists("%s%s/Vehicle.glb" % [MODEL_ROOT, id], "PackedScene")


static func try_create(id: StringName) -> LicensedVehicleVisual:
	if id not in IDS:
		return null
	if not _records_loaded:
		_load_records()
	var record: Variant = _records.get(String(id))
	if not record is Dictionary:
		return null
	var spec: Variant = record.get("spec")
	if not _valid_spec(spec):
		push_warning("Invalid gameplay specification for licensed vehicle %s." % id)
		return null
	var resource_path := "%s%s/Vehicle.glb" % [MODEL_ROOT, id]
	if not ResourceLoader.exists(resource_path, "PackedScene"):
		return null
	var scene := ResourceLoader.load(resource_path, "PackedScene") as PackedScene
	if scene == null:
		return null
	var art := scene.instantiate() as Node3D
	if art == null:
		return null
	var visual := LicensedVehicleVisual.new()
	if not visual._configure(art, spec, record.get("driver_hip_unreal_cm")):
		visual.free()
		return null
	return visual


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


static func _valid_spec(spec: Variant) -> bool:
	if not spec is Dictionary or not spec.get("label") is String or String(spec["label"]).length() > 50:
		return false
	var measures: Variant = spec.get("dimensions_m")
	var radii: Variant = spec.get("wheel_radii_m")
	return measures is Array and measures.size() == 3 and _bounded(measures[0], 1.0, 6.0) \
		and _bounded(measures[1], 0.35, 2.5) and _bounded(measures[2], 0.65, 2.5) \
		and radii is Array and radii.size() == 2 and _bounded(radii[0], 0.12, 0.55) and _bounded(radii[1], 0.12, 0.55) \
		and _bounded(spec.get("wheelbase_m"), 0.9, float(measures[0])) and _bounded(spec.get("mass_kg"), 12.0, 3000.0) \
		and _bounded(spec.get("speed_kph"), 8.0, 180.0) and _bounded(spec.get("reverse_kph"), 2.0, 25.0) \
		and _bounded(spec.get("launch_mps2"), 0.5, 6.0) and _bounded(spec.get("brake_mps2"), 1.5, 12.0) \
		and _bounded(spec.get("grip"), 0.30, 1.2) and _bounded(spec.get("steer_degrees"), 15.0, 48.0)


func _configure(art: Node3D, spec: Dictionary, driver_anchor: Variant) -> bool:
	name = "LicensedVehicleMesh"
	profile = spec
	var measures: Array = spec["dimensions_m"]
	dimensions = Vector3(float(measures[1]), float(measures[2]), float(measures[0]))
	wheelbase = spec["wheelbase_m"]
	steer_limit = deg_to_rad(float(spec["steer_degrees"]))
	front_radius = spec["wheel_radii_m"][0]
	rear_radius = spec["wheel_radii_m"][1]
	if driver_anchor is Array and driver_anchor.size() == 3 \
			and _bounded(driver_anchor[0], -150.0, 150.0) and _bounded(driver_anchor[1], 15.0, 85.0) \
			and _bounded(driver_anchor[2], 45.0, 125.0):
		driver_hips = Vector3(float(driver_anchor[1]), float(driver_anchor[2]) - 50.0, -float(driver_anchor[0])) / 100.0
	add_child(art)
	art.position.y = -0.50
	art.rotation.y = PI * 0.5
	_fork = art.find_child("Fork", true, false) as Node3D
	if _fork != null:
		_rest[_fork] = _fork.basis
	_find_wheels(art, FRONT_NAMES, _front)
	_find_wheels(art, REAR_NAMES, _rear)
	return not _front.is_empty() and not _rear.is_empty()


func _find_wheels(art: Node3D, names: Array, result: Array[Node3D]) -> void:
	for wheel_name: StringName in names:
		var wheel := art.find_child(String(wheel_name), true, false) as Node3D
		if wheel != null:
			_rest[wheel] = wheel.basis
			result.append(wheel)


func set_motion(travel: float, steering: float) -> void:
	_front_roll = wrapf(_front_roll - travel / front_radius, -PI, PI)
	_rear_roll = wrapf(_rear_roll - travel / rear_radius, -PI, PI)
	var turn := Basis(Vector3.UP, -steering)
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
