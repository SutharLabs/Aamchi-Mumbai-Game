extends RefCounted
## Original wagon-shaped Tour H3 taxi body. Local +X is the driver side and -Z is forward.

const Body := preload("res://vehicle/vehicle_body_mesh.gd")
const Wiper := preload("res://vehicle/vehicle_wiper_mesh.gd")
const SurfaceDetail := preload("res://world/arrival_bus_surface_detail.gd")
const WINDSCREEN_LOW := Vector3(0.716, 0.446, -0.966)
const WINDSCREEN_HIGH := Vector3(0.620, 1.057, -0.442)
const HATCH_LOW := Vector3(0.705, 0.462, 1.746)
const HATCH_HIGH := Vector3(0.618, 1.043, 1.535)
const FRONT_TRACK := 0.715
const REAR_TRACK := 0.720
const TYRE_RADIUS := 0.289
const TYRE_WIDTH := 0.155
const TYRE_CENTRE_HEIGHT := -0.211
const SHELL_HALF_LENGTH := 1.8275
const BODY_STATIONS := [
	-SHELL_HALF_LENGTH, -1.810, -1.781, -1.741, -1.685, -1.604, -1.560, -1.543, -1.525,
	-1.470, -1.405, -1.323, -1.215, -1.106, -1.025, -0.961, -0.910, -0.888, -0.872,
	-0.805, -0.708, -0.552, -0.324, -0.044, 0.23, 0.51, 0.70, 0.815, 0.868,
	0.884, 0.904, 0.956, 1.023, 1.108, 1.215, 1.320, 1.401, 1.467, 1.522, 1.542,
	1.558, 1.624, 1.686, 1.741, 1.784, 1.812, SHELL_HALF_LENGTH,
]

var _host: Node3D
var _body_paint: StandardMaterial3D
var _roof_paint: StandardMaterial3D
var _glass: StandardMaterial3D
var _rubber := material("181b1b", 0.79)
var _vinyl := material("222626", 0.78)
var _steel := material("818789", 0.41, 0.61)
var _chrome := material("bbc2c4", 0.23, 0.81)
var _paper_yellow := material("e5ae28", 0.56)
var _lamp_clear := material("d7e1e4", 0.17, 0.18)
var _smoke_lens := material("acb8bc", 0.25, 0.21)
var _lamp_red := material("861b23", 0.32, 0.13)
var _high_stop: StandardMaterial3D
var _bumper_reflector: StandardMaterial3D
var _amber := material("b86922", 0.37, 0.12)
var _lamp_reflector := material("c7cbd0", 0.29, 0.45)
var _lamp_return := material("b32c34", 0.26, 0.16)
var _black_paint := material("2d3132", 0.47, 0.03)
var _edge_seal := material("313438", 0.56)
var _front_skin := PackedVector3Array()
var _side_skin := PackedVector3Array()
var _label_ink := material("171a19", 0.67)


func _init(host: Node3D, body_paint: StandardMaterial3D, roof_paint: StandardMaterial3D,
		glass: StandardMaterial3D) -> void:
	_host = host
	_body_paint = body_paint
	_roof_paint = roof_paint
	_glass = glass
	_glass.cull_mode = BaseMaterial3D.CULL_DISABLED
	_glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_glass.albedo_color = Color(0.48, 0.61, 0.62, 0.16)
	_glass.roughness = 0.13
	SurfaceDetail.apply(_body_paint, SurfaceDetail.Kind.PAINT)
	_rubber.cull_mode = BaseMaterial3D.CULL_DISABLED
	_steel.cull_mode = BaseMaterial3D.CULL_DISABLED
	_lamp_red.cull_mode = BaseMaterial3D.CULL_DISABLED
	_lamp_red.emission_enabled = true
	_lamp_red.emission = Color("b82524")
	_lamp_red.emission_energy_multiplier = 0.18
	_high_stop = _lamp_red.duplicate() as StandardMaterial3D
	_high_stop.emission_energy_multiplier = 0.0
	_bumper_reflector = _lamp_red.duplicate() as StandardMaterial3D
	_bumper_reflector.emission_enabled = false
	_lamp_red.resource_name = "Hatchback_TailStop"
	_high_stop.resource_name = "Hatchback_HighStop"
	_bumper_reflector.resource_name = "Hatchback_BumperReflector"
	_lamp_clear.cull_mode = BaseMaterial3D.CULL_DISABLED
	_lamp_clear.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_lamp_clear.albedo_color.a = 0.35
	_edge_seal.cull_mode = BaseMaterial3D.CULL_DISABLED
	_smoke_lens.cull_mode = BaseMaterial3D.CULL_DISABLED
	_amber.cull_mode = BaseMaterial3D.CULL_DISABLED
	_lamp_reflector.cull_mode = BaseMaterial3D.CULL_DISABLED


static func material(hex: String, roughness: float, metal := 0.0) -> StandardMaterial3D:
	var result := StandardMaterial3D.new()
	result.albedo_color = Color(hex)
	result.roughness = roughness
	result.metallic = metal
	return result


static func shell_ring(z: float, wheel_offset: float) -> PackedVector3Array:
	var end := smoothstep(1.48, SHELL_HALF_LENGTH, absf(z))
	var width := lerpf(0.810, 0.664, end)
	var sill := lerpf(-0.301, -0.236, end)
	var arch := sqrt(maxf(0.0, 0.327 * 0.327 - wheel_offset * wheel_offset))
	var bottom := lerpf(sill, maxf(sill, TYRE_CENTRE_HEIGHT + arch), 1.0 - smoothstep(0.306, 0.333, wheel_offset))
	var shoulder := lerpf(0.424, 0.328 if z < 0.0 else 0.385, end)
	var fender := 1.0 - smoothstep(0.215, 0.47, wheel_offset)
	var crown := 0.019 if z < 0.0 else 0.032
	var door_press := smoothstep(-0.89, -0.54, z) * (1.0 - smoothstep(0.69, 1.06, z))
	var rim := PackedVector3Array([
		Vector3(width - 0.059, bottom, z),
		Vector3(width - 0.029, bottom + 0.014, z),
		Vector3(width - 0.017 - 0.034 * door_press, lerpf(bottom, shoulder, 0.20), z),
		Vector3(width - 0.020 - 0.047 * door_press, lerpf(bottom, shoulder, 0.35), z),
		Vector3(width - 0.008 - 0.021 * door_press, lerpf(bottom, shoulder, 0.56), z),
		Vector3(width - 0.008 + fender * 0.008, lerpf(bottom, shoulder, 0.77), z),
		Vector3(width - 0.011, shoulder - 0.046, z),
		Vector3(width - 0.028, shoulder - 0.012, z),
		Vector3(width * 0.84, shoulder + 0.017, z),
		Vector3(width * 0.49, shoulder + crown, z),
	])
	if z <= -SHELL_HALF_LENGTH + 0.001:
		for i in rim.size():
			rim[i].z += 0.036 * smoothstep(-0.155, 0.096, rim[i].y)
	var ring := PackedVector3Array()
	for point in rim:
		ring.append(point * Vector3(-1, 1, 1))
	for i in range(rim.size() - 1, -1, -1):
		ring.append(rim[i])
	return ring


