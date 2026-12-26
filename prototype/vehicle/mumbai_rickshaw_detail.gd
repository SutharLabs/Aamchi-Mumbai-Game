extends RefCounted
## Original Bajaj RE-style detail at the shared rickshaw's metre-scale anchors.

const BodyMesh := preload("res://vehicle/vehicle_body_mesh.gd")
const FareDisplay := preload("res://vehicle/fare_meter_display.gd")
const Wiper := preload("res://vehicle/vehicle_wiper_mesh.gd")
const SurfaceDetail := preload("res://world/arrival_bus_surface_detail.gd")
const SignFont := preload("res://startup/art/NotoSansDevanagari.ttf")

static var _canvas: ImageTexture


static func finish(id: String, color: String, roughness: float, metallic := 0.0) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.resource_name = id
	material.albedo_color = Color(color)
	material.roughness = roughness
	material.metallic = metallic
	return material


static func canvas_finish() -> StandardMaterial3D:
	var fabric := finish("RickshawBlackVinylCanopy", "303236", 0.87)
	fabric.cull_mode = BaseMaterial3D.CULL_DISABLED
	if _canvas == null:
		var image := Image.create_empty(128, 128, false, Image.FORMAT_RGB8)
		var dust := RandomNumberGenerator.new()
		dust.seed = 40178
		for row in image.get_height():
			for column in image.get_width():
				var weave := 0.018 * sin(float(column) * PI * 0.5) * cos(float(row) * PI * 0.5)
				var crease := sin(float(row) * 0.112 + sin(float(column) * 0.045) * 2.1)
				var value := 0.84 + weave + crease * 0.042 + dust.randf_range(-0.022, 0.022)
				image.set_pixel(column, row, Color(value, value, value))
		image.generate_mipmaps()
		_canvas = ImageTexture.create_from_image(image)
	fabric.albedo_texture = _canvas
	return fabric


static func loft(parent: Node3D, label: String, sections: Array[PackedVector3Array], material: Material,
		closed := true) -> MeshInstance3D:
	# Keep the longitudinal and cross-section directions continuous across the vinyl and paint.
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var width := sections[0].size()
	var edge_count := width if closed else width - 1
	var start_z := sections[0][0].z
	var length := maxf(sections[sections.size() - 1][0].z - start_z, 0.01)
	for section in range(sections.size() - 1):
		var near_ring := sections[section]
		var far_ring := sections[section + 1]
		var v_near := (near_ring[0].z - start_z) / length
		var v_far := (far_ring[0].z - start_z) / length
		for index in edge_count:
			var next := (index + 1) % width
			var left := float(index) / edge_count
			var right := float(index + 1) / edge_count
			surface.add_triangle_fan(PackedVector3Array([near_ring[index], near_ring[next], far_ring[next], far_ring[index]]),
				PackedVector2Array([Vector2(left, v_near), Vector2(right, v_near),
					Vector2(right, v_far), Vector2(left, v_far)]))
	if closed:
		surface.set_smooth_group(-1)
		var front: PackedVector3Array = sections[0].duplicate()
		front.reverse()
		for cap: PackedVector3Array in [front, sections.back()]:
			var uvs := PackedVector2Array()
			for point: Vector3 in cap:
				uvs.append(Vector2(0.5 + point.x, 0.5 - point.y))
			surface.add_triangle_fan(cap, uvs)
	surface.generate_normals()
	surface.generate_tangents()
	surface.index()
	return BodyMesh.part(parent, label, surface.commit(), material)


