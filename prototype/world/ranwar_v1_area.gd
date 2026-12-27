extends Node3D
## The v1 tiles share the original game frame. Render detail and collision have independent lifetimes.

const FacadeWindows := preload("res://world/ranwar_facade_windows.gd")
const VestibuleDoor := preload("res://world/ranwar_vestibule_door.gd")
const ASSET_PATH := "res://world/areas/ranwar_v1/ranwar-v1.glb"
const MANIFEST_PATH := "res://world/areas/ranwar_v1/area.json"
const VAIDYA_LAYOUT_PATH := "res://world/areas/ranwar_v1/vaidya-roads.json"
const ASSET_NAME := "ranwar-v1.glb"
const TILE_PREFIX := "V1_Tile_"
const MANIFEST_MAX_BYTES := 1024 * 1024
const VESTIBULE_DOORS_PATH := "res://world/areas/ranwar_v1/vestibule-doors.json"
const VESTIBULE_DOORS_MAX_BYTES := 4 * 1024 * 1024
const DOOR_REACH := 1.65
const FACADE_RANGE := 120.0
const PROP_RANGE := 125.0
const TREE_RANGE := 180.0
const MOBILE_RANGE_FACTOR := 0.8
const REFRESH_INTERVAL := 0.12
const CAMERA_CUT_SQUARED := 30.0 * 30.0
const SECTIONS: Array[String] = ["architecture", "ground", "props", "vegetation", "near", "far", "collision"]


class Tile:
	var center: Vector2
	var facade_bounds: Rect2
	var prop_bounds: Rect2
	var sections: Array[String] = []
	var parts: Dictionary[String, MeshInstance3D] = {}


var extent := Rect2()
var has_vaidya_extension := false
var access_points: Array[Dictionary] = []
var _tiles: Dictionary[Vector2i, Tile] = {}
var _total_meshes := 0
var _collision_tiles := 0
var _active_meshes := 0
var _active_tiles := 0
var _peak_active_meshes := 0
var _last_focus := Vector2.INF
var _next_refresh := 0.0
var _range_factor := 1.0
var _facade_windows: FacadeWindows
var _vestibule_doors: Array[VestibuleDoor] = []


func load_tiles() -> bool:
	var manifest := read_manifest()
	if manifest.is_empty() or not ResourceLoader.exists(ASSET_PATH, "PackedScene"):
		return false
	var layout_hash: Variant = manifest.get("vaidya_layout_sha256", "")
	if not layout_hash is String:
		return false
	if not layout_hash.is_empty():
		if not FileAccess.file_exists(VAIDYA_LAYOUT_PATH) \
				or FileAccess.get_sha256(VAIDYA_LAYOUT_PATH) != layout_hash:
			return false
		has_vaidya_extension = true
	var vestibule_hash: Variant = manifest.get("vestibule_doors_sha256", "")
	if not vestibule_hash is String:
		return false
	var bounds: Array = manifest["bounds_xz"]
	var minimum := Vector2(float(bounds[0]), float(bounds[1]))
	var maximum := Vector2(float(bounds[2]), float(bounds[3]))
	extent = Rect2(minimum, maximum - minimum)
	if not extent.is_finite() or not extent.has_area():
		return false
	for value: Variant in manifest["tiles"]:
		if not _register_tile(value):
			return false
	for value: Variant in manifest["access_points"]:
		if not _register_access_point(value):
			return false
	var packed := ResourceLoader.load(ASSET_PATH, "PackedScene") as PackedScene
	if packed == null:
		return false
	var source := packed.instantiate()
	if source == null:
		return false
	var root_pose := (source as Node3D).transform if source is Node3D else Transform3D.IDENTITY
	if not _register_meshes(source, root_pose) or _total_meshes == 0 or _collision_tiles == 0:
		source.free()
		return false
	for tile: Tile in _tiles.values():
		if tile.parts.size() != tile.sections.size():
			source.free()
			return false
		if not tile.parts.has("collision"):
			continue
		var source_mesh := tile.parts["collision"]
		var shape := source_mesh.mesh.create_trimesh_shape()
		if shape == null:
			source.free()
			return false
		shape.backface_collision = true
		var collider := StaticBody3D.new()
		collider.name = "DistrictCollision"
		var collision := CollisionShape3D.new()
		collision.shape = shape
		collider.add_child(collision)
		source_mesh.add_child(collider)
		source_mesh.mesh = null
		tile.parts.erase("collision")
	name = "RanwarV1"
	add_child(source)
	_range_factor = MOBILE_RANGE_FACTOR if OS.has_feature("mobile") else 1.0
	return _load_vestibule_doors(vestibule_hash)