static func shell_mesh(rings: Array[PackedVector3Array]) -> ArrayMesh:
	# The upper bonnet skin ends at the scuttle. It leaves a real cabin behind the glass.
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for section in range(rings.size() - 1):
		var start := rings[section]
		var next := rings[section + 1]
		var at := (start[0].z + next[0].z) * 0.5
		for point in start.size():
			if at > -0.965 and at < 1.729 and point >= 7 and point <= 11:
				continue
			var j := (point + 1) % start.size()
			for v: Vector3 in [start[point], start[j], next[j], start[point], next[j], next[point]]:
				surface.set_uv(Vector2(v.z * 0.48 + v.x * 0.26, v.y * 0.91))
				surface.add_vertex(v)
	for end in [0, rings.size() - 1]:
		var cap := rings[end].duplicate()
		if end > 0:
			_rear_cap(surface, cap)
			continue
		if end == 0:
			cap.reverse()
		for point in range(1, cap.size() - 1):
			for v: Vector3 in [cap[0], cap[point], cap[point + 1]]:
				surface.set_uv(Vector2(0.5 + v.x * 0.62, 0.5 + v.y))
				surface.add_vertex(v)
	surface.generate_normals()
	surface.index()
	return surface.commit()


static func _rear_cap(surface: SurfaceTool, cap: PackedVector3Array) -> void:
	var edge := PackedVector2Array()
	for v in cap:
		edge.append(Vector2(v.x, v.y))
	var mouth := PackedVector2Array([
		Vector2(-0.282, 0.259), Vector2(-0.247, 0.296), Vector2(0.247, 0.296),
		Vector2(0.282, 0.259), Vector2(0.249, 0.118), Vector2(0.190, 0.086),
		Vector2(-0.190, 0.086), Vector2(-0.249, 0.118),
	])
	var inset := PackedVector2Array()
	var center := Vector2(0, 0.19)
	for point in mouth:
		inset.append(center.lerp(point, 0.84))
	var angles: Array[float] = []
	for loop in [edge, mouth, inset]:
		for vertex: Vector2 in loop:
			var angle := (vertex - center).angle()
			if not angles.any(func(other: float) -> bool: return absf(other - angle) < 0.0001):
				angles.append(angle)
	angles.sort()
	angles.reverse()
	for i in angles.size():
		var a := Vector2.from_angle(angles[i])
		var b := Vector2.from_angle(angles[(i + 1) % angles.size()])
		var outer_a := _cap_point(edge, center, a, SHELL_HALF_LENGTH)
		var outer_b := _cap_point(edge, center, b, SHELL_HALF_LENGTH)
		var lip_a := _cap_point(mouth, center, a, SHELL_HALF_LENGTH)
		var lip_b := _cap_point(mouth, center, b, SHELL_HALF_LENGTH)
		var inner_a := _cap_point(inset, center, a, SHELL_HALF_LENGTH - 0.024)
		var inner_b := _cap_point(inset, center, b, SHELL_HALF_LENGTH - 0.024)
		var pocket_center := Vector3(center.x, center.y, SHELL_HALF_LENGTH - 0.024)
		var zones := [
			[outer_a, outer_b, lip_b, outer_a, lip_b, lip_a],
			[lip_a, lip_b, inner_b, lip_a, inner_b, inner_a],
			[inner_a, inner_b, pocket_center],
		]
		for zone in zones.size():
			for v: Vector3 in zones[zone]:
				surface.set_smooth_group(zone + 1)
				surface.set_uv(Vector2(0.5 + v.x * 0.62, 0.5 + v.y))
				surface.add_vertex(v)


static func _cap_point(edge: PackedVector2Array, center: Vector2, ray: Vector2, z: float) -> Vector3:
	for index in edge.size():
		var a := edge[index] - center
		var span := edge[(index + 1) % edge.size()] - edge[index]
		var d := ray.cross(span)
		if absf(d) < 0.000001:
			continue
		var hit := a.cross(span) / d
		var along := a.cross(ray) / d
		if hit > 0.0 and along >= -0.0001 and along <= 1.0001:
			var point := center + ray * hit
			return Vector3(point.x, point.y, z)
	return Vector3(center.x, center.y, z)


