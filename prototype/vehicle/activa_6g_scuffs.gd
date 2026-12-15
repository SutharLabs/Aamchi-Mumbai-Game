extends RefCounted
## Surface abrasion for the rigged Activa's opaque body mesh.

const SCUFF_SHADER := preload("res://vehicle/activa_6g_scuffs.gdshader")
const MAX_MARKS := 6

var _body: MeshInstance3D
var _surface: TriangleMesh
var _overlay: ShaderMaterial
var _original_overlay: Material
var _centers := PackedVector4Array()
var _normals := PackedVector4Array()
var _count := 0
var _next := 0


func mark(visual: Node3D, world_position: Vector3, world_outward: Vector3, severity: float) -> bool:
	if severity < 0.04 or not is_instance_valid(visual) or not visual.is_inside_tree():
		return false
	if not is_instance_valid(_body):
		_body = visual.find_child("Body_Mesh", true, false) as MeshInstance3D
		if _body == null or _body.mesh == null:
			return false
		_surface = _body.mesh.generate_triangle_mesh()
		_original_overlay = _body.material_overlay
	if _surface == null:
		return false

	var origin := _body.to_local(world_position)
	var direction := (_body.global_basis.inverse() * world_outward).normalized()
	var hit := _surface.intersect_segment(origin + direction * 0.16, origin - direction * 0.38)
	if hit.is_empty():
		return false

	if _overlay == null:
		_centers.resize(MAX_MARKS)
		_normals.resize(MAX_MARKS)
		_overlay = ShaderMaterial.new()
		_overlay.shader = SCUFF_SHADER
		_body.material_overlay = _overlay

	var point: Vector3 = hit["position"]
	var surface_normal: Vector3 = hit["normal"]
	if surface_normal.dot(direction) < 0.0:
		surface_normal = -surface_normal
	var radius := lerpf(0.045, 0.16, clampf(severity, 0.0, 1.0))
	_centers[_next] = Vector4(point.x, point.y, point.z, radius)
	_normals[_next] = Vector4(surface_normal.x, surface_normal.y, surface_normal.z, severity)
	_next = (_next + 1) % MAX_MARKS
	_count = mini(_count + 1, MAX_MARKS)
	_overlay.set_shader_parameter("mark_centers", _centers)
	_overlay.set_shader_parameter("mark_normals", _normals)
	_overlay.set_shader_parameter("mark_count", _count)
	return true


func clear() -> void:
	if is_instance_valid(_body) and _overlay != null:
		_body.material_overlay = _original_overlay
	_overlay = null
	_count = 0
	_next = 0
