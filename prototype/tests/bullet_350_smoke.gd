extends SceneTree
## Isolated test road for the production Bullet GLB, instrument binding and two-wheel handling.

const Fleet := preload("res://vehicle/ranwar_fleet.gd")
const Visual := preload("res://vehicle/licensed_vehicle_visual.gd")
const Bullet := preload("res://vehicle/licensed_two_wheeler.gd")

var _checks := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var stage := Node3D.new()
	root.add_child(stage)
	var floor_body := _test_road(stage)
	var bike := Fleet.create_licensed(Visual.BULLET_350_ID) as Bullet
	if not _check(bike != null, "Production Bullet spawns from the licensed fleet"):
		_finish(stage)
		return
	stage.add_child(bike)
	bike.reset_to(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.56, 0.0)))
	await _ticks(15)
	_check(bike.is_on_floor(), "Bullet settles on both wheels")
	var rig := bike.licensed_visual
	var instruments := rig.ride_instruments
	var load := bike.ride_load
	if not _check(load != null and instruments != null, "Authored Bullet instruments and physics manifest are staged"):
		_finish(stage)
		return
	var geometry_ready := instruments._needle != null and instruments._parked_numerals != null and instruments._digits.size() == 6 		and instruments._low_fuel_lamp != null
	if not _check(geometry_ready, "Imported gauge pivots and isolated low-fuel lamp surface resolve"):
		_finish(stage)
		return
	_check(rig._front[0].get_parent() == rig._fork and rig._rear[0].get_parent() != rig._fork,
		"Front axle is steered with the raked fork, rear axle is independent")
	var depletion := Bullet.TwoWheelerLoad.new()
	depletion.configure(rig.ride_physics, true)
	depletion.set_rider_active(true)
	depletion.set_fuel_l(0.01)
	depletion.update_travel(2.0, true, 1.0 / 60.0)
	depletion.update_travel(348.0, true, 1.0 / 60.0)
	_check(depletion.fuel_l == 0.0, "Consuming the remaining fuel across two updates reaches exact zero")
	var dry_mass := load.dry_mass_kg
	var full_mass := load.mass_kg
	var full_center := load.center
	load.set_fuel_l(load.capacity_l * 0.90)
	_check(absf(load.mass_kg - 186.0) < 0.001 and is_equal_approx(load.capacity_l, 13.5),
		"13.5 L tank and 90% curb load reproduce the 186 kg specification")
	load.set_fuel_l(0.0)
	_check(absf(full_mass - dry_mass - 10.0575) < 0.0001 and load.center.y < full_center.y
		and load.center.z > full_center.z, "A full tank adds 10.0575 kg and shifts estimated CG up and forwards")
	bike.set_driver_active(true)
	_check(is_equal_approx(bike.chassis_mass, dry_mass + load.rider_mass_kg) and load.center.y > full_center.y,
		"Mounted rider adds its mass and shifts the estimated center of gravity")
	bike.set_controls(1.0, 0.0, false)
	await _ticks(18)
	_check(bike.get_speed_mps() < 0.1 and instruments._low_fuel_lamp.emission_enabled,
		"An empty tank lights the stock warning and cannot drive the rear wheel")
	_check(InputMap.has_action(&"refuel_bullet") and bike.refuel(), "Stopped rider can refill the tank")
	_check(not instruments._low_fuel_lamp.emission_enabled and is_equal_approx(load.fuel_l, load.capacity_l),
		"Refill clears the low-fuel lamp and restores the full tank")
	bike.set_controls(1.0, 0.0, false)
	await _ticks(510)
	var travelled := -bike.global_position.z
	var front_speed_kph := bike.get_speed_mps() * 3.6
	var expected_angle := deg_to_rad(-211.0) * instruments._speed_kph / 160.0
	var needle_basis := instruments._needle_rest * Basis(instruments._needle_axis, expected_angle)
	_check(travelled > 100.0 and absf(load.odometer_m - travelled) < 0.30 and front_speed_kph > 70.0,
		"Actual front wheel odometer totals %.2f m at %.1f km/h" % [load.odometer_m, front_speed_kph])
	_check(absf(instruments._speed_kph - front_speed_kph) < 1.1
		and instruments._needle.basis.is_equal_approx(needle_basis), "Clockwise needle follows front-wheel road speed")
	_check(instruments._shown_tenths == floori(load.odometer_m / 100.0)
		and instruments._digits[5].visible and instruments._digits[5].text.to_int() == instruments._shown_tenths % 10,
		"Mechanical display advances its tenths-kilometre wheel")
	_check(load.fuel_l < load.capacity_l - 0.002 and not bike.refuel(), "Driving uses fuel and disallows moving refills")
	var steering_rest := rig._fork.basis
	bike.set_controls(0.65, 0.55, false)
	await _ticks(28)
	_check(not rig._fork.basis.is_equal_approx(steering_rest) and absf(bike.lean_visual.rotation.z) > 0.03,
		"Raked steering and visual lean work through a ridden turn")
	# Enter the test surface from above so the floor contact samples the grip value.
	floor_body.set_meta("tire_grip", 0.23)
	bike.recover_to(Transform3D(Basis.IDENTITY, Vector3(0.0, 1.20, 0.0)))
	await _ticks(26)
	bike.set_controls(1.0, 0.0, false)
	await _ticks(160)
	var front_roll := rig._front_roll
	var rear_roll := rig._rear_roll
	bike.set_controls(0.0, 0.0, true)
	await _ticks(4)
	var front_change := absf(angle_difference(front_roll, rig._front_roll))
	var rear_change := absf(angle_difference(rear_roll, rig._rear_roll))
	_check(is_equal_approx(bike._profile_surface, 0.23) and front_change > 0.2 and rear_change < 0.001,
		"On %.2f-grip asphalt the ABS front wheel rolls %.3f rad while the rear drum rolls %.3f rad under braking"
			% [bike._profile_surface, front_change, rear_change])
	var recorded_distance := load.odometer_m
	var remaining_fuel := load.fuel_l
	bike.recover_to(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.56, 0.0)))
	bike.set_driver_active(false)
	await _ticks(12)
	_check(is_equal_approx(load.odometer_m, recorded_distance) and is_equal_approx(load.fuel_l, remaining_fuel)
		and is_zero_approx(instruments._speed_kph), "Recovery parks the needle and retains odometer and fuel")
	_finish(stage)


func _test_road(stage: Node3D) -> StaticBody3D:
	var solid := StaticBody3D.new()
	var collider := CollisionShape3D.new()
	var road := BoxShape3D.new()
	road.size = Vector3(240.0, 0.30, 2000.0)
	collider.shape = road
	solid.position = Vector3(0.0, -0.15, -900.0)
	solid.add_child(collider)
	stage.add_child(solid)
	return solid


func _ticks(count: int) -> void:
	for tick in count:
		await physics_frame


func _check(success: bool, detail: String) -> bool:
	_checks += 1
	if not success:
		_failures += 1
	print("%s %s" % ["PASS" if success else "FAIL", detail])
	return success


func _finish(stage: Node3D) -> void:
	stage.queue_free()
	print("BULLET_350 %d checks, %d failures" % [_checks, _failures])
	quit(1 if _failures else 0)
