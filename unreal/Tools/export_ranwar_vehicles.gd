extends SceneTree
## Export complete parked vehicle geometry and separate wiper assemblies for Unreal.

const Fleet := preload("res://vehicle/ranwar_fleet.gd")
const VEHICLES := {
	"Hatchback": &"hatch",
	"Rickshaw": &"rickshaw",
	"Motorcycle": &"commuter",
	"Scooter": &"scooter",
}


func _initialize() -> void:
	_export.call_deferred()


func _export() -> void:
	var arguments := OS.get_cmdline_user_args()
	var wagonr_road := arguments.size() == 2 and arguments[1] == "--wagonr-road"
	if (arguments.size() != 1 and not wagonr_road) or not arguments[0].is_absolute_path():
		printerr("Pass an absolute output directory and optionally --wagonr-road after --.")
		quit(ERR_INVALID_PARAMETER)
		return
	var output := arguments[0]
	var result := DirAccess.make_dir_recursive_absolute(output)
	if result == OK and wagonr_road:
		result = _export_vehicle("Hatchback", &"hatch", output, true)
	elif result == OK:
		for asset_name: String in VEHICLES:
			result = _export_vehicle(asset_name, VEHICLES[asset_name], output)
			if result != OK:
				break
	if result != OK:
		printerr("Ranwar vehicle export failed: ", error_string(result))
	quit(result)


func _export_vehicle(asset_name: String, kind: StringName, output: String, road: bool = false) -> Error:
	var vehicle := Fleet.create(kind)
	root.add_child(vehicle)
	# Unreal Interchange maps glTF (X,Y,Z) to (X,Z,Y). Move the Godot vehicle's
	# -Z nose to glTF +X, and its +X right side to glTF +Z.
	var axis_conversion := Transform3D(Basis(Vector3.UP, -PI / 2.0), Vector3.ZERO)
	var parts: Array[Dictionary] = []
	var wipers: Array[Dictionary] = []
	var wheel_pivots: Dictionary[Node3D, String] = {}
	if road:
		for roll: Node3D in vehicle.get("_wheel_rolls"):
			var pivot := roll.get_parent_node_3d()
			var name := "Front" if pivot.position.z < 0.0 else "Rear"
			name += "Left" if pivot.position.x < 0.0 else "Right"
			wheel_pivots[pivot] = name + "Wheel"
	_collect_visible_parts(vehicle, axis_conversion, parts, wipers, wheel_pivots, road)
	if parts.is_empty():
		vehicle.free()
		return ERR_INVALID_DATA
	var ground_y := INF
	for part: Dictionary in parts:
		var transform: Transform3D = part.transform
		var positions: PackedVector3Array = part.arrays[Mesh.ARRAY_VERTEX]
		for position: Vector3 in positions:
			ground_y = minf(ground_y, (transform * position).y)
	var finishes: Dictionary[Material, StandardMaterial3D] = {}
	for part: Dictionary in parts:
		var material := part.material as StandardMaterial3D
		if material == null:
			vehicle.free()
			printerr("Ranwar vehicle mesh part has no original standard material.")
			return ERR_INVALID_DATA
		if not finishes.has(material):
			var finish := material.duplicate() as StandardMaterial3D
			if material.resource_name.begins_with(asset_name + "_"):
				finish.resource_name = material.resource_name
			else:
				finish.resource_name = "%s_Finish_%02d" % [asset_name, finishes.size()]
			finishes[material] = finish
	var ground := Vector3(0, ground_y, 0)
	if road:
		var road_result := _export_road_parts(vehicle, parts, wheel_pivots, axis_conversion, ground, finishes, output)
		vehicle.free()
		return road_result
	var result := _write_glb(asset_name, parts, ground, finishes, output)
	if result == OK and not wipers.is_empty():
		result = _export_wipers(asset_name, parts, wipers, ground, finishes, output)
	vehicle.free()
	return result


func _export_road_parts(vehicle: Node3D, parts: Array[Dictionary], wheel_pivots: Dictionary[Node3D, String],
		axes: Transform3D, ground: Vector3, finishes: Dictionary[Material, StandardMaterial3D], output: String) -> Error:
	if wheel_pivots.size() != 4:
		return ERR_INVALID_DATA
	var by_part: Dictionary[String, Array] = {"Body": []}
	for name: String in wheel_pivots.values():
		by_part[name] = []
	for part: Dictionary in parts:
		if part.wiper < 0:
			by_part[part.wheel].append(part)
	var body: Array[Dictionary] = []
	body.assign(by_part["Body"])
	var result := _write_glb("Body", body, ground, finishes, output)
	if result != OK:
		return result
	var wheel_records := {}
	for pivot: Node3D in wheel_pivots:
		var name: String = wheel_pivots[pivot]
		var wheel: Array[Dictionary] = []
		wheel.assign(by_part[name])
		var center := axes * pivot.position
		result = _write_glb(name, wheel, center, finishes, output)
		if result != OK:
			return result
		wheel_records[name] = {"pivot_gltf_m": [center.x, center.y - ground.y, center.z],
			"radius_m": vehicle.get("wheel_radius")}
	var record := FileAccess.open(output.path_join("wagonr-road.json"), FileAccess.WRITE)
	if record == null:
		return FileAccess.get_open_error()
	record.store_string(JSON.stringify({"wheels": wheel_records, "ground_y": ground.y}, "\t") + "\n")
	return record.get_error()


