extends SceneTree
## Drive the actual fleet models through the shared fuel, instruments and handling controls.

const Fleet := preload("res://vehicle/ranwar_fleet.gd")
const TwoWheeler := preload("res://vehicle/phase1_two_wheeler.gd")
const Activa := preload("res://vehicle/activa_6g.gd")
const MODELS := {
	&"yamaha-rx100": [10.5, false, false, "analog"],
	&"pulsar-135-ls-2": [8.0, false, false, "lcd"],
	&"royal-enfield-classic-350": [13.5, true, true, "lamp"],
	&"scooter": [5.3, false, false, "fuel_needle"],
}

var _checks := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var stage := Node3D.new()
	root.add_child(stage)
	var solid := StaticBody3D.new()
	var collider := CollisionShape3D.new()
	var road := BoxShape3D.new()
	road.size = Vector3(30.0, 0.4, 1400.0)
	collider.shape = road
	solid.position = Vector3(0.0, -0.2, -600.0)
	solid.add_child(collider)
	stage.add_child(solid)
	for id: StringName in MODELS:
		var started := Fleet.create(id) if id == &"scooter" else Fleet.create_licensed(id)
		if not _check(started is TwoWheeler, "%s spawns from the real fleet" % id):
			if started != null:
				started.free()
			continue
		var bike := started as TwoWheeler
		stage.add_child(bike)
		await _drive(bike, MODELS[id], solid)
		bike.queue_free()
		await process_frame
	stage.queue_free()
	print("TWO_WHEELER_FLEET %d checks, %d failures" % [_checks, _failures])
	await process_frame
	quit(1 if _failures else 0)


func _drive(bike: TwoWheeler, spec: Array, road: StaticBody3D) -> void:
	var label := bike.vehicle_label
	var home := Transform3D(Basis.IDENTITY, Vector3(0.0, 0.56, 0.0))
	bike.reset_to(home)
	await _ticks(15)
	var load := bike.ride_load
	var meter := bike.ride_instruments
	if not _check(load != null and meter != null and bike.is_on_floor(),
			"%s imports a load and cockpit calibration and settles on the road" % label):
		return
	var display := String(spec[3])
	var has_speed := meter._speed_segments.size() == 21 if display == "lcd" else meter._needle != null
	var has_distance := not meter._digits.is_empty()
	if not _check(has_speed and has_distance and is_equal_approx(load.capacity_l, float(spec[0]))
			and load.front_abs == bool(spec[1]) and load.rear_abs == bool(spec[2]),
			"%s resolves rolling instruments, tank size and correct ABS channels" % label):
		return
	if bike.licensed_visual != null:
		var span := load.axle_span_m
		_check(span > 0.9 and absf(span - bike.licensed_visual.wheelbase) < 0.06,
			"%s measures the real axle span and midpoint from the imported GLB" % label)
	var full_mass := load.mass_kg
	var full_center := load.center
	load.set_fuel_l(load.capacity_l * 0.5)
	bike.set_driver_active(true)
	_check(load.center.is_finite() and load.center.distance_to(full_center) > 0.005
		and absf(bike.chassis_mass - full_mass - load.rider_mass_kg + load.capacity_l * load.density_kg_per_l * 0.5) < 0.001,
		"%s combines rider mass and half tank and recalculates center of mass" % label)
	var half_fuel_pose := meter._fuel_needle.basis if meter._fuel_needle != null else Basis.IDENTITY
	var half_fuel_bars := meter._shown_fuel_bars
	load.set_fuel_l(0.0)
	bike.set_controls(1.0, 0.0, false)
	await _ticks(18)
	var empty_fuel_pose := meter._fuel_needle.basis if meter._fuel_needle != null else Basis.IDENTITY
	var empty_bars := meter._shown_fuel_bars
	var indication_empty := _fuel_indication(bike, display, 0, half_fuel_pose)
	_check(load.is_low_fuel() and bike.get_speed_mps() < 0.10 and indication_empty,
		"%s reaches empty, cuts propulsion and renders its trim's empty indication" % label)
	_check(bike.refuel() and is_equal_approx(load.fuel_l, load.capacity_l) and not load.is_low_fuel()
		and _fuel_indication(bike, display, 1, empty_fuel_pose),
		"%s refills at rest and restores the full indication" % label)
	if display == "lcd":
		meter.update_readout(0.0, 0.0, true, 0.0, 2.4 / load.capacity_l, 2.4)
		var at_two_point_four := meter._shown_fuel_bars
		meter.update_readout(0.0, 0.0, false, 0.0, 7.2 / load.capacity_l, 7.2)
		_check(at_two_point_four == 2 and meter._shown_fuel_bars == 6,
			"%s applies the manual's measured LCD thresholds" % label)
		_check(empty_bars == 0 and half_fuel_bars > 0 and meter._shown_fuel_bars > half_fuel_bars,
			"%s resolves different empty, middle and full LCD bar counts" % label)
	var at_rest := bike.global_position
	var before_distance := load.odometer_m
	bike.set_controls(1.0, 0.0, false)
	for tick in 940:
		await physics_frame
		if load.odometer_m - before_distance >= 103.0:
			break
	var rolled := load.odometer_m - before_distance
	var travelled := at_rest.z - bike.global_position.z
	var actual_speed := bike.get_speed_mps() * 3.6
	_check(rolled >= 103.0 and absf(rolled - travelled) < 0.4 and actual_speed > 30.0,
		"%s logged %.2f m from the front wheel at %.1f km/h" % [label, rolled, actual_speed])
	var dynamic_speed := meter._shown_speed == roundi(actual_speed) if display == "lcd" else (
		meter._needle != null and not meter._needle.basis.is_equal_approx(meter._needle_rest))
	var limit := 2.0 if display == "lcd" else 3.0
	_check(dynamic_speed and absf(meter._speed_kph - actual_speed) < limit
		and (meter._digits.is_empty()
			or meter._shown_tenths == floori(load.odometer_m * meter._odometer_units_per_km / 1000.0)),
		"%s advances its live speed and odometer displays" % label)
	_check(load.fuel_l < load.capacity_l and not bike.refuel(), "%s burns fuel and blocks refilling in motion" % label)
	var fork_before := _steering_frame(bike)
	bike.set_controls(0.7, 0.65, false)
	await _ticks(31)
	_check(absf(bike.lean_visual.rotation.z) > 0.03
		and not _steering_frame(bike).is_equal_approx(fork_before),
		"%s turns the cockpit and leans through an actual driven corner" % label)
	if bike.licensed_visual != null:
		await _check_wheel_lock(bike, home, road)
	var remaining := load.fuel_l
	var recorded := load.odometer_m
	bike.recover_to(home)
	bike.set_driver_active(false)
	await _ticks(15)
	_check(is_equal_approx(load.fuel_l, remaining) and is_equal_approx(load.odometer_m, recorded)
		and is_zero_approx(meter._speed_kph) and not bike.refuel(),
		"%s parks the speed display and retains remaining fuel and odometer on recovery" % label)


