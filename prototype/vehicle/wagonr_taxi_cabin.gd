extends RefCounted
## Tour H3 five-seat cabin. All distances are metres in the original drivable rig.

const Body := preload("res://vehicle/vehicle_body_mesh.gd")
const Taxi := preload("res://vehicle/wagonr_taxi_detail.gd")
const FareDisplay := preload("res://vehicle/fare_meter_display.gd")
const SurfaceDetail := preload("res://world/arrival_bus_surface_detail.gd")
const FONT := preload("res://startup/art/NotoSansDevanagari.ttf")
static var _seat_fabric: ImageTexture

var _host: Node3D
var _wheel_pose: Transform3D
var _carpet := Taxi.material("242827", 0.97)
var _console := Taxi.material("222728", 0.71, 0.04)
var _dash := Taxi.material("303536", 0.73, 0.05)
var _lower_trim := Taxi.material("79746a", 0.81)
var _rubber := Taxi.material("161b1b", 0.91)
var _satin := Taxi.material("9ca5a8", 0.42, 0.54)
var _seat := Taxi.material("454340", 0.85)
var _woven := Taxi.material("68645a", 0.86)
var _thread := Taxi.material("898171", 0.88)
var _screen := Taxi.material("402826", 0.51)
var _readout := Taxi.material("e5944f", 0.52)
var _ink := Taxi.material("d3d3c1", 0.68)
var _red := Taxi.material("a43129", 0.62)
var _dome := Taxi.material("d2c4a0", 0.54)


func _init(host: Node3D, wheel_pose: Transform3D) -> void:
	_host = host
	_wheel_pose = wheel_pose


func build() -> void:
	_woven.albedo_texture = _woven_fabric_texture()
	SurfaceDetail.apply(_rubber, SurfaceDetail.Kind.RUBBER)
	_readout.emission_enabled = true
	_readout.emission = Color("f7a55f")
	_readout.emission_energy_multiplier = 0.30
	_console.cull_mode = BaseMaterial3D.CULL_DISABLED
	_ink.cull_mode = BaseMaterial3D.CULL_DISABLED
	_floor_and_trim()
	_cockpit()
	_front_and_rear_seats()


static func _woven_fabric_texture() -> ImageTexture:
	if _seat_fabric == null:
		var weave := Image.create_empty(64, 64, false, Image.FORMAT_RGBA8)
		for y in 64:
			for x in 64:
				var yarn := 0.050 * cos((x + y) * PI / 4.0) + 0.037 * cos((x - y) * PI / 4.0)
				var fleck := 0.026 * ((x * 17 + y * 11) % 13) / 12.0
				var tone := 0.85 + yarn + fleck
				weave.set_pixel(x, y, Color(tone, tone, tone))
		weave.generate_mipmaps()
		_seat_fabric = ImageTexture.create_from_image(weave)
	return _seat_fabric