func _write_glb(asset_name: String, parts: Array[Dictionary], origin: Vector3,
		finishes: Dictionary[Material, StandardMaterial3D], output: String) -> Error:
	var mesh := _combine_parts(asset_name, parts, origin, finishes)
	if mesh == null or mesh.get_surface_count() == 0:
		return ERR_INVALID_DATA
	var visual := MeshInstance3D.new()
	visual.name = asset_name
	visual.mesh = mesh
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var result := document.append_from_scene(visual, state)
	var path := output.path_join(asset_name + ".glb")
	if result == OK:
		result = document.write_to_filesystem(state, path)
	visual.free()
	if result == OK:
		print(asset_name, ": ", mesh.get_surface_count(), " material sections, ", mesh.get_aabb().size, " m, ", path)
	return result


func _export_wipers(asset_name: String, parts: Array[Dictionary], wipers: Array[Dictionary], ground: Vector3,
		finishes: Dictionary[Material, StandardMaterial3D], output: String) -> Error:
	var body: Array[Dictionary] = []
	var moving: Dictionary[int, Array] = {}
	for part: Dictionary in parts:
		var wiper_index: int = part.wiper
		if wiper_index < 0:
			body.append(part)
		else:
			if not moving.has(wiper_index):
				var blades: Array[Dictionary] = []
				moving[wiper_index] = blades
			moving[wiper_index].append(part)
	var result := _write_glb(asset_name + "Driving", body, ground, finishes, output)
	if result != OK:
		return result
	var metadata: Array[Dictionary] = []
	for index in wipers.size():
		var wiper := wipers[index]
		if not moving.has(index):
			return ERR_INVALID_DATA
		var pivot: Vector3 = wiper.pivot
		var axis: Vector3 = wiper.axis
		var name: String = wiper.name
		var blades: Array[Dictionary] = moving[index]
		result = _write_glb(name, blades, pivot, finishes, output)
		if result != OK:
			return result
		metadata.append({
			"part": name,
			"pivot_cm": [100 * pivot.x, 100 * pivot.z, 100 * (pivot.y - ground.y)],
			"axis": [axis.x, axis.z, axis.y],
			"sweep_degrees": wiper.sweep,
			"position": "front",
		})
	var file := FileAccess.open(output.path_join(asset_name + "-wipers.json"), FileAccess.WRITE)
	if file == null:
		return FileAccess.get_open_error()
	file.store_string(JSON.stringify({"schema": 1, "wipers": metadata}, "\t") + "\n")
	return file.get_error()


func _collect_visible_parts(node: Node3D, parent: Transform3D, parts: Array[Dictionary],
		wipers: Array[Dictionary], wheel_pivots: Dictionary[Node3D, String], road: bool,
		wiper_index: int = -1, wheel: String = "Body") -> void:
	# The Windows meter renders the readout at runtime.
	if not node.visible or node.has_meta(&"fare_preview"):
		return
	if node.has_meta(&"road_instrument_preview") or (road and node.name == &"SpeedometerNeedle"):
		return
	wheel = wheel_pivots.get(node, wheel)
	var transform := parent * node.transform
	if node.has_meta(&"wiper_axis"):
		wiper_index = wipers.size()
		wipers.append({
			"name": String(node.name),
			"pivot": transform.origin,
			"axis": (transform.basis * Vector3(node.get_meta(&"wiper_axis"))).normalized(),
			"sweep": node.get_meta(&"wiper_sweep_degrees"),
		})
	var visual := node as MeshInstance3D
	if visual != null and visual.mesh != null:
		for surface_index in visual.mesh.get_surface_count():
			parts.append({
				"arrays": visual.mesh.surface_get_arrays(surface_index),
				"material": visual.get_active_material(surface_index),
				"transform": transform,
				"wiper": wiper_index,
				"wheel": wheel,
			})
	for child: Node in node.get_children():
		if child is Node3D:
			_collect_visible_parts(child, transform, parts, wipers, wheel_pivots, road, wiper_index, wheel)


func _combine_parts(asset_name: String, parts: Array[Dictionary], origin: Vector3,
		finishes: Dictionary[Material, StandardMaterial3D]) -> ArrayMesh:
	var surfaces: Dictionary[Material, SurfaceTool] = {}
	var offsets: Dictionary[Material, int] = {}
	for part: Dictionary in parts:
		var arrays: Array = part.arrays
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var material := part.material as StandardMaterial3D
		if material == null or vertices.is_empty() or normals.size() != vertices.size():
			printerr("Ranwar vehicle mesh part is missing its original material, vertices, or normals.")
			return null
		if not surfaces.has(material):
			var surface := SurfaceTool.new()
			surface.begin(Mesh.PRIMITIVE_TRIANGLES)
			surface.set_material(finishes[material])
			surfaces[material] = surface
			offsets[material] = 0
		var surface: SurfaceTool = surfaces[material]
		var vertex_offset: int = offsets[material]
		var transform: Transform3D = part.transform
		var normal_basis := transform.basis.inverse().transposed()
		var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV] if arrays[Mesh.ARRAY_TEX_UV] != null else PackedVector2Array()
		for vertex_index in vertices.size():
			var vertex := transform * vertices[vertex_index] - origin
			surface.set_normal((normal_basis * normals[vertex_index]).normalized())
			surface.set_uv(uvs[vertex_index] if vertex_index < uvs.size() else Vector2.ZERO)
			surface.add_vertex(vertex)
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
		if indices.is_empty():
			for vertex_index in vertices.size():
				surface.add_index(vertex_offset + vertex_index)
		else:
			for vertex_index: int in indices:
				surface.add_index(vertex_offset + vertex_index)
		offsets[material] += vertices.size()
	var mesh := ArrayMesh.new()
	mesh.resource_name = asset_name
	for surface: SurfaceTool in surfaces.values():
		surface.commit(mesh)
	return mesh
