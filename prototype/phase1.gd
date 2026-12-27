extends Node3D

signal pause_requested

const World := preload("res://world/phase1_world.gd")
const VestibuleDoor := preload("res://world/ranwar_vestibule_door.gd")
const Traffic := preload("res://world/ambient_traffic.gd")
const Vehicle := preload("res://vehicle/phase1_vehicle.gd")
const Car := preload("res://vehicle/phase1_car.gd")
const CarDriver := preload("res://vehicle/phase1_car_driver.gd")
const Rickshaw := preload("res://vehicle/phase1_rickshaw.gd")
const Motorcycle := preload("res://vehicle/phase1_motorcycle.gd")
const Scooter := preload("res://vehicle/activa_6g.gd")
const TwoWheeler := preload("res://vehicle/phase1_two_wheeler.gd")
const Fleet := preload("res://vehicle/ranwar_fleet.gd")
const Walker := preload("res://player.gd")
const Pedestrian := preload("res://character/practice_pedestrian.gd")
const Hud := preload("res://phase1_hud.gd")
const DeliveryRoute := preload("res://mission/ranwar_delivery_route.gd")
const LedgerRoute := preload("res://mission/hill_road_ledger.gd")
const MissionProgress := preload("res://mission/mission_progress.gd")
const Delivery := preload("res://mission/ranwar_delivery.gd")
const Career := preload("res://mission/ranwar_career.gd")
const ArrivalIntro := preload("res://mission/ranwar_arrival_intro.gd")
const Dialogue := preload("res://mission/ranwar_dialogue.gd")
const Daylight := preload("res://world/district_daylight.gd")
const Parking := preload("res://world/ranwar_parking.gd")
const PLAYER_START := World.PLAYER_START
const CAR_START := World.VEHICLE_START
const RICKSHAW_START := World.RICKSHAW_START
const ENTER_RANGE := 3.2
const TALK_RANGE := 2.35
const TALK_TIME := 4.8
const EXIT_SPEED := 0.65
const STREET_SOLIDS := 1 | 2 | 4
const GAMEPAD_LOOK_SPEED := 680.0
const TRAFFIC_ENTRY_ROAD := 3 # West Waroda Road.
const FIRST_AID := Vector3(-13.4, 0.0, 5.0)
const WITNESS_RANGE := 17.0
const CLAIMED_RETIRE_RANGE := 225.0
const CURBSIDE_LOAD_RANGE := 130.0
const CURBSIDE_RETIRE_RANGE := 180.0
const CURBSIDE_RETRY_SECONDS := 2.4

var world := World.new()
var daylight := Daylight.new()
var traffic := Traffic.new()
var ambient_traffic_enabled := true
var player := Walker.new()
var car := Car.new()
var rickshaw := Rickshaw.new()
var motorcycle: TwoWheeler = Motorcycle.new()
var scooter: TwoWheeler = Scooter.new()
var camera := Camera3D.new()
var hud := Hud.new()
var dialogue := Dialogue.new()
var dialogue_preferences: Node
var avatar_options: Dictionary = {}
var pedestrians: Array[Pedestrian] = []
var active_vehicle: Vehicle
var startup_pause_enabled := false
var look_sensitivity := 1.0
var delivery_progress: MissionProgress
var delivery: DeliveryRoute
var ledger: LedgerRoute
var career: Career
var _mira: Pedestrian
var _arrival_guide: Pedestrian
var _arrival_intro: ArrivalIntro
var _arrival_guided := false
var _player_car_driver: CarDriver
var _parking_poses: Dictionary[Vehicle, Transform3D] = {}
var _curbside_bays: Array[Array] = []
var _curbside_vehicles: Dictionary[int, Vehicle] = {}
var _curbside_retry_at: Dictionary[int, float] = {}
var _curbside_elapsed := 0.0
var _curbside_clock := 0.0
var _selectable_bays: Dictionary[Vehicle, Dictionary] = {}
var _vehicle_keys: Dictionary[Vehicle, bool] = {}
var _entered_vehicles: Dictionary[Vehicle, bool] = {}
var _claimed_traffic: Array[Vehicle] = []
var _loan_bike: Vehicle
var _first_arrival := false
var _claimed_check_time := 0.0
var driving: bool:
	get:
		return active_vehicle != null
var _yaw := 0.0
var _pitch := 0.32
var _camera_target_height := 0.0
var _manual_look_time := 0.0
var _interact_requested := false
var _cycle_requested := false
var _reset_requested := false
var _refuel_requested := false
var _message := ""
var _message_time := 0.0
var _message_is_dialogue := false
var _arrival_voice_started := false