static func cabin(parent: Node3D, paint: Material, yellow: Material, vinyl: Material, plastic: Material,
		metal: Material, seam: Material) -> void:
	var rubber := finish("RickshawRibbedFloorRubber", "333837", 0.85)
	SurfaceDetail.apply(rubber, SurfaceDetail.Kind.CAB_FOOTWELL)
	var markings := finish("RickshawIvoryGaugeMarkings", "cfcfc0", 0.62)
	var red := finish("RickshawIndicatorRed", "b34d31", 0.42)
	var green := finish("RickshawIndicatorGreen", "699c57", 0.45)
	var dull_chrome := finish("RickshawSatinFasteners", "a1a7a1", 0.49, 0.62)
	var footwell := BodyMesh.part(parent, "DriverRubberFootwell", SurfaceDetail.cab_panel_box(), rubber)
	footwell.position = Vector3(0, -0.131, -0.454)
	footwell.scale = Vector3(0.82, 0.031, 0.673)
	var passenger_floor := BodyMesh.part(parent, "PassengerRubberFootwell", SurfaceDetail.cab_panel_box(), rubber)
	passenger_floor.position = Vector3(0, -0.119, 0.26)
	passenger_floor.scale = Vector3(1.02, 0.036, 0.588)
	_box(parent, "RearFloorOverPowertrain", Vector3(0, -0.132, 0.846), Vector3(0.959, 0.040, 0.588), paint)
	_box(parent, "EnclosedEngineSeatBox", Vector3(0, 0.016, 0.830), Vector3(0.961, 0.284, 0.561), paint)
	_box(parent, "SeatBoxServiceFlange", Vector3(0, 0.022, 0.546), Vector3(0.802, 0.186, 0.016), plastic)
	var panel_fasteners: Array[Array] = []
	for x: float in [-0.373, 0.373]:
		for y: float in [-0.045, 0.087]:
			panel_fasteners.append([Vector3(x, y, 0.536), Vector3(0.010, 0.010, 0.004)])
	BodyMesh.detail_boxes(parent, "SeatBoxServiceFasteners", panel_fasteners, dull_chrome)
	var tread_ribs: Array[Array] = []
	for index in 11:
		var z := -0.012 + index * 0.050
		tread_ribs.append([Vector3(0, -0.099, z), Vector3(0.931, 0.006, 0.006)])
		if index < 9:
			tread_ribs.append([Vector3(0, -0.112, -0.72 + index * 0.050), Vector3(0.745, 0.006, 0.006)])
	BodyMesh.detail_boxes(parent, "RaisedFloorMatRibs", tread_ribs, plastic)
	for side: float in [-1.0, 1.0]:
		var x := side * 0.534
		_box(parent, "StampedEntrySill", Vector3(x, -0.151, 0.235), Vector3(0.106, 0.035, 0.710), paint)
		_box(parent, "AluminiumSillEdge", Vector3(x, -0.132, 0.235), Vector3(0.086, 0.011, 0.649), metal)
		var sill_tread: Array[Array] = []
		for index in 13:
			sill_tread.append([Vector3(x, -0.124, -0.05 + index * 0.047), Vector3(0.073, 0.006, 0.016)])
		BodyMesh.detail_boxes(parent, "SillGripTreads", sill_tread, plastic)
		BodyMesh.bar(parent, "FloorCrossTube", Vector3(side * 0.19, -0.103, -0.095),
			Vector3(side * 0.52, -0.120, 0.17), 0.012, paint)
		BodyMesh.bar(parent, "PassengerBenchPedestal", Vector3(side * 0.405, -0.115, 0.547),
			Vector3(side * 0.405, 0.155, 0.579), 0.028, paint)
		BodyMesh.bar(parent, "OpenSideRoofFrame", Vector3(side * 0.522, 0.944, -0.61),
			Vector3(side * 0.555, 0.946, 1.156), 0.011, paint)
		_box(parent, "InboardRearWheelTub", Vector3(side * 0.470, 0.013, 0.951), Vector3(0.142, 0.266, 0.511), plastic)
	for split: float in [-0.151, 0.151]:
		BodyMesh.bar(parent, "BenchPiping", Vector3(split, 0.271, 0.512),
			Vector3(split, 0.299, 0.802), 0.003, seam)
		BodyMesh.bar(parent, "BackrestPiping", Vector3(split, 0.295, 0.872),
			Vector3(split, 0.593, 0.910), 0.003, seam)
	_box(parent, "RearCabinScuffPlate", Vector3(0, 0.264, 1.158), Vector3(1.039, 0.420, 0.018), vinyl)
	var dash := Node3D.new()
	dash.name = "REInstrumentConsole"
	dash.position = Vector3(0, 0.480, -0.817)
	dash.rotation.x = -0.53
	parent.add_child(dash)
	_box(dash, "PressedYellowScuttleInside", Vector3(0, -0.011, -0.026), Vector3(0.831, 0.193, 0.024), yellow)
	_box(dash, "InstrumentConsoleHousing", Vector3(0, 0, 0), Vector3(0.603, 0.157, 0.055), plastic)
	_circular_control(dash, Vector3(-0.104, 0.018, 0.035), 0.067, 0.014, dull_chrome)
	_circular_control(dash, Vector3(-0.104, 0.018, 0.044), 0.061, 0.009, rubber)
	_circular_control(dash, Vector3(0.106, 0.018, 0.035), 0.060, 0.016, dull_chrome)
	_circular_control(dash, Vector3(0.106, 0.018, 0.045), 0.052, 0.009, rubber)
	for index in 21:
		var angle := deg_to_rad(-38.0 + index * 12.1)
		var major := index % 4 == 0
		var radius := 0.050 if major else 0.054
		var center := Vector3(-0.104 + radius * cos(angle), 0.018 + radius * sin(angle), 0.050)
		var tick := _box(dash, "SpeedometerGraduation", center, Vector3(0.011 if major else 0.004, 0.0018, 0.001), markings)
		tick.rotation.z = angle
	var needle := _box(dash, "SpeedometerNeedle", Vector3(-0.120, 0.008, 0.051), Vector3(0.047, 0.0022, 0.001), red)
	needle.rotation.z = 0.47
	_circular_control(dash, Vector3(-0.104, 0.018, 0.053), 0.006, 0.005, markings)
	_box(dash, "OdometerAperture", Vector3(-0.103, 0.040, 0.050), Vector3(0.036, 0.009, 0.002), plastic)
	_label(dash, "SpeedometerOdometerDigits", "000618", Vector3(-0.103, 0.040, 0.052), Vector2(0.031, 0.006), markings)
	for side: float in [-1.0, 1.0]:
		_circular_control(dash, Vector3(0.107 + side * 0.018, 0.029, 0.052), 0.007, 0.002, green)
		_circular_control(dash, Vector3(0.107 + side * 0.019, 0.003, 0.052), 0.007, 0.002, red if side < 0.0 else dull_chrome)
	for index in 5:
		_box(dash, "ConsoleRockerSwitch", Vector3(-0.223 + index * 0.111, -0.057, 0.034),
			Vector3(0.035, 0.018, 0.013), red if index == 1 else rubber)
	_circular_control(dash, Vector3(0, -0.005, 0.036), 0.018, 0.011, dull_chrome)
	_box(dash, "IgnitionKeyway", Vector3(0, -0.005, 0.042), Vector3(0.005, 0.013, 0.002), plastic)
	_fare_meter(parent, plastic, dull_chrome)
	for side: float in [-1.0, 1.0]:
		var start := Vector3(side * 0.173, 0.367, -0.575)
		var end := Vector3(side * 0.283, 0.367, -0.575)
		BodyMesh.bar(parent, "TwistShiftGrip" if side < 0.0 else "TwistThrottleGrip", start, end, 0.026, plastic)
		for index in 8:
			var point := start.lerp(end, 0.11 + index * 0.105)
			BodyMesh.bar(parent, "GripMouldedRib", point, point + Vector3(side * 0.0023, 0, 0), 0.027, rubber)
		_box(parent, "HandlebarSwitchHousing", Vector3(side * 0.159, 0.365, -0.574), Vector3(0.040, 0.055, 0.056), plastic)
		_box(parent, "HandlebarControlButton", Vector3(side * 0.157, 0.385, -0.551), Vector3(0.015, 0.014, 0.008),
			red if side > 0.0 else markings)
		var cable_start := Vector3(side * 0.158, 0.334, -0.579)
		var cable_end := Vector3(side * 0.067, 0.188, -0.738)
		BodyMesh.bar(parent, "HandlebarCableUpper", cable_start, cable_start.lerp(cable_end, 0.46) + Vector3(0, -0.022, 0.015), 0.004, rubber)
		BodyMesh.bar(parent, "HandlebarCableLower", cable_start.lerp(cable_end, 0.46) + Vector3(0, -0.022, 0.015), cable_end, 0.004, rubber)
	BodyMesh.bar(parent, "LeftClutchLever", Vector3(-0.175, 0.382, -0.607), Vector3(-0.272, 0.394, -0.625), 0.007, dull_chrome)
	var brake_rubber := finish("RickshawMoldedPedalRubber", "242827", 0.89)
	SurfaceDetail.apply(brake_rubber, SurfaceDetail.Kind.RUBBER)
	# The base embeds in the top of the driver's rubber floor at y = -0.1155.
	_box(parent, "RightFootBrakeFloorFlange", Vector3(0.207, -0.115, -0.701),
		Vector3(0.052, 0.010, 0.048), plastic)
	var pivot := Vector3(0.207, -0.104, -0.701)
	BodyMesh.bar(parent, "RightFootBrakeCrossPin", pivot - Vector3(0.023, 0, 0),
		pivot + Vector3(0.023, 0, 0), 0.008, plastic)
	var brake_pad := Node3D.new()
	brake_pad.name = "RightFootBrakePad"
	brake_pad.position = Vector3(0.206, -0.050, -0.588)
	brake_pad.rotation.x = -0.23
	parent.add_child(brake_pad)
	BodyMesh.bar(parent, "RightFootBrakeArm", pivot, brake_pad.position, 0.0095, plastic)
	_box(brake_pad, "RightFootBrakeTread", Vector3.ZERO, Vector3(0.067, 0.014, 0.045), brake_rubber)
	var brake_ribs: Array[Array] = []
	for ridge in 4:
		brake_ribs.append([Vector3(0, 0.008, (ridge - 1.5) * 0.008), Vector3(0.057, 0.003, 0.0035)])
	BodyMesh.detail_boxes(brake_pad, "RightFootBrakeGripRibs", brake_ribs, brake_rubber)
	BodyMesh.bar(parent, "SideParkingBrake", Vector3(0.317, -0.092, -0.204), Vector3(0.323, 0.115, -0.314), 0.009, metal)
	BodyMesh.bar(parent, "SideParkingBrakeGrip", Vector3(0.323, 0.082, -0.297), Vector3(0.326, 0.138, -0.326), 0.014, plastic)
	BodyMesh.bar(parent, "ReverseSelector", Vector3(-0.252, -0.101, -0.463), Vector3(-0.233, 0.068, -0.575), 0.010, metal)
	_circular_control(parent, Vector3(-0.233, 0.072, -0.576), 0.022, 0.023, plastic)


