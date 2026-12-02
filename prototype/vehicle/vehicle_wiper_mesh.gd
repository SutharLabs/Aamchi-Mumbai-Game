extends RefCounted
## Fixed spindle and a separate arm with a framed, spring-backed rubber blade.

const Body := preload("res://vehicle/vehicle_body_mesh.gd")


static func install(parent: Node3D, part_name: String, pivot: Vector3, glass_up: Vector3,
		park_degrees: float, sweep_degrees: float, reach: float, length: float,
		blade_offset_degrees: float, frame: Material, rubber: Material, contact_drop: float) -> void:
	var normal := glass_up.cross(Vector3.RIGHT)
	var bearing := Body.bar(parent, "FixedWiperSpindle", pivot - normal * 0.014, pivot, 0.015, rubber)
	(bearing.mesh as CylinderMesh).radial_segments = 16
	var base := Body.bar(parent, "FixedWiperSeat", pivot - normal * 0.009, pivot - normal * 0.004, 0.020, frame)
	(base.mesh as CylinderMesh).radial_segments = 16

	var arm := Node3D.new()
	arm.name = part_name
	arm.position = pivot
	arm.set_meta(&"wiper_axis", normal)
	arm.set_meta(&"wiper_sweep_degrees", sweep_degrees)
	parent.add_child(arm)
	var direction := _in_glass_plane(glass_up, park_degrees)
	var blade_dir := _in_glass_plane(glass_up, park_degrees + blade_offset_degrees)
	var elbow := direction * (reach * 0.79) + normal * 0.011
	var attachment := direction * reach + normal * (0.013 - contact_drop)
	_strip(arm, "SpringArm", normal * 0.006, elbow, normal, 0.013, 0.007, frame)
	_strip(arm, "ArmHook", elbow, attachment, normal, 0.009, 0.005, frame)
	_strip(arm, "BladeAdapter", attachment - blade_dir * 0.023, attachment + blade_dir * 0.023,
		normal, 0.019, 0.013, frame)
	var middle := direction * reach - normal * contact_drop
	for side: float in [-1.0, 1.0]:
		var tip := middle + blade_dir * side * length * 0.5
		var support := middle + blade_dir * side * length * 0.28 + normal * 0.008
		_strip(arm, "BladeBridge", attachment, support, normal, 0.010, 0.006, frame)
		_strip(arm, "YokeSpring", support, tip + normal * 0.001, normal, 0.007, 0.004, frame)
		_strip(arm, "RubberWipingLip", middle - normal * 0.003, tip - normal * 0.004,
			normal, 0.0085, 0.006, rubber)


static func _in_glass_plane(up: Vector3, angle_degrees: float) -> Vector3:
	var radians := deg_to_rad(angle_degrees)
	return Vector3.RIGHT * cos(radians) + up * sin(radians)


static func _strip(parent: Node3D, part_name: String, first: Vector3, last: Vector3,
		normal: Vector3, width: float, thickness: float, material: Material) -> void:
	var along := (last - first).normalized()
	var across := normal.cross(along).normalized()
	var mesh := BoxMesh.new()
	mesh.size = Vector3(first.distance_to(last), width, thickness)
	var piece := Body.part(parent, part_name, mesh, material)
	piece.transform = Transform3D(Basis(along, across, along.cross(across)), (first + last) * 0.5)