func _floor_and_trim() -> void:
	_round("CabinCarpetFloor", Vector3(0, 0.020, 0.277), Vector3(1.416, 0.060, 2.41), 0.029, _carpet)
	_round("RearCargoFloor", Vector3(0, 0.177, 1.398), Vector3(1.37, 0.058, 0.648), 0.022, _carpet)
	_round("PassengerHeadliner", Vector3(0, 1.024, 0.510), Vector3(1.17, 0.034, 1.69), 0.016, _lower_trim)
	_round("RearHatchInteriorFinisher", Vector3(0, 0.282, 1.681), Vector3(1.375, 0.293, 0.083), 0.035, _console)
	_round("DomeLightSurround", Vector3(0, 1.006, -0.241), Vector3(0.145, 0.029, 0.092), 0.012, _console)
	_round("DomeLightLens", Vector3(0, 0.989, -0.251), Vector3(0.099, 0.012, 0.049), 0.006, _dome)
	for side: float in [-1.0, 1.0]:
		_round("InteriorDoorSillBacking", Vector3(side * 0.671, 0.067, 0.271), Vector3(0.100, 0.166, 2.18), 0.021, _console)
		_round("FrontFootwellKickPanel", Vector3(side * 0.704, 0.206, -0.692), Vector3(0.085, 0.394, 0.416), 0.033, _console)
		_round("RearInteriorQuarterPanel", Vector3(side * 0.636, 0.305, 1.304), Vector3(0.073, 0.331, 0.508), 0.035, _console)
		_round("FoldingSunVisor", Vector3(side * 0.315, 1.001, -0.353), Vector3(0.306, 0.035, 0.130), 0.012, _lower_trim)
		_bar("VisorHingePin", Vector3(side * 0.443, 1.009, -0.408),
			Vector3(side * 0.484, 1.009, -0.408), 0.005, _console)
		if side > 0.0:
			_round("DriverVisorTicketBand", Vector3(0.345, 0.982, -0.352), Vector3(0.021, 0.004, 0.105), 0.002, _seat)
		_round("FrontFloorMat", Vector3(side * 0.368, 0.059, -0.491), Vector3(0.469, 0.016, 0.550), 0.007, _rubber)
		_round("RearFloorMat", Vector3(side * 0.355, 0.059, 0.598), Vector3(0.47, 0.017, 0.331), 0.007, _rubber)
		for j in range(17):
			_bar("FloorMatRaisedTread", Vector3(side * 0.365 - 0.187, 0.069, -0.716 + j * 0.028),
				Vector3(side * 0.365 + 0.187, 0.069, -0.716 + j * 0.028), 0.0013, _dash)
		for z: float in [-0.239, 0.766]:
			_door_card(side, z, z < 0.0)
		_bar("FrontSillInnerWeatherstrip", Vector3(side * 0.706, 0.104, -0.822), Vector3(side * 0.706, 0.104, 1.199), 0.016, _console)
	_bar("InteriorMirrorMount", Vector3(0, 1.019, -0.460), Vector3(0, 0.985, -0.449), 0.014, _console)
	_round("DayNightRearVisionMirror", Vector3(0, 0.976, -0.452), Vector3(0.222, 0.060, 0.025), 0.011, _console)
	_round("InteriorMirrorGlass", Vector3(0, 0.975, -0.435), Vector3(0.198, 0.040, 0.009), 0.004, _satin)


func _door_card(side: float, z: float, front: bool) -> void:
	var body := _host
	var card := Node3D.new()
	card.name = "FrontDoorCard" if front else "RearDoorCard"
	card.position.x = -side * 0.082
	body.add_child(card)
	_host = card
	var length := 0.886 if front else 0.721
	var panel_y := 0.238 if front else 0.304
	var panel_height := 0.361 if front else 0.229
	_round("LowerMouldedDoorCard", Vector3(side * 0.751, panel_y, z), Vector3(0.096, panel_height, length), 0.041, _lower_trim)
	_round("UpperDoorCap", Vector3(side * 0.746, 0.437, z), Vector3(0.080, 0.098, length), 0.026, _console)
	_round("InteriorPullRecess", Vector3(side * 0.689, 0.328, z + 0.013), Vector3(0.074, 0.062, length * 0.54), 0.027, _dash)
	_round("DoorArmrest", Vector3(side * 0.652, 0.298, z + 0.031), Vector3(0.083, 0.052, length * 0.63), 0.025, _console)
	_round("DoorMapPocket", Vector3(side * 0.678, 0.147, z + 0.086), Vector3(0.074, 0.097, length * 0.50), 0.032, _console)
	_round("MapPocketInset", Vector3(side * 0.638, 0.170, z + 0.087), Vector3(0.021, 0.045, length * 0.41), 0.009, _rubber)
	_bottle_holder(Vector3(side * 0.632, 0.193, z + 0.175), 0.046)
	_bar("InteriorReleaseHandle", Vector3(side * 0.692, 0.405, z - 0.287),
		Vector3(side * 0.688, 0.406, z - 0.192), 0.009, _satin)
	if front:
		_round("FrontWindowSwitchPanel", Vector3(side * 0.655, 0.326, z - 0.092), Vector3(0.062, 0.019, 0.124), 0.009, _dash)
		for shift: float in [-0.024, 0.031]:
			_round("RockingWindowSwitch", Vector3(side * 0.655, 0.340, z - 0.092 + shift),
				Vector3(0.042, 0.015, 0.029), 0.004, _rubber)
	else:
		_disc("RearWindowWinderPivot", Vector3(side * 0.684, 0.394, z - 0.144), 0.030, 0.016,
			_console, Basis(Vector3.BACK, PI * 0.5), 22)
		_bar("RearWindowCrank", Vector3(side * 0.674, 0.397, z - 0.145),
			Vector3(side * 0.668, 0.354, z - 0.096), 0.007, _satin)
		_round("RearWinderGrip", Vector3(side * 0.653, 0.354, z - 0.097), Vector3(0.030, 0.027, 0.027), 0.009, _rubber)
	_disc("DoorSpeakerGrille", Vector3(side * 0.692, 0.192, z - 0.269), 0.066, 0.017, _console,
		Basis(Vector3.BACK, PI * 0.5), 32)
	for row in range(-3, 4):
		var span := 0.044 - absf(row) * 0.007
		_bar("SpeakerSlots", Vector3(side * 0.679, 0.192 + row * 0.012, z - 0.269 - span),
			Vector3(side * 0.679, 0.192 + row * 0.012, z - 0.269 + span), 0.0017, _rubber)
	_host = body