func make_greenhouse() -> void:
	var windscreen := _end_glass(WINDSCREEN_LOW, WINDSCREEN_HIGH, -0.027)
	var hatch := _end_glass(HATCH_LOW, HATCH_HIGH, 0.019)
	_window("CurvedFrontGlass", windscreen, Vector3.FORWARD)
	_window("HatchGlass", hatch, Vector3.BACK)
	_close_rear_glass_base(hatch)
	var roofs: Array[PackedVector3Array] = []
	for station: Vector4 in [
		Vector4(-0.481, 0.616, 1.055, 1.096), Vector4(-0.437, 0.642, 1.058, 1.116),
		Vector4(-0.33, 0.661, 1.059, 1.149), Vector4(-0.12, 0.669, 1.061, 1.167),
		Vector4(0.20, 0.670, 1.059, 1.175), Vector4(0.47, 0.671, 1.052, 1.169),
		Vector4(0.79, 0.667, 1.048, 1.164), Vector4(1.14, 0.665, 1.041, 1.152),
		Vector4(1.35, 0.656, 1.032, 1.132), Vector4(1.487, 0.642, 1.030, 1.087),
		Vector4(1.554, 0.625, 1.041, 1.096),
	]:
		roofs.append(_roof_section(station))
	Body.loft(_host, "PressedTallRoof", roofs, _roof_paint)
	for side: float in [-1.0, 1.0]:
		var mirror := Vector3(side, 1, 1)
		var glass_out := Vector3(side, 0, 0)
		var front_bottom := Vector3(0.743, 0.452, -0.873)
		var front_top := Vector3(0.620, 1.031, -0.428)
		var b_top := Vector3(0.650, 1.037, 0.302)
		var b_low := Vector3(0.766, 0.459, 0.331)
		var c_top := Vector3(0.644, 1.024, 1.176)
		var c_low := Vector3(0.765, 0.470, 1.209)
		var tail_top := Vector3(0.624, 1.015, 1.472)
		var tail_low := Vector3(0.739, 0.473, 1.650)
		_window("FrontDoorGlass", _mirrored([front_bottom, front_top, b_top, b_low], mirror), glass_out)
		_window("RearDoorGlass", _mirrored([b_low + Vector3(0, 0, 0.064), b_top + Vector3(0, 0, 0.061),
			c_top, c_low], mirror), glass_out)
		var quarter := _rounded_outline(_mirrored([c_low + Vector3(0, 0, 0.007), c_top + Vector3(0, 0, 0.009),
			tail_top, tail_low, HATCH_LOW], mirror), 0.10)
		Body.faces(_host, "BlackRearQuarterGarnish", [_facing(quarter, glass_out)], _vinyl)
		_build_front_and_center_pillars(side)
		_body_pillar("CPillar", (c_low + Vector3(0, 0, 0.027)) * mirror, (c_top + Vector3(0, 0, 0.031)) * mirror, 0.044, _vinyl)
		_body_pillar("HatchCornerPillar", HATCH_LOW * mirror, HATCH_HIGH * mirror, 0.054, _vinyl)
		_box("FrontScuttleShoulder", Vector3(side * 0.715, 0.424, -0.93), Vector3(0.139, 0.105, 0.11), _body_paint)
		_polyline("SideRoofGutter", _mirrored([front_top, b_top, c_top, tail_top], mirror), 0.0085, _rubber)
		_polyline("WindowWeatherstrip", _mirrored([front_bottom, b_low, c_low, tail_low], mirror), 0.010, _rubber)
		_polyline("PaintedWindowSill", _mirrored([
			front_bottom - Vector3(0, 0.031, 0), b_low - Vector3(0, 0.029, 0), c_low - Vector3(0, 0.029, 0), tail_low - Vector3(0, 0.031, 0),
		], mirror), 0.020, _body_paint)
	_build_wipers()
	_box("RoofAntennaGasket", Vector3(0, 1.166, -0.142), Vector3(0.045, 0.022, 0.052), _rubber)
	_bar("RadioAerial", Vector3(0, 1.176, -0.143), Vector3(0, 1.340, -0.047), 0.004, _rubber)


func _build_front_and_center_pillars(side: float) -> void:
	# Section coordinates run from the scuttle or belt to the pressed roof flange.
	var front_stations: Array[Vector4] = [
		Vector4(0.414, 0.752, -0.982, -0.852),
		Vector4(0.476, 0.745, -0.955, -0.844),
		Vector4(0.655, 0.704, -0.802, -0.674),
		Vector4(0.884, 0.658, -0.606, -0.506),
		Vector4(1.044, 0.632, -0.465, -0.386),
		Vector4(1.079, 0.630, -0.447, -0.379),
	]
	var center_stations: Array[Vector4] = [
		Vector4(0.424, 0.778, 0.319, 0.400),
		Vector4(0.477, 0.778, 0.323, 0.398),
		Vector4(0.718, 0.726, 0.311, 0.388),
		Vector4(1.026, 0.665, 0.296, 0.369),
		Vector4(1.063, 0.665, 0.294, 0.366),
	]
	_pillar_loft("PressedWindscreenAPillar", front_stations, side, 0.047, _roof_paint)
	_pillar_loft("FlatBlackBPillarSash", center_stations, side, 0.040, _vinyl)
	var joint := PackedVector3Array()
	for station: Vector4 in center_stations:
		joint.append(Vector3(side * (station.y + 0.0005), station.x, lerpf(station.z, station.w, 0.47)))
	_polyline("BPillarDoorFrameShutline", joint, 0.0029, _rubber)


func _pillar_loft(label: String, stations: Array[Vector4], side: float, thickness: float, finish: Material) -> void:
	var rings: Array[PackedVector3Array] = []
	const BEVEL := 0.006
	for station: Vector4 in stations:
		var y := station.x
		var outer := station.y
		var inner := outer - thickness
		var front := station.z
		var rear := station.w
		var ring := _mirrored([
			Vector3(inner + BEVEL, y, rear), Vector3(inner, y, rear - BEVEL),
			Vector3(inner, y, front + BEVEL), Vector3(inner + BEVEL, y, front),
			Vector3(outer - BEVEL, y, front), Vector3(outer, y, front + BEVEL),
			Vector3(outer, y, rear - BEVEL), Vector3(outer - BEVEL, y, rear),
		], Vector3(side, 1, 1))
		if side < 0.0:
			ring.reverse()
		rings.append(ring)
	Body.loft(_host, label, rings, finish)


func _close_rear_glass_base(hatch: PackedVector3Array) -> void:
	var base: Array[PackedVector3Array] = []
	for i in 2:
		var a := hatch[i] + Vector3(0, 0.003, 0.001)
		var b := hatch[i + 1] + Vector3(0, 0.003, 0.001)
		var lower_a := Vector3(a.x * 0.90, 0.384, 1.819)
		var lower_b := Vector3(b.x * 0.90, 0.384, 1.819)
		base.append(_facing(PackedVector3Array([a, b, lower_b, lower_a]), Vector3.BACK))
	Body.faces(_host, "PressedLowerGlassHatchApron", base, _body_paint)


func _end_glass(low: Vector3, high: Vector3, bow: float) -> PackedVector3Array:
	return PackedVector3Array([
		-low * Vector3(1, -1, -1), Vector3(0, low.y - 0.011, low.z + bow),
		low, high, Vector3(0, high.y + 0.016, high.z + bow * 0.70), -high * Vector3(1, -1, -1),
	])