func _ready() -> void:
	add_child(daylight)
	if delivery_progress != null:
		if career == null:
			career = Career.new(delivery_progress)
		var saved := delivery_progress.load_snapshot()
		_first_arrival = (not career.arrival_seen and not delivery_progress.has_incompatible_save()
			and saved.get("state", String(Delivery.OFFER)) == String(Delivery.OFFER))
	world.spawn_at_arrival = _first_arrival
	world.name = "RanwarPracticeArea"
	world.enable_facade_windows = true
	add_child(world)
	daylight.facade_lighting_changed.connect(world.set_facade_night_amount)
	world.set_facade_night_amount(daylight.facade_night_amount)
	player.name = "Walker"
	player.avatar_options = avatar_options
	player.position = world.arrival_position() if _first_arrival else world.recovery_position()
	if _first_arrival:
		_yaw = world.arrival_yaw()
		player.rotation.y = _yaw
	add_child(player)
	var mira_tip := "Hill Road runs past Apostolic Carmel School." if world.uses_v1_area() else "The practice yard is just west of Hill Road."
	_mira = _add_pedestrian("Mira", mira_tip, 1.0, 0.08, Color("a4654d"))
	_add_pedestrian("Rafiq", "Nagrana Lane is easier on foot. Take Waroda Road if you're driving.", -1.0, 0.25, Color("50617b"), true)
	var parking: Array[Transform3D] = [Transform3D(Basis.IDENTITY, CAR_START), Transform3D(Basis.IDENTITY, RICKSHAW_START),
		Transform3D(Basis.IDENTITY, World.MOTORCYCLE_START), Transform3D(Basis.IDENTITY, World.SCOOTER_START)]
	if career != null or world.uses_v1_area():
		var bay_rng := RandomNumberGenerator.new()
		bay_rng.randomize()
		parking = Parking.plan(world.arrival_position(), world.arrival_yaw(), bay_rng, world.v1_parking_layout)
	_add_practice_vehicle(car, "PracticeCar", parking[0])
	_add_practice_vehicle(rickshaw, "PracticeRickshaw", parking[1])
	_add_practice_vehicle(motorcycle, "PracticeMotorcycle", parking[2])
	_add_practice_vehicle(scooter, "PracticeScooter", parking[3])
	_register_selectable_bay(car, &"hatch")
	_register_selectable_bay(rickshaw, &"rickshaw")
	_register_selectable_bay(motorcycle, &"commuter")
	_register_selectable_bay(scooter, &"scooter")
	for bay: Array in world.v1_parking_layout.get("curbside", []):
		if World.V1_EXTENT.has_point(Vector2(float(bay[1]), float(bay[2]))) and Fleet.curbside_available(StringName(bay[0])):
			_curbside_bays.append(bay)
	if career != null:
		_populate_streets(parking)
		traffic.civilian_limit = 3 if OS.has_feature("mobile") else 4
	traffic.name = "AmbientTraffic"
	add_child(traffic)
	traffic.child_entered_tree.connect(_watch_impact)
	if ambient_traffic_enabled:
		traffic.start(world.lane_graph.loop_for_road(TRAFFIC_ENTRY_ROAD), 26.0, camera)
	camera.fov = 68.0
	camera.far = 570.0
	add_child(camera)
	camera.make_current()
	if delivery_progress != null:
		delivery = DeliveryRoute.new()
		delivery.name = "RanwarParcelRun"
		add_child(delivery)
		var board := Parking.anchor(world.v1_parking_layout, "job_board") if world.uses_v1_area() else DeliveryRoute.BOARD
		delivery.setup(delivery_progress, world._gully, player.visual.skeleton, world.uses_v1_area(), board)
		career.parcel_completed = delivery.flow.state == Delivery.COMPLETED
		ledger = LedgerRoute.new()
		ledger.name = "HillRoadLedger"
		add_child(ledger)
		ledger.setup(delivery_progress, career, world.building_entrances())
		_add_first_aid_sign()
	hud.pause_enabled = startup_pause_enabled
	add_child(hud)
	dialogue.use_ira = avatar_options.get("gender") == "woman"
	hud.add_child(dialogue)
	if dialogue_preferences != null:
		dialogue_preferences.changed.connect(_apply_dialogue_preferences)
	_apply_dialogue_preferences()
	var local_facilities := PackedVector3Array()
	for facility: Dictionary in world.facility_markers():
		if facility["playable"]:
			local_facilities.append(facility["position"])
	hud.set_map_geometry(world.map_road_geometry(), world._gully, local_facilities)
	hud.interact_pressed.connect(_request_interact)
	hud.vehicle_cycle_pressed.connect(func() -> void: _cycle_requested = true)
	hud.refuel_pressed.connect(func() -> void: _refuel_requested = true)
	hud.jump_pressed.connect(player.request_jump)
	hud.reset_pressed.connect(_request_reset)
	hud.pause_pressed.connect(func() -> void: pause_requested.emit())
	hud.look_dragged.connect(_apply_look)
	_update_camera(0.0)
	if _first_arrival:
		_arrival_intro = ArrivalIntro.new()
		_arrival_intro.name = "BandraBusArrival"
		add_child(_arrival_intro)
		_arrival_intro.setup(player, world.arrival_position(), world.arrival_yaw())
		hud.set_arrival_intro(true)
		_update_arrival_intro(0.0)
	if not hud.touch_enabled and DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _add_practice_vehicle(vehicle: Vehicle, node_name: String, pose: Transform3D, with_key := true) -> void:
	vehicle.name = node_name
	vehicle.transform = pose
	if vehicle is Rickshaw or vehicle is TwoWheeler:
		vehicle.avatar_options = avatar_options
	add_child(vehicle)
	vehicle.reset_to(pose)
	_parking_poses[vehicle] = pose
	_vehicle_keys[vehicle] = with_key
	_watch_impact(vehicle)


func _add_pedestrian(speaker: String, greeting: String, side: float, offset: float, shirt: Color, wears_overshirt: bool = false) -> Pedestrian:
	return _spawn_pedestrian(speaker, greeting, world.practice_pedestrian_path(side), offset, shirt, wears_overshirt)


func _spawn_pedestrian(speaker: String, greeting: String, path: PackedVector3Array,
		offset: float, shirt: Color, wears_overshirt: bool) -> Pedestrian:
	var pedestrian := Pedestrian.new()
	pedestrian.name = speaker
	pedestrian.display_name = speaker
	pedestrian.greeting = greeting
	pedestrian.path_start = path[0]
	pedestrian.path_end = path[1]
	pedestrian.start_fraction = offset
	pedestrian.shirt_color = shirt
	pedestrian.wears_overshirt = wears_overshirt
	add_child(pedestrian)
	pedestrians.append(pedestrian)
	return pedestrian