func _cockpit() -> void:
	_round("ContouredUpperDash", Vector3(0, 0.483, -0.663), Vector3(1.365, 0.206, 0.278), 0.071, _dash)
	_round("DualToneLowerDash", Vector3(0, 0.350, -0.687), Vector3(1.318, 0.178, 0.218), 0.056, _lower_trim)
	_round("PassengerGlovebox", Vector3(-0.384, 0.379, -0.564), Vector3(0.459, 0.133, 0.038), 0.018, _console)
	_round("GloveboxRelease", Vector3(-0.384, 0.419, -0.538), Vector3(0.096, 0.021, 0.019), 0.007, _satin)
	_round("CentreConsoleBezel", Vector3(0, 0.478, -0.560), Vector3(0.334, 0.294, 0.078), 0.037, _satin)
	_round("BlackCentralControlPanel", Vector3(0, 0.479, -0.521), Vector3(0.304, 0.268, 0.054), 0.026, _console)
	for x: float in [-0.541, -0.077, 0.077, 0.541]:
		var wide := 0.128 if absf(x) < 0.3 else 0.101
		_round("RecessedDashVent", Vector3(x, 0.570, -0.481), Vector3(wide, 0.062, 0.023), 0.008, _rubber)
		for j in 5:
			var y := 0.550 + j * 0.010
			_bar("DirectionalAirVentVane", Vector3(x - wide * 0.40, y, -0.466),
				Vector3(x + wide * 0.40, y, -0.466), 0.0029, _dash)
		_round("VentThumbwheel", Vector3(x, 0.568, -0.455), Vector3(0.011, 0.024, 0.010), 0.004, _satin)
	_round("FleetRadioBlankPanel", Vector3(0, 0.493, -0.484), Vector3(0.251, 0.059, 0.023), 0.007, _rubber)
	_round("HazardSwitch", Vector3(0, 0.549, -0.460), Vector3(0.022, 0.017, 0.009), 0.003, _red)
	for x: float in [-0.081, 0.0, 0.081]:
		_disc("ManualHVACControl", Vector3(x, 0.403, -0.483), 0.025, 0.016, _rubber,
			Basis(Vector3.RIGHT, PI * 0.5), 32)
		_bar("HVACIndex", Vector3(x, 0.416, -0.471), Vector3(x, 0.422, -0.469), 0.0018, _ink)
		for tick in 9:
			var angle := lerpf(-2.63, 0.7, tick / 8.0)
			var tickmark := Vector3(x + cos(angle) * 0.031, 0.403 + sin(angle) * 0.031, -0.472)
			_round("HVACModeMark", tickmark, Vector3(0.0032, 0.0032, 0.0016), 0.0005, _ink)
	_round("CenterTunnel", Vector3(0, 0.179, -0.192), Vector3(0.198, 0.242, 0.930), 0.062, _console)
	_bottle_holder(Vector3(-0.044, 0.321, -0.206), 0.043)
	_gear_controls()
	_cluster()
	_steering()
	_meter()


func _bottle_holder(at: Vector3, radius: float) -> void:
	var lip: Array[PackedVector3Array] = []
	var wall: Array[PackedVector3Array] = []
	for index in 24:
		var first := TAU * index / 24.0
		var last := TAU * (index + 1) / 24.0
		var a := Vector3(cos(first), 0, sin(first))
		var b := Vector3(cos(last), 0, sin(last))
		var rim_a := at + a * radius
		var rim_b := at + b * radius
		var base_a := rim_a - a * 0.006 - Vector3.UP * 0.029
		var base_b := rim_b - b * 0.006 - Vector3.UP * 0.029
		lip.append(PackedVector3Array([rim_a, rim_a + a * 0.006, rim_b + b * 0.006, rim_b]))
		wall.append(PackedVector3Array([rim_a, rim_b, base_b, base_a]))
	Body.faces(_host, "MouldedBottleHolderBevel", lip, _console)
	Body.faces(_host, "BottleHolderInnerWall", wall, _rubber)
	_disc("BottleHolderRubberFloor", at - Vector3.UP * 0.027, radius - 0.006, 0.004, _rubber, Basis.IDENTITY, 24)