static func _fare_meter(parent: Node3D, housing: Material, fastener: Material) -> void:
	# The Mumbai field installation sits on the left end of the scuttle, beside the windshield jamb.
	var meter := Node3D.new()
	meter.name = "ElectronicFareMeter"
	meter.position = Vector3(-0.359, 0.576, -0.823)
	meter.rotation = Vector3(-0.06, 0.105, 0.0)
	parent.add_child(meter)
	var face := finish("AutoFareMeterFaceplate", "a99a80", 0.51, 0.16)
	var screen := finish("AutoFareMeterSmokedWindows", "351219", 0.25)
	var digits := finish("AutoFareMeterRedSegments", "fc3529", 0.30)
	digits.emission_enabled = true
	digits.emission = Color("f14632")
	digits.emission_energy_multiplier = 0.72
	_box(meter, "FareMeterHousing", Vector3.ZERO, Vector3(0.148, 0.132, 0.067), housing)
	_box(meter, "FareMeterTopLip", Vector3(0, 0.065, 0.012), Vector3(0.153, 0.006, 0.060), housing)
	_box(meter, "FareMeterFaceplate", Vector3(0, 0.015, 0.034), Vector3(0.132, 0.092, 0.003), face)
	BodyMesh.detail_boxes(meter, "RecessedFareTimeDistanceWindows", [
		[Vector3(0, 0.028, 0.036), Vector3(0.099, 0.031, 0.002)],
		[Vector3(-0.027, 0.001, 0.036), Vector3(0.049, 0.018, 0.002)],
		[Vector3(0.027, 0.001, 0.036), Vector3(0.049, 0.018, 0.002)],
	], screen)
	_circular_control(meter, Vector3(0.054, -0.018, 0.0363), 0.0018, 0.0015, digits)
	FareDisplay.segments(meter, "FareDigits", "50.00", Vector3(0, 0.028, 0.0374), 0.025, digits)
	FareDisplay.segments(meter, "TimeDigits", "12.09", Vector3(-0.027, 0.001, 0.0374), 0.013, digits)
	FareDisplay.segments(meter, "DistanceDigits", "0.47", Vector3(0.027, 0.001, 0.0374), 0.013, digits)
	_label(meter, "FareCaption", "FARE", Vector3(0, 0.052, 0.0359), Vector2(0.026, 0.008), housing)
	_label(meter, "TimeCaption", "TIME", Vector3(-0.027, -0.014, 0.0359), Vector2(0.024, 0.006), housing)
	_label(meter, "DistanceCaption", "KM", Vector3(0.027, -0.014, 0.0359), Vector2(0.017, 0.006), housing)
	_box(meter, "FareMeterLowerPlate", Vector3(0, -0.046, 0.034), Vector3(0.114, 0.024, 0.003), face)
	_label(meter, "FareMeterLowerCaption", "ELECTRONIC FARE METER", Vector3(0, -0.046, 0.036),
		Vector2(0.095, 0.008), housing)
	_box(meter, "FareMeterMountBase", Vector3(0, -0.083, -0.014), Vector3(0.135, 0.005, 0.066), fastener)
	for side: float in [-1.0, 1.0]:
		var x := side * 0.053
		_box(meter, "FareMeterBracket", Vector3(x, -0.072, -0.020), Vector3(0.016, 0.022, 0.035), housing)
		for y: float in [-0.024, 0.054]:
			_circular_control(meter, Vector3(x * 1.17, y, 0.0365), 0.0021, 0.002, fastener)
	BodyMesh.bar(meter, "ConcealedMeterLead", Vector3(0.037, -0.062, -0.029),
		Vector3(0.023, -0.099, -0.037), 0.003, housing)


