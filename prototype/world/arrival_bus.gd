extends Node3D

const LENGTH := 9.0
const FRONT_STEP := Vector3(-0.79, 0.60, -3.50)
const LOWER_STEP := Vector3(-1.10, 0.30, -3.50)
const ENTRY_SILL := -1.26
const SECOND_TREAD_EDGE := -0.94
const ENTRY_DECK_EDGE := -0.61
const NOSE_LIMIT := -4.53
const DOOR_HALF_WIDTH := 0.58
const CABIN_FLOOR := 0.90
const CABIN_CEILING := 3.02
const CABIN_HALF_WIDTH := 1.16
const CABIN_FRONT := -4.25
const CABIN_REAR := 4.14
const AISLE_HALF_WIDTH := 0.48
const AXLES := [-2.25, 2.96]
const WHEEL_RADIUS := 0.47
const WHEEL_ARCH_RADIUS := 0.55
const DOOR_HINGE_OFFSET := 0.555
const DOOR_LEAF_HALF := 0.275
const WHEEL_SEGMENTS := 96
const SurfaceDetail := preload("res://world/arrival_bus_surface_detail.gd")
const InteriorDetail := preload("res://world/arrival_bus_interior_detail.gd")
const Wipers := preload("res://world/arrival_bus_wipers.gd")
const BEST_LETTERING := preload("res://startup/art/NotoSansDevanagari.ttf")
# Packed XY triangle corners of the shaped बेस्ट badge. The source is this
# project's Noto Sans Devanagari under OFL. FreeType/RAQM shapes the Marathi text,
# then the filled contours are triangulated together for portable GLB export.
const BEST_BADGE_ASPECT := 1.63218391
const BEST_BADGE_TRIANGLES := (
	"261526171f1734153817341738173b2039203b203d263b263d263f2c3d2c3f2c41323f32444c0061004c39b632a739b032a72d9b32a12d9b" +
	"28902d953b7b3f8a3d8d3f8a3b7b3f7b3b7b24783b78247b1d7e1d7b1b950b90148109a40bc407a41bc114d30bc416a1179b17a12d9b28a7" +
	"209e32a739b634c124c71bc124c41bc117b919b917b916b317b309a416a116b324c722d91bd922d934dc22dc34d93bd63bd944d353fc44fc" +
	"8a87879588876a956f8d6ca46ca46aa46a956ca46ead6cad7eb675c171bf75c17acd75c77acd83df7ad39eed9ef393ff93ff9ef397ff83df" +
	"80bf9eed7eb681b381b681b388ad85b395a190b38cad8a8797849793978499729984977295619764dd84cf87cf84c2a1bb93c08abea7b0a4" +
	"b7939ca495a19ca187959398939e9ca4acb995b6acb9aec7acc7aec7b0d3aed3c2dfbef0bbf0cde8cdf9c0f6cdf9e0fccdfce0f9edf3edf6" +
	"edf3f1f0f1f3f6e2f8eaf4f0f8eaf6e2f8e2f6e2efd9f4d6eddfe6e5e6e2e6e5e0e8e0e5cde8c2dfcde5bed9bbcdbdcdbbb3bea7bdb3c2a1" +
	"c99bc99ec99bd098d09beb61ff4cff61514c4f4351434f434a294b2938173d06441234032400340024031b091d031f171b092615444c4461" +
	"00613d8d288d3b7b3b7b247b24781b9514811d7e16b30bc409a40bc416b317b934d934dc22d944b9536153fc6f8d788d6ca471bf6ead7eb6" +
	"80bf83df7acd93ff83e59eed8795939e8cad977299729784bea7b793bb938cad939e95a1b2e2b0d3bed9bbf0b2e2bed9e0f9e0fccdf9eddf" +
	"f6e2f1f0f4f0f1f0f6e2f6e2eddfefd99561514cff4c3b2038174412240324003403240326151b09288d247b3b7b09a40b9016a10bc417b9" +
	"1bc124c734d922d9788d80986ca480bf7acd75c183e583df9eed8cad88ad85988a8797729784c08ac99bc2a195b390b395a1bbcdbed9b0d3" +
	"e0e8e0f9cdf9f1f0edf3eddfedf3e6e5eddf3d263b2044122615240334033403341526151d7e247b288d0b90179b16a117d314d31bc134c7" +
	"3bd634d96ead6ca4809875c17eb680bf8cad8598879588619561977295a19ca495b3edf3e0f9e6e534033d0634151b951d7e288d0b901b95" +
	"179b1bc124c717d33dbc44d33bd680987eb66ead95b695b39ca4e0f9e0e8e6e53d063817341520981b95288d1bd917d324c781b37eb68098" +
	"9ca4b0a4acb9cde8e0e8cdf944124a293d26288d2890209834d924c734c788ad81b38098bbb3bbcdaec7c0f6bef0cde83f2c3d264a292890" +
	"2d9b20983bd634c73dbc8098859888adbef0c2dfcde841323f2c4a29209e20982d9b3dbc34c734c18a8793988795bbf0bed9c2df4a294f43" +
	"41322d9b32a728a734c139b63dbc979393988a87b0d3aec7bbcd444c41324f4328ad28a732a78a8788619772aec7acb9bbb34f43514c444c" +
	"34c128ad32a7acb9b0a4bbb34461444c514c42bc44d33dbcb0a4bea7bbb344b944d342bcbb93c2a1bea753fc44d344b9c08acf87c99b4461" +
	"536144b9d098c99bcf87514c53614461cf87dd84d098514c88615361dd84eb98d098514c95618861eb61eb98dd84ff4cdd619561dd84dd61" +
	"eb61ff4ceb61dd61"
)

var _doors: Array[Node3D] = []
var _paint := _material("be252a", 0.47)
var _rubber := _material("171e22")
var _tire_tread := _material("252728", 0.92)
var _tire_sidewall := _material("292c2e", 0.86)
var _steel := _material("778084", 0.36, 0.45)
var _wheel_hub := _material("adad9f", 0.57, 0.44)
var _wheelhouse := _material("222426", 0.93)
var _grille_metal := _material("4f4841", 0.6, 0.34)
var _trim := _material("dbd1bc")
var _lamp := _material("a4b3b5", 0.19, 0.30)
var _sealed_glass := _material("c0c7bc", 0.26, 0.25)
var _lamp_trim := _material("384952", 0.23, 0.55)
var _safety := _material("cb9a32", 0.48)
var _brake := _material("d7503a")
var _roof_silver := _material("b8b8b0", 0.58, 0.12)
var _grille_shadow := _material("302121", 0.81)
var _indicator := _material("d8822e", 0.43)
var _window := _window_material()
var _floor := _material("b1b5b1", 0.68, 0.59)
var _step_plate := _material("92999a", 0.76, 0.63)
var _wheelwell_plate := _material("a3aaa9", 0.62, 0.68)
var _headliner := _material("ede8d9", 0.30, 0.06)
var _roof_enamel := _material("e7e5dc", 0.39, 0.08)
var _cabin_aluminum := _material("a3a6a1", 0.53, 0.57)
var _sash_metal := _material("828782", 0.54, 0.48)
var _saloon_alloy := _material("adb1ae", 0.60, 0.53)
var _vent_gasket := _material("474c48", 0.87)
var _window_surround := _material("c4c3b5", 0.50, 0.44)
var _window_visor := _material("e9e1d1", 0.44, 0.22)
var _roof_hatch := _material("4d6660", 0.28, 0.38)
var _upholstery := _material("1b2d30", 0.67)
var _priority_upholstery := _material("203336", 0.66)
var _cabin_light := _light_material()
var _badge_ivory := _material("f1e9d9", 0.73)
var _destination_sign: StandardMaterial3D
var _tail_route: StandardMaterial3D
var _tail_registration: StandardMaterial3D
var _best_badge: StandardMaterial3D
var _mutp_belt: StandardMaterial3D
var _box_mesh := BoxMesh.new()
var _window_mesh := QuadMesh.new()
var _badge_mesh: ArrayMesh


func _ready() -> void:
	_build_coach()
	set_door_open(0.0)


func set_door_open(amount: float) -> void:
	for index in _doors.size():
		var side := -1.0 if index == 0 else 1.0
		_doors[index].rotation.y = -side * PI * 0.5 * clampf(amount, 0.0, 1.0)


func set_wiper_sweep(amount: float) -> void:
	Wipers.set_sweep(self, amount)


