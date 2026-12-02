extends "./export_ranwar_vehicles.gd"
## Bake the arrival coach and the arrival and parcel contact looks for Unreal.

const Bus := preload("res://world/arrival_bus.gd")
const Civilian := preload("res://character/locomotion_visual.gd")
const UNREAL_AXES := Basis(Vector3.UP, -PI / 2.0)
const BUS_FINISHES := "BestBus_Classic"
const BUS_MOVING_PARTS := ["WheelFrontLeft", "WheelFrontRight", "WheelRearLeft", "WheelRearRight",
	"DoorFront", "DoorRear", "WiperLeft", "WiperRight"]
const CIVILIANS := [
	["AnjaliKurta", Color("8b513c"), false, true, 0.94, 0],
	["Pedestrian", Color("587e77"), true, false, 1.00, 0],
	["Farah", Color("6c536f"), false, true, 0.97, 1],
	["Nitin", Color("a5744f"), true, false, 1.03, 0],
	["Leena", Color("809262"), false, true, 0.99, 2],
	["Iqbal", Color("62788d"), false, false, 0.98, 0],
	["Ravi", Color("786859"), true, false, 1.00, 0],
	["Kavita", Color("567c75"), false, true, 0.96, 1],
]


func _export() -> void:
	var arguments := OS.get_cmdline_user_args()
	var split_bus := arguments.size() == 2 and arguments[1] == "--bus-parts"
	if (arguments.size() != 1 and not split_bus) or not arguments[0].is_absolute_path():
		printerr("Pass an absolute arrival output directory after --, optionally followed by --bus-parts.")
		quit(ERR_INVALID_PARAMETER)
		return
	var output := arguments[0]
	var result := DirAccess.make_dir_recursive_absolute(output)
	if result == OK:
		result = _write_bus(output)
	if not split_bus:
		for entry: Array in CIVILIANS:
			if result != OK:
				break
			var mesh := _bake_civilian(entry[0], entry[1], entry[2], entry[3], entry[4], entry[5])
			result = _write_mesh(mesh, entry[0], output)
	if result != OK:
		printerr("Ranwar arrival export failed: ", error_string(result))
	quit(result)


func _write_bus(output: String) -> Error:
	var bus := Bus.new()
	root.add_child(bus)
	bus.set_door_open(1.0)
	var parts: Array[Dictionary] = []
	_collect_visible_parts(bus, Transform3D(UNREAL_AXES, Vector3.ZERO), parts)
	var result := _write_mesh(_combine_parts(BUS_FINISHES, parts, 0.0), "BestBus", output)
	if result == OK:
		result = _write_bus_parts(bus, parts, output)
	bus.free()
	return result


func _write_bus_parts(bus: Node3D, complete: Array[Dictionary], output: String) -> Error:
	var finishes: Dictionary[Material, int] = {}
	for part: Dictionary in complete:
		var material: Material = part.material
		if not finishes.has(material):
			finishes[material] = finishes.size()
	var pivots := {}
	var wiper_sweep := {}
	bus.set_door_open(0.0)
	for node_name: String in BUS_MOVING_PARTS:
		var node := bus.get_node_or_null(node_name) as Node3D
		if node == null:
			push_error("Cannot export missing BEST coach assembly: " + node_name)
			return ERR_INVALID_DATA
		var name := "BestBus" + node_name
		var pivot := UNREAL_AXES * node.position
		pivots[name] = [snappedf(pivot.x * 100.0, 0.01),
			snappedf(pivot.z * 100.0, 0.01), snappedf(pivot.y * 100.0, 0.01)]
		if node_name.begins_with("Wiper"):
			wiper_sweep[name] = [node.get_meta("ue_outer_sweep_degrees"), node.get_meta("ue_inner_sweep_degrees")]
		var pieces: Array[Dictionary] = []
		_collect_visible_parts(node, Transform3D(UNREAL_AXES, -pivot), pieces)
		var result := _write_mesh(_share_bus_finishes(pieces, finishes), name, output)
		if result != OK:
			return result
		node.hide()
	var body: Array[Dictionary] = []
	_collect_visible_parts(bus, Transform3D(UNREAL_AXES, Vector3.ZERO), body)
	var result := _write_mesh(_share_bus_finishes(body, finishes), "BestBusBody", output)
	if result != OK:
		return result
	var center := -Bus.FRONT_STEP.z * 100.0
	var half_width := Bus.DOOR_HALF_WIDTH * 100.0
	var placement := {
		"axes": "Unreal local centimeters: +X forward, -Y curb/left, +Z up",
		"pivots_cm": pivots,
		"door_open_yaw_degrees": {"BestBusDoorFront": -90.0, "BestBusDoorRear": 90.0},
		"wiper_sweep_degrees_from_park": wiper_sweep,
		"door_opening_x_cm": [snappedf(center - half_width, 0.01), snappedf(center + half_width, 0.01)],
		"front_wheel_radius_cm": snappedf(Bus.WHEEL_RADIUS * 100.0, 0.01),
		"rear_wheel_radius_cm": snappedf(Bus.WHEEL_RADIUS * 100.0, 0.01),
	}
	var manifest := FileAccess.open(output.path_join("BestBus-pivots.json"), FileAccess.WRITE)
	if manifest == null:
		return FileAccess.get_open_error()
	manifest.store_string(JSON.stringify(placement, "  ") + "\n")
	return OK