static func lights(parent: Node3D, metal: Material, plastic: Material, lamp: Material, amber: Material) -> void:
	var reflector := finish("RickshawHeadlampReflector", "c3c7c7", 0.32, 0.38)
	var chrome := finish("RickshawThinLampBezel", "aeb5b6", 0.35, 0.48)
	reflector.cull_mode = BaseMaterial3D.CULL_DISABLED
	chrome.cull_mode = BaseMaterial3D.CULL_DISABLED
	var mask := finish("RickshawStampedLampCarrier", "2d3134", 0.48)
	mask.cull_mode = BaseMaterial3D.CULL_DISABLED
	var center_panel := PackedVector3Array([
		Vector3(-0.139, 0.256, -1.297), Vector3(0, 0.249, -1.300), Vector3(0.139, 0.256, -1.297),
		Vector3(0.129, 0.110, -1.300), Vector3(0.084, 0.010, -1.299),
		Vector3(-0.084, 0.010, -1.299), Vector3(-0.129, 0.110, -1.300),
	])
	var central_faces: Array[PackedVector3Array] = []
	for vertex in center_panel.size():
		central_faces.append(PackedVector3Array([
			Vector3(0, 0.149, -1.301), center_panel[vertex], center_panel[(vertex + 1) % center_panel.size()],
		]))
	BodyMesh.faces(parent, "ShapedCentralLampCarrier", central_faces, mask)
	for vent in 3:
		_box(parent, "FrontFasciaCoolingSlot", Vector3(0, 0.053 + 0.021 * vent, -1.305),
			Vector3(0.086 + vent * 0.014, 0.0065, 0.004), plastic)
	for side: float in [-1.0, 1.0]:
		var x := side * 0.222
		var wing := PackedVector3Array([
			Vector3(0.114, 0.255, -1.299), Vector3(0.218, 0.273, -1.281),
			Vector3(0.342, 0.263, -1.241), Vector3(0.362, 0.237, -1.224),
			Vector3(0.349, 0.126, -1.240), Vector3(0.266, 0.103, -1.284),
			Vector3(0.124, 0.119, -1.301),
		])
		for vertex in wing.size():
			wing[vertex].x *= side
		BodyMesh.faces(parent, "ShapedHeadlampWing", [wing], mask)
		var optics := Node3D.new()
		optics.name = "RoundHeadlampOptics"
		optics.position = Vector3(x, 0.183, -1.290)
		optics.rotation.y = -side * 0.24
		parent.add_child(optics)
		var ring: Array[PackedVector3Array] = []
		var dish: Array[PackedVector3Array] = []
		for segment in 36:
			var a := float(segment) * TAU / 36.0
			var b := float(segment + 1) * TAU / 36.0
			ring.append(PackedVector3Array([
				_lamp_point(a, 0.0845, -0.006), _lamp_point(a, 0.079, -0.013),
				_lamp_point(b, 0.079, -0.013), _lamp_point(b, 0.0845, -0.006),
			]))
			for depth: Vector3 in [Vector3(0.079, 0.053, -0.010), Vector3(0.053, 0.024, -0.007)]:
				dish.append(PackedVector3Array([
					_lamp_point(a, depth.x, depth.z), _lamp_point(a, depth.y, depth.z + 0.003),
					_lamp_point(b, depth.y, depth.z + 0.003), _lamp_point(b, depth.x, depth.z),
				]))
			dish.append(PackedVector3Array([
				_lamp_point(a, 0.024, -0.004), Vector3(0, 0, -0.003), _lamp_point(b, 0.024, -0.004),
			]))
		BodyMesh.faces(optics, "RolledMetalHeadlampRetainer", ring, chrome)
		BodyMesh.faces(optics, "PressedMultiFacetHeadlampReflector", dish, reflector)
		_circular_control(optics, Vector3(0, 0, -0.004), 0.010, 0.008, metal)
		var dome := SphereMesh.new()
		dome.radius = 0.5
		dome.height = 1.0
		dome.radial_segments = 32
		dome.rings = 12
		var lens_cover := BodyMesh.part(optics, "ConvexRoundHeadlampGlass", dome, lamp)
		lens_cover.position.z = -0.012
		lens_cover.scale = Vector3(0.157, 0.157, 0.014)
		var ribs: Array[Array] = []
		for index in range(-4, 5):
			var offset := index * 0.014
			var half := sqrt(0.073 * 0.073 - offset * offset)
			ribs.append([Vector3(offset, 0, -0.014), Vector3(0.0012, half * 2.0, 0.0011)])
		BodyMesh.detail_boxes(optics, "FlutesMouldedIntoTheLens", ribs, lamp)
		for bolt_y: float in [0.156, 0.223]:
			_circular_control(parent, Vector3(side * 0.327, bolt_y, -1.241), 0.0040, 0.004, chrome)
		var housing := _box(parent, "FrontIndicatorBezel", Vector3(side * 0.358, 0.287, -1.157), Vector3(0.150, 0.061, 0.031), metal)
		housing.rotation.y = -side * 0.21
		var lens := _box(parent, "FrontAmberIndicatorLens", Vector3(side * 0.358, 0.287, -1.174), Vector3(0.126, 0.040, 0.010), amber)
		lens.rotation.y = -side * 0.21
		for index in range(-3, 4):
			var groove := _box(parent, "IndicatorGlassMoulding", lens.position + lens.basis.x * index * 0.015 + Vector3(0, 0, -0.005),
				Vector3(0.0014, 0.034, 0.0010), metal)
			groove.rotation.y = lens.rotation.y


