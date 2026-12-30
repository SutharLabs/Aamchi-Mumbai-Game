extends Node3D
## A swing door or gate whose surfaces and hinge come from the district bake.

const SWING_SPEED := 2.2
const SHUTTER_SPEED := 1.6
const SWEEP_STEP := 0.055
const STREET_SOLIDS := 1 | 2 | 4

var _body: AnimatableBody3D
var _model: MeshInstance3D
var _shape: CollisionShape3D
var _width := 0.0
var _height := 0.0
var _open_angle := 0.0
var _angle := 0.0
var _target := 0.0
var _is_gate := false
var _is_shutter := false
var _shutter_lift := 0.0
var _shutter_target := 0.0


func configure(record: Dictionary) -> bool:
	var hinge := _vector3(record.get("hinge"))
	var along := _vector2(record.get("along_xz"))
	var outward := _vector2(record.get("outward_xz"))
	if not hinge.is_finite() or not along.is_finite() or not outward.is_finite():
		return false
	if not is_equal_approx(along.length_squared(), 1.0) or not is_equal_approx(outward.length_squared(), 1.0):
		return false
	var width_value: Variant = record.get("width_m")
	var height_value: Variant = record.get("height_m")
	_is_shutter = record.get("kind", "") == "shutter"
	var swing_value: Variant = 90.0 if _is_shutter else record.get("swing_degrees")
	if not _number(width_value) or not _number(height_value) or not _number(swing_value):
		return false
	_width = float(width_value)
	_height = float(height_value)
	var swing := float(swing_value)
	if _width <= 0.0 or _height <= 0.0 or is_zero_approx(swing) or absf(swing) > 100.0:
		return false
	_is_gate = record.get("kind", "") == "gate"
	var local_depth := outward * -signf(swing)
	var local_frame := Basis(Vector3(along.x, 0.0, along.y), Vector3.UP, Vector3(local_depth.x, 0.0, local_depth.y))
	if not is_equal_approx(local_frame.determinant(), 1.0):
		return false
	var leaf := _leaf_mesh(record.get("sections"))
	if leaf == null:
		return false

	transform = Transform3D(local_frame, hinge)
	_open_angle = -deg_to_rad(swing)
	_body = AnimatableBody3D.new()
	_body.name = "DoorLeaf"
	_body.sync_to_physics = false
	add_child(_body)
	_model = MeshInstance3D.new()
	_model.mesh = leaf
	_body.add_child(_model)
	var bounds := leaf.get_aabb()
	var box := BoxShape3D.new()
	box.size = Vector3(_width, _height, maxf(0.035, bounds.size.z))
	_shape = CollisionShape3D.new()
	_shape.shape = box
	_shape.position = Vector3(_width * 0.5, _height * 0.5, bounds.get_center().z)
	_body.add_child(_shape)
	set_physics_process(false)
	return true


func interaction_point() -> Vector3:
	return to_global(Vector3(_width * 0.5, minf(_height * 0.5, 1.0), 0.0))


func leaf_rid() -> RID:
	return _body.get_rid()


func interaction_prompt() -> String:
	if _is_shutter:
		return "Lower shutter" if _shutter_target > 0.0 else "Raise shutter"
	if _is_gate:
		return "Close gate" if not is_zero_approx(_target) else "Open gate"
	return "Close front door" if not is_zero_approx(_target) else "Open front door"


func toggle() -> bool:
	if _is_shutter:
		_shutter_target = 0.0 if _shutter_target > 0.0 else _height
		set_physics_process(true)
		return true
	var next_target := _open_angle if is_zero_approx(_target) else 0.0
	if _sweep_is_blocked(_angle, next_target):
		return false
	_target = next_target
	set_physics_process(true)
	return true


func _physics_process(delta: float) -> void:
	if _is_shutter:
		_move_shutter(delta)
		return
	var next := move_toward(_angle, _target, SWING_SPEED * delta)
	if _sweep_is_blocked(_angle, next):
		return
	_angle = next
	_body.rotation.y = _angle
	if is_equal_approx(_angle, _target):
		set_physics_process(false)


func _move_shutter(delta: float) -> void:
	var next := move_toward(_shutter_lift, _shutter_target, SHUTTER_SPEED * minf(delta, 0.08))
	var exposed := _height - next
	var box := _shape.shape as BoxShape3D
	var size := Vector3(_width, exposed, box.size.z)
	var center := Vector3(_width * 0.5, next + exposed * 0.5, _shape.position.z)
	if next < _shutter_lift:
		var probe := BoxShape3D.new()
		probe.size = size
		var query := PhysicsShapeQueryParameters3D.new()
		query.shape = probe
		query.collision_mask = STREET_SOLIDS
		query.exclude = [_body.get_rid()]
		query.transform = global_transform * Transform3D(Basis.IDENTITY, center)
		for hit: Dictionary in get_world_3d().direct_space_state.intersect_shape(query, 16):
			var collider: Variant = hit.get("collider")
			if collider is CharacterBody3D or collider is RigidBody3D:
				_shutter_target = _height
				return
	_shutter_lift = next
	_model.visible = not is_zero_approx(exposed)
	_shape.disabled = not _model.visible
	if _model.visible:
		_model.position.y = next
		_model.scale.y = exposed / _height
		box.size = size
		_shape.position = center
	if is_equal_approx(_shutter_lift, _shutter_target):
		set_physics_process(false)


