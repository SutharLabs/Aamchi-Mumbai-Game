extends "res://vehicle/phase1_vehicle.gd"
## Original open-sided Mumbai auto with separate body and fabric canopy.

const BodyMesh := preload("res://vehicle/vehicle_body_mesh.gd")
const RickshawDetail := preload("res://vehicle/mumbai_rickshaw_detail.gd")
const SurfaceDetail := preload("res://world/arrival_bus_surface_detail.gd")
const DriverBody := preload("res://character/player_character.gd")
const WHEEL_WIDTH := 0.155
const DRIVER_SCALE := 0.84

var avatar_options: Dictionary = {}:
	set(options):
		avatar_options = options
		_driver.avatar_options = options

var _driver := DriverBody.new()


func _init(prepared: LicensedVehicleVisual = null) -> void:
	super()
	name = "Phase1Rickshaw"
	vehicle_label = "Auto-rickshaw"
	chassis_mass = 440.0
	exit_side_offset = 1.30
	follow_distance = 6.2
	max_forward_speed = 13.0
	max_reverse_speed = 3.5
	acceleration = 5.8
	brake_deceleration = 12.0
	coast_deceleration = 3.3
	turn_rate = 2.0
	steering_full_speed = 2.3
	high_speed_steering_factor = 0.40
	visual_steering_angle = 0.54
	wheel_radius = 0.25
	if prepared == null:
		_build_collision(Vector3(1.30, 1.65, 2.70), Vector3(0.0, 0.325, 0.0))
		_build_bodywork()
	else:
		_mount_licensed_visual(prepared, self)
		_build_collision(prepared.dimensions, Vector3.UP * (prepared.dimensions.y * 0.5 - 0.50))
	_driver.name = "SeatedDriver"
	_driver.wears_dhotar = true
	_driver.scale = Vector3.ONE * DRIVER_SCALE
	_driver.position = Vector3(0.0, 0.245 - 0.90 * DRIVER_SCALE, -0.185)
	_driver.hide()
	add_child(_driver)


func _ready() -> void:
	super._ready()
	_pose_driver()


func set_driver_active(active: bool) -> void:
	super.set_driver_active(active)
	_driver.visible = active


func _pose_driver() -> void:
	var rig := _driver.skeleton
	rig.set_bone_pose_rotation(rig.find_bone("Spine"), Quaternion(Vector3.RIGHT, -0.28))
	rig.set_bone_pose_rotation(rig.find_bone("Chest"), Quaternion(Vector3.RIGHT, -0.08))
	rig.set_bone_pose_rotation(rig.find_bone("Neck"), Quaternion(Vector3.RIGHT, 0.21))
	for side: float in [-1.0, 1.0]:
		var label := "Left" if side < 0.0 else "Right"
		rig.set_bone_pose_rotation(rig.find_bone(label + "UpperLeg"), Quaternion(Vector3.RIGHT, deg_to_rad(86.0)))
		rig.set_bone_pose_rotation(rig.find_bone(label + "LowerLeg"), Quaternion(Vector3.RIGHT, deg_to_rad(-141.0)))
		rig.set_bone_pose_rotation(rig.find_bone(label + "Foot"), Quaternion(Vector3.RIGHT, deg_to_rad(55.0)))
		var arm_axis := Vector3(side, 0.0, 0.0)
		var grip := Vector3(side * 0.247, 0.373, -0.576)
		_point_driver_bone(label + "UpperArm", arm_axis, Vector3(side * 0.236, 0.440, -0.353))
		_point_driver_bone(label + "LowerArm", arm_axis, grip)
		_point_driver_bone(label + "Hand", arm_axis, grip + Vector3(0.0, -0.012, -0.028))