func _roof_section(station: Vector4) -> PackedVector3Array:
	var z := station.x
	var x := station.y
	var base := station.z
	var height := station.w
	return PackedVector3Array([
		Vector3(-x, base, z), Vector3(-x * 0.965, lerpf(base, height, 0.47), z),
		Vector3(-x * 0.89, lerpf(base, height, 0.82), z), Vector3(-x * 0.69, height - 0.012, z),
		Vector3(-x * 0.36, height - 0.004, z), Vector3(0, height, z),
		Vector3(x * 0.36, height - 0.004, z), Vector3(x * 0.69, height - 0.012, z),
		Vector3(x * 0.89, lerpf(base, height, 0.82), z), Vector3(x * 0.965, lerpf(base, height, 0.47), z),
		Vector3(x, base, z),
	])


func _window(label: String, boundary: PackedVector3Array, outward: Vector3) -> void:
	var center := _mean(boundary)
	var rounding := _rounded_outline(boundary, 0.115)
	var moulding := PackedVector3Array()
	for point: Vector3 in rounding:
		moulding.append(point + outward * 0.004)
	_polyline(label + "Moulding", moulding, 0.0072, _rubber, true)
	var panes: Array[PackedVector3Array] = []
	for i in rounding.size():
		var j := (i + 1) % rounding.size()
		panes.append(_facing(PackedVector3Array([center, rounding[i], rounding[j]]), outward))
	Body.faces(_host, label, panes, _glass)


func _build_wipers() -> void:
	var glass_up := ((WINDSCREEN_HIGH - WINDSCREEN_LOW) * Vector3(0, 1, 1)).normalized()
	# Both front arms park toward the passenger side, with the driver's longer blade.
	Wiper.install(_host, "HatchbackWiperFrontLeft", Vector3(-0.032, 0.444, -1.006),
		glass_up, 171.0, -78.0, 0.362, 0.440, 5.0, _vinyl, _rubber, 0.010)
	Wiper.install(_host, "HatchbackWiperFrontRight", Vector3(0.571, 0.447, -0.993),
		glass_up, 169.0, -82.0, 0.375, 0.550, 6.0, _vinyl, _rubber, 0.003)


func build_door_hardware(side: float) -> void:
	for seam: Array in [
		[Vector3(0.793, 0.426, -0.878), Vector3(0.809, 0.350, -0.835), Vector3(0.793, -0.163, -0.790)],
		[Vector3(0.791, 0.430, 0.354), Vector3(0.817, 0.290, 0.359), Vector3(0.804, -0.235, 0.375)],
		[Vector3(0.792, 0.432, 1.237), Vector3(0.813, 0.245, 1.234), Vector3(0.797, 0.133, 1.159),
			Vector3(0.788, 0.035, 1.040), Vector3(0.792, -0.217, 0.886)],
	]:
		_fit_shutline(PackedVector3Array(seam), side)
	_fit_shutline(PackedVector3Array([
		Vector3(0.792, -0.221, -0.789), Vector3(0.804, -0.227, -0.33),
		Vector3(0.804, -0.225, 0.34), Vector3(0.796, -0.218, 0.880),
	]), side)
	for z: float in [0.105, 1.059]:
		var at := _skin_side(Vector3(0.806, 0.281, z), side, 0.004)
		_rounded("DoorHandleRecess", at, Vector3(0.012, 0.040, 0.136), 0.006, _rubber)
		_rounded("MouldedDoorPull", at + Vector3(side * 0.012, 0.008, -0.002),
			Vector3(0.029, 0.023, 0.111), 0.009, _black_paint)
		_rounded("FixedDoorPullEnd", at + Vector3(side * 0.011, 0.008, 0.055),
			Vector3(0.023, 0.025, 0.022), 0.006, _vinyl)
		if side > 0.0 and z < 0.2:
			_disc("DriverDoorLockCylinder", at + Vector3(side * 0.017, 0.008, 0.056),
				0.006, 0.004, _steel, Basis(Vector3.BACK, PI * 0.5), 16)
	if side < 0.0:
		var filler := _rounded_outline(PackedVector3Array([
			Vector3(0.790, 0.201, 1.340), Vector3(0.790, 0.201, 1.501),
			Vector3(0.790, 0.354, 1.515), Vector3(0.790, 0.354, 1.336),
		]), 0.17)
		filler.append(filler[0])
		_fit_shutline(filler, side)
	_box("MirrorSail", Vector3(side * 0.759, 0.523, -0.688), Vector3(0.029, 0.100, 0.105), _rubber)
	_bar("MirrorPivot", Vector3(side * 0.757, 0.530, -0.686),
		Vector3(side * 0.847, 0.550, -0.706), 0.022, _rubber)
	_rounded("BlackDoorMirror", Vector3(side * 0.887, 0.563, -0.739), Vector3(0.185, 0.110, 0.144), 0.028, _vinyl)
	_rounded("SilverMirrorGlass", Vector3(side * 0.896, 0.567, -0.669), Vector3(0.153, 0.078, 0.010), 0.012, _chrome)
	var side_marker := Vector3(side * 0.807, 0.308, -1.066)
	_rounded("FenderTurnSignal", side_marker, Vector3(0.016, 0.026, 0.061), 0.007, _amber)