func _populate_streets(parking: Array[Transform3D]) -> void:
	var arrival := world.arrival_position()
	var west := Vector3.FORWARD.rotated(Vector3.UP, world.arrival_yaw())
	var church_side := Vector3(west.z, 0.0, -west.x)
	_loan_bike = Fleet.create_arrival_motorcycle()
	var stops: Array[Vehicle] = [_loan_bike, Fleet.create(&"sedan"), Fleet.create(&"electric_scooter")]
	var first_stop := parking.size() - Parking.BEST_BAY_COUNT
	for index in stops.size():
		_add_practice_vehicle(stops[index], "StopVehicle%d" % index, parking[first_stop + index], index == 0)
	var yard_kinds: Array[StringName] = [&"classic", &"roadster", &"scrambler", &"mpv", &"suv"]
	for index in mini(yard_kinds.size(), first_stop - 4):
		_add_practice_vehicle(Fleet.create(yard_kinds[index]), "YardVehicle%d" % index, parking[4 + index], false)
	var names := ["Anjali", "Sameer", "Farah", "Nitin", "Leena", "Iqbal"]
	var colours := [Color("8b513c"), Color("587e77"), Color("6c536f"), Color("a5744f"), Color("809262"), Color("62788d")]
	for index in (4 if OS.has_feature("mobile") else names.size()):
		var across := -16.3 if index % 2 == 1 else 0.0
		var lane_offset := -0.36 if index % 3 == 1 else 0.36
		var start := arrival + west * 16.0 + church_side * (across + lane_offset)
		start.y = World.SIDEWALK_HEIGHT
		var end := start + west * 15.0
		var path := PackedVector3Array([end, start] if index % 3 == 1 else [start, end])
		var walker := _spawn_pedestrian(names[index], "The Hill Road job board is west of here.", path,
			0.15 + floorf(float(index) * 0.5) * 0.31, colours[index], index % 2 == 1)
		if index == 0:
			_arrival_guide = walker


func _update_arrival_intro(delta: float) -> void:
	var skip := _arrival_intro.elapsed >= 0.25 and (
		_interact_requested or Input.is_action_just_pressed(&"interact"))
	_interact_requested = false
	_reset_requested = false
	if skip:
		dialogue.stop()
	if skip or _arrival_intro.advance(delta, camera):
		finish_arrival()
	else:
		if _arrival_intro.elapsed >= ArrivalIntro.ARRIVE and not _arrival_voice_started:
			_arrival_voice_started = true
			dialogue.speak("omkar-arrival")
		hud.update_display(false, 0.0, "Skip intro", "", true, _arrival_intro.subtitle())


