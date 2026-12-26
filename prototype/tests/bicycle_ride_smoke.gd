extends SceneTree
## Verify production bicycle joints and rider contact on a flat test road.

const Fleet := preload("res://vehicle/ranwar_fleet.gd")
const Bicycle := preload("res://vehicle/licensed_bicycle.gd")

var _checks := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var road := StaticBody3D.new()
	var road_shape := BoxShape3D.new()
	road_shape.size = Vector3(30.0, 1.0, 120.0)
	var collision := CollisionShape3D.new()
	collision.shape = road_shape
	collision.position.y = -0.5
	road.add_child(collision)
	root.add_child(road)
	var bike := Fleet.create_curbside(&"indian-bicycle") as Bicycle
	if not _check(bike != null, "The mapped roster creates a Utility Roadster Bicycle"):
		quit(1)
		return
	bike.position.y = 0.56
	root.add_child(bike)
	await _ticks(15)
	var art := bike.licensed_visual
	if not _check(bike.is_on_floor() and bike._crank != null and art._fork != null
			and art._front[0].get_parent() == art._fork and bike._leg_joints.size() == 2,
			"The bicycle lands with a fork assembly, crank, and rider leg joints"):
		_finish(bike, road)
		return
	var parts: Array[Node3D] = [art.road_instrument_mount(), art._fork, art._front[0], art._rear[0], bike._crank]
	parts.append_array(bike._pedals)
	_check(_uses_shared_materials(parts), "All seven imported meshes use the assembled model's shared textures")

	bike.set_driver_active(true)
	bike.set_controls(1.0, 0.0, false)
	var accumulated_crank := 0.0
	var accumulated_wheel := 0.0
	var foot_errors := Vector2.ZERO
	var deck_up_error := 0.0
	var opposite_error := 0.0
	var rig: Skeleton3D = bike._rider_model.skeleton
	var crank_frame := bike._crank.get_parent_node_3d()
	for frame in 240:
		var previous_phase := bike._crank_phase
		var previous_wheel := art._rear_roll
		await physics_frame
		accumulated_crank += angle_difference(previous_phase, bike._crank_phase)
		accumulated_wheel -= angle_difference(previous_wheel, art._rear_roll)
		for index in 2:
			var ankle := rig.get_bone_global_pose(bike._leg_joints[index].z).origin
			foot_errors[index] = maxf(foot_errors[index], ankle.distance_to(bike._pedal_ankle_target(index)))
			deck_up_error = maxf(deck_up_error,
				1.0 - bike._pedals[index].global_basis.y.dot(bike.lean_visual.global_basis.y))
		var left := crank_frame.to_local(bike._pedals[0].global_position) - bike._crank.position
		var right := crank_frame.to_local(bike._pedals[1].global_position) - bike._crank.position
		opposite_error = maxf(opposite_error, Vector2(left.x + right.x, left.y + right.y).length())
	_check(accumulated_crank >= TAU and absf(accumulated_crank * bike._gear_ratio - accumulated_wheel) < 0.001,
		"Crank covers %.3f turns at the measured rear-wheel/gear ratio" % [accumulated_crank / TAU])
	_check(foot_errors.x < 0.003 and foot_errors.y < 0.003,
		"Foot targets through the full cycle have %.3f mm left and %.3f mm right peak ankle error"
		% [foot_errors.x * 1000.0, foot_errors.y * 1000.0])
	_check(deck_up_error < 0.0001 and opposite_error < 0.003,
		"The pedal decks stay level and the cranks remain opposite (peak %.2f mm)" % [opposite_error * 1000.0])

	var coast_phase := bike._crank_phase
	var coast_wheel := art._rear_roll
	var coast_crank_pose := bike._crank.basis
	var initial_fork := art._fork.basis
	bike.set_controls(0.0, 0.45, false)
	await _ticks(16)
	_check(absf(angle_difference(coast_wheel, art._rear_roll)) > 0.25 and is_equal_approx(coast_phase, bike._crank_phase)
		and bike._crank.basis.is_equal_approx(coast_crank_pose) and not initial_fork.is_equal_approx(art._fork.basis),
		"Wheels and fork keep moving while the rider coasts with the crank held")
	bike.set_controls(1.0, 0.0, true)
	await _ticks(100)
	_check(bike.get_speed_mps() < 0.1 and is_equal_approx(coast_phase, bike._crank_phase),
		"Braking stops the bicycle and preserves pedal phase")
	bike.set_controls(-1.0, 0.0, false)
	await _ticks(35)
	_check(bike._signed_speed < -0.3 and is_equal_approx(coast_phase, bike._crank_phase),
		"Backing up keeps the pedals still")
	_finish(bike, road)


func _uses_shared_materials(parts: Array[Node3D]) -> bool:
	var textures := {}
	var surfaces := 0
	for node: Node3D in parts:
		var instance := node as MeshInstance3D
		if instance == null or instance.mesh == null or instance.mesh.get_surface_count() == 0:
			return false
		for surface in instance.mesh.get_surface_count():
			var material := instance.get_active_material(surface) as BaseMaterial3D
			if material == null or material.albedo_texture == null:
				return false
			textures[material.albedo_texture] = true
			surfaces += 1
	return surfaces > textures.size()


func _ticks(count: int) -> void:
	for frame in count:
		await physics_frame


func _check(passed: bool, description: String) -> bool:
	_checks += 1
	if not passed:
		_failures += 1
	print("%s %s" % ["PASS" if passed else "FAIL", description])
	return passed


func _finish(bike: Bicycle, road: StaticBody3D) -> void:
	bike.queue_free()
	road.queue_free()
	print("BICYCLE_RIG %d checks, %d failures" % [_checks, _failures])
	quit(1 if _failures else 0)