func _point_driver_bone(name: String, rest_axis: Vector3, target: Vector3) -> void:
	var rig := _driver.skeleton
	var index := rig.find_bone(name)
	var parent_pose := rig.get_bone_global_pose(rig.get_bone_parent(index))
	var bone_position := rig.get_bone_global_pose(index).origin
	var target_in_rig := _driver.transform.affine_inverse() * target
	var local_direction := parent_pose.basis.inverse() * (target_in_rig - bone_position).normalized()
	rig.set_bone_pose_rotation(index, Quaternion(rest_axis, local_direction))


func _build_bodywork() -> void:
	var paint := RickshawDetail.finish("RickshawBlackEnamel", "23282a", 0.44, 0.09)
	var yellow := RickshawDetail.finish("RickshawMumbaiYellow", "efb51d", 0.50, 0.07)
	var fabric := RickshawDetail.canvas_finish()
	var seat := RickshawDetail.finish("RickshawWeatheredVinyl", "3a3735", 0.59)
	var seam := RickshawDetail.finish("RickshawVinylPiping", "625a50", 0.73)
	var trim := RickshawDetail.finish("RickshawDarkMetal", "53595b", 0.54, 0.38)
	var tire := RickshawDetail.finish("RickshawTyreRubber", "1d2022", 0.84)
	var bar_material := RickshawDetail.finish("RickshawMouldedControls", "252b2c", 0.63)
	var rim := RickshawDetail.finish("RickshawPressedSteel", "929897", 0.53, 0.47)
	SurfaceDetail.apply(paint, SurfaceDetail.Kind.PAINT)
	SurfaceDetail.apply(yellow, SurfaceDetail.Kind.PAINT)
	SurfaceDetail.apply(seat, SurfaceDetail.Kind.UPHOLSTERY)
	var rear_sections: Array[PackedVector3Array] = []
	for z: float in [-0.555, -0.45, -0.35, -0.23, -0.05, 0.14, 0.33, 0.58, 0.665, 0.69, 0.72, 0.76, 0.81,
			0.87, 0.94, 1.01, 1.07, 1.12, 1.16, 1.194, 1.211, 1.261, 1.288, 1.308]:
		var setback := smoothstep(1.16, 1.345, z)
		var width := lerpf(0.498, 0.650, smoothstep(-0.52, 0.48, z)) - setback * 0.086
		var wheel_offset := absf(z - 0.94)
		var bottom := -0.29
		if wheel_offset < 0.274:
			bottom = -0.25 + sqrt(0.274 * 0.274 - wheel_offset * wheel_offset)
		var shoulder := lerpf(-0.071, 0.286, smoothstep(0.33, 1.10, z)) - setback * 0.039
		rear_sections.append(_rear_shell_ring(z, width, bottom, shoulder))
	RickshawDetail.loft(self, "StampedSideShell", rear_sections, paint, false)
	RickshawDetail.loft(self, "StampedTailAndEngineCover", [
		_body_ring(1.154, 0.562, -0.291, 0.267, 0.020),
		_body_ring(1.239, 0.585, -0.286, 0.283, 0.022),
		_body_ring(1.284, 0.574, -0.271, 0.270, 0.018),
		_body_ring(1.305, 0.542, -0.243, 0.252, 0.011),
	], paint)
	RickshawDetail.loft(self, "PressedFrontCowl", [
		_body_ring(-1.287, 0.204, -0.124, 0.141, 0.009),
		_body_ring(-1.263, 0.280, -0.125, 0.227, 0.014),
		_body_ring(-1.228, 0.343, -0.126, 0.274, 0.023),
		_body_ring(-1.188, 0.386, -0.132, 0.318, 0.026),
		_body_ring(-1.133, 0.433, -0.146, 0.356, 0.029),
		_body_ring(-1.056, 0.468, -0.174, 0.380, 0.025),
		_body_ring(-0.935, 0.499, -0.209, 0.394, 0.024),
		_body_ring(-0.825, 0.509, -0.233, 0.356, 0.024),
		_body_ring(-0.714, 0.518, -0.258, 0.319, 0.024),
		_body_ring(-0.551, 0.490, -0.267, 0.252, 0.020),
	], paint)
	RickshawDetail.loft(self, "YellowScuttle", [
		_body_ring(-1.159, 0.380, 0.321, 0.359, 0.014),
		_body_ring(-1.124, 0.427, 0.329, 0.395, 0.023),
		_body_ring(-1.066, 0.459, 0.336, 0.427, 0.025),
		_body_ring(-0.991, 0.489, 0.341, 0.447, 0.027),
		_body_ring(-0.887, 0.500, 0.338, 0.429, 0.026),
		_body_ring(-0.797, 0.505, 0.332, 0.399, 0.021),
		_body_ring(-0.745, 0.494, 0.332, 0.382, 0.018),
	], yellow)
	_build_cabin(yellow, fabric, seat, bar_material, trim)
	_build_lighting(bar_material, rim)
	_build_service_details(bar_material, rim, yellow)
	RickshawDetail.cabin(self, paint, yellow, seat, bar_material, rim, seam)
	_build_cabin_divider(paint, bar_material, rim)
	RickshawDetail.signs_and_trim(self, paint, bar_material, rim)
	for side: float in [-1.0, 1.0]:
		var wheel := _add_wheel_at(Vector3(side * 0.539, -0.25, 0.94), tire, rim, false, wheel_radius, WHEEL_WIDTH)
		BodyMesh.dress_wheel(wheel, wheel_radius, WHEEL_WIDTH, tire, rim, bar_material, 0)
		RickshawDetail.pressed_wheel(wheel, WHEEL_WIDTH, rim, bar_material)
	var front_wheel := _add_wheel_at(Vector3(0.0, -0.25, -1.05), tire, rim, true, wheel_radius, WHEEL_WIDTH)
	BodyMesh.dress_wheel(front_wheel, wheel_radius, WHEEL_WIDTH, tire, rim, bar_material, 0)
	RickshawDetail.pressed_wheel(front_wheel, WHEEL_WIDTH, rim, bar_material)
	for side: float in [-1.0, 1.0]:
		var fork_bottom := Vector3(side * 0.091, 0.041, 0.022)
		var fork_top := Vector3(side * 0.103, 0.375, 0.141)
		BodyMesh.bar(front_wheel, "FrontSuspensionStanchion", fork_bottom, fork_top, 0.019, rim)
		BodyMesh.spring(front_wheel, "FrontSuspensionSpring", fork_bottom.lerp(fork_top, 0.24), fork_top, 0.029, 0.0047, trim)
	_build_front_fender(front_wheel, paint)