func _build_coach() -> void:
	_build_livery_finishes()
	SurfaceDetail.apply(_paint, SurfaceDetail.Kind.PAINT)
	SurfaceDetail.apply(_rubber, SurfaceDetail.Kind.RUBBER)
	SurfaceDetail.apply(_tire_sidewall, SurfaceDetail.Kind.RUBBER)
	SurfaceDetail.apply(_tire_tread, SurfaceDetail.Kind.TREAD)
	SurfaceDetail.apply(_floor, SurfaceDetail.Kind.FLOOR)
	SurfaceDetail.apply(_step_plate, SurfaceDetail.Kind.DIAMOND_PLATE)
	SurfaceDetail.apply(_wheelwell_plate, SurfaceDetail.Kind.DIAMOND_PLATE)
	SurfaceDetail.apply(_headliner, SurfaceDetail.Kind.PAINT)
	SurfaceDetail.apply(_roof_enamel, SurfaceDetail.Kind.PAINT)
	_roof_enamel.emission_enabled = true
	_roof_enamel.emission = Color("e3e1d9")
	_roof_enamel.emission_energy_multiplier = 0.15
	_apply_brushed_alloy()
	SurfaceDetail.apply(_sash_metal, SurfaceDetail.Kind.PAINT)
	SurfaceDetail.apply(_upholstery, SurfaceDetail.Kind.UPHOLSTERY)
	SurfaceDetail.apply(_priority_upholstery, SurfaceDetail.Kind.UPHOLSTERY)
	SurfaceDetail.apply(_sealed_glass, SurfaceDetail.Kind.SEALED_BEAM)
	_wheelhouse.cull_mode = BaseMaterial3D.CULL_DISABLED
	# Rounded plan section with a narrower, slightly inset nose and tail.
	_body_band(0.53, 1.20, 1.26, _paint, true)
	_body_band(2.60, 2.92, 1.26, _paint, false, false)
	_build_silver_roof()
	_box(Vector3(0.18, 0.44, 0), Vector3(1.30, 0.18, 8.40), _rubber)
	_box(Vector3(0, 0.52, -4.35), Vector3(2.19, 0.24, 0.28), _rubber)
	_build_front()
	Wipers.build(self)
	_front_corner_closures()
	_build_rear()
	for side in [-1.0, 1.0]:
		_box(Vector3(side * 1.286, 2.25, -4.05), Vector3(0.40, 0.07, 0.075), _rubber).rotation.z = -side * 0.20
		_box(Vector3(side * 1.42, 2.15, -4.05), Vector3(0.14, 0.35, 0.15), _rubber)
		_box(Vector3(side * 1.42, 2.15, -3.966), Vector3(0.11, 0.28, 0.015), _lamp_trim)
		_build_side_glazing(side)
		for z in AXLES:
			_wheel(Vector3(side * 1.16, WHEEL_RADIUS, z), side)
			_wheelhouse_liner(side, z)
		_side_fittings(side)
	_build_cabin()
	for index in 2:
		var side := -1.0 if index == 0 else 1.0
		var hinge := Node3D.new()
		hinge.name = "DoorFront" if index == 0 else "DoorRear"
		hinge.position = Vector3(-1.258, 0.0, FRONT_STEP.z + side * DOOR_HINGE_OFFSET)
		add_child(hinge)
		_doors.append(hinge)
		var panel := Node3D.new()
		panel.position.z = -side * DOOR_LEAF_HALF
		hinge.add_child(panel)
		_box(Vector3(0, 0.656, 0), Vector3(0.09, 0.683, DOOR_LEAF_HALF * 2.0), _paint, panel)
		_box(Vector3(0, 2.46, 0), Vector3(0.09, 0.094, DOOR_LEAF_HALF * 2.0), _paint, panel)
		for edge in [-0.255, 0.255]:
			_box(Vector3(0, 1.72, edge), Vector3(0.09, 1.50, 0.040), _trim, panel)
		_window_panel(Vector3(-0.043, 1.72, 0), Vector2(0.469, 1.43), -PI / 2.0, panel)
		_box(Vector3(-0.069, 1.23, 0), Vector3(0.018, 0.032, 0.42), _steel, panel)
	_build_best_markings()


func _build_silver_roof() -> void:
	var controls := PackedVector2Array([
		Vector2(-1.26, 2.92), Vector2(-1.18, 3.086), Vector2(-1.00, 3.202), Vector2(-0.73, 3.274),
		Vector2(-0.38, 3.310), Vector2(0.00, 3.32), Vector2(0.38, 3.310), Vector2(0.73, 3.274),
		Vector2(1.00, 3.202), Vector2(1.18, 3.086), Vector2(1.26, 2.92),
	])
	var crown := PackedVector2Array()
	for i in range(controls.size() - 1):
		for step in 5:
			var sample := controls[i].cubic_interpolate(controls[i + 1], controls[maxi(0, i - 1)],
				controls[mini(controls.size() - 1, i + 2)], float(step) / 5.0)
			crown.append(Vector2(sample.x, minf(sample.y, 3.32)))
	crown.append(controls[-1])
	var stations := [0.0, 0.009, 0.024, 0.044, 0.075, 0.22, 0.39, 0.61, 0.78, 0.925, 0.956, 0.976, 0.991, 1.0]
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(crown.size() - 1):
		var a: Vector2 = crown[i]
		var b: Vector2 = crown[i + 1]
		for j in range(stations.size() - 1):
			surface.add_triangle_fan(PackedVector3Array([_roof_point(a, stations[j]),
				_roof_point(b, stations[j]), _roof_point(b, stations[j + 1]), _roof_point(a, stations[j + 1])]))
		surface.add_triangle_fan(PackedVector3Array([Vector3(0, 2.918, -4.49), _roof_point(b, 0), _roof_point(a, 0)]))
		surface.add_triangle_fan(PackedVector3Array([Vector3(0, 2.918, 4.47), _roof_point(a, 1), _roof_point(b, 1)]))
	surface.generate_normals()
	surface.index()
	var crown_mesh := MeshInstance3D.new()
	crown_mesh.mesh = surface.commit()
	var painted := _roof_silver.duplicate() as StandardMaterial3D
	painted.cull_mode = BaseMaterial3D.CULL_DISABLED
	crown_mesh.material_override = painted
	add_child(crown_mesh)
	for side in [-1.0, 1.0]:
		_box(Vector3(side * 1.256, 2.923, -0.025), Vector3(0.035, 0.037, 8.52), _roof_silver)


func _roof_point(crown: Vector2, station: float) -> Vector3:
	var rise := crown.y - 2.92
	var end := pow(maxf(0.0, 1.0 - minf(station, 1.0 - station) / 0.075), 2.0)
	var side := absf(crown.x) / 1.26
	var shoulder := end * 0.032 * side * side * side
	return Vector3(crown.x * (1.0 - shoulder), crown.y - end * 0.018 * (1.0 - side * side),
		lerpf(-4.49 + rise * 0.36, 4.47 - rise * 0.28, station))


func _build_best_markings() -> void:
	# The classic Mumbai single-decker uses light belt trim and oval Marathi badges.
	for side: float in [-1.0, 1.0]:
		var yaw := side * PI / 2.0
		var spans := [Vector2(-4.12, 4.08)]
		if side < 0.0:
			spans = [Vector2(-4.12, FRONT_STEP.z - DOOR_HALF_WIDTH),
				Vector2(FRONT_STEP.z + DOOR_HALF_WIDTH, 4.08)]
		for span: Vector2 in spans:
			var middle := (span.x + span.y) * 0.5
			var length := span.y - span.x
			_box(Vector3(side * 1.262, 1.176, middle), Vector3(0.009, 0.044, length), _badge_ivory)
			var stripe_start := span.x
			for axle: float in AXLES:
				if axle + WHEEL_RADIUS <= span.x or axle - WHEEL_RADIUS >= span.y:
					continue
				_amber_stripe(side, stripe_start, axle - WHEEL_RADIUS)
				stripe_start = axle + WHEEL_RADIUS
			_amber_stripe(side, stripe_start, span.y)
		_livery_oval(Vector3(side * 1.267, 0.886, 0.86), Vector2(0.67, 0.312), yaw)


func _amber_stripe(side: float, start: float, finish: float) -> void:
	if finish > start:
		_box(Vector3(side * 1.262, 0.782, (start + finish) * 0.5),
			Vector3(0.009, 0.024, finish - start), _safety)


func _livery_oval(at: Vector3, dimensions: Vector2, yaw: float) -> void:
	var points := PackedVector3Array([Vector3.ZERO])
	var uvs := PackedVector2Array([Vector2(0.5, 0.5)])
	for index in range(33):
		var angle := -TAU * float(index) / 32.0
		var radial := Vector2(cos(angle), sin(angle))
		points.append(Vector3(radial.x * dimensions.x * 0.5, radial.y * dimensions.y * 0.5, 0.0))
		uvs.append(Vector2(0.5 + radial.x * 0.5, 0.5 - radial.y * 0.5))
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	surface.add_triangle_fan(points, uvs)
	surface.generate_normals()
	var badge := MeshInstance3D.new()
	badge.mesh = surface.commit()
	badge.position = at
	badge.rotation.y = yaw
	badge.material_override = _best_badge
	add_child(badge)


func _build_livery_finishes() -> void:
	_destination_sign = _livery_texture(Vector2i(512, 96), "#171e22", [
		["BANDRA", "#ffc156", Vector2(256, 48), Vector2(305, 65)],
		["बेस्ट", "#f1e9d9", Vector2(65, 50), Vector2(62, 34)],
		["बेस्ट", "#f1e9d9", Vector2(447, 50), Vector2(62, 34)],
	])
	_tail_route = _livery_texture(Vector2i(144, 64), "#252629", [
		["220", "#efbd67", Vector2(72, 34), Vector2(95, 46)],
	])
	_tail_registration = _livery_texture(Vector2i(128, 96), "#dba936", [
		["MH 01", "#231e17", Vector2(64, 28), Vector2(98, 31)],
		["AM 0237", "#231e17", Vector2(64, 65), Vector2(111, 31)],
	])
	_best_badge = _livery_texture(Vector2i(256, 128), "#f1e9d9", [
		["बेस्ट", "#a81725", Vector2(128, 49), Vector2(142, 43)],
		["BEST", "#a81725", Vector2(128, 92), Vector2(105, 25)],
	])
	_mutp_belt = _livery_texture(Vector2i(384, 32), "#f1e9d9", [
		["MUTP", "#302121", Vector2(192, 16), Vector2(70, 20)],
	])


func _livery_texture(dimensions: Vector2i, backing: String, lettering: Array) -> StandardMaterial3D:
	# Paint the existing panels using outlines from the pinned OFL font.
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">' % [dimensions.x, dimensions.y]
	svg += '<rect width="%d" height="%d" fill="%s"/>' % [dimensions.x, dimensions.y, backing]
	for mark: Array in lettering:
		svg += '<path fill="%s" d="%s"/>' % [mark[1], _livery_path(mark[0], mark[2], mark[3])]
	var image := Image.new()
	var finish := _material("ffffff", 0.76)
	if image.load_svg_from_string(svg + "</svg>") != OK:
		push_error("Could not rasterize the BEST livery.")
		finish.albedo_color = Color(backing)
		return finish
	image.generate_mipmaps()
	finish.albedo_texture = ImageTexture.create_from_image(image)
	return finish