func _gear_controls() -> void:
	_round("GearBootBezel", Vector3(0, 0.316, -0.361), Vector3(0.148, 0.027, 0.131), 0.012, _satin)
	for i in 5:
		var fraction := i / 4.0
		_round("PleatedShiftGaiter", Vector3(0.006 * fraction, lerpf(0.343, 0.406, fraction), -0.37 + 0.016 * fraction),
			Vector3(lerpf(0.133, 0.042, fraction), 0.025, lerpf(0.117, 0.041, fraction)), 0.012, _rubber)
	_bar("FiveSpeedGearLever", Vector3(0.006, 0.399, -0.354), Vector3(0.021, 0.505, -0.369), 0.012, _satin)
	_round("FiveSpeedShiftKnob", Vector3(0.021, 0.520, -0.369), Vector3(0.059, 0.055, 0.064), 0.025, _console)
	_label("1 3 5", Vector3(0.021, 0.549, -0.373), 0.031, _ink, Basis(Vector3.RIGHT, -PI * 0.5))
	_label("2 4 R", Vector3(0.021, 0.549, -0.359), 0.031, _ink, Basis(Vector3.RIGHT, -PI * 0.5))
	_bar("MechanicalHandbrake", Vector3(0.041, 0.245, 0.207), Vector3(0.040, 0.295, 0.037), 0.017, _rubber)
	_bar("HandbrakeReleasePin", Vector3(0.040, 0.295, 0.038), Vector3(0.040, 0.299, 0.023), 0.006, _satin)
	_round("PedalCarrier", Vector3(0.352, 0.273, -0.750), Vector3(0.317, 0.056, 0.050), 0.012, _console)
	for x: float in [0.23, 0.36, 0.47]:
		var accelerator := x > 0.43
		var pad_at := Vector3(x, 0.145 if accelerator else 0.167, -0.733 if accelerator else -0.714)
		var size := Vector3(0.038, 0.013, 0.094) if accelerator else Vector3(0.060, 0.014, 0.056)
		var arm_at := Vector3(x, 0.281 if accelerator else 0.277, -0.744)
		_bar("PedalArm", arm_at, pad_at, 0.0075, _console)
		var pad := _round("TexturedFootPedal", pad_at, size, 0.005, _rubber)
		pad.rotation.x = -0.52 if accelerator else -0.59
		for row in 5:
			var offset := Vector3(0, size.y * 0.52, (row - 2) * size.z * 0.15)
			var centre := pad_at + pad.basis * offset
			var half_width := Vector3.RIGHT * size.x * 0.39
			_bar("PedalGripRidge", centre - half_width, centre + half_width, 0.0015, _rubber)


func _cluster() -> void:
	var x := _wheel_pose.origin.x
	_round("RightHandInstrumentHood", Vector3(x, 0.671, -0.639), Vector3(0.334, 0.241, 0.132), 0.065, _dash)
	var at := Vector3(x, 0.668, -0.568)
	_disc("MainSpeedometerBezel", at, 0.090, 0.012, _satin, Basis(Vector3.RIGHT, PI * 0.5), 56)
	_disc("AmberSpeedometerFace", at + Vector3(0, 0, 0.008), 0.080, 0.010, _rubber, Basis(Vector3.RIGHT, PI * 0.5), 56)
	for j in 25:
		var turn := lerpf(4.02, -0.80, j / 24.0)
		var axis := Vector3(cos(turn), sin(turn), 0)
		var outer := at + axis * 0.070 + Vector3(0, 0, 0.015)
		_bar("SpeedometerIndex", outer, outer - axis * (0.010 if j % 3 == 0 else 0.005), 0.00125, _readout)
	for dial: Vector3 in [Vector3(-0.051, -0.045, 0.015), Vector3(-0.047, 0.035, 0.015),
			Vector3(0, 0.055, 0.015), Vector3(0.047, 0.036, 0.015), Vector3(0.051, -0.044, 0.015)]:
		var names := ["0", "40", "80", "120", "160"]
		var index := 0 if dial.x < -0.05 else 1 if dial.x < -0.01 else 2 if dial.x < 0.01 else 3 if dial.y > 0 else 4
		_label(names[index], at + dial, 0.017 if index > 2 else 0.015, _readout)
	_round("SmallMultiInformationScreen", at + Vector3(0, -0.034, 0.017), Vector3(0.074, 0.028, 0.010), 0.004, _screen)
	_disc("NeedlePivot", at + Vector3(0, 0, 0.019), 0.009, 0.009, _satin, Basis(Vector3.RIGHT, PI * 0.5), 20)
	for side: float in [-1.0, 1.0]:
		for j in 3:
			_round("WarningTellTale", at + Vector3(side * 0.114, -0.025 + j * 0.024, 0.013),
				Vector3(0.020, 0.012, 0.008), 0.003, _screen)
		_round("FuelStatusDisplay", at + Vector3(side * 0.113, 0.055, 0.013), Vector3(0.039, 0.014, 0.008), 0.003, _screen)