func _build_service_details(trim: Material, metal: Material, yellow: Material) -> void:
	var mudflaps: Array[Array] = []
	for side: float in [-1.0, 1.0]:
		mudflaps.append([Vector3(side * 0.54, -0.292, 1.268), Vector3(0.148, 0.176, 0.014)])
	BodyMesh.detail_boxes(self, "RearMudflaps", mudflaps, trim)
	RickshawDetail.build_engine_cover(self, trim, metal, yellow)


func _body_ring(z: float, width: float, bottom: float, shoulder: float, crown: float) -> PackedVector3Array:
	return PackedVector3Array([
		Vector3(-width * 0.78, bottom, z), Vector3(-width * 0.94, lerpf(bottom, shoulder, 0.08), z),
		Vector3(-width, lerpf(bottom, shoulder, 0.22), z), Vector3(-width, lerpf(bottom, shoulder, 0.81), z),
		Vector3(-width * 0.968, lerpf(bottom, shoulder, 0.95), z), Vector3(-width * 0.90, shoulder, z),
		Vector3(-width * 0.70, shoulder + crown * 0.80, z), Vector3(0, shoulder + crown, z),
		Vector3(width * 0.70, shoulder + crown * 0.80, z), Vector3(width * 0.90, shoulder, z),
		Vector3(width * 0.968, lerpf(bottom, shoulder, 0.95), z), Vector3(width, lerpf(bottom, shoulder, 0.81), z),
		Vector3(width, lerpf(bottom, shoulder, 0.22), z), Vector3(width * 0.94, lerpf(bottom, shoulder, 0.08), z),
		Vector3(width * 0.78, bottom, z),
	])