func _livery_path(text: String, center: Vector2, limits: Vector2) -> String:
	var lettering: Mesh = _marathi_badge() if text == "बेस्ट" else _latin_outline(text)
	var bounds := lettering.get_aabb()
	if bounds.size.x <= 0.0 or bounds.size.y <= 0.0:
		push_error("Missing BEST livery glyphs: " + text)
		return ""
	var fit := minf(limits.x / bounds.size.x, limits.y / bounds.size.y)
	var origin := bounds.get_center()
	var corners := lettering.get_faces()
	var paths := PackedStringArray()
	for i in range(0, corners.size(), 3):
		var a := Vector2(corners[i].x - origin.x, origin.y - corners[i].y) * fit + center
		var b := Vector2(corners[i + 1].x - origin.x, origin.y - corners[i + 1].y) * fit + center
		var c := Vector2(corners[i + 2].x - origin.x, origin.y - corners[i + 2].y) * fit + center
		if (b - a).cross(c - a) < 0.0:
			var temp := b
			b = c
			c = temp
		paths.append("M%.3f %.3fL%.3f %.3fL%.3f %.3fZ" % [a.x, a.y, b.x, b.y, c.x, c.y])
	return "".join(paths)


func _latin_outline(text: String) -> TextMesh:
	var mesh := TextMesh.new()
	mesh.font = BEST_LETTERING
	mesh.font_size = 36
	mesh.curve_step = 3.0
	mesh.depth = 0.0
	mesh.text = text
	return mesh


func _marathi_badge() -> ArrayMesh:
	if _badge_mesh != null:
		return _badge_mesh
	var corners := BEST_BADGE_TRIANGLES.hex_decode()
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(0, corners.size(), 2):
		var x := (float(corners[i]) / 255.0 - 0.5) * BEST_BADGE_ASPECT
		var y := 0.5 - float(corners[i + 1]) / 255.0
		surface.add_vertex(Vector3(x, y, 0.0))
	surface.generate_normals()
	_badge_mesh = surface.commit()
	return _badge_mesh


func _build_cabin() -> void:
	var door_front := FRONT_STEP.z - DOOR_HALF_WIDTH
	var door_rear := FRONT_STEP.z + DOOR_HALF_WIDTH
	_floor_panel(-CABIN_HALF_WIDTH, CABIN_HALF_WIDTH, CABIN_FRONT, door_front, CABIN_FLOOR, _floor)
	_floor_panel(-CABIN_HALF_WIDTH, CABIN_HALF_WIDTH, door_rear, CABIN_REAR, CABIN_FLOOR, _floor)
	_floor_panel(-0.53, CABIN_HALF_WIDTH, door_front, door_rear, CABIN_FLOOR, _floor, 0.22)
	_floor_panel(ENTRY_DECK_EDGE, -0.53, door_front, door_rear, CABIN_FLOOR, _step_plate, 0.30)
	_floor_panel(ENTRY_SILL, SECOND_TREAD_EDGE, door_front, door_rear, LOWER_STEP.y, _step_plate, 0.08)
	_floor_panel(SECOND_TREAD_EDGE, ENTRY_DECK_EDGE, door_front, door_rear, FRONT_STEP.y, _step_plate, 0.30)
	for tread in [Vector2(ENTRY_SILL, LOWER_STEP.y), Vector2(SECOND_TREAD_EDGE, FRONT_STEP.y),
			Vector2(ENTRY_DECK_EDGE, CABIN_FLOOR)]:
		_box(Vector3(tread.x + 0.016, tread.y + 0.0006, FRONT_STEP.z),
			Vector3(0.015, 0.0012, DOOR_HALF_WIDTH * 2.0 - 0.045), _safety)

	_ribbed_aisle()
	_build_cabin_ceiling()
	for side in [-1.0, 1.0]:
		var x: float = side * 1.205
		if side > 0.0:
			_box(Vector3(x, 1.07, -0.02), Vector3(0.096, 0.33, 8.34), _cabin_aluminum)
		else:
			_box(Vector3(x, 1.07, (CABIN_FRONT + door_front) * 0.5),
				Vector3(0.096, 0.33, door_front - CABIN_FRONT), _cabin_aluminum)
			_box(Vector3(x, 1.07, (CABIN_REAR + door_rear) * 0.5),
				Vector3(0.096, 0.33, CABIN_REAR - door_rear), _cabin_aluminum)
		_box(Vector3(x, 2.82, -0.02), Vector3(0.096, 0.27, 8.32), _headliner)
		_box(Vector3(side * 1.181, 2.661, -0.02), Vector3(0.045, 0.032, 8.31), _sash_metal)
		for z in AXLES:
			var center: float = side * 0.98
			_floor_panel(center - 0.195, center + 0.195, z - 0.475, z + 0.475,
				CABIN_FLOOR + 0.151, _wheelwell_plate, 0.15)
	for offset in [-DOOR_HALF_WIDTH + 0.025, DOOR_HALF_WIDTH - 0.025]:
		if offset > 0.0:
			_box(Vector3(-1.18, 1.45, FRONT_STEP.z + offset), Vector3(0.038, 1.89, 0.038), _safety)
		_box(Vector3(-0.65, 1.74, FRONT_STEP.z + offset), Vector3(0.039, 1.68, 0.039), _safety)
	_curb_entry_grab()

	_box(Vector3(0, 1.07, 4.29), Vector3(2.11, 0.30, 0.12), _headliner)
	_box(Vector3(0, 1.27, -4.22), Vector3(2.08, 0.32, 0.32), _rubber)
	InteriorDetail.build(self, _floor, _steel, _safety, _rubber, _upholstery, _priority_upholstery, _headliner)


func _floor_panel(left: float, right: float, front: float, rear: float, top: float, material: Material,
		thickness := 0.10) -> void:
	var at := Vector3((left + right) * 0.5, top - thickness * 0.5, (front + rear) * 0.5)
	var dimensions := Vector3(right - left, thickness, rear - front)
	var part := _box(at, dimensions, material)
	var arrays := _box_mesh.surface_get_arrays(0)
	var positions: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var repeat_scale := SurfaceDetail.FLOOR_METRES_PER_REPEAT if material == _floor else \
		Vector2.ONE * SurfaceDetail.DIAMOND_PLATE_METRES_PER_REPEAT
	var uvs := PackedVector2Array()
	for i in positions.size():
		var point := at + dimensions * positions[i]
		var normal := normals[i]
		var uv := Vector2(point.x, point.z)
		if absf(normal.x) > 0.5:
			uv = Vector2(point.z, point.y)
		elif absf(normal.z) > 0.5:
			uv = Vector2(point.x, point.y)
		uvs.append(uv / repeat_scale)
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.regen_normal_maps()
	part.mesh = mesh


func _ribbed_aisle() -> void:
	const AISLE_FRONT := -3.05
	const AISLE_REAR := 3.75
	var pitch := SurfaceDetail.FLOOR_METRES_PER_REPEAT.x / 18.0
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var stations := [Vector2(AISLE_FRONT, 0), Vector2(AISLE_FRONT + 0.07, 1),
		Vector2(AISLE_REAR - 0.07, 1), Vector2(AISLE_REAR, 0)]
	var cross_section := [Vector2(-0.010, 0), Vector2(-0.0075, 0.004),
		Vector2(0.0075, 0.004), Vector2(0.010, 0)]
	for station in range(stations.size() - 1):
		var fore: Vector2 = stations[station]
		var aft: Vector2 = stations[station + 1]
		_floor_strip(surface, Vector2(-AISLE_HALF_WIDTH, 0), Vector2(AISLE_HALF_WIDTH, 0), fore, aft)
		for rib in range(-8, 9):
			var offset := Vector2(float(rib) * pitch, 0)
			for face in range(cross_section.size() - 1):
				_floor_strip(surface, cross_section[face] + offset, cross_section[face + 1] + offset, fore, aft)
	_cabin_surface(surface, _floor)


func _floor_strip(surface: SurfaceTool, a: Vector2, b: Vector2, fore: Vector2, aft: Vector2) -> void:
	var points := PackedVector3Array([Vector3(a.x, CABIN_FLOOR + (0.010 + a.y) * fore.y, fore.x),
		Vector3(b.x, CABIN_FLOOR + (0.010 + b.y) * fore.y, fore.x),
		Vector3(b.x, CABIN_FLOOR + (0.010 + b.y) * aft.y, aft.x),
		Vector3(a.x, CABIN_FLOOR + (0.010 + a.y) * aft.y, aft.x)])
	var uvs := PackedVector2Array()
	for point in points:
		uvs.append(Vector2(point.x, point.z) / SurfaceDetail.FLOOR_METRES_PER_REPEAT)
	surface.add_triangle_fan(points, uvs)


func _build_cabin_ceiling() -> void:
	const FIRST_PANEL := -4.15
	const PANEL_LENGTH := 0.92
	var enamel := SurfaceTool.new()
	enamel.begin(Mesh.PRIMITIVE_TRIANGLES)
	var seams := SurfaceTool.new()
	seams.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hatch := SurfaceTool.new()
	hatch.begin(Mesh.PRIMITIVE_TRIANGLES)
	var seals := SurfaceTool.new()
	seals.begin(Mesh.PRIMITIVE_TRIANGLES)
	for row in 9:
		var start := FIRST_PANEL + float(row) * PANEL_LENGTH
		var end := start + PANEL_LENGTH
		_box(Vector3(0, CABIN_CEILING + 0.033, (start + end) * 0.5),
			Vector3(1.24, 0.066, PANEL_LENGTH - 0.004), _roof_enamel)
		for side: float in [-1.0, 1.0]:
			if row % 2 == 1:
				_ceiling_hatch(enamel, seams, hatch, seals, side, start, end)
			else:
				_ceiling_patch(enamel, side, 0.62, 1.245, start + 0.002, end - 0.002)
			_ceiling_patch(seams, side, 0.622, 1.241, start - 0.005, start + 0.009, -0.005)
			if start > -2.835:
				for station in [0.680, 0.901, 1.185]:
					var height := _ceiling_height(station) - 0.006
					_cabin_rivet(seams, Vector3(side * station, height, start + 0.002),
						Vector3(-side * 0.30, -0.954, 0.0), 0.005)
	for side: float in [-1.0, 1.0]:
		_box(Vector3(side * 0.584, CABIN_CEILING - 0.004, -0.01),
			Vector3(0.034, 0.012, 8.26), _saloon_alloy)
		for z in [-2.70, -0.35, 2.05]:
			_ceiling_diffuser(side, z)
	_cabin_surface(enamel, _roof_enamel)
	_cabin_surface(seams, _saloon_alloy)
	_cabin_surface(hatch, _roof_hatch)
	_cabin_surface(seals, _vent_gasket)


