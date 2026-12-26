extends Node3D
## Maps the authored +X-forward Activa skeleton into the game's -Z vehicle frame.

const MODEL := preload("res://vehicle/models/activa_6g.glb")
const TwoWheelerInstruments := preload("res://vehicle/two_wheeler_instruments.gd")
const Drive := preload("res://vehicle/activa_6g_dynamics.gd")
const STEERING_AXIS := Vector3(-sin(Drive.CASTER), cos(Drive.CASTER), 0.0)
const LEGACY_GRIP_CENTER := Vector3(0.288, 1.027, 0.279)
const WHEEL_AXIS := Vector3.FORWARD

var ride_instruments: TwoWheelerInstruments
var _instrument_data: Dictionary
var _grip_center := LEGACY_GRIP_CENTER
var _grip_inward := Vector3.ZERO
var _model: Node3D
var _rig: Skeleton3D
var _steer := -1
var _front := -1
var _rear := -1
var _steer_axis_local := Vector3.UP
var _front_axis_local := Vector3.RIGHT
var _rear_axis_local := Vector3.RIGHT
var _steer_rest := Quaternion.IDENTITY
var _front_rest := Quaternion.IDENTITY
var _rear_rest := Quaternion.IDENTITY
var _steer_pivot := Vector3(0.24650383, 0.875, 0.0)
var _steer_angle := 0.0


func _init(instruments := {}, grip_center: Variant = null, grip_inward: Variant = null) -> void:
	_instrument_data = instruments
	if grip_center is Array and grip_center.size() == 3:
		_grip_center = Vector3(float(grip_center[0]), float(grip_center[1]), float(grip_center[2]))
	if grip_inward is Array and grip_inward.size() == 3:
		_grip_inward = Vector3(float(grip_inward[0]), float(grip_inward[1]), float(grip_inward[2])).normalized()
	name = "Activa6GVisual"
	_model = MODEL.instantiate() as Node3D
	_model.rotation.y = PI / 2.0
	add_child(_model)


func _ready() -> void:
	var skeletons := _model.find_children("*", "Skeleton3D", true, false)
	if skeletons.size() != 1:
		push_error("The Activa gameplay asset requires one model skeleton.")
		return
	_rig = skeletons[0] as Skeleton3D
	_steer = _rig.find_bone("Steer")
	_front = _rig.find_bone("FrontWheel")
	_rear = _rig.find_bone("RearWheel")
	if mini(_steer, mini(_front, _rear)) < 0:
		push_error("The Activa gameplay asset lost a steering or wheel bone.")
		_rig = null
		return
	var steer_rest: Transform3D = _rig.get_bone_global_rest(_steer)
	_steer_pivot = steer_rest.origin
	_steer_axis_local = steer_rest.basis.inverse() * STEERING_AXIS
	_front_axis_local = _rig.get_bone_global_rest(_front).basis.inverse() * WHEEL_AXIS
	_rear_axis_local = _rig.get_bone_global_rest(_rear).basis.inverse() * WHEEL_AXIS
	_steer_rest = _rig.get_bone_rest(_steer).basis.get_rotation_quaternion()
	_front_rest = _rig.get_bone_rest(_front).basis.get_rotation_quaternion()
	_rear_rest = _rig.get_bone_rest(_rear).basis.get_rotation_quaternion()
	for player in _model.find_children("*", "AnimationPlayer", true, false):
		(player as AnimationPlayer).stop()
		(player as AnimationPlayer).active = false

	if not _instrument_data.is_empty():
		var attachment := BoneAttachment3D.new()
		attachment.name = "InstrumentSteeringAttachment"
		attachment.bone_name = "Steer"
		_rig.add_child(attachment)
		var cluster := Node3D.new()
		cluster.name = "InstrumentArtFrame"
		attachment.add_child(cluster)
		var rest_in_art := _model.global_transform.affine_inverse() * _rig.global_transform * steer_rest
		cluster.transform = rest_in_art.affine_inverse()
		ride_instruments = TwoWheelerInstruments.new(cluster, _instrument_data)
		add_child(ride_instruments)


func set_pose(steering_radians: float, front_roll_radians: float, rear_roll_radians: float) -> void:
	if not is_instance_valid(_rig):
		return
	_steer_angle = -clampf(steering_radians, -Drive.STEERING_LOCK, Drive.STEERING_LOCK)
	_rig.set_bone_pose_rotation(_steer, _steer_rest * Quaternion(_steer_axis_local, _steer_angle))
	_rig.set_bone_pose_rotation(_front, _front_rest * Quaternion(_front_axis_local, front_roll_radians))
	_rig.set_bone_pose_rotation(_rear, _rear_rest * Quaternion(_rear_axis_local, rear_roll_radians))


func reset_motion() -> void:
	set_pose(0.0, 0.0, 0.0)


## Returns a grip contact and its orientation in the parent lean pivot's space.
func grip_transform(side: float) -> Transform3D:
	var steer_basis := Basis(STEERING_AXIS, _steer_angle)
	var grip := Vector3(_grip_center.x, _grip_center.y, side * _grip_center.z)
	var moved_grip := _steer_pivot + steer_basis * (grip - _steer_pivot)
	var mount: Transform3D = _model.transform
	var hand_orientation := mount.basis * steer_basis * mount.basis.inverse()
	if not _grip_inward.is_zero_approx():
		var inward := Vector3(_grip_inward.x, _grip_inward.y, side * _grip_inward.z)
		var forward := (Vector3.RIGHT - inward * inward.dot(Vector3.RIGHT)).normalized()
		hand_orientation = Basis.looking_at(mount.basis * steer_basis * forward, mount.basis * steer_basis * Vector3.UP)
	return transform * Transform3D(hand_orientation, mount * moved_grip)