func _rear_shell_ring(z: float, width: float, bottom: float, shoulder: float) -> PackedVector3Array:
	# This pressed shell wraps the sides and underbody. Separate floor panels leave the entries open.
	return PackedVector3Array([
		Vector3(width * 0.955, shoulder, z), Vector3(width * 0.987, shoulder - 0.014, z),
		Vector3(width, lerpf(bottom, shoulder, 0.69), z), Vector3(width * 0.984, lerpf(bottom, shoulder, 0.16), z),
		Vector3(width * 0.893, bottom, z), Vector3(width * 0.60, minf(-0.274, bottom), z),
		Vector3(-width * 0.60, minf(-0.274, bottom), z), Vector3(-width * 0.893, bottom, z),
		Vector3(-width * 0.984, lerpf(bottom, shoulder, 0.16), z), Vector3(-width, lerpf(bottom, shoulder, 0.69), z),
		Vector3(-width * 0.987, shoulder - 0.014, z), Vector3(-width * 0.955, shoulder, z),
	])


func _build_cabin(yellow: Material, fabric: Material, seat: Material, bar_material: Material, trim: Material) -> void:
	var glazing := RickshawDetail.finish("RickshawWindshieldGlass", "b9d7d7", 0.19)
	glazing.albedo_color.a = 0.19
	glazing.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glazing.cull_mode = BaseMaterial3D.CULL_DISABLED
	var windscreen := PackedVector3Array([
		Vector3(-0.415, 0.466, -1.004), Vector3(-0.452, 0.496, -0.986),
		Vector3(-0.491, 0.966, -0.672), Vector3(-0.463, 1.012, -0.653),
		Vector3(-0.407, 1.026, -0.647), Vector3(0.407, 1.026, -0.647),
		Vector3(0.463, 1.012, -0.653), Vector3(0.491, 0.966, -0.672),
		Vector3(0.452, 0.496, -0.986), Vector3(0.415, 0.466, -1.004),
	])
	BodyMesh.faces(self, "SlopedWindscreen", [windscreen], glazing)
	var pressed_surround: Array[PackedVector3Array] = []
	var flange := PackedVector3Array()
	for point: Vector3 in windscreen:
		var shoulder := (point.y - 0.744) * 0.132
		flange.append(Vector3(point.x * 1.070, point.y + shoulder, point.z + shoulder * 0.635 + 0.016))
	for index in range(windscreen.size()):
		var next := (index + 1) % windscreen.size()
		var a := windscreen[index]
		var b := windscreen[next]
		pressed_surround.append(PackedVector3Array([a, b, flange[next], flange[index]]))
		BodyMesh.bar(self, "RolledYellowWindscreenFlange", flange[index], flange[next], 0.008, yellow)
		BodyMesh.bar(self, "FlatGlazingRubberSeal", a - Vector3(0, 0, 0.005), b - Vector3(0, 0, 0.005), 0.007, bar_material)
	BodyMesh.faces(self, "WindscreenPressedSteelSurround", pressed_surround, yellow)
	RickshawDetail.loft(self, "StretchedBlackCanopy", [
		_canopy_ring(-0.711, 0.475, 1.017, 1.076),
		_canopy_ring(-0.693, 0.503, 1.022, 1.091),
		_canopy_ring(-0.652, 0.529, 1.017, 1.119),
		_canopy_ring(-0.597, 0.551, 1.012, 1.139),
		_canopy_ring(-0.523, 0.571, 1.005, 1.161),
		_canopy_ring(-0.421, 0.583, 0.999, 1.177),
		_canopy_ring(-0.18, 0.599, 0.995, 1.187),
		_canopy_ring(0.254, 0.610, 0.988, 1.186),
		_canopy_ring(0.613, 0.614, 0.976, 1.172),
		_canopy_ring(0.925, 0.609, 0.966, 1.157),
		_canopy_ring(1.102, 0.601, 0.952, 1.128),
		_canopy_ring(1.185, 0.588, 0.945, 1.108),
		_canopy_ring(1.248, 0.567, 0.938, 1.104),
	], fabric, false)
	BodyMesh.bar(self, "CanopyHeader", Vector3(-0.428, 1.003, -0.675), Vector3(0.428, 1.003, -0.675), 0.019, yellow)
	for side: float in [-1.0, 1.0]:
		BodyMesh.bar(self, "CurvedSideEdge", Vector3(side * 0.536, 0.993, -0.598), Vector3(side * 0.604, 0.979, 0.31), 0.017, bar_material)
		BodyMesh.bar(self, "RearSideEdge", Vector3(side * 0.604, 0.979, 0.31), Vector3(side * 0.596, 0.945, 1.18), 0.017, bar_material)
		BodyMesh.bar(self, "FrontCabPillar", Vector3(side * 0.490, 0.347, -0.929), Vector3(side * 0.510, 1.005, -0.650), 0.018, yellow)
		BodyMesh.bar(self, "CanopyRearPole", Vector3(side * 0.544, 0.220, 1.204), Vector3(side * 0.584, 0.974, 1.180), 0.024, bar_material)
		BodyMesh.bar(self, "PassengerStep", Vector3(side * 0.502, -0.187, -0.11), Vector3(side * 0.565, -0.170, 0.54), 0.021, trim)
		BodyMesh.bar(self, "MirrorStalk", Vector3(side * 0.507, 0.650, -0.795), Vector3(side * 0.649, 0.737, -0.807), 0.012, trim)
		var shell := _oval("RoundMirrorHousing", Vector3(side * 0.650, 0.756, -0.815), Vector3(0.105, 0.108, 0.037), bar_material)
		shell.rotation.y = side * 0.095
		var mirror := _oval("ConvexMirrorGlass", Vector3(side * 0.650, 0.756, -0.798), Vector3(0.088, 0.091, 0.012), trim)
		mirror.rotation.y = side * 0.095
		for station: Vector3 in [Vector3(0.571, 0.998, -0.510), Vector3(0.600, 0.986, 0.146), Vector3(0.609, 0.975, 0.721)]:
			BodyMesh.bar(self, "CanopyRetainerFold", Vector3(side * station.x, station.y - 0.036, station.z),
				Vector3(side * station.x, station.y + 0.014, station.z + 0.005), 0.009, fabric)
	_build_back_curtain(fabric, glazing, bar_material)
	_build_seats(seat, bar_material)
	BodyMesh.bar(self, "SteeringStem", Vector3(0.0, -0.032, -0.767), Vector3(0.0, 0.378, -0.555), 0.033, trim)
	BodyMesh.bar(self, "Handlebar", Vector3(-0.273, 0.367, -0.575), Vector3(0.273, 0.367, -0.575), 0.024, bar_material)


