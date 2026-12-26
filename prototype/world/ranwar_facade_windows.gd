extends RefCounted
## Adds a batched interior illusion only to authored opaque panes in the exterior tiles.

const ROOM_SHADER := preload("res://world/ranwar_facade_windows.gdshader")
const GENERIC_GLASS := "mat_l2_glass"
const NIGHT_OCCUPANCY := 0.86
const EXTERIOR_GLASS: Array[String] = [
	GENERIC_GLASS, "mat_v1_mat_bandra_win_glass", "mat_v1_mat_balcony_door_glass",
	"mat_l2_anzar_curtain_glass", "mat_l2_anzar_window",
	"mat_l2_bandra_virendra_window_glass", "mat_l2_bandra_bay_view_glazing",
	"mat_l2_bandra_street_house_gallery_glass", "mat_l2_bandra_peninsula_shaded_glazing",
	"mat_l2_bandra_studio_junction_shaded_windows", "mat_l2_royal_manor_glazing",
	"mat_l2_vaidya_context_marian_deep_glass", "mat_l2_vaidya_context_glazing",
	"mat_l2_vaidya_met_recessed_glazing", "mat_l2_vaidya_met_atrium_glazing",
	"mat_l2_vaidya_lilavati_window_glass", "mat_l2_hill113_glass",
	"mat_l2_hill_front_glass", "mat_l2_chapel_frontage_glass", "mat_l2_carmel_glass",
	"mat_l2_bandra_coastal_apartments_window_0", "mat_l2_bandra_coastal_apartments_window_1",
	"mat_l2_mural_site_glass", "mat_l2_waroda_chemist_glass",
]
const PUBLIC_INTERIOR_BUFFER := 22.0
# Additional modeled walk-in storefronts without public_shop_door records.
const WALK_IN_FRONTAGES: Array[Vector3] = [
	Vector3(74.0, -70.0, 22.0), # Veronica's
	Vector3(127.49, -470.83, 22.0), # Jimme's Kitchen
	Vector3(115.38, -286.79, 22.0), # Mr MISU
	Vector3(-41.65, -104.55, 22.0), # Hearsch
]
const CORNERS: Array[Vector2] = [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1),
	Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]

var pane_count := 0
var lit_pane_count := 0
var batch_count := 0
var protected_pane_count := 0
var _public_entries := WALK_IN_FRONTAGES.duplicate()
var _material := ShaderMaterial.new()
var _draw_range := 190.0


func _init(access_points: Array[Dictionary], walk_in_shops: Array[Dictionary]) -> void:
	_material.shader = ROOM_SHADER
	if OS.has_feature("mobile"):
		_material.set_shader_parameter(&"night_fade_range", Vector2(60.0, 90.0))
		_draw_range = 145.0
	for entrance in access_points:
		if entrance["kind"] in ["public_shop_door", "scheduled_bank_door", "landmark_door"]:
			var buffer := 30.0 if entrance.get("entrance") == "wanton-house" else PUBLIC_INTERIOR_BUFFER
			_public_entries.append(Vector3(float(entrance["x"]), float(entrance["z"]), buffer))
	for shop in walk_in_shops:
		var threshold: Vector3 = shop["threshold"]
		_public_entries.append(Vector3(threshold.x, threshold.z, PUBLIC_INTERIOR_BUFFER))


func set_night_amount(value: float) -> void:
	_material.set_shader_parameter(&"night_amount", value)


func add_to_tile(architecture: MeshInstance3D, near: MeshInstance3D) -> void:
	var has_embedded_shop := false
	if architecture != null:
		for index in architecture.mesh.get_surface_count():
			var material := architecture.mesh.surface_get_material(index)
			if material != null and material.resource_name.to_lower() == "mat_l2_shop_room_floor":
				has_embedded_shop = true
				break
		_add_panes(architecture, has_embedded_shop)
	if near != null:
		_add_panes(near, has_embedded_shop)