func _sweep_is_blocked(from_angle: float, to_angle: float) -> bool:
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = _shape.shape
	query.collision_mask = STREET_SOLIDS
	query.exclude = [_body.get_rid()]
	query.margin = 0.015
	var space := get_world_3d().direct_space_state
	var count := maxi(1, ceili(absf(to_angle - from_angle) / SWEEP_STEP))
	for step in range(1, count + 1):
		var yaw := lerpf(from_angle, to_angle, float(step) / count)
		query.transform = global_transform * Transform3D(Basis(Vector3.UP, yaw), Vector3.ZERO) * _shape.transform
		for hit: Dictionary in space.intersect_shape(query, 16):
			var body: Variant = hit.get("collider")
			if body is CharacterBody3D or body is RigidBody3D:
				return true
	return false


static func _leaf_mesh(value: Variant) -> ArrayMesh:
	if not value is Array or value.is_empty():
		return null
	var result := ArrayMesh.new()
	for section: Variant in value:
		if not section is Dictionary:
			return null
		var source_vertices: Variant = section.get("vertices")
		var source_normals: Variant = section.get("normals")
		var source_uvs: Variant = section.get("uvs", [])
		var source_triangles: Variant = section.get("triangles")
		if not source_vertices is Array or not source_normals is Array or not source_uvs is Array \
				or not source_triangles is Array or source_vertices.size() != source_normals.size() \
				or (not source_uvs.is_empty() and source_uvs.size() != source_vertices.size()) \
				or source_vertices.size() < 3 or source_triangles.is_empty() or source_triangles.size() % 3 != 0:
			return null
		var vertices := PackedVector3Array()
		var normals := PackedVector3Array()
		var uvs := PackedVector2Array()
		var indices := PackedInt32Array()
		for i in source_vertices.size():
			var point := _vector3(source_vertices[i])
			var normal := _vector3(source_normals[i])
			if not point.is_finite() or not normal.is_finite() or normal.is_zero_approx():
				return null
			vertices.append(Vector3(point.x, point.y, -point.z))
			normals.append(Vector3(normal.x, normal.y, -normal.z).normalized())
			if not source_uvs.is_empty():
				var uv := _vector2(source_uvs[i])
				if not uv.is_finite():
					return null
				uvs.append(uv)
		for index: Variant in source_triangles:
			if not _number(index) or float(index) != int(index) or int(index) < 0 or int(index) >= vertices.size():
				return null
			indices.append(int(index))
		# Godot's front faces are clockwise after conversion from the source frame.
		for i in range(0, indices.size(), 3):
			var a := indices[i]
			var b := indices[i + 1]
			var c := indices[i + 2]
			if (vertices[b] - vertices[a]).cross(vertices[c] - vertices[a]).dot(normals[a] + normals[b] + normals[c]) > 0.0:
				indices[i + 1] = c
				indices[i + 2] = b
		var material := _leaf_material(section)
		if material == null:
			return null
		var arrays: Array = []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = vertices
		arrays[Mesh.ARRAY_NORMAL] = normals
		if not uvs.is_empty():
			arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_INDEX] = indices
		result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		result.surface_set_material(result.get_surface_count() - 1, material)
	return result


static func _leaf_material(section: Dictionary) -> StandardMaterial3D:
	var components: Variant = section.get("color")
	var roughness: Variant = section.get("roughness")
	var metallic: Variant = section.get("metallic")
	if not components is Array or components.size() != 4 or not _number(roughness) or not _number(metallic):
		return null
	for component: Variant in components:
		if not _number(component):
			return null
	var result := StandardMaterial3D.new()
	result.resource_name = str(section.get("material", "Door finish"))
	result.albedo_color = Color(float(components[0]), float(components[1]), float(components[2]), float(components[3]))
	result.roughness = float(roughness)
	result.metallic = float(metallic)
	return result


static func _number(value: Variant) -> bool:
	return (value is float or value is int) and is_finite(float(value))


static func _vector2(value: Variant) -> Vector2:
	if not value is Array or value.size() != 2 or not _number(value[0]) or not _number(value[1]):
		return Vector2.INF
	return Vector2(float(value[0]), float(value[1]))


static func _vector3(value: Variant) -> Vector3:
	if not value is Array or value.size() != 3 or not _number(value[0]) or not _number(value[1]) or not _number(value[2]):
		return Vector3.INF
	return Vector3(float(value[0]), float(value[1]), float(value[2]))