func _canopy_ring(z: float, width: float, edge: float, crown: float) -> PackedVector3Array:
	crown += 0.013 * smoothstep(-0.72, -0.17, z)
	return PackedVector3Array([
		Vector3(-width, edge, z), Vector3(-width * 0.968, edge + 0.065, z),
		Vector3(-width * 0.72, crown - 0.024, z), Vector3(-width * 0.37, crown - 0.008, z),
		Vector3(0.0, crown, z), Vector3(width * 0.37, crown - 0.008, z),
		Vector3(width * 0.72, crown - 0.024, z), Vector3(width * 0.968, edge + 0.065, z),
		Vector3(width, edge, z),
	])


func _build_back_curtain(fabric: Material, glazing: Material, seam: Material) -> void:
	var low_left := Vector3(-0.255, 0.586, 1.251)
	var high_left := Vector3(-0.285, 0.829, 1.235)
	var low_right := Vector3(0.255, 0.586, 1.251)
	var high_right := Vector3(0.285, 0.829, 1.235)
	var hem := _canopy_ring(1.248, 0.567, 0.938, 1.104)
	var upper := PackedVector3Array([high_left])
	upper.append_array(hem)
	upper.append(high_right)
	BodyMesh.faces(self, "ShapedRearCurtain", [
		PackedVector3Array([Vector3(-0.572, 0.285, 1.306), hem[0], high_left, low_left]),
		PackedVector3Array([low_right, high_right, hem[hem.size() - 1], Vector3(0.572, 0.285, 1.306)]),
		upper,
		PackedVector3Array([Vector3(-0.572, 0.285, 1.306), low_left, low_right, Vector3(0.572, 0.285, 1.306)]),
	], fabric)
	BodyMesh.faces(self, "RearCurtainGlazing", [PackedVector3Array([low_left, high_left, high_right, low_right])], glazing)
	var edge := [low_left, high_left, high_right, low_right]
	for index in range(edge.size()):
		BodyMesh.bar(self, "RearGlazingSeam", edge[index], edge[(index + 1) % edge.size()], 0.011, seam)
	for side: float in [-1.0, 1.0]:
		RickshawDetail.build_curtain_side(self, side, fabric, glazing, seam)


