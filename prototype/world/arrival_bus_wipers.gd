extends RefCounted
## Top-hung windshield wipers on the two upper panes of the classic BEST coach.

const PIVOTS := [Vector3(-0.929, 2.654, -4.523), Vector3(0.929, 2.654, -4.523)]
const WIPERS := [&"WiperLeft", &"WiperRight"]
const PARKED_DEGREES := 30.0
const OUTER_DEGREES := 4.0
const INNER_DEGREES := 70.0


static func build(coach: Node3D) -> void:
	var enamel := _finish("242b2b", 0.46, 0.35)
	var rubber := _finish("141a1a", 0.83, 0.0)
	var steel := _finish("727877", 0.48, 0.69)
	var mounts := Node3D.new()
	mounts.name = "WiperMounts"
	coach.add_child(mounts)
	var pin := CylinderMesh.new()
	pin.top_radius = 0.012
	pin.bottom_radius = 0.012
	pin.height = 0.024
	pin.radial_segments = 16
	pin.rings = 0
	for index in WIPERS.size():
		var pivot: Vector3 = PIVOTS[index]
		# The rubber escutcheon seats on the header and the bearing remains fixed.
		_box(mounts, pivot + Vector3(0, 0, 0.006), Vector3(0.042, 0.039, 0.013), rubber)
		_part(mounts, pin, pivot - Vector3(0, 0, 0.012), steel, Basis(Vector3.RIGHT, PI / 2.0))
		var arm := Node3D.new()
		arm.name = WIPERS[index]
		arm.position = pivot
		var side := 1.0 if index == 0 else -1.0
		# Export bakes the park pose. Native sweeps are relative to that authored zero.
		arm.set_meta(&"ue_outer_sweep_degrees", side * (OUTER_DEGREES - PARKED_DEGREES))
		arm.set_meta(&"ue_inner_sweep_degrees", side * (INNER_DEGREES - PARKED_DEGREES))
		coach.add_child(arm)
		_build_arm(arm, enamel, rubber, steel, pin, side)
	set_sweep(coach, 0.0)


static func set_sweep(coach: Node3D, amount: float) -> void:
	# Amount is relative to the photographed park position: -1 outboard, +1 inboard.
	var endpoint := OUTER_DEGREES if amount < 0.0 else INNER_DEGREES
	var roll := deg_to_rad(lerpf(PARKED_DEGREES, endpoint, clampf(absf(amount), 0.0, 1.0)))
	for index in WIPERS.size():
		var arm := coach.get_node_or_null(NodePath(String(WIPERS[index]))) as Node3D
		if arm != null:
			arm.rotation.z = roll if index == 0 else -roll


static func _build_arm(arm: Node3D, enamel: Material, rubber: Material, steel: Material, pin: Mesh,
		side: float) -> void:
	# Dished root, pressed upper channel, tapered sprung lower member and separate blade joint.
	_part(arm, pin, Vector3(0, 0, -0.021), enamel, Basis(Vector3.RIGHT, PI / 2.0))
	_bar(arm, Vector3(0, -0.008, -0.026), Vector3(-side * 0.007, -0.173, -0.034), 0.026, 0.021,
		0.014, enamel)
	_bar(arm, Vector3(-side * 0.007, -0.169, -0.034), Vector3(side * 0.006, -0.507, -0.030), 0.016, 0.009,
		0.010, enamel)
	_bar(arm, Vector3(-side * 0.015, -0.116, -0.018), Vector3(-side * 0.014, -0.210, -0.028), 0.007, 0.005,
		0.006, steel)
	_box(arm, Vector3(side * 0.008, -0.517, -0.028), Vector3(0.034, 0.055, 0.019), enamel)
	_box(arm, Vector3(side * 0.008, -0.517, -0.039), Vector3(0.012, 0.023, 0.005), steel)
	var blade := Node3D.new()
	blade.name = &"BladeJoint"
	blade.position = Vector3(side * 0.009, -0.519, -0.024)
	blade.rotation.z = side * 0.064
	arm.add_child(blade)

	# A narrow squeegee lip sits close to the glass. The hinged bow and clips stand off its spine.
	_bar(blade, Vector3(0, 0.197, 0.032), Vector3(0, -0.203, 0.032), 0.008, 0.008, 0.009, rubber)
	_bar(blade, Vector3(0, 0.193, 0.025), Vector3(0, -0.200, 0.025), 0.011, 0.011, 0.007, enamel)
	var spine := PackedVector3Array([Vector3(0, 0.175, 0.002), Vector3(0, 0.104, -0.010),
		Vector3(0, 0.027, -0.018), Vector3(0, -0.030, -0.018),
		Vector3(0, -0.114, -0.010), Vector3(0, -0.179, 0.002)])
	for index in spine.size() - 1:
		_bar(blade, spine[index], spine[index + 1], 0.0075, 0.0075, 0.006, enamel)
	for y: float in [-0.153, -0.064, 0.060, 0.148]:
		_box(blade, Vector3(0, y, 0.007), Vector3(0.014, 0.018, 0.036), enamel)


static func _bar(parent: Node3D, a: Vector3, b: Vector3, width_a: float, width_b: float,
		depth: float, material: Material) -> void:
	var axis := (b - a).normalized()
	var side := axis.cross(Vector3.BACK).normalized()
	var normal := side.cross(axis).normalized()
	var along := [a, b]
	var widths := [width_a, width_b]
	var corners: PackedVector3Array = []
	for ring in 2:
		for corner: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
			corners.append(along[ring] + side * (0.5 * widths[ring] * corner.x)
				+ normal * (0.5 * depth * corner.y))
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var center := (a + b) * 0.5
	for face: Array in [[0, 1, 2, 3], [4, 5, 6, 7], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]:
		var face_center := (corners[face[0]] + corners[face[1]] + corners[face[2]] + corners[face[3]]) * 0.25
		var n := (corners[face[2]] - corners[face[0]]).cross(corners[face[1]] - corners[face[0]]).normalized()
		if n.dot(face_center - center) < 0.0:
			face.reverse()
			n = -n
		for corner: int in [0, 1, 2, 0, 2, 3]:
			surface.set_normal(n)
			surface.add_vertex(corners[face[corner]])
	surface.index()
	_part(parent, surface.commit(), Vector3.ZERO, material)


static func _box(parent: Node3D, at: Vector3, size: Vector3, material: Material) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	_part(parent, mesh, at, material)


static func _part(parent: Node3D, mesh: Mesh, at: Vector3, material: Material,
		basis := Basis.IDENTITY) -> void:
	var part := MeshInstance3D.new()
	part.mesh = mesh
	part.material_override = material
	part.transform = Transform3D(basis, at)
	parent.add_child(part)


static func _finish(color: String, roughness: float, metallic: float) -> StandardMaterial3D:
	var finish := StandardMaterial3D.new()
	finish.albedo_color = Color(color)
	finish.roughness = roughness
	finish.metallic = metallic
	return finish
