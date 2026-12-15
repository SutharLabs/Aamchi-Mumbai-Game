extends Node3D
## Maps the authored +X-forward Activa skeleton into the game's -Z vehicle frame.

const MODEL := preload("res://vehicle/models/activa_6g.glb")
const STEERING_LOCK := deg_to_rad(30.0)
const STEERING_AXIS := Vector3(-0.4617486132, 0.8870108332, 0.0)
const GRIP_CENTER := Vector3(0.288, 1.027, 0.279)
const WHEEL_AXIS := Vector3.FORWARD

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


func _init() -> void:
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


func set_pose(steering_radians: float, front_roll_radians: float, rear_roll_radians: float) -> void:
	if not is_instance_valid(_rig):
		return
	_steer_angle = -clampf(steering_radians, -STEERING_LOCK, STEERING_LOCK)
	_rig.set_bone_pose_rotation(_steer, _steer_rest * Quaternion(_steer_axis_local, _steer_angle))
	_rig.set_bone_pose_rotation(_front, _front_rest * Quaternion(_front_axis_local, front_roll_radians))
	_rig.set_bone_pose_rotation(_rear, _rear_rest * Quaternion(_rear_axis_local, rear_roll_radians))


func reset_motion() -> void:
	set_pose(0.0, 0.0, 0.0)


## Returns a grip contact and its orientation in the parent lean pivot's space.
func grip_transform(side: float) -> Transform3D:
	var steer_basis := Basis(STEERING_AXIS, _steer_angle)
	var grip := Vector3(GRIP_CENTER.x, GRIP_CENTER.y, side * GRIP_CENTER.z)
	var moved_grip := _steer_pivot + steer_basis * (grip - _steer_pivot)
	# Include the authored orientation for position. At rest the returned basis
	# is the game's vehicle frame so rider bones still face local -Z.
	var mount: Transform3D = _model.transform
	return transform * Transform3D(mount.basis * steer_basis * mount.basis.inverse(), mount * moved_grip)