func _steering() -> void:
	var wheel := TorusMesh.new()
	wheel.inner_radius = 0.134
	wheel.outer_radius = 0.170
	wheel.rings = 64
	wheel.ring_segments = 18
	var rim := Body.part(_host, "UrethaneThreeSpokeSteeringRim", wheel, _rubber)
	rim.transform = _wheel_pose
	var column_end := _wheel_pose.origin - Vector3(0, 0.057, 0.105)
	_bar("SteeringColumn", _wheel_pose.origin, column_end, 0.041, _console)
	for segment: Vector2 in [Vector2(-0.135, 0), Vector2(0.135, 0), Vector2(0, -0.141)]:
		var end := _wheel_pose * Vector3(segment.x, 0, segment.y)
		_bar("WideSteeringSpoke", _wheel_pose.origin, end, 0.019, _console)
		_bar("SpokeRelief", _wheel_pose.origin + Vector3(0, 0.004, 0.008),
			end + Vector3(0, 0.004, 0.008), 0.004, _satin)
	var horn := _round("MouldedHornPad", _wheel_pose.origin + _wheel_pose.basis.y * 0.016,
		Vector3(0.135, 0.049, 0.110), 0.020, _dash)
	horn.basis = _wheel_pose.basis
	_round("ColumnShroud", column_end - Vector3(0, 0, 0.006), Vector3(0.163, 0.104, 0.157), 0.035, _console)
	for side: float in [-1.0, 1.0]:
		var stalk := column_end + Vector3(side * 0.138, 0.047, 0.022)
		_bar("ColumnControlStalk", column_end, stalk, 0.009, _rubber)
		_round("ColumnSwitchGrip", stalk, Vector3(0.054, 0.030, 0.032), 0.012, _console)