func start(initial_focus: Vector3) -> void:
	_refresh(Vector2(initial_focus.x, initial_focus.z))


func build_facade_windows(walk_in_shops: Array[Dictionary]) -> void:
	_facade_windows = FacadeWindows.new(access_points, walk_in_shops)
	for tile: Tile in _tiles.values():
		_facade_windows.add_to_tile(tile.parts.get("architecture"), tile.parts.get("near"))


func set_facade_night_amount(value: float) -> void:
	if _facade_windows != null:
		_facade_windows.set_night_amount(value)


func stats() -> Dictionary:
	return {
		"mode": "v1",
		"total_chunks": _tiles.size(),
		"active_chunks": _active_tiles,
		"total_meshes": _total_meshes,
		"active_meshes": _active_meshes,
		"peak_active_meshes": _peak_active_meshes,
		"collision_tiles": _collision_tiles,
		"vestibule_doors": _vestibule_doors.size(),
		"facade_windows": _facade_windows.pane_count if _facade_windows != null else 0,
		"lit_facade_windows": _facade_windows.lit_pane_count if _facade_windows != null else 0,
		"facade_window_batches": _facade_windows.batch_count if _facade_windows != null else 0,
		"protected_facade_panes": _facade_windows.protected_pane_count if _facade_windows != null else 0,
	}


func vestibule_door_for(player: CharacterBody3D, collision_mask: int) -> VestibuleDoor:
	var from := player.global_position + Vector3.UP
	var best_distance := DOOR_REACH * DOOR_REACH
	var best: VestibuleDoor
	var space := get_world_3d().direct_space_state
	for door: VestibuleDoor in _vestibule_doors:
		var to := door.interaction_point()
		var distance := from.distance_squared_to(to)
		if distance >= best_distance or absf(from.y - to.y) > 0.8:
			continue
		var reach := PhysicsRayQueryParameters3D.create(from, to, collision_mask, [player.get_rid(), door.leaf_rid()])
		if not from.is_equal_approx(to) and not space.intersect_ray(reach).is_empty():
			continue
		best = door
		best_distance = distance
	return best


func _load_vestibule_doors(expected_sha256: String) -> bool:
	if expected_sha256.is_empty():
		return true
	var file := FileAccess.open(VESTIBULE_DOORS_PATH, FileAccess.READ)
	if file == null or file.get_length() > VESTIBULE_DOORS_MAX_BYTES \
			or FileAccess.get_sha256(VESTIBULE_DOORS_PATH) != expected_sha256:
		push_error("Could not read the Ranwar vestibule door manifest.")
		return false
	var definition: Variant = JSON.parse_string(file.get_as_text())
	if not definition is Dictionary or not definition.get("doors") is Array:
		push_error("Invalid Ranwar vestibule door manifest.")
		return false
	var unique := {}
	for value: Variant in definition["doors"]:
		if not value is Dictionary:
			push_error("Invalid Ranwar vestibule door entry.")
			return false
		var id := str(value.get("id", ""))
		var door := VestibuleDoor.new()
		if id.is_empty() or unique.has(id) or not door.configure(value):
			door.free()
			push_error("Invalid or duplicate Ranwar vestibule door: %s" % id)
			return false
		door.name = "VestibuleDoor_%s" % id.validate_node_name()
		door.set_meta("vestibule_door_id", id)
		add_child(door, true)
		_vestibule_doors.append(door)
		unique[id] = true
	return true


func _process(delta: float) -> void:
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var local_focus := to_local(camera.global_position)
	var focus := Vector2(local_focus.x, local_focus.z)
	_next_refresh -= delta
	if focus.distance_squared_to(_last_focus) >= CAMERA_CUT_SQUARED or _next_refresh <= 0.0:
		_refresh(focus)
		_next_refresh = REFRESH_INTERVAL