func _build_seats(seat: Material, bar_material: Material) -> void:
	RickshawDetail.loft(self, "PassengerCushion", [
		_body_ring(0.47, 0.439, 0.146, 0.235, 0.019),
		_body_ring(0.50, 0.493, 0.135, 0.256, 0.020),
		_body_ring(0.551, 0.503, 0.133, 0.266, 0.020),
		_body_ring(0.775, 0.508, 0.151, 0.282, 0.021),
		_body_ring(0.858, 0.498, 0.159, 0.275, 0.020),
		_body_ring(0.888, 0.475, 0.190, 0.261, 0.013),
	], seat)
	RickshawDetail.loft(self, "PassengerBackrest", [
		_body_ring(0.874, 0.434, 0.249, 0.475, 0.025),
		_body_ring(0.902, 0.473, 0.237, 0.575, 0.026),
		_body_ring(0.932, 0.494, 0.218, 0.608, 0.024),
		_body_ring(1.016, 0.494, 0.236, 0.617, 0.022),
		_body_ring(1.081, 0.474, 0.267, 0.579, 0.020),
		_body_ring(1.110, 0.430, 0.281, 0.525, 0.016),
	], seat)
	RickshawDetail.loft(self, "DriverSaddle", [
		_body_ring(-0.441, 0.226, 0.052, 0.106, 0.008),
		_body_ring(-0.360, 0.265, 0.039, 0.146, 0.017),
		_body_ring(-0.144, 0.266, 0.048, 0.159, 0.022),
		_body_ring(-0.067, 0.218, 0.059, 0.134, 0.014),
	], seat)
	RickshawDetail.loft(self, "DriverBackrest", [
		_body_ring(-0.145, 0.203, 0.147, 0.328, 0.011),
		_body_ring(-0.082, 0.229, 0.146, 0.407, 0.018),
		_body_ring(-0.024, 0.215, 0.172, 0.367, 0.012),
	], seat)
	for side: float in [-1.0, 1.0]:
		BodyMesh.bar(self, "SeatBracket", Vector3(side * 0.168, -0.252, -0.235), Vector3(side * 0.168, 0.082, -0.235), 0.026, bar_material)