func _meter() -> void:
	# Dimensions and control layout follow Dial Tone Systems' DTS-T100 taxi meter.
	var cabin := _host
	var meter := Node3D.new()
	meter.name = "ElectronicTaxiMeter"
	meter.position = Vector3(-0.130, 0.617, -0.660)
	cabin.add_child(meter)
	_host = meter

	var fascia := Taxi.material("9ca6aa", 0.57, 0.16)
	var glass := Taxi.material("1b1013", 0.28)
	var caption := Taxi.material("243644", 0.73)
	var led := Taxi.material("f52a26", 0.53)
	caption.cull_mode = BaseMaterial3D.CULL_DISABLED
	led.emission_enabled = true
	led.emission = Color("ee221e")
	led.emission_energy_multiplier = 0.90

	_round("TaxiMeterMetalHousing", Vector3.ZERO, Vector3(0.155, 0.060, 0.050), 0.0028, _console)
	_round("TaxiMeterPrintedFace", Vector3(0, 0, 0.0248), Vector3(0.147, 0.051, 0.0018), 0.0008, fascia)
	for x: float in [-0.085, 0.085]:
		_round("DashMountingFoot", Vector3(x, -0.032, 0.001), Vector3(0.024, 0.004, 0.032), 0.0018, _console)
		_round("SideMountingBracket", Vector3(signf(x) * 0.078, -0.013, 0.001), Vector3(0.004, 0.038, 0.032), 0.0018, _console)
		_disc("DashboardMountingScrew", Vector3(signf(x) * 0.087, -0.0294, 0.009), 0.0028, 0.0012, _satin, Basis.IDENTITY, 12)
		_disc("MeterSideScrew", Vector3(signf(x) * 0.0804, -0.003, 0.001), 0.0032, 0.0012, _satin,
			Basis(Vector3.FORWARD, PI * 0.5), 12)
	_bar("TaxiMeterCable", Vector3(0.040, -0.020, -0.024), Vector3(0.038, -0.032, -0.034), 0.0020, _rubber)

	_round("FareDisplayWindow", Vector3(-0.038, 0.008, 0.0261), Vector3(0.063, 0.022, 0.0016), 0.0007, glass)
	_round("DistanceDisplayWindow", Vector3(0.023, 0.008, 0.0261), Vector3(0.047, 0.019, 0.0016), 0.0007, glass)
	_round("RateDisplayWindow", Vector3(0.057, 0.008, 0.0261), Vector3(0.013, 0.019, 0.0016), 0.0007, glass)
	_round("TaxiMeterPowerLamp", Vector3(0.069, -0.011, 0.0261), Vector3(0.003, 0.003, 0.0018), 0.0007, led)
	FareDisplay.segments(meter, "TaxiMeterFare", "58.00", Vector3(-0.038, 0.008, 0.0271), 0.014, led)
	FareDisplay.segments(meter, "TaxiMeterDistance", "2.30", Vector3(0.023, 0.008, 0.0271), 0.012, led)
	FareDisplay.segments(meter, "TaxiMeterRate", "0", Vector3(0.057, 0.008, 0.0271), 0.012, led)
	_label("FARE", Vector3(-0.038, 0.021, 0.0258), 0.013, caption)
	_label("TIME / DIST", Vector3(0.023, 0.021, 0.0258), 0.023, caption)
	_label("RATE", Vector3(0.057, 0.021, 0.0258), 0.011, caption)
	_label("TAXI FARE METER", Vector3(-0.045, -0.011, 0.0258), 0.043, caption)
	_label("PAY BY METER", Vector3(-0.045, -0.019, 0.0258), 0.035, caption)

	var button_positions: Array[float] = [0.001, 0.019, 0.037, 0.056]
	var button_names: Array[String] = ["HIRE", "VACANT", "PRINT", "MODE"]
	var button_finishes: Array[Material] = [_red, Taxi.material("2b5b49", 0.69), Taxi.material("c59d28", 0.69), _console]
	var front := Basis(Vector3.RIGHT, PI * 0.5)
	for index in button_positions.size():
		var x := button_positions[index]
		_disc("TaxiMeterButtonSocket", Vector3(x, -0.011, 0.0267), 0.0053, 0.002, _rubber, front, 16)
		_disc("TaxiMeterPushButton", Vector3(x, -0.011, 0.028), 0.0042, 0.0024, button_finishes[index], front, 16)
		_label(button_names[index], Vector3(x, -0.020, 0.0258), 0.012, caption)
	_host = cabin