func _refresh(focus: Vector2) -> void:
	_last_focus = focus
	_active_meshes = 0
	_active_tiles = 0
	var facade_range := FACADE_RANGE * _range_factor
	var prop_range := PROP_RANGE * _range_factor
	var tree_range := TREE_RANGE * _range_factor
	for tile: Tile in _tiles.values():
		var show_near := tile.parts.has("near") and (not tile.parts.has("far") or
			_distance_squared_to_bounds(focus, tile.facade_bounds) < facade_range * facade_range)
		var any_visible := false
		for section: String in tile.parts:
			var part := tile.parts[section]
			var show_part := true
			match section:
				"near": show_part = show_near
				"far": show_part = not show_near
				"props": show_part = _distance_squared_to_bounds(focus, tile.prop_bounds) < prop_range * prop_range
				"vegetation": show_part = focus.distance_squared_to(tile.center) < tree_range * tree_range
			if part.visible != show_part:
				part.visible = show_part
			if show_part:
				_active_meshes += 1
				any_visible = true
		if any_visible:
			_active_tiles += 1
	_peak_active_meshes = maxi(_peak_active_meshes, _active_meshes)


static func _distance_squared_to_bounds(focus: Vector2, bounds: Rect2) -> float:
	return focus.distance_squared_to(focus.clamp(bounds.position, bounds.end))


static func read_manifest() -> Dictionary:
	if not FileAccess.file_exists(MANIFEST_PATH):
		return {}
	var file := FileAccess.open(MANIFEST_PATH, FileAccess.READ)
	if file == null or file.get_length() > MANIFEST_MAX_BYTES:
		return {}
	var parser := JSON.new()
	if parser.parse(file.get_as_text()) != OK or not parser.data is Dictionary:
		return {}
	var manifest: Dictionary = parser.data
	var bounds: Variant = manifest.get("bounds_xz")
	var tiles: Variant = manifest.get("tiles")
	var points: Variant = manifest.get("access_points")
	if manifest.get("schema_version") != 1 or manifest.get("asset") != ASSET_NAME:
		return {}
	if not bounds is Array or bounds.size() != 4 or not tiles is Array or tiles.is_empty():
		return {}
	if not points is Array or points.is_empty():
		return {}
	for coordinate: Variant in bounds:
		if not _is_number(coordinate):
			return {}
	return manifest


func _register_tile(value: Variant) -> bool:
	if not value is Dictionary:
		return false
	var x: Variant = value.get("x")
	var z: Variant = value.get("z")
	var center: Variant = value.get("center_xz")
	var sections: Variant = value.get("sections")
	if not _is_number(x) or not _is_number(z) or not center is Array or center.size() != 2:
		return false
	if float(x) != int(x) or float(z) != int(z):
		return false
	if not _is_number(center[0]) or not _is_number(center[1]) or not sections is Array or sections.is_empty():
		return false
	var id := Vector2i(int(x), int(z))
	if _tiles.has(id):
		return false
	var tile := Tile.new()
	tile.center = Vector2(float(center[0]), float(center[1]))
	for section: Variant in sections:
		if not section is String or section not in SECTIONS or section in tile.sections:
			return false
		tile.sections.append(section)
	_tiles[id] = tile
	return true


func _register_access_point(value: Variant) -> bool:
	if not value is Dictionary or not value.get("kind") is String or not value.get("owner") is String:
		return false
	for key: String in ["x", "z", "heading_deg", "width"]:
		if not _is_number(value.get(key)):
			return false
	if float(value["width"]) <= 0.0:
		return false
	access_points.append(value)
	return true


func _register_meshes(parent: Node, pose: Transform3D) -> bool:
	for child: Node in parent.get_children():
		var child_pose := pose * (child as Node3D).transform if child is Node3D else pose
		if child is MeshInstance3D:
			var part := child as MeshInstance3D
			var label := String(part.name)
			if not label.begins_with(TILE_PREFIX) or part.mesh == null:
				return false
			var fields := label.trim_prefix(TILE_PREFIX).split("_")
			if fields.size() != 3 or not fields[0].is_valid_int() or not fields[1].is_valid_int() or fields[2] not in SECTIONS:
				return false
			var tile: Tile = _tiles.get(Vector2i(fields[0].to_int(), fields[1].to_int()))
			var section := fields[2]
			if tile == null or section not in tile.sections or tile.parts.has(section):
				return false
			tile.parts[section] = part
			if section == "ground":
				part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			if section == "near" or section == "props":
				var world_box := child_pose * part.get_aabb()
				var bounds := Rect2(Vector2(world_box.position.x, world_box.position.z),
					Vector2(world_box.size.x, world_box.size.z))
				if section == "near":
					tile.facade_bounds = bounds
				else:
					tile.prop_bounds = bounds
			if section == "collision":
				_collision_tiles += 1
			else:
				_total_meshes += 1
		if not _register_meshes(child, child_pose):
			return false
	return true


static func _is_number(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value))