func _build_cabin_divider(paint: Material, trim: Material, metal: Material) -> void:
	# The seat frame separates the footwells at floor height.
	RickshawDetail.loft(self, "PressedDriverSeatBase", [
		_body_ring(-0.404, 0.273, -0.136, 0.065, 0.014),
		_body_ring(-0.347, 0.288, -0.141, 0.091, 0.019),
		_body_ring(-0.143, 0.289, -0.132, 0.099, 0.015),
		_body_ring(-0.042, 0.262, -0.128, 0.074, 0.012),
	], paint)
	RickshawDetail.loft(self, "PressedPassengerFootwellDivider", [
		_body_ring(-0.009, 0.490, -0.135, 0.155, 0.012),
		_body_ring(0.014, 0.519, -0.140, 0.179, 0.010),
		_body_ring(0.050, 0.517, -0.135, 0.180, 0.010),
		_body_ring(0.073, 0.493, -0.131, 0.157, 0.012),
	], paint)
	BodyMesh.bar(self, "PassengerDividerEdgeTrim", Vector3(-0.504, 0.178, 0.039),
		Vector3(0.504, 0.178, 0.039), 0.014, trim)
	BodyMesh.bar(self, "TransversePassengerHandrail", Vector3(-0.531, 0.395, 0.062),
		Vector3(0.531, 0.395, 0.062), 0.018, trim)
	for side: float in [-1.0, 1.0]:
		BodyMesh.bar(self, "SeatBackRailBracket", Vector3(side * 0.207, 0.131, 0.040),
			Vector3(side * 0.207, 0.396, 0.055), 0.015, trim)
		BodyMesh.bar(self, "CabinDividerSideStanchionFoot", Vector3(side * 0.538, -0.125, 0.047),
			Vector3(side * 0.542, 0.206, 0.053), 0.021, paint)
		BodyMesh.bar(self, "SlimCabinDividerSideStanchion", Vector3(side * 0.542, 0.192, 0.053),
			Vector3(side * 0.557, 0.993, 0.068), 0.016, trim)
		BodyMesh.bar(self, "CabinDividerRoofBracket", Vector3(side * 0.557, 0.982, 0.068),
			Vector3(side * 0.588, 0.991, 0.068), 0.015, trim)
		var rib := PackedVector3Array([
			Vector3(side * 0.125, -0.031, 0.074), Vector3(side * 0.381, -0.068, 0.074),
			Vector3(side * 0.424, -0.042, 0.074), Vector3(side * 0.424, 0.082, 0.074),
			Vector3(side * 0.383, 0.108, 0.074), Vector3(side * 0.125, 0.060, 0.074),
		])
		for index in rib.size():
			BodyMesh.bar(self, "DividerPressedReinforcement", rib[index], rib[(index + 1) % rib.size()], 0.0038, paint)
		BodyMesh.detail_boxes(self, "PassengerDividerFasteners", [
			[Vector3(side * 0.468, 0.111, 0.074), Vector3(0.015, 0.015, 0.007)],
			[Vector3(side * 0.468, -0.046, 0.074), Vector3(0.015, 0.015, 0.007)],
		], metal)
	_build_passenger_side_guard(trim, metal)


func _build_passenger_side_guard(trim: Material, metal: Material) -> void:
	# The flat guard links the right stanchion and rear quarter. Passengers board on the left.
	var front := Vector3(0.557, 0.252, 0.058)
	var rear := Vector3(0.629, 0.255, 0.941)
	var profile := PackedVector3Array([
		Vector3(-0.005, -0.016, 0), Vector3(-0.008, -0.013, 0),
		Vector3(-0.008, 0.013, 0), Vector3(-0.005, 0.016, 0),
		Vector3(0.005, 0.016, 0), Vector3(0.008, 0.013, 0),
		Vector3(0.008, -0.013, 0), Vector3(0.005, -0.016, 0),
	])
	var near_end := PackedVector3Array()
	var far_end := PackedVector3Array()
	for point: Vector3 in profile:
		near_end.append(front + point)
		far_end.append(rear + point)
	BodyMesh.loft(self, "RightPassengerSideGuard", [near_end, far_end], metal)
	BodyMesh.detail_boxes(self, "PassengerSideGuardMounts", [
		[Vector3(0.551, 0.252, 0.062), Vector3(0.028, 0.056, 0.038)],
		[Vector3(0.632, 0.243, 0.939), Vector3(0.024, 0.061, 0.050)],
	], trim)
	BodyMesh.bar(self, "PassengerSideGuardFrontBolt", Vector3(0.563, 0.252, 0.069),
		Vector3(0.568, 0.252, 0.069), 0.005, metal)
	BodyMesh.bar(self, "PassengerSideGuardRearBolt", Vector3(0.642, 0.252, 0.930),
		Vector3(0.648, 0.252, 0.930), 0.005, metal)