func _add_panes(part: MeshInstance3D, has_embedded_shop: bool) -> void:
	var panes := SurfaceTool.new()
	panes.begin(Mesh.PRIMITIVE_TRIANGLES)
	var initial_count := pane_count
	var world_pose := part.global_transform
	for surface_index in part.mesh.get_surface_count():
		var original := part.mesh.surface_get_material(surface_index) as StandardMaterial3D
		if original == null or original.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
			continue
		var source_name := original.resource_name.to_lower()
		if source_name not in EXTERIOR_GLASS and not source_name.begins_with("mat_l2_bandra_studio_glazing_"):
			continue
		var buffers := part.mesh.surface_get_arrays(surface_index)
		_add_rectangles(panes, buffers, world_pose, original.albedo_color, has_embedded_shop)
	if pane_count == initial_count:
		return
	panes.index()
	var glazing := MeshInstance3D.new()
	glazing.name = "ExteriorRoomWindows"
	glazing.mesh = panes.commit()
	glazing.material_override = _material
	glazing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	glazing.visibility_range_end = _draw_range
	part.add_child(glazing)
	batch_count += 1


func _add_rectangles(panes: SurfaceTool, buffers: Array, world_pose: Transform3D, tint: Color,
		has_embedded_shop: bool) -> void:
	if not buffers[Mesh.ARRAY_INDEX] is PackedInt32Array or not buffers[Mesh.ARRAY_NORMAL] is PackedVector3Array:
		return
	var positions: PackedVector3Array = buffers[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = buffers[Mesh.ARRAY_NORMAL]
	var indices: PackedInt32Array = buffers[Mesh.ARRAY_INDEX]
	var diagonals: Dictionary[Vector2i, int] = {}
	for offset in range(0, indices.size() - 2, 3):
		var first := indices[offset]
		var second := indices[offset + 1]
		var third := indices[offset + 2]
		var normal := normals[first]
		if absf(normal.y) > 0.08 or normal.dot(normals[second]) < 0.99 or normal.dot(normals[third]) < 0.99:
			continue
		var ab := positions[first].distance_squared_to(positions[second])
		var bc := positions[second].distance_squared_to(positions[third])
		var ca := positions[third].distance_squared_to(positions[first])
		if bc > ab and bc >= ca:
			var swap := first
			first = second
			second = third
			third = swap
		elif ca > ab and ca > bc:
			var swap := second
			second = first
			first = third
			third = swap
		var key := Vector2i(mini(first, second), maxi(first, second))
		if not diagonals.has(key):
			diagonals[key] = third
			continue
		var opposite := diagonals[key]
		diagonals.erase(key)
		if normals[opposite].dot(normal) < 0.99:
			continue
		var diagonal := positions[second] - positions[first]
		var center := positions[first] + diagonal * 0.5
		if (positions[third] + positions[opposite]).distance_squared_to(center * 2.0) > 0.0001:
			continue
		var right := normal.cross(Vector3.UP).normalized()
		var size := Vector2(absf(diagonal.dot(right)), absf(diagonal.y))
		if size.x < 0.28 or size.y < 0.38 or size.x > 9.0 or size.y > 5.0:
			continue
		var edge := positions[third] - positions[first]
		if absf(edge.y) > 0.015 and absf(edge.dot(right)) > 0.015:
			continue
		var location := world_pose * center
		if (has_embedded_shop and location.y < 3.75) or _is_protected(location, size.x):
			protected_pane_count += 1
			continue
		_add_pane(panes, center, right, normal, size, tint, location)
		pane_count += 1


func _is_protected(location: Vector3, width: float) -> bool:
	var flat := Vector2(location.x, location.z)
	for entrance: Vector3 in _public_entries:
		var buffered := entrance.z + width * 0.5
		if flat.distance_squared_to(Vector2(entrance.x, entrance.y)) <= buffered * buffered:
			return true
	return false


func _add_pane(panes: SurfaceTool, center: Vector3, right: Vector3, normal: Vector3, size: Vector2,
		tint: Color, location: Vector3) -> void:
	var key := Vector3i((location * 20.0).round())
	var variation := float(hash(key) & 1023) / 1023.0
	var room := float(hash(key + Vector3i(7, 19, 31)) & 255) / 255.0
	var occupancy := 0.0
	if variation < NIGHT_OCCUPANCY:
		# Retain the brighter rooms and mix in dimmer lamps as occupancy increases.
		var lamp_strength := 1.0 - 0.28 * smoothstep(0.34, NIGHT_OCCUPANCY, variation)
		occupancy = lerpf(0.64, 1.0, room) * lamp_strength
		lit_pane_count += 1
	panes.set_normal(normal)
	panes.set_color(tint)
	panes.set_uv2(Vector2(occupancy, room))
	for corner in CORNERS:
		panes.set_uv(corner)
		var local := (corner - Vector2(0.5, 0.5)) * size
		panes.add_vertex(center + normal * 0.012 + right * local.x + Vector3.UP * local.y)