func finish_arrival() -> void:
	if _arrival_intro == null:
		return
	_arrival_intro.hide()
	_arrival_intro.queue_free()
	_arrival_intro = null
	_yaw = world.arrival_yaw()
	_pitch = 0.32
	player.global_position = world.arrival_position()
	player.rotation.y = _yaw
	player.set_on_foot(true)
	hud.set_arrival_intro(false)
	career.record_arrival()
	_show_message("Talk to Anjali near the parked bikes or head to the Hill Road job board.", 5.0)
	_update_camera(0.0)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventJoypadButton and event.pressed:
		hud.set_gamepad_input(true)
	elif event is InputEventJoypadMotion and absf(event.axis_value) > 0.35:
		hud.set_gamepad_input(true)
	elif (event is InputEventKey and event.pressed) or event is InputEventMouse:
		hud.set_gamepad_input(false)
	if not startup_pause_enabled and event.is_action_pressed(&"ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif not hud.touch_enabled:
		if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		elif event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			_apply_look(event.relative)


func _physics_process(delta: float) -> void:
	_curbside_elapsed += delta
	_curbside_clock -= delta
	if _curbside_clock <= 0.0 and not _curbside_bays.is_empty():
		_curbside_clock = 0.6
		_refresh_curbside(_actor_position())
	if _arrival_intro != null:
		_update_arrival_intro(delta)
		return
	if not _resolve_recovery(delta):
		if _interact_requested or Input.is_action_just_pressed(&"interact"):
			_try_interact()
		elif not driving and (_cycle_requested or Input.is_action_just_pressed(&"cycle_parked_vehicle")):
			_cycle_parked_vehicle()
	_reset_requested = false
	_interact_requested = false
	_cycle_requested = false
	if driving and (_refuel_requested or Input.is_action_just_pressed(&"refuel_bullet")) and active_vehicle.refuel():
		_show_message("%s refueled" % active_vehicle.vehicle_label)
	_refuel_requested = false
	var intent := Input.get_vector(&"move_left", &"move_right", &"move_forward", &"move_back")
	if hud.move_axis.length_squared() > intent.length_squared():
		intent = hud.move_axis
	if driving:
		active_vehicle.set_controls(-intent.y, intent.x, Input.is_action_pressed(&"brake") or hud.brake_held)
	else:
		player.direction = Basis(Vector3.UP, _yaw) * Vector3(intent.x, 0.0, intent.y)
		player.running = Input.is_action_pressed(&"run") or hud.run_held
	var look := Input.get_vector(&"look_left", &"look_right", &"look_up", &"look_down")
	if look != Vector2.ZERO:
		_apply_look(look * GAMEPAD_LOOK_SPEED * delta)
	_update_camera(delta)
	_retire_claimed_traffic(delta)
	_message_time = maxf(0.0, _message_time - delta)
	var prompt := ""
	var speed := 0.0
	var vehicle_label := ""
	var can_interact := false
	var can_cycle := false
	if driving:
		speed = active_vehicle.get_speed_mps()
		vehicle_label = active_vehicle.vehicle_label
		if speed <= EXIT_SPEED:
			prompt = "Dismount" if active_vehicle.is_two_wheeler else "Get out"
			can_interact = true
	elif player.can_interact():
		prompt = _special_interaction()
		if prompt.is_empty():
			var door := _nearby_vestibule_door()
			if door != null:
				prompt = door.interaction_prompt()
		if prompt.is_empty():
			var nearby := _nearby_interaction()
			if nearby is Pedestrian:
				prompt = "Talk to %s" % nearby.display_name
				if nearby == _mira and career != null and career.has_lead():
					prompt = "Ask Mira about the parcel"
				elif nearby == _arrival_guide and _first_arrival and not _arrival_guided:
					prompt = "Ask Anjali about work"
			elif nearby is Vehicle:
				prompt = _entry_prompt(nearby)
				can_cycle = _can_cycle_parked_vehicle(nearby)
				if can_cycle and not hud.touch_enabled:
					prompt += " · %s changes model" % hud.vehicle_cycle_hint()
		can_interact = not prompt.is_empty()
	if _message_time > 0.0 and not _message_is_dialogue:
		prompt = _message
		can_interact = false
	hud.set_vehicle_cycle_available(can_cycle)
	var fuel_status := ""
	var fuel := active_vehicle.get_fuel_load() if driving else null
	var can_refuel := driving and active_vehicle.can_refuel()
	hud.set_refuel_available(can_refuel)
	if fuel != null:
		fuel_status = "Fuel %.1f L" % fuel.fuel_l
		if fuel.is_low_fuel():
			fuel_status += " · Low fuel"
		if can_refuel and not hud.touch_enabled:
			var refuel_key := hud.refuel_hint()
			if not refuel_key.is_empty():
				fuel_status += " · %s to refuel" % refuel_key
	var objective := delivery.objective(_actor_position()) if delivery != null else ""
	if objective.is_empty() and _first_arrival and delivery.flow.state == Delivery.OFFER and delivery.target().is_finite():
		objective = "Find work at the Hill Road job board · %d m" % roundi(_actor_position().distance_to(delivery.target()))
	if objective.is_empty() and career != null and career.has_lead():
		objective = "Talk to Mira on Hill Road · %d m" % roundi(_actor_position().distance_to(_mira.global_position))
	if objective.is_empty() and ledger != null:
		objective = ledger.objective(_actor_position())
	var edge_notice := world.district_edges.notice_at(_actor_position())
	if not edge_notice.is_empty() and (driving or not world.mapped_buildings.contains_interior(player.global_position)):
		objective = edge_notice if objective.is_empty() else objective + "\n" + edge_notice
	var forward := -active_vehicle.global_basis.z if driving else -player.global_basis.z
	var condition := active_vehicle.condition_percent() if driving else -1
	hud.update_live_map(_actor_position(), forward, story_target())
	if career != null:
		hud.update_player_status(career.health, career.wanted, career.cash, condition)
	else:
		hud.update_player_status(-1.0, 0, -1, condition)
	hud.update_display(driving, speed, prompt, vehicle_label, can_interact, objective, fuel_status)


func story_target() -> Vector3:
	var destination := delivery.target() if delivery != null else Vector3.INF
	if not destination.is_finite() and career != null and career.has_lead():
		return _mira.global_position
	if not destination.is_finite() and ledger != null:
		return ledger.target()
	return destination


func session_status() -> String:
	if career == null:
		return ""
	var status := "₹%d  ·  Health %d%%" % [career.cash, ceili(career.health)]
	if career.wanted > 0:
		status += "  ·  Police alert %d" % career.wanted
	if career.lead_seen:
		status += "\n%s complete" % LedgerRoute.NAME if career.ledger_completed else "\nLead logged · %s" % LedgerRoute.NAME
	return status


func _special_interaction() -> String:
	if delivery == null:
		return ""
	var job := delivery.prompt_for(player.global_position)
	if not job.is_empty():
		return job
	var ledger_prompt := ledger.prompt_for(player.global_position)
	if not ledger_prompt.is_empty():
		return ledger_prompt
	if _at_first_aid() and career.health < Career.MAX_HEALTH and career.wanted == 0:
		return "First aid · ₹%d" % Career.TREATMENT_PRICE
	return ""


func _at_first_aid() -> bool:
	return player.global_position.distance_squared_to(FIRST_AID) <= 2.2 * 2.2


func _add_first_aid_sign() -> void:
	var sign := Label3D.new()
	sign.name = "FirstAidSign"
	sign.text = "FIRST AID"
	sign.font_size = 48
	sign.pixel_size = 0.0035
	sign.modulate = Color("b8f2d0")
	sign.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	sign.position = FIRST_AID + Vector3.UP * 1.45
	add_child(sign)


func _watch_impact(node: Node) -> void:
	if node is Vehicle:
		node.impacted.connect(_on_vehicle_impact)


func _on_vehicle_impact(vehicle: Vehicle, collider: Object, speed: float) -> void:
	if collider is Pedestrian or collider == player:
		var struck := collider as CharacterBody3D
		var approach := vehicle.impact_velocity.slide(Vector3.UP).normalized()
		var away := -vehicle.impact_normal.slide(Vector3.UP).normalized()
		var push := approach * 0.35 + away * 0.65
		if push.is_zero_approx():
			push = struck.global_position - vehicle.global_position
		collider.receive_vehicle_impact(push, speed)
	if career == null:
		return
	if vehicle == active_vehicle:
		if (collider is Pedestrian or (collider is Vehicle and collider.driver_active)) and career.report_collision():
			_show_message("Traffic collision reported · Police alert %d" % career.wanted, 3.0)
		if speed >= 7.0:
			career.damage(13.0 + (speed - 7.0) * 6.0)
	elif collider == player and not driving:
		career.damage(20.0 + (speed - 5.0) * 8.0)


func _resolve_recovery(delta: float) -> bool:
	var requested := _reset_requested or Input.is_action_just_pressed(&"recover")
	if career != null and career.health <= 0.0:
		_reset_run(&"clinic")
		return true
	if requested:
		_reset_run(&"detained" if career != null and career.wanted > 0 else &"")
		return true
	var controlled_body: CharacterBody3D = active_vehicle if driving else player
	var safe := world.district_edges.recovery_pose(controlled_body, Transform3D(Basis.IDENTITY, world.recovery_position()))
	if safe.origin.is_finite():
		if driving:
			active_vehicle.recover_to(safe)
		else:
			player.global_transform = safe
			player.reset_physics_interpolation()
			player.set_on_foot(true)
		_show_message("Returned to nearby solid ground.")
		return true
	if career == null:
		return false
	var previous_alert := career.wanted
	var patrol := traffic.police_vehicle()
	var seen := false
	var stopped_near := false
	if previous_alert > 0 and patrol != null:
		var actor := _actor_position()
		var distance_squared := actor.distance_squared_to(patrol.global_position)
		if distance_squared < 42.0 * 42.0:
			var sight := PhysicsRayQueryParameters3D.create(patrol.global_position + Vector3.UP,
				actor + Vector3.UP, 1)
			seen = get_world_3d().direct_space_state.intersect_ray(sight).is_empty()
			var speed := active_vehicle.get_speed_mps() if driving else player.get_real_velocity().length()
			stopped_near = seen and distance_squared < 8.0 * 8.0 and speed < 1.2
	if career.step(delta, seen, stopped_near):
		_reset_run(&"detained")
		return true
	traffic.set_police_alert(career.wanted, _actor_position())
	if previous_alert > 0 and career.wanted == 0:
		_show_message("Police alert cleared", 2.8)
	return false


func _request_interact() -> void:
	_interact_requested = true


func _request_reset() -> void:
	_reset_requested = true


func _apply_look(motion: Vector2) -> void:
	_yaw = wrapf(_yaw - motion.x * 0.0031 * look_sensitivity, -PI, PI)
	_pitch = clampf(_pitch + motion.y * 0.0027 * look_sensitivity, 0.10, 1.00)
	_manual_look_time = 1.5


func _actor_position() -> Vector3:
	return active_vehicle.global_position if driving else player.global_position


func _nearby_vehicle() -> Vehicle:
	var best: Vehicle
	var distance_limit := ENTER_RANGE * ENTER_RANGE
	var candidates: Array[Vehicle] = []
	candidates.assign(_parking_poses.keys())
	candidates.append_array(_claimed_traffic)
	candidates.append_array(traffic.interaction_vehicles())
	for candidate: Vehicle in candidates:
		var distance := player.global_position.distance_squared_to(candidate.global_position)
		if distance < distance_limit and candidate.get_speed_mps() <= EXIT_SPEED:
			best = candidate
			distance_limit = distance
	return best


func _register_selectable_bay(vehicle: Vehicle, kind: StringName) -> void:
	var options: Array[StringName] = []
	for candidate: StringName in Fleet.PARKED_VARIANTS[kind]:
		if Fleet.LicensedVisual.exists_for(candidate):
			options.append(candidate)
	if not options.is_empty():
		_selectable_bays[vehicle] = {"kind": kind, "options": options, "index": 0}


func _can_cycle_parked_vehicle(vehicle: Vehicle) -> bool:
	return is_instance_valid(vehicle) and _selectable_bays.has(vehicle) \
		and vehicle.global_position.distance_squared_to(_parking_poses[vehicle].origin) < 0.65


func _cycle_parked_vehicle() -> void:
	if not player.can_interact():
		return
	var current := _nearby_vehicle()
	if not _can_cycle_parked_vehicle(current) or not _can_reach(current, Vector3.UP * 0.3):
		return
	var bay: Dictionary = _selectable_bays[current]
	var options: Array = bay["options"]
	var index := (int(bay["index"]) + 1) % (options.size() + 1)
	var next := Fleet.create(bay["kind"]) if index == 0 else Fleet.create_licensed(options[index - 1])
	if next == null:
		_show_message("This model is unavailable")
		return
	var pose := _parking_poses[current]
	if not _bay_fits(next, current, pose):
		next.free()
		_show_message("Move away from the parking bay first")
		return
	var node_name := String(current.name)
	var with_key := bool(_vehicle_keys[current])
	_parking_poses.erase(current)
	_vehicle_keys.erase(current)
	_entered_vehicles.erase(current)
	_selectable_bays.erase(current)
	remove_child(current)
	current.queue_free()
	_add_practice_vehicle(next, node_name, pose, with_key)
	bay["index"] = index
	_selectable_bays[next] = bay
	match bay["kind"]:
		&"hatch": car = next as Car
		&"rickshaw": rickshaw = next as Rickshaw
		&"commuter": motorcycle = next as TwoWheeler
		&"scooter": scooter = next as TwoWheeler
	_show_message(next.vehicle_label)


func _bay_fits(next: Vehicle, current: Vehicle, pose: Transform3D) -> bool:
	var collider := next.get_node("ChassisCollision") as CollisionShape3D
	var shape := collider.shape.duplicate() as BoxShape3D
	shape.size.y -= 0.10
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = shape
	query.transform = pose * collider.transform.translated_local(Vector3.UP * 0.05)
	query.collision_mask = STREET_SOLIDS
	if current != null:
		query.exclude = [current.get_rid()]
	return get_world_3d().direct_space_state.intersect_shape(query, 1).is_empty()


func _refresh_curbside(focus: Vector3) -> void:
	var observer := Vector2(focus.x, focus.z)
	for index in _curbside_bays.size():
		var bay := _curbside_bays[index]
		var distance := observer.distance_squared_to(Vector2(float(bay[1]), float(bay[2])))
		if _curbside_vehicles.has(index):
			if distance <= CURBSIDE_RETIRE_RANGE * CURBSIDE_RETIRE_RANGE:
				continue
			var parked := _curbside_vehicles[index]
			if _entered_vehicles.has(parked) or parked.condition_percent() < 100:
				continue
			_curbside_vehicles.erase(index)
			_parking_poses.erase(parked)
			_vehicle_keys.erase(parked)
			remove_child(parked)
			parked.queue_free()
		elif distance <= CURBSIDE_LOAD_RANGE * CURBSIDE_LOAD_RANGE and _curbside_elapsed >= _curbside_retry_at.get(index, 0.0):
			var vehicle := _park_curbside(index, bay)
			if vehicle == null:
				_curbside_retry_at[index] = _curbside_elapsed + CURBSIDE_RETRY_SECONDS
			else:
				_curbside_retry_at.erase(index)
				_curbside_vehicles[index] = vehicle


func _park_curbside(index: int, bay: Array) -> Vehicle:
	var vehicle := Fleet.create_curbside(StringName(bay[0]))
	if vehicle == null:
		return null
	var basis := Basis(Vector3.UP, deg_to_rad(float(bay[3])))
	var center := Vector3(float(bay[1]), 0.55, float(bay[2]))
	var space := get_world_3d().direct_space_state
	for offset: float in [0.0, 0.45, -0.45, 0.90, -0.90]:
		var origin := center + basis.z * offset
		var probe := PhysicsRayQueryParameters3D.create(origin + Vector3.UP * 0.30,
			origin - Vector3.UP * 1.2, Vehicle.WORLD_LAYER)
		var ground := space.intersect_ray(probe)
		if ground.is_empty() or ground["normal"].y < cos(vehicle.floor_max_angle):
			continue
		origin.y = ground["position"].y + 0.55
		var pose := Transform3D(basis, origin)
		if _bay_fits(vehicle, null, pose):
			_add_practice_vehicle(vehicle, "CurbsideVehicle%d" % index, pose, false)
			return vehicle
	vehicle.free()
	return null


func _entry_prompt(vehicle: Vehicle) -> String:
	var label := vehicle.vehicle_label.to_lower()
	if _entered_vehicles.has(vehicle):
		return "Mount the %s" % label if vehicle.is_two_wheeler else "Get in the %s" % label
	return "Unlock the %s" % label if _vehicle_keys.get(vehicle, false) else "Steal the %s" % label


func _witness_reports_theft(vehicle: Vehicle) -> bool:
	var near := vehicle.global_position + Vector3.UP * 0.6
	for pedestrian in pedestrians:
		if pedestrian.is_reacting() or pedestrian.global_position.distance_squared_to(near) > WITNESS_RANGE ** 2:
			continue
		var sight := PhysicsRayQueryParameters3D.create(pedestrian.global_position + Vector3.UP * 1.4, near, 1)
		if get_world_3d().direct_space_state.intersect_ray(sight).is_empty():
			pedestrian.hurry_for(4.0)
			return true
	return false


func _retire_claimed_traffic(delta: float) -> void:
	if _claimed_traffic.is_empty():
		return
	_claimed_check_time += delta
	if _claimed_check_time < 1.0:
		return
	_claimed_check_time = 0.0
	for index in range(_claimed_traffic.size() - 1, -1, -1):
		var vehicle := _claimed_traffic[index]
		if vehicle == active_vehicle:
			continue
		if vehicle.global_position.distance_squared_to(_actor_position()) > CLAIMED_RETIRE_RANGE ** 2 \
				and not camera.is_position_in_frustum(vehicle.global_position):
			_claimed_traffic.remove_at(index)
			_entered_vehicles.erase(vehicle)
			vehicle.queue_free()


func _nearby_interaction() -> PhysicsBody3D:
	var best: PhysicsBody3D = _nearby_vehicle()
	var distance_limit := TALK_RANGE * TALK_RANGE
	if best != null:
		distance_limit = minf(distance_limit, player.global_position.distance_squared_to(best.global_position))
	for pedestrian in pedestrians:
		if pedestrian.is_reacting():
			continue
		var distance := player.global_position.distance_squared_to(pedestrian.global_position)
		if distance < distance_limit and _can_reach(pedestrian, Vector3.UP):
			best = pedestrian
			distance_limit = distance
	return best


func _can_reach(target: PhysicsBody3D, offset: Vector3) -> bool:
	var reach := PhysicsRayQueryParameters3D.create(
		player.global_position + Vector3.UP, target.global_position + offset, STREET_SOLIDS)
	reach.exclude = [player.get_rid(), target.get_rid()]
	return get_world_3d().direct_space_state.intersect_ray(reach).is_empty()


func _nearby_vestibule_door() -> VestibuleDoor:
	if world._v1_area == null:
		return null
	return world._v1_area.vestibule_door_for(player, STREET_SOLIDS)


func _try_interact() -> void:
	if driving:
		if active_vehicle.get_speed_mps() > EXIT_SPEED:
			_show_message("Stop before dismounting" if active_vehicle.is_two_wheeler else "Stop before getting out")
			return
		var exit_pose := _find_exit(active_vehicle)
		if not exit_pose.is_finite():
			_show_message("Both sides are blocked. Repark and try again.")
			return
		player.global_position = exit_pose
		player.rotation.y = active_vehicle.rotation.y
		_release_player_car_driver()
		player.set_on_foot(true)
		active_vehicle.set_driver_active(false)
		active_vehicle = null
		_message_time = 0.0
		return
	if not player.can_interact():
		return
	if delivery != null and not delivery.prompt_for(player.global_position).is_empty():
		_interact_with_parcel()
		return
	if ledger != null and not ledger.prompt_for(player.global_position).is_empty():
		_interact_with_ledger()
		return
	if career != null and _at_first_aid() and career.health < Career.MAX_HEALTH and career.wanted == 0:
		var message := "First aid costs ₹%d." % Career.TREATMENT_PRICE
		if career.cash >= Career.TREATMENT_PRICE:
			message = "Treated · −₹%d" % Career.TREATMENT_PRICE if career.treat() else "Treatment could not be saved."
		_show_message(message, 3.0)
		return
	var door := _nearby_vestibule_door()
	if door != null:
		if not door.toggle():
			_show_message("Step clear of the doorway")
		return
	var target := _nearby_interaction()
	if target is Pedestrian:
		if target == _mira and career != null and career.has_lead():
			if career.record_lead():
				ledger.refresh_target()
				target.begin_conversation(player.global_position, dialogue.speak("mira-ledger"))
			else:
				_show_message("Mira’s lead could not be saved. Try again.", 5.0)
		elif target == _arrival_guide and _first_arrival and not _arrival_guided:
			_arrival_guided = true
			target.begin_conversation(player.global_position, dialogue.speak("anjali-bike"))
		else:
			var id := "%s-directions" % target.display_name.to_lower()
			if target == _mira and not world.uses_v1_area():
				id = "mira-yard"
			elif target.display_name == "Rafiq":
				id = "rafiq-lane"
			var spoken_time := dialogue.speak(id)
			var duration := maxf(spoken_time, TALK_TIME)
			target.begin_conversation(player.global_position, duration)
			_show_message("%s: %s" % [target.display_name, target.greeting], duration)
			_message_is_dialogue = spoken_time > 0.0
		return
	var vehicle := target as Vehicle
	if vehicle == null:
		return
	if not _can_reach(vehicle, Vector3.UP * 0.3):
		_show_message("Move closer to the vehicle from a clear side")
		return
	var first_entry := not _entered_vehicles.has(vehicle)
	var with_key: bool = _vehicle_keys.get(vehicle, false)
	var patrol := traffic.police_vehicle() == vehicle
	var occupied := traffic.take_for_player(vehicle)
	if occupied:
		_claimed_traffic.append(vehicle)
	_entered_vehicles[vehicle] = true
	player.set_on_foot(false)
	active_vehicle = vehicle
	active_vehicle.set_driver_active(true)
	if vehicle is Car:
		_seat_player_in_car(vehicle)
	_message_time = 0.0
	if first_entry:
		if with_key:
			_show_message("Unlocked with a loan key.")
		elif career != null and (occupied or _witness_reports_theft(vehicle)):
			career.report_theft(patrol)
			_show_message("Theft reported · Police alert %d" % career.wanted, 3.0)
		else:
			_show_message("Vehicle taken.")


func _interact_with_parcel() -> void:
	var before := delivery.flow.state
	var message := delivery.interact()
	var after := delivery.flow.state
	career.parcel_completed = after == Delivery.COMPLETED
	var line := ""
	if before == Delivery.PICKUP and after == Delivery.DROPOFF:
		line = DeliveryRoute.PICKUP_VOICE
	elif before == Delivery.DROPOFF and after == Delivery.COMPLETED:
		line = DeliveryRoute.HANDOFF_VOICE
		message = "Parcel delivered · +₹%d" % Career.PARCEL_PAY
	if not line.is_empty():
		var contact := delivery.contact_for(before)
		var direction := contact.global_position - player.global_position
		player.rotation.y = atan2(-direction.x, -direction.z)
		contact.begin_conversation(player.global_position, maxf(dialogue.speak(line), TALK_TIME))
	_show_message(message, 4.0)


func _interact_with_ledger() -> void:
	var result := ledger.interact()
	match result:
		LedgerRoute.PICKUP_LINE:
			var spoken := dialogue.speak(result)
			var message := "Ledger copy collected" if spoken > 0.0 \
				else "Asha: Here’s the ledger copy. Take it to Chapel Corner Grocer by St Peter’s Road."
			_show_message(message, maxf(spoken, 4.0))
		LedgerRoute.HANDOFF_LINE:
			dialogue.speak(result)
			_show_message("%s complete · +₹%d" % [LedgerRoute.NAME, Career.LEDGER_PAY], 5.0)
		_:
			if not result.is_empty():
				_show_message(result, 4.5)


func _seat_player_in_car(vehicle: Car) -> void:
	if _player_car_driver == null:
		_player_car_driver = CarDriver.new()
		_player_car_driver.name = "OmkarInDriverSeat"
		_player_car_driver.wears_dhotar = player.visual.wears_dhotar
		_player_car_driver.avatar_options = avatar_options
		vehicle.add_child(_player_car_driver)
	else:
		_player_car_driver.reparent(vehicle, false)
	_player_car_driver.fit(vehicle.licensed_visual)
	_player_car_driver.show()


func _release_player_car_driver() -> void:
	if _player_car_driver == null or _player_car_driver.get_parent() == player:
		return
	_player_car_driver.hide()
	_player_car_driver.reparent(player, false)


func _find_exit(vehicle: Vehicle) -> Vector3:
	var space := get_world_3d().direct_space_state
	for side: float in [vehicle.preferred_exit_side, -vehicle.preferred_exit_side]:
		var candidate := vehicle.global_position + vehicle.global_basis.x * (vehicle.exit_side_offset * side)
		var ray := PhysicsRayQueryParameters3D.create(candidate + Vector3.UP * 1.1, candidate - Vector3.UP * 1.0, 1)
		var ground := space.intersect_ray(ray)
		if ground.is_empty():
			continue
		var normal: Vector3 = ground.normal
		var surface: Vector3 = ground.position
		if normal.y < 0.72 or absf(surface.y - vehicle.global_position.y) > 0.80:
			continue
		var feet := surface + Vector3.UP * 0.055
		var clearance := PhysicsShapeQueryParameters3D.new()
		clearance.shape = player.body_shape
		clearance.transform = Transform3D(Basis.IDENTITY, feet + Vector3.UP * Walker.BODY_HEIGHT * 0.5)
		clearance.collision_mask = STREET_SOLIDS
		if space.intersect_shape(clearance, 1).is_empty():
			return feet
	return Vector3.INF


func _show_message(message: String, duration := 2.3) -> void:
	_message = message
	_message_time = duration
	_message_is_dialogue = false


func _apply_dialogue_preferences() -> void:
	if dialogue_preferences == null:
		dialogue.configure(true, true, false, 1.0, hud.touch_enabled)
		return
	dialogue.configure(dialogue_preferences.subtitle_enabled, dialogue_preferences.subtitle_speaker_names,
		dialogue_preferences.subtitle_large, dialogue_preferences.dialogue_volume, hud.touch_enabled)


func can_abandon_delivery() -> bool:
	return (delivery != null and delivery.can_abandon()) or (ledger != null and ledger.can_abandon())


func abandon_delivery() -> void:
	if delivery != null and delivery.can_abandon():
		_show_message(delivery.abandon(), 4.0)
	elif ledger != null and ledger.can_abandon():
		dialogue.stop()
		_show_message(ledger.abandon(), 4.0)


func _reset_run(reason: StringName = &"") -> void:
	_release_player_car_driver()
	active_vehicle = null
	for claimed in _claimed_traffic:
		claimed.queue_free()
	_claimed_traffic.clear()
	_entered_vehicles.clear()
	_first_arrival = false
	for vehicle: Vehicle in _parking_poses:
		vehicle.set_driver_active(false)
		vehicle.reset_to(_parking_poses[vehicle])
	for pedestrian in pedestrians:
		pedestrian.reset_to_path()
	player.global_position = world.recovery_position()
	player.rotation = Vector3.ZERO
	player.set_on_foot(true)
	_yaw = 0.0
	_pitch = 0.32
	_manual_look_time = 0.0
	traffic.reset()
	world.district_edges.clear_checkpoint()
	var message := delivery.on_recovery() if delivery != null else ""
	if career != null and reason != &"":
		var treatment := reason == &"clinic"
		var fee := career.charge(Career.CLINIC_FEE if treatment else Career.POLICE_FINE)
		career.respawn()
		var outcome := "Clinic recovery" if treatment else "Detained"
		if fee > 0:
			outcome += " · −₹%d" % fee
		elif fee < 0:
			outcome += " · Fee could not be saved"
		_show_message("%s. %s" % [outcome, message] if not message.is_empty() else outcome, 4.8)
	else:
		_show_message(message if not message.is_empty() else "Back at the starting point")


func _update_camera(delta: float) -> void:
	_manual_look_time = maxf(0.0, _manual_look_time - delta)
	if driving and _manual_look_time <= 0.0:
		_yaw = lerp_angle(_yaw, active_vehicle.rotation.y, minf(delta * 4.5, 1.0))
	var target := _actor_position() + Vector3.UP * (1.10 if driving else 1.30)
	if driving:
		_camera_target_height = lerpf(_camera_target_height, target.y, 1.0 - exp(-delta * 12.0))
	else:
		_camera_target_height = target.y
	var focus := Vector3(target.x, _camera_target_height, target.z)
	var distance := active_vehicle.follow_distance if driving else 4.8
	var offset := Vector3(sin(_yaw) * cos(_pitch), sin(_pitch), cos(_yaw) * cos(_pitch))
	var desired := focus + offset * distance
	var space := get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.create(target, desired, 1)
	var hit := space.intersect_ray(query)
	if not hit.is_empty():
		var point: Vector3 = hit.position
		desired = target + (desired - target).normalized() * maxf(0.18, target.distance_to(point) - 0.24)
	if not driving and world._distance_to_path(Vector3(target.x, 0, target.z), world._gully) < 1.2:
		# Keep the shoulder camera within the lane even when the higher aim ray clears the wall.
		var shoulder := player.global_position + Vector3.UP * 0.9
		var horizontal := (desired - target).slide(Vector3.UP)
		if horizontal.length_squared() > 0.06:
			var shoulder_ray := PhysicsRayQueryParameters3D.create(shoulder, shoulder + horizontal, 1)
			var shoulder_hit := space.intersect_ray(shoulder_ray)
			if not shoulder_hit.is_empty():
				var limit := maxf(0.18, shoulder.distance_to(shoulder_hit.position) - 0.20)
				desired = target.lerp(desired, limit / horizontal.length())
	if world.uses_v1_area():
		# Use more depth precision outdoors and leave room for the actor when walls compress the camera.
		var near_plane := clampf(desired.distance_to(focus) * 0.35, 0.05, 0.25)
		if not is_equal_approx(camera.near, near_plane):
			camera.near = near_plane
	camera.global_position = desired
	camera.look_at(focus)