func build_fascias(track_panel: Callable, shell_faces: PackedVector3Array) -> Array[MeshInstance3D]:
	_side_skin = shell_faces
	for first in range(0, shell_faces.size(), 3):
		if maxf(shell_faces[first].z, maxf(shell_faces[first + 1].z, shell_faces[first + 2].z)) < -1.36:
			_front_skin.append_array(shell_faces.slice(first, first + 3))
	var head: Array[PackedVector3Array] = []
	var head_backing: Array[PackedVector3Array] = []
	var rear: Array[PackedVector3Array] = []
	var reflectors: Array[PackedVector3Array] = []
	var tail_clear: Array[PackedVector3Array] = []
	var indicators: Array[PackedVector3Array] = []
	for side: float in [-1.0, 1.0]:
		var flip := Vector3(side, 1, 1)
		var h := _mirrored([
			Vector3(0.376, 0.197, -1.834), Vector3(0.381, 0.344, -1.824),
			Vector3(0.506, 0.384, -1.786), Vector3(0.664, 0.414, -1.683),
			Vector3(0.746, 0.400, -1.565), Vector3(0.758, 0.347, -1.569),
			Vector3(0.711, 0.257, -1.694), Vector3(0.587, 0.184, -1.815),
			Vector3(0.473, 0.173, -1.838),
		], flip)
		h = _rounded_outline(h, 0.13)
		_polyline("InsetHeadlampSeal", _front_outline(h, 0.016), 0.0022, _edge_seal, true)
		head.append(_facing(_front_outline(h, 0.021), Vector3.FORWARD))
		head_backing.append(_facing(_front_outline(h, 0.005), Vector3.FORWARD))
		_front_reflector(side)
		reflectors.append(_facing(_front_outline(_mirrored([
			Vector3(0.403, 0.201, -1.837), Vector3(0.564, 0.187, -1.823),
			Vector3(0.648, 0.221, -1.778), Vector3(0.573, 0.218, -1.819),
			Vector3(0.419, 0.223, -1.835),
		], flip), 0.014), Vector3.FORWARD))
		indicators.append(_facing(_front_outline(_mirrored([
			Vector3(0.534, 0.194, -1.833), Vector3(0.589, 0.195, -1.816),
			Vector3(0.636, 0.216, -1.788), Vector3(0.566, 0.213, -1.826),
		], flip), 0.018), Vector3.FORWARD))
		_fog_blank(side)
		var vertical := _mirrored([
			Vector3(0.633, 0.455, 1.784), Vector3(0.672, 0.422, 1.774),
			Vector3(0.745, 0.466, 1.714), Vector3(0.738, 0.605, 1.692),
			Vector3(0.692, 0.837, 1.629), Vector3(0.650, 0.990, 1.574),
			Vector3(0.610, 1.035, 1.554), Vector3(0.596, 0.958, 1.590),
			Vector3(0.620, 0.765, 1.671),
		], flip)
		var normal := Vector3(side * 0.48, 0, 1)
		_polyline("VerticalTailBezel", _rounded_outline(vertical, 0.11), 0.004, _edge_seal, true)
		rear.append(_facing(_rounded_outline(vertical, 0.12), normal))
		tail_clear.append(_facing(_mirrored([
			Vector3(0.640, 0.466, 1.784), Vector3(0.717, 0.473, 1.736),
			Vector3(0.719, 0.606, 1.710), Vector3(0.643, 0.602, 1.754),
		], flip), normal))
		_lens_ribs(_rounded_outline(vertical, 0.12), normal, 0.668, 0.968, 7, _lamp_return)
		_lens_ribs(tail_clear[-1], normal, 0.499, 0.578, 4, _lamp_reflector)
	var head_mesh := track_panel.call("SweptHeadlightLenses", head, _lamp_clear) as MeshInstance3D
	var backing_mesh := track_panel.call("SatinHeadlampBackings", head_backing, _lamp_reflector) as MeshInstance3D
	var tails := track_panel.call("VerticalTourH3TailLamps", rear, _lamp_red) as MeshInstance3D
	var indicators_mesh := track_panel.call("HeadlampTurnSignals", indicators, _amber) as MeshInstance3D
	var clear_mesh := track_panel.call("TailReversingStrips", tail_clear, _smoke_lens) as MeshInstance3D
	track_panel.call("HeadlampLowerDiffusers", reflectors, _lamp_reflector)
	_build_grilles(track_panel)
	_build_registration()
	_fascia_hardware()
	return [head_mesh, tails, indicators_mesh, clear_mesh, backing_mesh]


func _lens_ribs(boundary: PackedVector3Array, normal: Vector3, low: float, high: float,
		ribs: int, finish: Material) -> void:
	for row in ribs:
		var height := lerpf(low, high, float(row) / (ribs - 1))
		var cuts := PackedVector3Array()
		for index in boundary.size():
			var first := boundary[index]
			var last := boundary[(index + 1) % boundary.size()]
			if (first.y <= height) != (last.y <= height):
				cuts.append(first.lerp(last, (height - first.y) / (last.y - first.y)))
		if cuts.size() == 2:
			var offset := normal.normalized() * 0.0018
			_bar("FineLampLensPrism", cuts[0].lerp(cuts[1], 0.13) + offset,
				cuts[0].lerp(cuts[1], 0.87) + offset, 0.0011, finish)


func _fit_shutline(path: PackedVector3Array, side: float) -> void:
	var center: Array[PackedVector3Array] = []
	var flange: Array[PackedVector3Array] = []
	var outward := Vector3(side, 0, 0)
	for edge in range(path.size() - 1):
		var first := path[edge]
		var last := path[edge + 1]
		var across := (last - first).cross(Vector3.RIGHT).normalized()
		var steps := maxi(2, ceili(first.distance_to(last) / 0.07))
		for step in steps:
			var a := first.lerp(last, float(step) / steps)
			var b := first.lerp(last, float(step + 1) / steps)
			var left_a := _skin_side(a - across * 0.0028, side, 0.0020)
			var left_b := _skin_side(b - across * 0.0028, side, 0.0020)
			var right_a := _skin_side(a + across * 0.0028, side, 0.0020)
			var right_b := _skin_side(b + across * 0.0028, side, 0.0020)
			var lip_a := _skin_side(a + across * 0.005, side, 0.0039)
			var lip_b := _skin_side(b + across * 0.005, side, 0.0039)
			center.append(_facing(PackedVector3Array([left_a, left_b, right_b, right_a]), outward))
			flange.append(_facing(PackedVector3Array([right_a, right_b, lip_b, lip_a]), outward))
	Body.faces(_host, "FittedDoorShutline", center, _rubber)
	Body.faces(_host, "FoldedDoorEdge", flange, _body_paint)


func _skin_side(point: Vector3, side: float, offset: float) -> Vector3:
	var origin := Vector3(side * 1.1, point.y, point.z)
	var outside := Vector3(side, 0, 0)
	var found := -INF
	for first in range(0, _side_skin.size(), 3):
		var hit: Variant = Geometry3D.ray_intersects_triangle(origin, -outside,
			_side_skin[first], _side_skin[first + 1], _side_skin[first + 2])
		if hit is Vector3:
			found = maxf(found, hit.x * side)
	point.x = (found + offset if is_finite(found) else point.x - 0.012) * side
	return point


func get_brake_material() -> StandardMaterial3D:
	return _lamp_red


func get_high_stop_material() -> StandardMaterial3D:
	return _high_stop


func _front_point(point: Vector3, projection: float) -> Vector3:
	# Fit lenses and trim to the same curved skin that carries deformation and broken lamps.
	var origin := Vector3(point.x, point.y, -2.0)
	var face_z := INF
	for first in range(0, _front_skin.size(), 3):
		var hit: Variant = Geometry3D.ray_intersects_triangle(origin, Vector3.BACK,
			_front_skin[first], _front_skin[first + 1], _front_skin[first + 2])
		if hit is Vector3:
			face_z = minf(face_z, hit.z)
	point.z = maxf(-SHELL_HALF_LENGTH + 0.008, (face_z if is_finite(face_z) else point.z) - projection)
	return point