static func _lamp_point(angle: float, radius: float, z: float) -> Vector3:
	return Vector3(cos(angle) * radius, sin(angle) * radius, z)


static func build_curtain_side(parent: Node3D, side: float, fabric: Material, glass: Material, seam: Material) -> void:
	var window := PackedVector3Array([
		Vector3(side * 0.605, 0.826, 0.994), Vector3(side * 0.600, 0.852, 1.041),
		Vector3(side * 0.583, 0.834, 1.142), Vector3(side * 0.578, 0.762, 1.167),
		Vector3(side * 0.570, 0.637, 1.161), Vector3(side * 0.583, 0.610, 1.112),
		Vector3(side * 0.601, 0.638, 1.027), Vector3(side * 0.607, 0.701, 0.997),
	])
	var outside := PackedVector3Array([
		Vector3(side * 0.616, 0.931, 0.856), Vector3(side * 0.607, 0.975, 0.975),
		Vector3(side * 0.588, 0.958, 1.155), Vector3(side * 0.568, 0.940, 1.249),
		Vector3(side * 0.568, 0.551, 1.281), Vector3(side * 0.570, 0.291, 1.303),
		Vector3(side * 0.608, 0.339, 1.081), Vector3(side * 0.616, 0.557, 0.853),
	])
	var canvas: Array[PackedVector3Array] = []
	for i in window.size():
		var a := window[i]
		var b := window[(i + 1) % window.size()]
		canvas.append(PackedVector3Array([outside[i], outside[(i + 1) % outside.size()], b, a]))
		BodyMesh.bar(parent, "StitchedRearQuarterWindowEdge", a, b, 0.006, seam)
	BodyMesh.faces(parent, "RearSideCanvasCurtain", canvas, fabric)
	BodyMesh.faces(parent, "RearQuarterFlexibleClearPane", [window], glass)
	for index in [0, 1, 2, 4, 5, 6, 7]:
		BodyMesh.bar(parent, "RolledRearQuarterCurtainHem", outside[index],
			outside[(index + 1) % outside.size()], 0.006, seam)