func _front_and_rear_seats() -> void:
	for side: float in [-1.0, 1.0]:
		var x := side * _wheel_pose.origin.x
		for rail in [-0.161, 0.161]:
			_bar("FrontSeatRunner", Vector3(x + rail, 0.230, -0.192), Vector3(x + rail, 0.230, 0.380), 0.015, _satin)
			_round("SeatTrackMountingFoot", Vector3(x + rail, 0.153, 0.135), Vector3(0.067, 0.198, 0.205), 0.032, _console)
		_round("FrontSeatLowerShell", Vector3(x, 0.353, 0.062), Vector3(0.466, 0.169, 0.463), 0.073, _seat)
		_round("FrontSeatFabricCushion", Vector3(x, 0.435, 0.046), Vector3(0.327, 0.064, 0.387), 0.032, _woven)
		for bolster: float in [-1, 1]:
			_round("FrontSeatCushionBolster", Vector3(x + bolster * 0.181, 0.447, 0.069),
				Vector3(0.112, 0.090, 0.413), 0.043, _seat)
			_bar("FrontSeatFabricPiping", Vector3(x + bolster * 0.139, 0.469, -0.118),
				Vector3(x + bolster * 0.139, 0.469, 0.188), 0.0028, _thread)
		var shell := _round("FrontSeatSculptedBack", Vector3(x, 0.633, 0.258), Vector3(0.457, 0.470, 0.151), 0.067, _seat)
		shell.rotation.x = 0.14
		var insert := _round("FrontSeatBackFabric", Vector3(x, 0.659, 0.184), Vector3(0.316, 0.318, 0.077), 0.035, _woven)
		insert.rotation.x = 0.14
		_round("FrontSeatIntegratedHeadRestraint", Vector3(x, 0.894, 0.300), Vector3(0.259, 0.172, 0.125), 0.061, _seat)
		_round("FrontHeadrestFabricPad", Vector3(x, 0.902, 0.238), Vector3(0.205, 0.114, 0.046), 0.020, _woven)
		_round("FrontSeatbackPocket", Vector3(x, 0.542, 0.343), Vector3(0.298, 0.127, 0.031), 0.011, _console)
		_seatbelt("BpillarSeatBelt", Vector3(side * 0.676, 0.968, 0.259), Vector3(side * 0.685, 0.198, 0.306), 0.039)
		_round("FrontBeltBuckle", Vector3(side * 0.118, 0.475, 0.186), Vector3(0.050, 0.089, 0.044), 0.012, _rubber)
		_round("FrontBuckleReleaseButton", Vector3(side * 0.118, 0.525, 0.186), Vector3(0.036, 0.015, 0.029), 0.005, _red)
	_round("FiveSeatRearBenchBase", Vector3(0, 0.341, 1.034), Vector3(1.37, 0.182, 0.425), 0.080, _seat)
	_round("RearPassengerSeatBase", Vector3(0, 0.407, 1.017), Vector3(1.267, 0.073, 0.410), 0.036, _woven)
	_round("RearBenchBackrest", Vector3(0, 0.608, 1.252), Vector3(1.372, 0.453, 0.153), 0.069, _seat)
	for i in 3:
		var x := -0.417 + i * 0.417
		_round("RearSeatbackInset", Vector3(x, 0.633, 1.171), Vector3(0.396, 0.339, 0.070), 0.032, _woven)
		_round("RearIntegratedHeadRestraint", Vector3(x, 0.855, 1.263), Vector3(0.234, 0.149, 0.114), 0.051, _seat)
		_round("RearThreePointBeltBuckle", Vector3(x + 0.169, 0.463, 1.135), Vector3(0.041, 0.066, 0.043), 0.011, _rubber)
		_round("RearBeltRelease", Vector3(x + 0.169, 0.500, 1.138), Vector3(0.030, 0.012, 0.031), 0.005, _red)
	for side: float in [-1.0, 1.0]:
		_seatbelt("RearOuterThreePointBelt", Vector3(side * 0.624, 0.999, 1.365), Vector3(side * 0.619, 0.355, 1.112), 0.040)
	_seatbelt("RearCenterThreePointBelt", Vector3(0.015, 0.935, 1.371), Vector3(0.040, 0.336, 1.242), 0.039)


func _seatbelt(label: String, from: Vector3, to: Vector3, width: float) -> void:
	var node := _round(label, (from + to) * 0.5, Vector3(width, from.distance_to(to), 0.006), 0.003, _console)
	node.quaternion = Quaternion(Vector3.UP, (from - to).normalized())


func _round(label: String, at: Vector3, size: Vector3, radius: float, finish: Material) -> MeshInstance3D:
	var node := Body.part(_host, label, Taxi.rounded_box(size, radius, finish == _woven), finish)
	node.position = at
	return node


func _bar(label: String, from: Vector3, to: Vector3, radius: float, finish: Material) -> MeshInstance3D:
	return Body.bar(_host, label, from, to, radius, finish)


func _disc(label: String, at: Vector3, radius: float, height: float, finish: Material, basis: Basis, segments: int) -> void:
	var mesh := CylinderMesh.new()
	mesh.top_radius = radius
	mesh.bottom_radius = radius
	mesh.height = height
	mesh.radial_segments = segments
	mesh.rings = 0
	var node := Body.part(_host, label, mesh, finish)
	node.transform = Transform3D(basis, at)


func _label(label: String, at: Vector3, width: float, finish: Material, basis := Basis.IDENTITY) -> void:
	var mesh := TextMesh.new()
	mesh.font = FONT
	mesh.text = label
	mesh.font_size = 24
	mesh.depth = 0.0
	mesh.curve_step = 4.0
	var bounds := mesh.get_aabb()
	if bounds.size.x <= 0.0:
		return
	var scale := width / bounds.size.x
	var node := Body.part(_host, "CabinDialLettering", mesh, finish)
	node.transform = Transform3D(basis.scaled(Vector3.ONE * scale), at - basis * bounds.get_center() * scale)