func _front_outline(points: PackedVector3Array, projection: float) -> PackedVector3Array:
	var fitted := PackedVector3Array()
	for point in points:
		fitted.append(_front_point(point, projection))
	return fitted


func _build_grilles(track_panel: Callable) -> void:
	var upper := _rounded_outline(PackedVector3Array([
		Vector3(-0.382, 0.212, -1.836), Vector3(-0.367, 0.359, -1.830),
		Vector3(0.367, 0.359, -1.830), Vector3(0.382, 0.212, -1.836),
	]), 0.065)
	track_panel.call("TripleScallopedUpperIntake", [_facing(_front_outline(upper, 0.010), Vector3.FORWARD)], _rubber)
	for y: float in [0.242, 0.281, 0.322]:
		_polyline("ScallopedRadiatorVane", _front_outline(PackedVector3Array([
			Vector3(-0.363, y + 0.012, -1.841), Vector3(-0.271, y, -1.844), Vector3(-0.184, y, -1.845),
			Vector3(-0.135, y + 0.016, -1.847), Vector3(0.135, y + 0.016, -1.847),
			Vector3(0.184, y, -1.845), Vector3(0.271, y, -1.844), Vector3(0.363, y + 0.012, -1.841),
		]), 0.014), 0.0045, _black_paint)
	for x: float in [-0.314, -0.25, -0.189, -0.118, -0.059, 0.059, 0.118, 0.189, 0.25, 0.314]:
		_bar("RecessedRadiatorStay", _front_point(Vector3(x, 0.223, -1.839), 0.011),
			_front_point(Vector3(x + 0.009, 0.330, -1.838), 0.011), 0.003, _vinyl)
	for x: float in [-1.0, 1.0]:
		_bar("ShortChromeWing", _front_point(Vector3(x * 0.058, 0.291, -1.854), 0.019),
			_front_point(Vector3(x * 0.354, 0.292, -1.845), 0.017), 0.0065, _chrome)
	var lower := _front_outline(_rounded_outline(PackedVector3Array([
		Vector3(-0.470, -0.186, -1.823), Vector3(-0.400, -0.041, -1.831),
		Vector3(-0.322, 0.014, -1.834), Vector3(0.322, 0.014, -1.834),
		Vector3(0.400, -0.041, -1.831), Vector3(0.470, -0.186, -1.823),
	]), 0.12), 0.012)
	_polyline("WideTrapezoidBumperLip", lower, 0.0075, _vinyl, true)
	track_panel.call("LowerIntakeDepth", [_facing(lower, Vector3.FORWARD)], _rubber)
	for i in range(5):
		var y := -0.167 + i * 0.036
		var width := lerpf(0.421, 0.342, i / 4.0)
		_bar("LowerIntakeHorizontalBlade", _front_point(Vector3(-width, y, -1.834), 0.021),
			_front_point(Vector3(width, y, -1.834), 0.021), 0.006, _vinyl)
	_badge("FrontMarutiStyleEmblem", _front_point(Vector3(0, 0.294, -1.837), 0.027), true)


func _badge(label: String, at: Vector3, front: bool) -> void:
	var segments: Array[PackedVector3Array] = []
	for profile: Array in [
		[Vector2(-0.021, 0.016), Vector2(-0.007, 0.027), Vector2(0.022, 0.005),
			Vector2(0.035, 0.013), Vector2(0.008, 0.041)],
		[Vector2(0.021, -0.016), Vector2(0.007, -0.027), Vector2(-0.022, -0.005),
			Vector2(-0.035, -0.013), Vector2(-0.008, -0.041)],
	]:
		var points := PackedVector3Array()
		for p: Vector2 in profile:
			points.append(at + Vector3(p.x if not front else -p.x, p.y, 0))
		segments.append(_facing(points, Vector3.FORWARD if front else Vector3.BACK))
	Body.faces(_host, label, segments, _chrome)


func _fog_blank(side: float) -> void:
	var center := Vector3(side * 0.535, -0.071, -1.786)
	var mount := Basis(Vector3.UP, side * -0.25)
	var shape := PackedVector3Array()
	for index in 20:
		var a := TAU * index / 20.0
		shape.append(center + mount * Vector3(cos(a) * 0.081, sin(a) * 0.057, 0.0))
	Body.faces(_host, "FogBlankSculptedRecess", [_facing(_front_outline(shape, 0.006), Vector3.FORWARD)], _rubber)
	_disc("RoundFogBlank", _front_point(center, 0.016), 0.038, 0.005, _vinyl, mount * Basis(Vector3.RIGHT, PI * 0.5), 28)


func _front_reflector(side: float) -> void:
	var reflection: Array[PackedVector3Array] = []
	var flip := Vector3(side, 1, 1)
	var aperture := _rounded_outline(_mirrored([
		Vector3(0.401, 0.239, -1.81), Vector3(0.409, 0.323, -1.81),
		Vector3(0.537, 0.371, -1.74), Vector3(0.682, 0.389, -1.66),
		Vector3(0.722, 0.366, -1.64), Vector3(0.684, 0.287, -1.71),
		Vector3(0.583, 0.249, -1.76), Vector3(0.498, 0.232, -1.80),
	], flip), 0.13)
	var origin := Vector3(side * 0.546, 0.296, -1.78)
	for i in aperture.size():
		var a := aperture[i]
		var b := aperture[(i + 1) % aperture.size()]
		reflection.append(_facing(PackedVector3Array([
			_front_point(origin, 0.008), _front_point(a, 0.016), _front_point(b, 0.016),
		]), Vector3.FORWARD))
	Body.faces(_host, "BroadFacetedMainReflector", reflection, _lamp_reflector)
	for i in 12:
		var width := i / 11.0
		var low := Vector3(side * lerpf(0.432, 0.665, width), lerpf(0.246, 0.277, width), -1.780)
		var high := low + Vector3(side * 0.005, lerpf(0.071, 0.087, width), 0.004)
		_bar("PressedVerticalReflectorOptic", _front_point(low, 0.018), _front_point(high, 0.018),
			0.0014, _steel)
	_disc("MainHalogenBulb", _front_point(origin, 0.019), 0.012, 0.006, _smoke_lens, Basis(Vector3.RIGHT, PI * 0.5), 18)
	_disc("SmallParkingLampBulb", _front_point(Vector3(side * 0.636, 0.271, -1.73), 0.018),
		0.006, 0.004, _chrome, Basis(Vector3.RIGHT, PI * 0.5), 14)


