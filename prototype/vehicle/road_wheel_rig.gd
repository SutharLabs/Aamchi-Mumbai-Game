extends RefCounted
## Rolling from each grounded wheel's path, relative to its own steering and mounted axle.

var wheelbase := 0.0
var axle_midpoint_m := 0.0
var _pivots: Array[Node3D]
var _roll_nodes: Array[Node3D]
var _centers: PackedVector3Array
var _radii: PackedFloat32Array
var _rest: Array[Basis] = []
var _roll := PackedFloat32Array([0.0, 0.0, 0.0, 0.0])
var _art_axes := false


func _init(pivots: Array[Node3D], roll_nodes: Array[Node3D], centers: PackedVector3Array,
		radii: PackedFloat32Array, art_axes: bool) -> void:
	_pivots = pivots
	_roll_nodes = roll_nodes
	_centers = centers
	_radii = radii
	_art_axes = art_axes
	var front := (_centers[0].z + _centers[1].z) * 0.5
	var rear := (_centers[2].z + _centers[3].z) * 0.5
	wheelbase = rear - front
	axle_midpoint_m = -(front + rear) * 0.5
	for pivot in _pivots:
		_rest.append(pivot.basis)


func update(travel: Vector3, previous: Basis, current: Basis, steering: float,
		grounded: bool, locked_axles: Vector2) -> void:
	var middle := previous.slerp(current, 0.5)
	var curvature := tan(steering) / wheelbase
	for i in 4:
		var front := i < 2
		var center := _centers[i]
		var turn := atan2(curvature * wheelbase, 1.0 - curvature * center.x) if front else 0.0
		if grounded and (locked_axles.x == 0.0 if front else locked_axles.y == 0.0):
			var displacement := travel + current * center - previous * center
			var rolling_axis := middle * Vector3.FORWARD.rotated(Vector3.UP, -turn)
			_roll[i] = wrapf(_roll[i] - displacement.dot(rolling_axis) / _radii[i], -PI, PI)
		_apply_wheel(i, turn)


func reset() -> void:
	for i in 4:
		_roll[i] = 0.0
		_apply_wheel(i, 0.0)


func _apply_wheel(index: int, turn: float) -> void:
	var steered := _rest[index] * Basis(Vector3.UP, -turn)
	if _art_axes:
		_pivots[index].basis = steered * Basis(Vector3.BACK, _roll[index])
	else:
		_pivots[index].basis = steered
		_roll_nodes[index].rotation.x = _roll[index]