func _check_wheel_lock(bike: TwoWheeler, home: Transform3D, road: StaticBody3D) -> void:
	var art := bike.licensed_visual
	var from_above := home.translated(Vector3.UP * 0.64)
	road.set_meta("tire_grip", 0.23)
	bike.recover_to(from_above)
	await _ticks(26)
	bike.set_controls(1.0, 0.0, false)
	await _ticks(190)
	var front_before := art._front_roll
	var rear_before := art._rear_roll
	var moving := bike.get_speed_mps() > 2.0
	bike.set_controls(0.0, 0.0, true)
	await _ticks(4)
	var front_travel := absf(angle_difference(front_before, art._front_roll))
	var rear_travel := absf(angle_difference(rear_before, art._rear_roll))
	var front_correct := front_travel > 0.10 if bike.ride_load.front_abs else front_travel < 0.001
	var rear_correct := rear_travel > 0.10 if bike.ride_load.rear_abs else rear_travel < 0.001
	_check(moving and front_correct and rear_correct and is_equal_approx(bike._profile_surface, 0.23),
		"%s brake test on 0.23-grip asphalt logged wheel travel %.3f / %.3f rad"
			% [bike.vehicle_label, front_travel, rear_travel])
	road.set_meta("tire_grip", 1.0)


func _fuel_indication(bike: TwoWheeler, display: String, level: int, previous: Basis) -> bool:
	var meter := bike.ride_instruments
	match display:
		"lcd":
			return (meter._shown_fuel_bars == 0 if level == 0
				else meter._shown_fuel_bars > 0 and meter._shown_fuel_bars == meter._fuel_slots.size())
		"lamp":
			return meter._low_fuel_lamp != null and meter._low_fuel_lamp.emission_enabled == (level == 0)
		"fuel_needle":
			return meter._fuel_needle != null and not meter._fuel_needle.basis.is_equal_approx(previous)
		_:
			return (meter._fuel_needle == null and meter._low_fuel_lamp == null
				and meter._fuel_slots.is_empty())


func _steering_frame(bike: TwoWheeler) -> Basis:
	if bike is Activa:
		var art_frame := bike.ride_instruments._needle.get_parent_node_3d()
		return bike.lean_visual.global_basis.inverse() * art_frame.global_basis
	return bike.licensed_visual._fork.basis


func _ticks(count: int) -> void:
	for tick in count:
		await physics_frame


func _check(success: bool, detail: String) -> bool:
	_checks += 1
	if not success:
		_failures += 1
	print("%s %s" % ["PASS" if success else "FAIL", detail])
	return success