func _build_lighting(trim: Material, rim: Material) -> void:
	var lamp := RickshawDetail.finish("RickshawClearHeadlampGlass", "e5e6da", 0.19, 0.06)
	lamp.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	lamp.albedo_color.a = 0.30
	var turn_lens := RickshawDetail.finish("RickshawAmberLens", "c27b21", 0.31, 0.11)
	_brake_material = RickshawDetail.finish("RickshawRedTailLampLens", "9e1827", 0.30, 0.08)
	_brake_material.emission_enabled = true
	_brake_material.emission = Color("e10822")
	_brake_material.emission_energy_multiplier = 0.3
	RickshawDetail.lights(self, rim, trim, lamp, turn_lens)
	for side: float in [-1.0, 1.0]:
		_add_box("RearVerticalLampHousing", Vector3(0.100, 0.192, 0.020), Vector3(side * 0.462, 0.150, 1.296), trim)
		_add_box("RearStopLens", Vector3(0.081, 0.077, 0.009), Vector3(side * 0.462, 0.132, 1.307), _brake_material)
		_add_box("RearAmberSignalLens", Vector3(0.081, 0.041, 0.009), Vector3(side * 0.462, 0.204, 1.307), turn_lens)
		_add_box("RearReflectorStrip", Vector3(0.079, 0.018, 0.009), Vector3(side * 0.462, 0.076, 1.307), _brake_material)
		for rib in range(4):
			_add_box("RearStopLensMoulding", Vector3(0.077, 0.0015, 0.0018),
				Vector3(side * 0.462, 0.115 + 0.013 * rib, 1.312), _brake_material)
		for rib in range(-2, 3):
			_add_box("RearAmberLensMoulding", Vector3(0.0013, 0.033, 0.0017),
				Vector3(side * 0.462 + rib * 0.013, 0.204, 1.312), turn_lens)
		_add_box("RearLensHousingDivider", Vector3(0.082, 0.004, 0.002),
			Vector3(side * 0.462, 0.177, 1.312), trim)


func _oval(label: String, at: Vector3, size: Vector3, material: Material) -> MeshInstance3D:
	var sphere := SphereMesh.new()
	sphere.radius = 0.5
	sphere.height = 1.0
	sphere.radial_segments = 16
	sphere.rings = 5
	var node := BodyMesh.part(self, label, sphere, material)
	node.position = at
	node.scale = size
	return node


func _build_front_fender(pivot: Node3D, paint: Material) -> void:
	var strips: Array[PackedVector3Array] = []
	for index in 24:
		var start := -1.15 + 2.27 * index / 24.0
		var end := -1.15 + 2.27 * (index + 1.0) / 24.0
		for band in 8:
			var a := lerpf(-1.0, 1.0, band / 8.0)
			var b := lerpf(-1.0, 1.0, (band + 1.0) / 8.0)
			strips.append(PackedVector3Array([
				_fender_point(start, a), _fender_point(start, b),
				_fender_point(end, b), _fender_point(end, a),
			]))
	BodyMesh.faces(pivot, "SteeringFrontMudguard", strips, paint)


func _fender_point(angle: float, band: float) -> Vector3:
	var lip := 0.257 + 0.023 * sqrt(maxf(0.0, 1.0 - band * band))
	return Vector3(band * 0.106, cos(angle) * lip, sin(angle) * lip)