func _ceiling_hatch(enamel: SurfaceTool, frame: SurfaceTool, hatch: SurfaceTool, seals: SurfaceTool,
		side: float, fore: float, aft: float) -> void:
	const OUTER_LEFT := 0.815
	const OUTER_RIGHT := 1.115
	const INSET := 0.019
	var start := fore + 0.207
	var end := aft - 0.207
	_ceiling_patch(enamel, side, 0.62, 1.245, fore + 0.002, start)
	_ceiling_patch(enamel, side, 0.62, 1.245, end, aft - 0.002)
	_ceiling_patch(enamel, side, 0.62, OUTER_LEFT, start, end)
	_ceiling_patch(enamel, side, OUTER_RIGHT, 1.245, start, end)
	_ceiling_patch(frame, side, OUTER_LEFT, OUTER_RIGHT, start, start + INSET, -0.004)
	_ceiling_patch(frame, side, OUTER_LEFT, OUTER_RIGHT, end - INSET, end, -0.004)
	_ceiling_patch(frame, side, OUTER_LEFT, OUTER_LEFT + INSET, start + INSET, end - INSET, -0.004)
	_ceiling_patch(frame, side, OUTER_RIGHT - INSET, OUTER_RIGHT, start + INSET, end - INSET, -0.004)
	_ceiling_patch(hatch, side, OUTER_LEFT, OUTER_RIGHT, start, end, 0.019)
	var inner_left := OUTER_LEFT + INSET
	var inner_right := OUTER_RIGHT - INSET
	_ceiling_patch(seals, side, inner_left, inner_left + 0.008, start + INSET, end - INSET, 0.008)
	_ceiling_patch(seals, side, inner_right - 0.008, inner_right, start + INSET, end - INSET, 0.008)
	for strip in [0.18, 0.34, 0.50, 0.66, 0.82]:
		var blade := lerpf(start, end, strip)
		_ceiling_patch(frame, side, inner_left + 0.008, inner_right - 0.008, blade, blade + 0.011, 0.012)
		_ceiling_patch(seals, side, inner_left + 0.008, inner_right - 0.008, blade + 0.011, blade + 0.015, 0.015)
	for x in [OUTER_LEFT + 0.009, OUTER_RIGHT - 0.009]:
		for z in [start + 0.009, end - 0.009]:
			_cabin_rivet(frame, Vector3(side * x, _ceiling_height(x) - 0.005, z),
				Vector3(-side * 0.30, -0.954, 0), 0.0045)


func _ceiling_patch(surface: SurfaceTool, side: float, left: float, right: float,
		fore: float, aft: float, recess := 0.0) -> void:
	var left_y := _ceiling_height(left) + recess
	var right_y := _ceiling_height(right) + recess
	var corners := PackedVector3Array([Vector3(side * left, left_y, fore), Vector3(side * left, left_y, aft),
		Vector3(side * right, right_y, aft), Vector3(side * right, right_y, fore)])
	if side < 0.0:
		corners.reverse()
	var uvs := PackedVector2Array()
	for point in corners:
		uvs.append(Vector2(point.x / 0.96, point.z / 1.60))
	surface.add_triangle_fan(corners, uvs)


func _ceiling_height(x: float) -> float:
	return lerpf(CABIN_CEILING, 2.79, inverse_lerp(0.62, 1.245, x))


func _ceiling_diffuser(side: float, z: float) -> void:
	var x := side * 0.498
	_box(Vector3(x, CABIN_CEILING - 0.004, z), Vector3(0.088, 0.014, 0.570), _saloon_alloy)
	var lens := SurfaceTool.new()
	lens.begin(Mesh.PRIMITIVE_TRIANGLES)
	for strip in 8:
		var a := float(strip) / 4.0 - 1.0
		var b := float(strip + 1) / 4.0 - 1.0
		var low := Vector2(x + a * 0.034, CABIN_CEILING - 0.022 + a * a * 0.008)
		var high := Vector2(x + b * 0.034, CABIN_CEILING - 0.022 + b * b * 0.008)
		lens.add_triangle_fan(PackedVector3Array([Vector3(low.x, low.y, z - 0.247),
			Vector3(low.x, low.y, z + 0.247), Vector3(high.x, high.y, z + 0.247),
			Vector3(high.x, high.y, z - 0.247)]))
	for cap: float in [-1.0, 1.0]:
		_box(Vector3(x, CABIN_CEILING - 0.013, z + cap * 0.256), Vector3(0.077, 0.024, 0.026), _vent_gasket)
	_cabin_surface(lens, _cabin_light)


func _cabin_rivet(surface: SurfaceTool, at: Vector3, direction: Vector3, radius: float) -> void:
	var fore := Vector3.FORWARD
	var across := direction.cross(fore).normalized()
	var points := PackedVector3Array([at + direction * 0.002])
	var uvs := PackedVector2Array([Vector2(0.5, 0.5)])
	for i in 9:
		var angle := -TAU * float(i) / 8.0
		var radial := Vector2(cos(angle), sin(angle))
		points.append(at + radius * (fore * radial.x + across * radial.y))
		uvs.append(Vector2(0.5, 0.5) + radial * 0.5)
	surface.add_triangle_fan(points, uvs)


func _cabin_surface(surface: SurfaceTool, finish: StandardMaterial3D) -> void:
	surface.generate_normals()
	surface.index()
	if finish.normal_enabled:
		surface.generate_tangents()
	var part := MeshInstance3D.new()
	part.mesh = surface.commit()
	part.material_override = finish
	add_child(part)


func _build_side_glazing(side: float) -> void:
	const PASSENGER_BAYS := 8
	var fore := FRONT_STEP.z + DOOR_HALF_WIDTH + 0.036 if side < 0.0 else -2.836
	var aft := 3.540 if side < 0.0 else 4.112
	var pitch := (aft - fore) / PASSENGER_BAYS
	var channels := SurfaceTool.new()
	channels.begin(Mesh.PRIMITIVE_TRIANGLES)
	_side_window_belts(side, fore, aft)
	for index in PASSENGER_BAYS + 1:
		_side_window_pier(side, fore + index * pitch)
	for index in PASSENGER_BAYS:
		var center := fore + (index + 0.5) * pitch
		_passenger_window(side, center, pitch, channels)
		_saloon_sill(channels, side, center, pitch)
	_cabin_surface(channels, _saloon_alloy)
	if side < 0.0:
		_closed_rear_door(aft)
	else:
		_driver_side_glass(fore)


func _side_window_belts(side: float, fore: float, aft: float) -> void:
	var width := aft - fore
	var center := (fore + aft) * 0.5
	for panel in [Vector2(1.238, 0.100), Vector2(2.600, 0.060)]:
		_box(Vector3(side * 1.258, panel.x, center), Vector3(0.028, panel.y, width), _paint)


func _side_window_pier(side: float, z: float) -> void:
	_box(Vector3(side * 1.260, 1.925, z), Vector3(0.033, 1.38, 0.070), _paint)


func _passenger_window(side: float, z: float, span: float, channels: SurfaceTool) -> void:
	var width := span - 0.067
	_side_glass(Vector3(side * 1.253, 1.925, z), Vector2(width, 1.34), side * PI / 2.0, true)
	for y in [1.400, 1.535, 1.817]:
		_box(Vector3(side * 1.273, y, z), Vector3(0.023, 0.020, width - 0.066), _window_surround)
	var reach := width * 0.5 - 0.022
	var sliding_track := PackedVector2Array([
		Vector2(1.225, 1.791), Vector2(1.202, 1.791), Vector2(1.195, 1.799),
		Vector2(1.195, 1.809), Vector2(1.206, 1.813), Vector2(1.195, 1.817),
		Vector2(1.195, 1.829), Vector2(1.202, 1.837), Vector2(1.225, 1.837),
	])
	_saloon_channel(channels, side, z - reach, z + reach, sliding_track)
	var latch_z := z + width * 0.5 - 0.091
	_box(Vector3(side * 1.203, 1.831, latch_z), Vector3(0.030, 0.053, 0.084), _rubber)
	_box(Vector3(side * 1.184, 1.843, latch_z), Vector3(0.023, 0.021, 0.060), _steel)
	for direction in [-1.0, 1.0]:
		_box(Vector3(side * 1.212, 1.925, z + direction * (width * 0.5 - 0.025)),
			Vector3(0.031, 1.28, 0.030), _saloon_alloy)


func _saloon_sill(surface: SurfaceTool, side: float, z: float, span: float) -> void:
	const ENDS := 0.003
	var reach := span * 0.5 - ENDS
	var lip := PackedVector2Array([
		Vector2(1.193, 1.204), Vector2(1.166, 1.204), Vector2(1.158, 1.210),
		Vector2(1.158, 1.232), Vector2(1.169, 1.244), Vector2(1.215, 1.244),
	])
	_saloon_channel(surface, side, z - reach, z + reach, lip)
	for offset in [-reach + 0.043, reach - 0.043]:
		_cabin_rivet(surface, Vector3(side * 1.157, 1.220, z + offset), Vector3(-side, 0, 0), 0.0045)


func _saloon_channel(surface: SurfaceTool, side: float, fore: float, aft: float, profile: PackedVector2Array) -> void:
	var travel := 0.0
	for station in range(profile.size() - 1):
		var a := profile[station]
		var b := profile[station + 1]
		var next := travel + a.distance_to(b) / 0.10
		var points := PackedVector3Array([Vector3(side * a.x, a.y, fore), Vector3(side * b.x, b.y, fore),
			Vector3(side * b.x, b.y, aft), Vector3(side * a.x, a.y, aft)])
		var uvs := PackedVector2Array([Vector2(fore, travel), Vector2(fore, next),
			Vector2(aft, next), Vector2(aft, travel)])
		if side < 0.0:
			points.reverse()
			uvs.reverse()
		surface.add_triangle_fan(points, uvs)
		travel = next