func _share_bus_finishes(pieces: Array[Dictionary], finishes: Dictionary[Material, int], finish_namespace := BUS_FINISHES) -> ArrayMesh:
	var mesh := _combine_parts(finish_namespace, pieces, 0.0)
	if mesh == null:
		return null
	var seen: Dictionary[Material, bool] = {}
	for part: Dictionary in pieces:
		var material: Material = part.material
		if not seen.has(material):
			var finish := mesh.surface_get_material(seen.size())
			finish.resource_name = "%s_Finish_%02d" % [finish_namespace, finishes[material]]
			seen[material] = true
	return mesh


func _bake_civilian(identity: String, shirt: Color, overshirt: bool, kurta_with_dupatta: bool,
		stature: float, hair_style: int) -> ArrayMesh:
	var actor := Civilian.new()
	actor.shirt_color = shirt
	actor.wears_overshirt = overshirt
	actor.wears_kurta_with_dupatta = kurta_with_dupatta
	actor.kurta_hair_style = hair_style
	if identity in ["Ravi", "Kavita"]:
		actor.face_variant = identity
	root.add_child(actor)
	actor.animation_player.seek(0.32, true)
	actor.skeleton.force_update_all_bone_transforms()
	var body := actor.get_node("ClothedBody") as MeshInstance3D
	var arrays := body.mesh.surface_get_arrays(0)
	var positions: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var tangents: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT]
	var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
	var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
	const INFLUENCES := 4
	var transforms: Array[Transform3D] = []
	for bind in body.skin.get_bind_count():
		var bone := body.skin.get_bind_bone(bind)
		transforms.append(actor.skeleton.get_bone_global_pose(bone) * body.skin.get_bind_pose(bind))
	var ground_y := INF
	for index in positions.size():
		var position := Vector3.ZERO
		var normal := Vector3.ZERO
		var tangent := Vector3.ZERO
		var source_tangent := Vector3(tangents[4 * index], tangents[4 * index + 1], tangents[4 * index + 2])
		for influence in INFLUENCES:
			var slot := index * INFLUENCES + influence
			var weight := weights[slot]
			if weight > 0.0:
				var pose := transforms[bones[slot]]
				position += weight * (pose * positions[index])
				normal += weight * (pose.basis * normals[index])
				tangent += weight * (pose.basis * source_tangent)
		positions[index] = UNREAL_AXES * (position * stature)
		normals[index] = (UNREAL_AXES * normal).normalized()
		var rotated := (UNREAL_AXES * tangent).slide(normals[index]).normalized()
		tangents[4 * index] = rotated.x
		tangents[4 * index + 1] = rotated.y
		tangents[4 * index + 2] = rotated.z
		ground_y = minf(ground_y, positions[index].y)
	for index in positions.size():
		positions[index].y -= ground_y
	arrays[Mesh.ARRAY_VERTEX] = positions
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TANGENT] = tangents
	arrays[Mesh.ARRAY_BONES] = null
	arrays[Mesh.ARRAY_WEIGHTS] = null
	var result := ArrayMesh.new()
	result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	result.surface_set_material(0, body.get_active_material(0))
	actor.free()
	return result


func _write_mesh(mesh: ArrayMesh, asset_name: String, output: String) -> Error:
	if mesh == null or mesh.get_surface_count() == 0:
		return ERR_INVALID_DATA
	var is_coach := asset_name.begins_with("BestBus") or asset_name.begins_with("BestDoubleDecker")
	if is_coach:
		for surface in mesh.get_surface_count():
			var finish := mesh.surface_get_material(surface) as StandardMaterial3D
			if finish == null or not finish.emission_enabled or finish.emission_energy_multiplier >= 1.0:
				continue
			# Keep the low coach emission in core glTF instead of an optional extension.
			# GLTFDocument converts the exported copy to sRGB before writing the factor.
			var encoded := finish.emission.linear_to_srgb()
			var strength := finish.emission_energy_multiplier
			finish.emission = Color(encoded.r * strength, encoded.g * strength, encoded.b * strength).srgb_to_linear()
			finish.emission_energy_multiplier = 1.0
	if mesh.get_surface_count() == 1 and not is_coach:
		var finish := mesh.surface_get_material(0).duplicate() as Material
		finish.resource_name = asset_name + "_Civilian"
		mesh.surface_set_material(0, finish)
	var visual := MeshInstance3D.new()
	visual.name = asset_name
	visual.mesh = mesh
	mesh.resource_name = asset_name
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