func _build_registration() -> void:
	for face: float in [-1.0, 1.0]:
		var front := face < 0.0
		var at := Vector3(0.0, 0.089 if front else 0.170, -1.807 if front else 1.810)
		_rounded("BlackPlateCarrier", at, Vector3(0.334, 0.079, 0.008), 0.007, _rubber)
		_rounded("YellowMumbaiCommercialPlate", at + Vector3(0, 0, face * 0.006),
			Vector3(0.325, 0.071, 0.004), 0.004, _paper_yellow)
		Body.registration_text(_host, at + Vector3(0, 0, face * 0.009), front, false, _label_ink)
		for x: float in [-0.137, 0.137]:
			_disc("RegistrationFastener", at + Vector3(x, 0, face * 0.009), 0.0029, 0.0015,
				_steel, Basis(Vector3.RIGHT, PI * 0.5), 9)


func _fascia_hardware() -> void:
	_polyline("BonnetShutLine", PackedVector3Array([
		Vector3(-0.729, 0.407, -1.548), Vector3(-0.575, 0.380, -1.762), Vector3(-0.367, 0.366, -1.826),
		Vector3(0.367, 0.366, -1.826), Vector3(0.575, 0.380, -1.762), Vector3(0.729, 0.407, -1.548),
	]), 0.0036, _rubber)
	_rounded("BlackLiftgateGarnish", Vector3(0, 0.248, 1.818),
		Vector3(0.445, 0.048, 0.021), 0.010, _black_paint)
	_rounded("RecessedLiftgateRelease", Vector3(0, 0.245, 1.831),
		Vector3(0.134, 0.017, 0.009), 0.004, _rubber)
	for x: float in [-0.131, 0.131]:
		_rounded("PlateLampHousing", Vector3(x, 0.225, 1.827), Vector3(0.041, 0.010, 0.011), 0.003, _vinyl)
		_rounded("PlateLampDiffuser", Vector3(x, 0.220, 1.832), Vector3(0.031, 0.004, 0.006), 0.001, _smoke_lens)
	_badge("RearMarutiStyleEmblem", Vector3(0, 0.355, 1.825), false)
	_rounded("HighStopLampHousing", Vector3(0, 0.976, 1.542), Vector3(0.243, 0.049, 0.022), 0.012, _vinyl)
	_rounded("HighStopLampLens", Vector3(0, 0.975, 1.554), Vector3(0.212, 0.021, 0.007), 0.004, _high_stop)
	for i in range(11):
		var x := -0.095 + i * 0.019
		_bar("HighStopLensPrism", Vector3(x, 0.969, 1.558), Vector3(x, 0.982, 1.558), 0.0011, _lamp_return)
	_polyline("RearLiftgateSeam", PackedVector3Array([
		Vector3(-0.558, 0.448, 1.782), Vector3(-0.535, 0.290, 1.8275),
		Vector3(-0.484, 0.041, 1.8275), Vector3(-0.422, -0.023, 1.8275),
		Vector3(0.422, -0.023, 1.8275), Vector3(0.484, 0.041, 1.8275),
		Vector3(0.535, 0.290, 1.8275), Vector3(0.558, 0.448, 1.782),
	]), 0.0026, _rubber)
	for side: float in [-1.0, 1.0]:
		_rounded("RearBumperReflectorRecess", Vector3(side * 0.545, -0.102, 1.824),
			Vector3(0.103, 0.025, 0.006), 0.004, _black_paint)
		_rounded("RearBumperReflector", Vector3(side * 0.545, -0.102, 1.829),
			Vector3(0.094, 0.019, 0.006), 0.004, _bumper_reflector)
		for lateral: float in [0.215, 0.395]:
			var at := Vector3(side * lateral, -0.061, 1.825)
			_disc("RearParkingSensorSeal", at, 0.0090, 0.003, _edge_seal, Basis(Vector3.RIGHT, PI * 0.5), 16)
			_disc("FlushRearParkingSensor", at + Vector3(0, 0, 0.002), 0.0066, 0.002,
				_body_paint, Basis(Vector3.RIGHT, PI * 0.5), 16)


func build_wheelhouse(side: float, axle: float) -> void:
	_disc("MouldedWheelhouseLiner", Vector3(side * 0.668, -0.198, axle), 0.299,
		0.017, _rubber, Basis(Vector3.FORWARD, PI * 0.5), 48)


func dress_wheel(pivot: Node3D, side: float, front: bool, rubber: Material) -> void:
	var roll := pivot.get_child(0) as Node3D
	var tyre := roll.get_child(0) as MeshInstance3D
	var rim := roll.get_child(1) as MeshInstance3D
	tyre.rotation = Vector3.ZERO
	tyre.mesh = Body._revolve(PackedVector2Array([
		Vector2(-0.40, 0.62), Vector2(-0.52, 0.80), Vector2(-0.48, 0.91),
		Vector2(-0.36, 0.968), Vector2(-0.15, 1.0), Vector2(0.15, 1.0),
		Vector2(0.36, 0.968), Vector2(0.48, 0.91), Vector2(0.52, 0.80), Vector2(0.40, 0.62),
	]), TYRE_WIDTH, TYRE_RADIUS, 48)
	tyre.material_override = rubber
	rim.rotation = Vector3.ZERO
	rim.mesh = Body._revolve(PackedVector2Array([
		Vector2(-0.39, 0.51), Vector2(-0.46, 0.54), Vector2(-0.45, 0.574),
		Vector2(0.45, 0.574), Vector2(0.46, 0.54), Vector2(0.39, 0.51),
	]), TYRE_WIDTH, TYRE_RADIUS, 48)
	rim.material_override = _steel
	_pressed_steel_wheel(roll, side)
	if front:
		Body.brake_rotor(pivot, TYRE_RADIUS, TYRE_WIDTH, _steel, _vinyl)
	else:
		Body.brake_drum(pivot, TYRE_RADIUS, TYRE_WIDTH, _steel, _vinyl)