func _apply_brushed_alloy() -> void:
	var albedo := Image.create_empty(256, 64, false, Image.FORMAT_RGB8)
	var roughness := Image.create_empty(256, 64, false, Image.FORMAT_RGB8)
	var rng := RandomNumberGenerator.new()
	rng.seed = 153092
	for y in albedo.get_height():
		var grain := rng.randf_range(-1.0, 1.0)
		var scratch := float(y) / albedo.get_height()
		for x in albedo.get_width():
			var along := float(x) / albedo.get_width()
			var streak := sin(TAU * (along * 3.0 + scratch * 7.0))
			var oxide := 0.5 + 0.5 * sin(TAU * (along + scratch * 2.0))
			var shade := 0.940 + 0.025 * grain + 0.013 * streak - 0.022 * oxide - rng.randf() * 0.016
			var surface := 0.84 - 0.025 * grain + 0.079 * oxide + rng.randf() * 0.016
			albedo.set_pixel(x, y, Color(shade, shade, shade - 0.005))
			roughness.set_pixel(x, y, Color(surface, surface, surface))
	albedo.generate_mipmaps()
	roughness.generate_mipmaps()
	_saloon_alloy.albedo_texture = ImageTexture.create_from_image(albedo)
	_saloon_alloy.roughness_texture = ImageTexture.create_from_image(roughness)
	_saloon_alloy.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED


func _driver_side_glass(aft: float) -> void:
	const CAB_FORE := -4.170
	const CAB_DIVIDER := -3.622
	_side_window_belts(1.0, CAB_FORE, aft)
	_side_window_pier(1.0, CAB_DIVIDER)
	var quarter_width := CAB_DIVIDER - CAB_FORE - 0.082
	var leaf_width := aft - CAB_DIVIDER - 0.086
	_side_glass(Vector3(1.254, 1.937, (CAB_FORE + CAB_DIVIDER) * 0.5),
		Vector2(quarter_width, 1.27), PI * 0.5, false)
	_side_glass(Vector3(1.254, 1.918, (CAB_DIVIDER + aft) * 0.5),
		Vector2(leaf_width, 1.31), PI * 0.5, false)
	var handle_z := aft - 0.104
	_box(Vector3(1.276, 1.238, handle_z), Vector3(0.018, 0.042, 0.105), _sash_metal)
	_grab_tube(PackedVector3Array([Vector3(1.278, 1.241, handle_z - 0.032),
		Vector3(1.312, 1.243, handle_z - 0.028), Vector3(1.320, 1.246, handle_z + 0.017),
		Vector3(1.315, 1.246, handle_z + 0.050)]), 0.009, _window_surround)
	_driver_door_pull(CAB_DIVIDER + 0.014)
	for edge in [CAB_DIVIDER, aft]:
		_box(Vector3(1.274, 0.900, edge), Vector3(0.006, 0.622, 0.010), _grille_metal)
	for y in [0.875, 1.192]:
		_box(Vector3(1.281, y, CAB_DIVIDER + 0.052),
			Vector3(0.016, 0.040, 0.060), _window_surround)


func _closed_rear_door(fore: float) -> void:
	const AFT := 4.097
	var span := AFT - fore
	var center := (fore + AFT) * 0.5
	_box(Vector3(-1.269, 0.884, center), Vector3(0.021, 0.741, span - 0.027), _paint)
	_side_window_belts(-1.0, fore, AFT)
	_side_window_pier(-1.0, AFT)
	for hinge in [-1.0, 1.0]:
		var z := center + float(hinge) * span * 0.25
		_side_glass(Vector3(-1.266, 1.923, z),
			Vector2(span * 0.5 - 0.039, 1.27), -PI * 0.5, false)
		_box(Vector3(-1.283, 0.782, z), Vector3(0.009, 0.024, span * 0.5 - 0.024), _safety)
	_box(Vector3(-1.282, 1.573, center), Vector3(0.017, 2.053, 0.012), _rubber)
	_box(Vector3(-1.282, 1.216, center), Vector3(0.023, 0.030, 0.088), _window_surround)


func _side_glass(at: Vector3, size: Vector2, yaw: float, has_visor: bool, interior_trim := false) -> void:
	var radius := minf(0.127, size.x * 0.25)
	var outer := _rounded_outline(size, radius)
	var frame_inner := _rounded_outline(size - Vector2(0.033, 0.033), radius - 0.013)
	var inner := _rounded_outline(size - Vector2(0.057, 0.057), radius - 0.023)
	var glass := SurfaceTool.new()
	glass.begin(Mesh.PRIMITIVE_TRIANGLES)
	var frame := SurfaceTool.new()
	frame.begin(Mesh.PRIMITIVE_TRIANGLES)
	var gasket := SurfaceTool.new()
	gasket.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in outer.size():
		var j := (i + 1) % outer.size()
		glass.add_triangle_fan(PackedVector3Array([Vector3.ZERO, Vector3(inner[i].x, inner[i].y, 0),
			Vector3(inner[j].x, inner[j].y, 0)]))
		_window_ring_face(frame, outer[i], outer[j], frame_inner[j], frame_inner[i], 0.014, 0.027)
		_window_ring_face(gasket, frame_inner[i], frame_inner[j], inner[j], inner[i], 0.026, 0.023)
		if interior_trim:
			_window_ring_face(frame, outer[i], outer[j], frame_inner[j], frame_inner[i], -0.018, -0.012, true)
			_window_ring_face(gasket, frame_inner[i], frame_inner[j], inner[j], inner[i], -0.012, -0.004, true)
	var mesh := ArrayMesh.new()
	glass.generate_normals()
	glass.set_material(_window)
	glass.commit(mesh)
	frame.generate_normals()
	frame.set_material(_window_surround)
	frame.commit(mesh)
	gasket.generate_normals()
	gasket.generate_tangents()
	gasket.set_material(_rubber)
	gasket.commit(mesh)
	if has_visor:
		_add_window_visor(mesh, frame_inner, size, interior_trim)
	var pane := MeshInstance3D.new()
	pane.mesh = mesh
	pane.position = at
	pane.rotation.y = yaw
	add_child(pane)


func _window_ring_face(surface: SurfaceTool, a: Vector2, b: Vector2, c: Vector2, d: Vector2,
		exterior: float, interior: float, inward := false) -> void:
	var points := PackedVector3Array([Vector3(a.x, a.y, exterior), Vector3(b.x, b.y, exterior),
		Vector3(c.x, c.y, interior), Vector3(d.x, d.y, interior)])
	var uvs := PackedVector2Array([a, b, c, d])
	if inward:
		points.reverse()
		uvs.reverse()
	surface.add_triangle_fan(points, uvs)


func _add_window_visor(mesh: ArrayMesh, outline: PackedVector2Array, size: Vector2, backed: bool) -> void:
	var visor := SurfaceTool.new()
	visor.begin(Mesh.PRIMITIVE_TRIANGLES)
	var lower := size.y * 0.5 - 0.200
	var half := size.x * 0.5 - 0.027
	var cap := PackedVector3Array([Vector3(-half, lower + 0.017, 0.024)])
	# Rounded-outline stations 6 through 17 trace the upper two corners.
	for index in range(6, 18):
		cap.append(Vector3(outline[index].x, outline[index].y, 0.022))
	cap.append(Vector3(half, lower + 0.017, 0.024))
	cap.append(Vector3(half - 0.031, lower, 0.029))
	cap.append(Vector3(-half + 0.031, lower, 0.029))
	visor.add_triangle_fan(cap)
	if backed:
		var back := PackedVector3Array()
		for point: Vector3 in cap:
			back.append(Vector3(point.x, point.y, -0.014))
		for i in cap.size():
			var j := (i + 1) % cap.size()
			visor.add_triangle_fan(PackedVector3Array([cap[j], cap[i], back[i], back[j]]))
		back.reverse()
		visor.add_triangle_fan(back)
	visor.generate_normals()
	visor.set_material(_window_visor)
	visor.commit(mesh)


func _window_panel(at: Vector3, dimensions: Vector2, yaw: float, parent: Node3D = null) -> void:
	var panel := MeshInstance3D.new()
	panel.mesh = _window_mesh
	panel.position = at
	panel.scale = Vector3(dimensions.x, dimensions.y, 1.0)
	panel.rotation.y = yaw
	panel.material_override = _window
	(self if parent == null else parent).add_child(panel)


func _build_front() -> void:
	# Red squared frames and a silver lower divider preserve the see-through cockpit.
	for x in [-1.105, 0.0, 1.105]:
		_box(Vector3(x, 2.105, -4.488), Vector3(0.104, 1.16, 0.063), _paint)
	for y in [1.534, 2.668]:
		_box(Vector3(0, y, -4.485), Vector3(2.27, 0.116, 0.070), _paint)
	for side: float in [-1.0, 1.0]:
		var x := side * 0.549
		_front_panel(Vector3(x, 2.095, -4.510), Vector2(1.010, 1.067), 0.046, _window)
		for post in [x - 0.499, x + 0.499]:
			_box(Vector3(post, 2.086, -4.511), Vector3(0.027, 1.069, 0.016), _rubber)
		_box(Vector3(x, 1.625, -4.520), Vector3(1.015, 0.036, 0.014), _roof_silver)
		_box(Vector3(x, 1.704, -4.518), Vector3(1.012, 0.030, 0.018), _window_surround)
		for latch_x: float in [x - 0.340, x + 0.340]:
			_box(Vector3(latch_x, 1.691, -4.530), Vector3(0.043, 0.025, 0.017), _sash_metal)
		_front_panel(Vector3(side * 1.005, 1.031, -4.509), Vector2(0.134, 0.235), 0.032, _sash_metal)
		_front_disc(Vector3(side * 1.005, 1.085, -4.517), 0.041, _indicator)
		_front_disc(Vector3(side * 1.005, 0.974, -4.517), 0.034, _lamp)
		_sealed_beam(Vector3(side * 0.946, 0.825, -4.516), 0.101)

	_front_panel(Vector3(0, 1.418, -4.518), Vector2(2.218, 0.18), 0.047, _mutp_belt)
	for side: float in [-1.0, 1.0]:
		for i in range(3):
			_box(Vector3(side * (0.43 + float(i) * 0.174), 1.423, -4.521),
				Vector3(0.092, 0.038, 0.009), _grille_shadow)
	_front_panel(Vector3(0, 0.956, -4.502), Vector2(2.23, 0.785), 0.094, _paint)
	_front_panel(Vector3(0, 0.992, -4.516), Vector2(1.654, 0.655), 0.155, _grille_shadow)
	_radiator_slats()
	_front_disc(Vector3(0, 1.223, -4.518), 0.052, _grille_metal)
	_box(Vector3(0, 0.585, -4.472), Vector3(2.17, 0.175, 0.091), _paint)
	_front_panel(Vector3(0, 0.592, NOSE_LIMIT), Vector2(2.23, 0.206), 0.068, _paint)
	for side: float in [-1.0, 1.0]:
		_box(Vector3(side * 0.714, 0.587, -4.521), Vector3(0.53, 0.038, 0.010), _badge_ivory)
	_front_panel(Vector3(0, 2.911, -4.511), Vector2(2.147, 0.402), 0.167, _roof_silver)
	_front_panel(Vector3(0, 2.914, -4.523), Vector2(1.995, 0.332), 0.135, _destination_sign)