static func build_engine_cover(parent: Node3D, trim: Material, steel: Material, yellow: Material) -> void:
	var gasket := finish("RickshawEngineCoverGasket", "151719", 0.75)
	var cover := finish("RickshawPressedEngineDoor", "2a2c2e", 0.48, 0.18)
	gasket.cull_mode = BaseMaterial3D.CULL_DISABLED
	cover.cull_mode = BaseMaterial3D.CULL_DISABLED
	var profile := PackedVector3Array([
		Vector3(-0.329, 0.235, 1.298), Vector3(-0.285, 0.268, 1.304), Vector3(0.285, 0.268, 1.304),
		Vector3(0.329, 0.235, 1.298), Vector3(0.286, -0.137, 1.300), Vector3(0.236, -0.163, 1.298),
		Vector3(-0.236, -0.163, 1.298), Vector3(-0.286, -0.137, 1.300),
	])
	BodyMesh.faces(parent, "PressedRemovableEngineCover", [profile], cover)
	for i in profile.size():
		BodyMesh.bar(parent, "EngineDoorPartingLine", profile[i], profile[(i + 1) % profile.size()], 0.006, gasket)
	var vents: Array[Array] = []
	for pair: Vector3 in [Vector3(0.135, 0.512, 0.150), Vector3(-0.081, 0.392, 0.087)]:
		_box(parent, "DarkCoolingPlenum", Vector3(0.0, pair.x, 1.304), Vector3(pair.y, pair.z, 0.004), gasket)
		for index in 31:
			var x := lerpf(-pair.y * 0.475, pair.y * 0.475, index / 30.0)
			vents.append([Vector3(x, pair.x, 1.308), Vector3(0.004, pair.z * 0.86, 0.003)])
		for side: float in [-1.0, 1.0]:
			vents.append([Vector3(0, pair.x + side * pair.z * 0.29, 1.309), Vector3(pair.y * 0.94, 0.006, 0.004)])
	BodyMesh.detail_boxes(parent, "RearEngineGrilleMesh", vents, trim)
	_box(parent, "RearAccessDoorLatch", Vector3(0.310, 0.040, 1.307), Vector3(0.021, 0.037, 0.011), steel)
	var bumper_rings: Array[PackedVector3Array] = []
	for rung: Vector3 in [Vector3(1.209, 0.551, 0.010), Vector3(1.259, 0.582, 0.022),
			Vector3(1.292, 0.564, 0.012), Vector3(1.312, 0.522, 0.004)]:
		bumper_rings.append(PackedVector3Array([
			Vector3(-rung.y, -0.217, rung.x), Vector3(-rung.y, -0.157 + rung.z, rung.x),
			Vector3(-rung.y * 0.93, -0.143 + rung.z, rung.x), Vector3(rung.y * 0.93, -0.143 + rung.z, rung.x),
			Vector3(rung.y, -0.157 + rung.z, rung.x), Vector3(rung.y, -0.217, rung.x),
		]))
	loft(parent, "PressedRearBumperBeam", bumper_rings, yellow)
	BodyMesh.bar(parent, "RearCanopyRetainingRail", Vector3(-0.551, 0.287, 1.305),
		Vector3(0.551, 0.287, 1.305), 0.0095, yellow)