func _pressed_steel_wheel(roll: Node3D, side: float) -> void:
	# Stamped ventilation slots leave the disc visible beneath the steel face.
	var faces: Array[PackedVector3Array] = []
	var normals := Vector3(side, 0, 0)
	var sectors := 60
	for i in range(sectors):
		var a := TAU * i / sectors
		var b := TAU * (i + 1) / sectors
		var radii := [0.028, 0.095, 0.126, 0.156]
		var press := [0.069, 0.060, 0.063, 0.073]
		for band in range(3):
			if band == 1 and i % 6 in [2, 3]:
				continue
			faces.append(_facing(PackedVector3Array([
				Body._wheel_point(side * press[band], radii[band], a),
				Body._wheel_point(side * press[band + 1], radii[band + 1], a),
				Body._wheel_point(side * press[band + 1], radii[band + 1], b),
				Body._wheel_point(side * press[band], radii[band], b),
			]), normals))
	Body.faces(roll, "PressedSteelWheelWithVentSlots", faces, _steel)
	var core := CylinderMesh.new()
	core.top_radius = 0.039
	core.bottom_radius = 0.043
	core.radial_segments = 24
	core.rings = 0
	core.height = 0.017
	var cap := Body.part(roll, "SteelCentreDustCap", core, _vinyl)
	cap.rotation.z = -side * PI * 0.5
	cap.position.x = side * 0.073
	var lug := CylinderMesh.new()
	lug.top_radius = 0.0075
	lug.bottom_radius = 0.008
	lug.radial_segments = 6
	lug.rings = 0
	lug.height = 0.011
	for index in 4:
		var nut := Body.part(roll, "WheelHexLug", lug, _steel)
		nut.rotation.z = -side * PI * 0.5
		nut.position = Body._wheel_point(side * 0.070, 0.049, PI / 4.0 + float(index) * PI / 2.0)
	var valve := Body.bar(roll, "ValveStem", Body._wheel_point(side * 0.067, 0.143, 1.14),
		Body._wheel_point(side * 0.082, 0.132, 1.14), 0.0035, _rubber)
	valve.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _box(label: String, at: Vector3, size: Vector3, finish: Material) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	var node := Body.part(_host, label, mesh, finish)
	node.position = at
	return node


func _rounded(label: String, at: Vector3, size: Vector3, radius: float, finish: Material) -> MeshInstance3D:
	var mesh := rounded_box(size, radius)
	var node := Body.part(_host, label, mesh, finish)
	node.position = at
	return node


static func rounded_box(size: Vector3, radius: float, cloth_uv := false) -> ArrayMesh:
	var bevel := minf(radius, minf(size.x, minf(size.y, size.z)) * 0.49)
	var xs := size.x * 0.5
	var ys := size.y * 0.5
	var depth := size.z * 0.5
	var rings: Array[PackedVector3Array] = []
	for z: float in [-depth, -depth + bevel * 0.30, -depth + bevel, depth - bevel, depth - bevel * 0.30, depth]:
		var inset := bevel - sqrt(maxf(0.0, bevel * bevel - pow(maxf(0.0, absf(z) - depth + bevel), 2)))
		var ring := PackedVector3Array()
		var radius_xy := maxf(bevel - inset, 0.0002)
		for c in 4:
			var side_x := -1.0 if c < 2 else 1.0
			var side_y := -1.0 if c == 0 or c == 3 else 1.0
			var center := Vector2(side_x * (xs - bevel), side_y * (ys - bevel))
			var start := -PI * (0.5 + c * 0.5)
			for sample in 5:
				var angle := start - PI * sample / 8.0
				ring.append(Vector3(center.x + radius_xy * cos(angle), center.y + radius_xy * sin(angle), z))
		rings.append(ring)
	var bevelled := Body.loft_mesh(rings)
	if not cloth_uv:
		return bevelled
	var arrays := bevelled.surface_get_arrays(0)
	var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var uvs := PackedVector2Array()
	# Keep the same fabric scale across different seat inserts and cushions.
	for vertex in vertices:
		uvs.append(Vector2(vertex.x, vertex.z if size.y < size.z else vertex.y) * 6.0)
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


func _disc(label: String, at: Vector3, radius: float, height: float, finish: Material,
		basis: Basis, sides: int) -> void:
	var mesh := CylinderMesh.new()
	mesh.top_radius = radius
	mesh.bottom_radius = radius
	mesh.height = height
	mesh.radial_segments = sides
	mesh.rings = 0
	var node := Body.part(_host, label, mesh, finish)
	node.transform = Transform3D(basis, at)


func _body_pillar(label: String, a: Vector3, b: Vector3, width: float, finish: Material) -> void:
	var node := _rounded(label, (a + b) * 0.5, Vector3(width, a.distance_to(b) + 0.025, width * 0.78), width * 0.30, finish)
	node.quaternion = Quaternion(Vector3.UP, (b - a).normalized())


func _bar(label: String, a: Vector3, b: Vector3, radius: float, finish: Material) -> MeshInstance3D:
	return Body.bar(_host, label, a, b, radius, finish)


func _polyline(label: String, path: PackedVector3Array, radius: float, finish: Material, loop := false) -> void:
	for i in range(path.size() if loop else path.size() - 1):
		var a := path[i]
		var b := path[(i + 1) % path.size()]
		if a.distance_squared_to(b) > 1e-7:
			_bar(label, a, b, radius, finish)


static func _rounded_outline(boundary: PackedVector3Array, bend: float) -> PackedVector3Array:
	var smooth := PackedVector3Array()
	for i in boundary.size():
		var before := boundary[(i + boundary.size() - 1) % boundary.size()]
		var corner := boundary[i]
		var after := boundary[(i + 1) % boundary.size()]
		var enter := corner.lerp(before, bend)
		var exit := corner.lerp(after, bend)
		for step in 5:
			var t := step / 4.0
			smooth.append(enter.lerp(corner, t).lerp(corner.lerp(exit, t), t))
	return smooth


static func _mean(points: PackedVector3Array) -> Vector3:
	var center := Vector3.ZERO
	for point: Vector3 in points:
		center += point
	return center / points.size()


static func _facing(points: PackedVector3Array, face: Vector3) -> PackedVector3Array:
	if (points[2] - points[0]).cross(points[1] - points[0]).dot(face) < 0.0:
		points.reverse()
	return points


static func _mirrored(points: Array, sign_axis: Vector3) -> PackedVector3Array:
	var result := PackedVector3Array()
	for point: Vector3 in points:
		result.append(point * sign_axis)
	return result