func _front_panel(at: Vector3, size: Vector2, corner: float, material: StandardMaterial3D) -> void:
	var x := size.x * 0.5
	var outline := _rounded_outline(size, corner)
	outline.reverse()
	var points := PackedVector3Array([at])
	var uvs := PackedVector2Array([Vector2(0.5, 0.5)])
	for point: Vector2 in outline:
		var setback := 0.012 * pow(point.x / x, 2.0) * minf(size.x, 1.0) + point.y * 0.010
		points.append(Vector3(at.x + point.x, at.y + point.y, maxf(at.z + setback, NOSE_LIMIT)))
		uvs.append(Vector2(0.5 - point.x / size.x, 0.5 - point.y / size.y))
	points.append(points[1])
	uvs.append(uvs[1])
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	surface.add_triangle_fan(points, uvs)
	surface.generate_normals()
	if material.normal_enabled:
		surface.generate_tangents()
	var part := MeshInstance3D.new()
	part.mesh = surface.commit()
	var finish := material.duplicate() as StandardMaterial3D
	if material != _mutp_belt and material != _destination_sign:
		finish.cull_mode = BaseMaterial3D.CULL_DISABLED
	part.material_override = finish
	add_child(part)


func _front_corner_closures() -> void:
	var pillar := SurfaceTool.new()
	pillar.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side: float in [-1.0, 1.0]:
		var edge := -4.110 if side < 0.0 else -4.159
		_front_corner_section(pillar, side, Vector2(1.136, -4.513), Vector2(1.252, edge), 1.145, 2.710)
		_front_corner_section(pillar, side, Vector2(1.079, -4.524), Vector2(1.244, edge - 0.005), 0.489, 1.173)
		_box(Vector3(side * 1.165, 1.946, -4.438), Vector3(0.023, 1.43, 0.023), _rubber)
	_cabin_surface(pillar, _paint)


func _front_corner_section(surface: SurfaceTool, side: float, fore: Vector2, aft: Vector2,
		low: float, high: float) -> void:
	if side < 0.0:
		_curved_body_corner(surface, Vector2(-aft.x, aft.y), Vector2(-fore.x, fore.y), low, high, 1.261)
	else:
		_curved_body_corner(surface, fore, aft, low, high, 1.261)


func _build_rear() -> void:
	const PANE_CENTER := 0.505
	const PANE_HEIGHT := 1.002
	const PANE_WIDTH := 0.920
	const PANE_Y := 2.115
	var pane_size := Vector2(PANE_WIDTH, PANE_HEIGHT)
	_rear_corner_closures()
	_rear_panel(Vector3(0, 1.070, 4.503), Vector2(2.183, 1.088), 0.067, _paint, 0.003)
	_rear_panel(Vector3(0, 2.651, 4.499), Vector2(2.162, 0.101), 0.026, _paint)
	_box(Vector3(0, PANE_Y, 4.485), Vector3(0.093, 1.08, 0.029), _paint)
	var corners := SurfaceTool.new()
	corners.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side: float in [-1.0, 1.0]:
		var x := side * PANE_CENTER
		_side_glass(Vector3(x, PANE_Y, 4.471), pane_size, 0.0, false)
		_rear_panel(Vector3(side * 1.040, PANE_Y, 4.486), Vector2(0.161, 1.072), 0.015, _paint, 0.006)
		_rear_glass_corners(corners, Vector3(x, PANE_Y, 4.486), pane_size)
		_rear_lamp_cluster(side)
	_cabin_surface(corners, _paint)
	_rear_panel(Vector3(0, 2.810, 4.489), Vector2(2.186, 0.252), 0.044, _roof_silver, 0.012, -0.181)
	_rear_panel(Vector3(0, 2.812, 4.500), Vector2(0.442, 0.167), 0.027, _lamp_trim, 0.009, -0.181)
	_rear_panel(Vector3(0, 2.812, 4.508), Vector2(0.388, 0.127), 0.016, _tail_route, 0.008, -0.181)
	_rear_panel(Vector3(0, 1.499, 4.511), Vector2(2.135, 0.121), 0.021, _badge_ivory, 0.004)
	_rear_panel(Vector3(0, 1.434, 4.517), Vector2(0.420, 0.293), 0.020, _tail_registration)
	_box(Vector3(0, 1.594, 4.508), Vector3(0.149, 0.029, 0.033), _lamp_trim)
	_box(Vector3(0, 0.501, 4.480), Vector3(2.290, 0.107, 0.063), _roof_silver)
	_rear_panel(Vector3(0, 0.513, 4.525), Vector2(2.313, 0.085), 0.028, _roof_silver)
	for side: float in [-1.0, 1.0]:
		_rear_panel(Vector3(side * 1.052, 0.518, 4.523), Vector2(0.088, 0.042), 0.010, _brake)
		_box(Vector3(side * 0.841, 1.628, 4.498), Vector3(0.270, 0.015, 0.018), _sash_metal)
		_box(Vector3(side * 1.060, 0.905, 4.504), Vector3(0.014, 0.639, 0.012), _grille_metal)
	_rear_panel(Vector3(0, 0.823, 4.507), Vector2(1.781, 0.509), 0.031, _grille_metal, 0.007)
	_rear_panel(Vector3(0, 0.823, 4.512), Vector2(1.752, 0.481), 0.029, _paint, 0.007)
	for x: float in [-0.739, 0.739]:
		_box(Vector3(x, 1.046, 4.518), Vector3(0.107, 0.023, 0.014), _sash_metal)
		_box(Vector3(x, 0.646, 4.522), Vector3(0.067, 0.016, 0.019), _grille_metal)


func _rear_panel(at: Vector3, size: Vector2, radius: float, finish: StandardMaterial3D,
		bend := 0.014, slope := 0.0) -> void:
	var outline := _rounded_outline(size, radius)
	var points := PackedVector3Array([at])
	var uvs := PackedVector2Array([Vector2(0.5, 0.5)])
	for point in outline:
		var side := point.x / (size.x * 0.5)
		points.append(at + Vector3(point.x, point.y, -bend * side * side * minf(1.0, size.x) + slope * point.y))
		uvs.append(Vector2(0.5 + point.x / size.x, 0.5 - point.y / size.y))
	points.append(points[1])
	uvs.append(uvs[1])
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	surface.add_triangle_fan(points, uvs)
	_cabin_surface(surface, finish)


func _rear_glass_corners(surface: SurfaceTool, at: Vector3, size: Vector2) -> void:
	var outline := _rounded_outline(size, 0.127)
	var h := size * 0.5
	var squares := [Vector2(-h.x, -h.y), Vector2(-h.x, h.y), Vector2(h.x, h.y), Vector2(h.x, -h.y)]
	for i in squares.size():
		var corner: Vector2 = squares[i]
		var points := PackedVector3Array([at + Vector3(corner.x, corner.y, 0.0)])
		var uvs := PackedVector2Array([Vector2(0.5 + corner.x / size.x, 0.5 - corner.y / size.y)])
		for j in range(5, -1, -1):
			var point := outline[i * 6 + j]
			points.append(at + Vector3(point.x, point.y, 0.0))
			uvs.append(Vector2(0.5 + point.x / size.x, 0.5 - point.y / size.y))
		surface.add_triangle_fan(points, uvs)


func _rear_lamp_cluster(side: float) -> void:
	const CLUSTER_X := 0.878
	const CLUSTER_Y := 1.363
	_rear_panel(Vector3(side * CLUSTER_X, CLUSTER_Y, 4.510), Vector2(0.371, 0.133), 0.018, _sash_metal)
	var finishes := [_brake, _badge_ivory, _indicator]
	var rim := PackedVector2Array([Vector2(0.0, 0.047), Vector2(0.009, 0.046),
		Vector2(0.013, 0.039), Vector2(0.010, 0.037)])
	var lens := PackedVector2Array([Vector2(0.012, 0.037), Vector2(0.016, 0.033),
		Vector2(0.018, 0.021), Vector2(0.018, 0.0)])
	for bulb in finishes.size():
		var lamp := Node3D.new()
		lamp.position = Vector3(side * (CLUSTER_X + (bulb - 1) * 0.110), CLUSTER_Y, 4.506)
		lamp.rotation.y = -PI * 0.5
		add_child(lamp)
		_axial_mesh(lamp, rim, _grille_metal, 0, rim.size() - 1, 24)
		_axial_mesh(lamp, lens, finishes[bulb], 0, lens.size() - 1, 24)


func _driver_door_pull(z: float) -> void:
	for y in [1.780, 2.304]:
		_box(Vector3(1.274, y, z), Vector3(0.027, 0.047, 0.040), _sash_metal)
	_grab_tube(PackedVector3Array([
		Vector3(1.279, 1.780, z), Vector3(1.308, 1.773, z + 0.009),
		Vector3(1.337, 1.785, z + 0.019), Vector3(1.345, 1.812, z + 0.020),
		Vector3(1.341, 1.848, z + 0.017), Vector3(1.334, 2.232, z + 0.006),
		Vector3(1.326, 2.274, z + 0.004), Vector3(1.305, 2.295, z),
		Vector3(1.279, 2.304, z),
	]), 0.010, _window_visor)