static func signs_and_trim(parent: Node3D, paint: Material, plastic: Material, steel: Material) -> void:
	var black := finish("RickshawPlateInk", "161917", 0.72)
	var cream := finish("RickshawBadgeLettering", "dbdfd6", 0.41)
	var plate := finish("RickshawCommercialPlateYellow", "dca827", 0.58)
	_box(parent, "REFrontBadgeMount", Vector3(0, 0.273, -1.250), Vector3(0.103, 0.035, 0.011), plastic)
	_label(parent, "REFrontBadge", "RE", Vector3(0, 0.274, -1.257), Vector2(0.067, 0.025), cream, true)
	_box(parent, "CommercialPlateFront", Vector3(0, 0.363, -1.151), Vector3(0.181, 0.058, 0.010), plate)
	BodyMesh.registration_text(parent, Vector3(0, 0.363, -1.157), true, true, black)
	_box(parent, "CommercialPlateRear", Vector3(0.427, 0.022, 1.309), Vector3(0.192, 0.069, 0.008), plate)
	BodyMesh.registration_text(parent, Vector3(0.427, 0.022, 1.314), false, true, black)
	_label(parent, "RearBajajREBadge", "BAJAJ RE", Vector3(0, 0.033, 1.314), Vector2(0.155, 0.024), cream)
	_label(parent, "RearCNGIdentification", "CNG", Vector3(-0.423, 0.025, 1.309), Vector2(0.072, 0.029), cream)
	var glass_up := Vector3(0, 0.560, 0.357).normalized()
	# The RE has a single diagonal blade with the spindle below the left side of the glass.
	Wiper.install(parent, "RickshawWiperFront", Vector3(-0.132, 0.446, -1.031),
		glass_up, 51.0, 78.0, 0.325, 0.335, 4.0, plastic, black, 0.0048)
	for side: float in [-1.0, 1.0]:
		BodyMesh.bar(parent, "CanopySideHem", Vector3(side * 0.550, 0.993, -0.59),
			Vector3(side * 0.601, 0.956, 1.178), 0.010, plastic)
		var seams: Array[Array] = []
		for index in 38:
			var travel := float(index) / 37.0
			var point := Vector3(side * (0.564 + 0.042 * smoothstep(0.0, 0.55, travel)),
				0.990 - travel * 0.031, -0.513 + 1.62 * travel)
			seams.append([point, Vector3(0.002, 0.002, 0.013)])
		BodyMesh.detail_boxes(parent, "CanopyHemStitches", seams, steel)
		_box(parent, "CanopyCurtainRollFastener", Vector3(side * 0.585, 0.961, 0.805), Vector3(0.026, 0.061, 0.027), paint)