func _curb_entry_grab() -> void:
	# The pale curved grab is fastened to the solid jamb ahead of the treads.
	for y in [0.572, 2.246]:
		_box(Vector3(-1.243, y, -4.116), Vector3(0.038, 0.073, 0.037), _sash_metal)
	_grab_tube(PackedVector3Array([
		Vector3(-1.245, 0.572, -4.116), Vector3(-1.261, 0.611, -4.110),
		Vector3(-1.278, 0.679, -4.103), Vector3(-1.284, 0.797, -4.098),
		Vector3(-1.284, 1.993, -4.098), Vector3(-1.283, 2.096, -4.100),
		Vector3(-1.278, 2.166, -4.104), Vector3(-1.263, 2.220, -4.111),
		Vector3(-1.245, 2.246, -4.116),
	]), 0.014, _window_surround)


func _grab_tube(path: PackedVector3Array, radius: float, material: StandardMaterial3D) -> void:
	const SIDES := 12
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var path_axis := (path[-1] - path[0]).normalized()
	var reference := Vector3.UP if absf(path_axis.dot(Vector3.FORWARD)) > 0.55 else Vector3.FORWARD
	var previous := PackedVector3Array()
	for i in path.size():
		var direction := (path[mini(i + 1, path.size() - 1)] - path[maxi(i - 1, 0)]).normalized()
		var horizontal := direction.cross(reference).normalized()
		var vertical := direction.cross(horizontal).normalized()
		var ring := PackedVector3Array()
		for j in SIDES:
			var angle := TAU * float(j) / SIDES
			ring.append(path[i] + radius * (cos(angle) * horizontal + sin(angle) * vertical))
		if i > 0:
			for j in SIDES:
				var next := (j + 1) % SIDES
				surface.add_triangle_fan(PackedVector3Array([previous[j], ring[j], ring[next], previous[next]]))
		previous = ring
	_cabin_surface(surface, material)


func _rear_corner_closures() -> void:
	var panel := SurfaceTool.new()
	panel.begin(Mesh.PRIMITIVE_TRIANGLES)
	_curved_body_corner(panel, Vector2(1.256, 4.093), Vector2(0.974, 4.465), 1.176, 2.697, 1.26)
	_curved_body_corner(panel, Vector2(-0.974, 4.465), Vector2(-1.256, 4.093), 1.176, 2.697, 1.26)
	_cabin_surface(panel, _paint)


func _rounded_outline(size: Vector2, radius: float) -> PackedVector2Array:
	var half := size * 0.5
	var corner := minf(radius, minf(half.x, half.y) - 0.001)
	var x := half.x - corner
	var y := half.y - corner
	var centers := [Vector2(-x, -y), Vector2(-x, y), Vector2(x, y), Vector2(x, -y)]
	var points := PackedVector2Array()
	for i in centers.size():
		for step in 6:
			var angle := (-float(i) - float(step) / 5.0 - 1.0) * PI * 0.5
			points.append(centers[i] + Vector2(cos(angle), sin(angle)) * corner)
	return points


func _front_disc(at: Vector3, radius: float, material: StandardMaterial3D) -> void:
	var lamp := Node3D.new()
	lamp.position = at + Vector3(0.0, 0.0, 0.037)
	lamp.rotation.y = PI * 0.5
	add_child(lamp)
	var bezel := PackedVector2Array([Vector2(0.017, radius + 0.011), Vector2(0.028, radius + 0.009),
		Vector2(0.036, radius + 0.005), Vector2(0.039, radius), Vector2(0.034, radius - 0.004)])
	var lens := PackedVector2Array([Vector2(0.035, radius - 0.003), Vector2(0.041, radius - 0.010),
		Vector2(0.045, radius * 0.72), Vector2(0.047, radius * 0.42), Vector2(0.047, 0)])
	_axial_mesh(lamp, bezel, _steel, 0, bezel.size() - 1, 36)
	_axial_mesh(lamp, lens, material, 0, lens.size() - 1, 36)


func _sealed_beam(at: Vector3, radius: float) -> void:
	var lamp := Node3D.new()
	lamp.position = at + Vector3(0, 0, 0.039)
	lamp.rotation.y = PI * 0.5
	add_child(lamp)
	var pressing := PackedVector2Array([Vector2(0.015, radius + 0.037), Vector2(0.024, radius + 0.027),
		Vector2(0.035, radius + 0.015), Vector2(0.035, radius + 0.004)])
	var steel := PackedVector2Array([Vector2(0.033, radius + 0.010), Vector2(0.040, radius + 0.009),
		Vector2(0.042, radius + 0.002), Vector2(0.038, radius - 0.002)])
	_axial_mesh(lamp, pressing, _paint, 0, pressing.size() - 1, 40)
	_axial_mesh(lamp, steel, _steel, 0, steel.size() - 1, 40)
	_front_panel(at + Vector3(0, 0, -0.006), Vector2.ONE * radius * 2.0, radius, _sealed_glass)


func _radiator_slats() -> void:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var lip := PackedVector2Array([Vector2(-0.010, -4.515), Vector2(-0.009, -4.524),
		Vector2(-0.005, -4.529), Vector2(0.007, -4.529), Vector2(0.009, -4.525),
		Vector2(0.010, -4.516)])
	for i in 13:
		var level := float(i) / 12.0
		var width := lerpf(1.17, 1.61, minf(1.0, level * 1.28))
		var y := 0.724 + level * 0.552
		for column in 18:
			var x1 := width * (float(column) / 18.0 - 0.5)
			var x2 := width * (float(column + 1) / 18.0 - 0.5)
			var edge1 := 0.007 * (2.0 * x1 / width) ** 4
			var edge2 := 0.007 * (2.0 * x2 / width) ** 4
			for j in range(lip.size() - 1):
				var a := lip[j]
				var b := lip[j + 1]
				surface.add_triangle_fan(PackedVector3Array([Vector3(x1, y + a.x, a.y + edge1),
					Vector3(x2, y + a.x, a.y + edge2), Vector3(x2, y + b.x, b.y + edge2),
					Vector3(x1, y + b.x, b.y + edge1)]), PackedVector2Array([
						Vector2(x1, y + a.x), Vector2(x2, y + a.x), Vector2(x2, y + b.x), Vector2(x1, y + b.x)]))
	surface.generate_normals()
	surface.index()
	surface.generate_tangents()
	var trim := MeshInstance3D.new()
	trim.mesh = surface.commit()
	trim.material_override = _paint
	add_child(trim)


func _side_fittings(side: float) -> void:
	for position: float in [-0.86, 1.73]:
		_box(Vector3(side * 1.264, 0.690, position), Vector3(0.007, 0.160, 0.628), _grille_metal)
		_box(Vector3(side * 1.270, 0.690, position), Vector3(0.008, 0.141, 0.606), _paint)
		_box(Vector3(side * 1.278, 0.724, position + 0.188), Vector3(0.014, 0.019, 0.082), _steel)
	var front_marker := -4.143 if side < 0.0 else -3.92
	for position: float in [front_marker, 4.01]:
		_box(Vector3(side * 1.268, 0.692, position), Vector3(0.019, 0.051, 0.123), _lamp_trim)
		_box(Vector3(side * 1.281, 0.692, position), Vector3(0.022, 0.031, 0.100), _indicator)
	var rivets := SurfaceTool.new()
	rivets.begin(Mesh.PRIMITIVE_TRIANGLES)
	for y in [1.123, 2.629]:
		for slot in 38:
			var z := -4.015 + float(slot) * 0.215
			if side < 0.0 and absf(z - FRONT_STEP.z) <= DOOR_HALF_WIDTH + 0.015:
				continue
			var rim := PackedVector3Array([Vector3(side * 1.272, y, z)])
			for i in 9:
				var angle := -side * TAU * float(i) / 8.0
				rim.append(Vector3(side * 1.262, y + cos(angle) * 0.009, z + sin(angle) * 0.009))
			rivets.add_triangle_fan(rim)
	rivets.generate_normals()
	var trim := MeshInstance3D.new()
	trim.mesh = rivets.commit()
	trim.material_override = _steel
	add_child(trim)


func _body_band(low: float, high: float, width: float, material: Material,
		step_open := false, cap := true) -> void:
	var shape := PackedVector2Array([
		Vector2(-width * 0.83, -LENGTH * 0.5), Vector2(width * 0.83, -LENGTH * 0.5),
		Vector2(width, -LENGTH * 0.5 + 0.33), Vector2(width, LENGTH * 0.5 - 0.38),
		Vector2(width * 0.82, LENGTH * 0.5), Vector2(-width * 0.82, LENGTH * 0.5),
		Vector2(-width, LENGTH * 0.5 - 0.38), Vector2(-width, -LENGTH * 0.5 + 0.33)])
	var mesh := SurfaceTool.new()
	mesh.begin(Mesh.PRIMITIVE_TRIANGLES)
	for index in shape.size():
		var a := shape[index]
		var b := shape[(index + 1) % shape.size()]
		if step_open and index in [2, 6]:
			_lower_side_band(mesh, a, b, low, high)
		elif index in [1, 3, 5, 7]:
			_curved_body_corner(mesh, a, b, low, high, width)
		elif index != 4:
			_band_face(mesh, a, b, low, high)
		if not step_open and cap:
			mesh.add_triangle_fan(PackedVector3Array([
				Vector3(0.0, high, 0.0), Vector3(b.x, high, b.y), Vector3(a.x, high, a.y)]),
				PackedVector2Array([Vector2.ZERO, b * 0.5, a * 0.5]))
	mesh.generate_normals()
	mesh.index()
	mesh.generate_tangents()
	var instance := MeshInstance3D.new()
	instance.mesh = mesh.commit()
	# The band geometry also shows its undersides when viewed from the curb.
	var two_sided := material.duplicate() as StandardMaterial3D
	two_sided.cull_mode = BaseMaterial3D.CULL_DISABLED
	instance.material_override = two_sided
	add_child(instance)