static func pressed_wheel(wheel: Node3D, width: float, metal: Material, dark: Material) -> void:
	var roll: Node3D = wheel.get_child(0)
	for side: float in [-1.0, 1.0]:
		var cap := CylinderMesh.new()
		cap.height = 0.010
		cap.top_radius = 0.144
		cap.bottom_radius = 0.159
		cap.radial_segments = 24
		cap.rings = 0
		var face := BodyMesh.part(roll, "PressedSteelRadialDish", cap, metal)
		face.position.x = side * width * 0.451
		face.rotation.z = -side * PI * 0.5
		var apertures: Array[Array] = []
		for index in 8:
			var angle := float(index) / 8.0 * TAU
			var oval := SphereMesh.new()
			oval.radius = 0.5
			oval.height = 1.0
			oval.radial_segments = 9
			oval.rings = 4
			var recess := BodyMesh.part(roll, "StampedVentRecess", oval, dark)
			recess.position = Vector3(side * width * 0.487, sin(angle) * 0.115, cos(angle) * 0.115)
			recess.rotation.x = -angle
			recess.scale = Vector3(0.0029, 0.039, 0.031)
		for index in 4:
			var angle := index * PI * 0.5 + PI * 0.25
			apertures.append([Vector3(side * width * 0.487, sin(angle) * 0.059, cos(angle) * 0.059),
				Vector3(0.012, 0.018, 0.018)])
		BodyMesh.detail_boxes(roll, "WheelStuds", apertures, metal)


static func _circular_control(parent: Node3D, at: Vector3, radius: float, depth: float, material: Material) -> MeshInstance3D:
	var mesh := CylinderMesh.new()
	mesh.top_radius = radius
	mesh.bottom_radius = radius
	mesh.height = depth
	mesh.radial_segments = 28 if radius >= 0.04 else 12
	mesh.rings = 0
	var part := BodyMesh.part(parent, "CircularFitting", mesh, material)
	part.position = at
	part.rotation.x = PI * 0.5
	return part


static func _box(parent: Node3D, label: String, at: Vector3, size: Vector3, material: Material) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	var node := BodyMesh.part(parent, label, mesh, material)
	node.position = at
	return node


static func _label(parent: Node3D, label: String, letters: String, center: Vector3, size: Vector2,
		material: Material, toward_front := false) -> void:
	var mesh := TextMesh.new()
	mesh.font = SignFont
	mesh.font_size = 34
	mesh.text = letters
	mesh.depth = 0.0
	mesh.curve_step = 4.0
	var bounds := mesh.get_aabb()
	if bounds.size.x <= 0.0 or bounds.size.y <= 0.0:
		return
	var text_scale := minf(size.x / bounds.size.x, size.y / bounds.size.y)
	var node := BodyMesh.part(parent, label, mesh, material)
	if toward_front:
		node.rotation.y = PI
	node.scale = Vector3.ONE * text_scale
	node.position = center - node.basis * bounds.get_center()