func _band_face(mesh: SurfaceTool, a: Vector2, b: Vector2, low: float, high: float) -> void:
	_skin_face(mesh, PackedVector3Array([
		Vector3(a.x, low, a.y), Vector3(a.x, high, a.y),
		Vector3(b.x, high, b.y), Vector3(b.x, low, b.y)]))


func _curved_body_corner(mesh: SurfaceTool, a: Vector2, b: Vector2, low: float, high: float, width: float) -> void:
	var previous := a
	for i in range(1, 11):
		var t := float(i) / 10.0
		var point := a.lerp(b, t)
		point.x = signf(point.x) * minf(width, absf(point.x) + sin(t * PI) * 0.045)
		_band_face(mesh, previous, point, low, high)
		previous = point


func _skin_face(mesh: SurfaceTool, points: PackedVector3Array) -> void:
	points.reverse()
	var uvs := PackedVector2Array()
	var horizontal := points[3] - points[0]
	var use_z := absf(horizontal.z) >= absf(horizontal.x)
	for point in points:
		uvs.append(Vector2((point.z if use_z else point.x) * 0.5, point.y))
	mesh.add_triangle_fan(points, uvs)


func _lower_side_band(mesh: SurfaceTool, a: Vector2, b: Vector2, low: float, high: float) -> void:
	var openings := AXLES.duplicate()
	if a.x < 0.0:
		openings.push_front(FRONT_STEP.z)
		openings.reverse()
	var direction := signf(b.y - a.y)
	var arch_half := sqrt(WHEEL_ARCH_RADIUS * WHEEL_ARCH_RADIUS - (low - WHEEL_RADIUS) ** 2)
	var cursor := a
	for z: float in openings:
		var door := is_equal_approx(z, FRONT_STEP.z)
		var half := DOOR_HALF_WIDTH if door else arch_half
		var start := z - direction * half
		var finish := z + direction * half
		_band_face(mesh, cursor, Vector2(a.x, start), low, high)
		if not door:
			var current := Vector3(a.x, low, start)
			for segment in range(1, 33):
				var edge := lerpf(start, finish, float(segment) / 32.0)
				var rise := WHEEL_RADIUS + sqrt(maxf(0.0, WHEEL_ARCH_RADIUS * WHEEL_ARCH_RADIUS - (edge - z) ** 2))
				var next := Vector3(a.x, rise, edge)
				_skin_face(mesh, PackedVector3Array([current, Vector3(a.x, high, current.z),
					Vector3(a.x, high, edge), next]))
				current = next
		cursor = Vector2(a.x, finish)
	_band_face(mesh, cursor, b, low, high)


func _wheel(center: Vector3, side: float) -> void:
	var assembly := Node3D.new()
	assembly.name = "Wheel%s%s" % ["Front" if center.z < 0.0 else "Rear", "Left" if side < 0.0 else "Right"]
	assembly.position = center
	add_child(assembly)
	var tire := PackedVector2Array([
		Vector2(-0.154, 0.268), Vector2(-0.160, 0.30), Vector2(-0.158, 0.355),
		Vector2(-0.148, 0.414), Vector2(-0.129, 0.451), Vector2(-0.102, 0.464),
		Vector2(-0.079, WHEEL_RADIUS), Vector2(-0.039, 0.467), Vector2(0, WHEEL_RADIUS),
		Vector2(0.039, 0.467), Vector2(0.079, WHEEL_RADIUS), Vector2(0.102, 0.464),
		Vector2(0.129, 0.451), Vector2(0.148, 0.414), Vector2(0.158, 0.355),
		Vector2(0.160, 0.30), Vector2(0.154, 0.268),
	])
	_axial_mesh(assembly, tire, _tire_sidewall, 0, 5, WHEEL_SEGMENTS)
	_axial_mesh(assembly, tire, _tire_tread, 5, 11, WHEEL_SEGMENTS, true)
	_axial_mesh(assembly, tire, _tire_sidewall, 11, 16, WHEEL_SEGMENTS)
	var rim := PackedVector2Array([
		Vector2(0.141, 0.274), Vector2(0.171, 0.270), Vector2(0.181, 0.256),
		Vector2(0.171, 0.241), Vector2(0.150, 0.220), Vector2(0.148, 0.184),
		Vector2(0.160, 0.155), Vector2(0.174, 0.130), Vector2(0.177, 0.097),
		Vector2(0.194, 0.084), Vector2(0.204, 0.067), Vector2(0.206, 0.046),
		Vector2(0.206, 0.0),
	])
	if side < 0.0:
		rim.reverse()
		for i in rim.size():
			rim[i].x *= -1.0
	_axial_mesh(assembly, rim, _wheel_hub, 0, rim.size() - 1, 72)
	for i in 8:
		var angle := TAU * float(i) / 8.0
		var lug := CylinderMesh.new()
		lug.top_radius = 0.016
		lug.bottom_radius = 0.020
		lug.height = 0.023
		lug.radial_segments = 6
		lug.rings = 0
		var instance := MeshInstance3D.new()
		instance.mesh = lug
		instance.material_override = _steel
		instance.position = Vector3(side * 0.178, cos(angle) * 0.111, sin(angle) * 0.111)
		instance.rotation.z = -side * PI * 0.5
		assembly.add_child(instance)


func _wheelhouse_liner(side: float, axle: float) -> void:
	const OUTER_RADIUS := 0.543
	const INNER_RADIUS := 0.557
	const LIP_RADIUS := 0.518
	const LOW := 0.53
	var fan := SurfaceTool.new()
	fan.begin(Mesh.PRIMITIVE_TRIANGLES)
	var limit := acos((LOW - WHEEL_RADIUS) / OUTER_RADIUS)
	var last_outer := Vector3.ZERO
	var last_inner := Vector3.ZERO
	var last_back := Vector3.ZERO
	var last_lip := Vector3.ZERO
	for i in 29:
		var angle := lerpf(-limit, limit, float(i) / 28.0)
		var radial := Vector2(cos(angle), sin(angle))
		var outer := Vector3(side * 1.256, WHEEL_RADIUS + radial.x * OUTER_RADIUS, axle + radial.y * OUTER_RADIUS)
		var inner := Vector3(side * 0.763, WHEEL_RADIUS + radial.x * INNER_RADIUS, axle + radial.y * INNER_RADIUS)
		var lip := Vector3(side * 1.250, WHEEL_RADIUS + radial.x * LIP_RADIUS, axle + radial.y * LIP_RADIUS)
		var back_x := lerpf(0.689, 0.763, smoothstep(0.75, 0.95, inner.y))
		var back := Vector3(side * back_x, inner.y, inner.z)
		if i > 0:
			fan.add_triangle_fan(PackedVector3Array([last_outer, last_lip, lip, outer]))
			fan.add_triangle_fan(PackedVector3Array([last_outer, outer, inner, last_inner]))
			if not back.is_equal_approx(inner):
				fan.add_triangle_fan(PackedVector3Array([last_inner, inner, back]))
			if not last_back.is_equal_approx(last_inner):
				fan.add_triangle_fan(PackedVector3Array([last_inner, back, last_back]))
			fan.add_triangle_fan(PackedVector3Array([Vector3(side * 0.689, LOW, axle), last_back, back]))
		last_outer = outer
		last_inner = inner
		last_back = back
		last_lip = lip
	_cabin_surface(fan, _wheelhouse)


func _axial_mesh(parent: Node3D, profile: PackedVector2Array, material: StandardMaterial3D,
		first: int, finish: int, sectors: int, tread := false) -> MeshInstance3D:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for span in range(first, finish):
		for i in sectors:
			if profile[span + 1].y > 0.0001:
				_axial_vertex(surface, profile, span, i, sectors, tread)
				_axial_vertex(surface, profile, span + 1, i, sectors, tread)
				_axial_vertex(surface, profile, span + 1, i + 1, sectors, tread)
			if profile[span].y > 0.0001:
				_axial_vertex(surface, profile, span, i, sectors, tread)
				_axial_vertex(surface, profile, span + 1, i + 1, sectors, tread)
				_axial_vertex(surface, profile, span, i + 1, sectors, tread)
	surface.index()
	if material.normal_enabled:
		surface.generate_tangents()
	var instance := MeshInstance3D.new()
	instance.mesh = surface.commit()
	instance.material_override = material
	parent.add_child(instance)
	return instance


func _axial_vertex(surface: SurfaceTool, profile: PackedVector2Array,
		ring: int, step: int, sectors: int, tread: bool) -> void:
	var point := profile[ring]
	var tangent := (profile[mini(profile.size() - 1, ring + 1)] - profile[maxi(0, ring - 1)]).normalized()
	var radial := Vector2(cos(TAU * float(step) / sectors), sin(TAU * float(step) / sectors))
	var radius := point.y
	if tread and ring in [6, 7, 9, 10] and (step + (2 if ring > 8 else 0)) % 8 in [0, 1]:
		radius -= 0.004
	surface.set_normal(Vector3(-tangent.y, radial.x * tangent.x, radial.y * tangent.x))
	surface.set_uv(Vector2(float(step) / sectors, (point.x + 0.16) / 0.32))
	surface.add_vertex(Vector3(point.x, radial.x * radius, radial.y * radius))


func _box(at: Vector3, dimensions: Vector3, material: Material, parent: Node3D = null) -> MeshInstance3D:
	var part := MeshInstance3D.new()
	part.mesh = _box_mesh
	part.position = at
	part.scale = dimensions
	part.material_override = material
	(self if parent == null else parent).add_child(part)
	return part


func _material(hex: String, roughness := 0.72, metallic := 0.0) -> StandardMaterial3D:
	var surface := StandardMaterial3D.new()
	surface.albedo_color = Color(hex)
	surface.roughness = roughness
	surface.metallic = metallic
	return surface


func _window_material() -> StandardMaterial3D:
	var surface := _material("a3b2b538", 0.15, 0.04)
	surface.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	surface.cull_mode = BaseMaterial3D.CULL_DISABLED
	return surface


func _light_material() -> StandardMaterial3D:
	var surface := _material("e3e8df", 0.42)
	surface.emission_enabled = true
	surface.emission = Color("e4e8e0")
	surface.emission_energy_multiplier = 0.29
	return surface
