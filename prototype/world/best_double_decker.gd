extends "res://world/arrival_bus.gd"
## Closed-top Mumbai BEST double-decker with a permanently open curb-side rear platform.

const DOUBLE_AXLES := [-2.24, 2.37]
const DOUBLE_WHEEL_RADIUS := 0.46
const DOUBLE_ARCH_RADIUS := 0.54
const SIDE := 1.25
const SIDE_FRONT := -4.19
const SIDE_REAR := 4.28
const NOSE_Z := -4.52
const TAIL_Z := 4.52
const PORTAL_FRONT := 2.91
const PORTAL_REAR := 4.34
const PORTAL_HEAD := 2.66
const SIDE_SKIRT := 0.39
const UPPER_CROWN := 4.70
const DoubleInterior := preload("res://world/best_double_decker_interior.gd")

var _belt := _material("a5ad93", 0.52, 0.10)
var _paint_shadow := _material("70282a", 0.70, 0.12)
var _pressed_grille := _material("4f5150", 0.59, 0.40)
var _silver_gutter := _material("8a918d", 0.49, 0.39)
var _rear_destination: StandardMaterial3D
var _front_number: StandardMaterial3D


func _ready() -> void:
	_paint.albedo_color = Color("b7292d")
	_window_surround.albedo_color = Color("c0c1b5")
	_roof_silver.albedo_color = Color("c4c5ba")
	for material: StandardMaterial3D in [_paint, _wheelhouse, _roof_silver, _belt]:
		material.cull_mode = BaseMaterial3D.CULL_DISABLED
	SurfaceDetail.apply(_paint, SurfaceDetail.Kind.PAINT)
	SurfaceDetail.apply(_rubber, SurfaceDetail.Kind.RUBBER)
	SurfaceDetail.apply(_tire_sidewall, SurfaceDetail.Kind.RUBBER)
	SurfaceDetail.apply(_tire_tread, SurfaceDetail.Kind.TREAD)
	SurfaceDetail.apply(_sealed_glass, SurfaceDetail.Kind.SEALED_BEAM)
	_build_livery_finishes()
	_destination_sign = _livery_texture(Vector2i(352, 112), "#28302d", [
		["BANDRA", "#e1d8bc", Vector2(176, 56), Vector2(288, 65)],
	])
	_front_number = _livery_texture(Vector2i(112, 112), "#28302d", [
		["310", "#e1d8bc", Vector2(56, 56), Vector2(86, 70)],
	])
	_rear_destination = _livery_texture(Vector2i(400, 96), "#292d2c", [
		["310", "#dfc68c", Vector2(66, 47), Vector2(90, 57)],
		["BANDRA", "#e1d8bc", Vector2(254, 49), Vector2(220, 48)],
	])
	_tail_registration = _livery_texture(Vector2i(128, 96), "#e6b72a", [
		["MH 01", "#231e17", Vector2(64, 29), Vector2(105, 31)],
		["BD 4031", "#231e17", Vector2(64, 65), Vector2(111, 31)],
	])
	_build_double_roof()
	_build_double_nose()
	_build_double_tail()
	_box(Vector3(0, 0.41, 0.05), Vector3(1.35, 0.20, 8.38), _wheelhouse)
	for axle: float in DOUBLE_AXLES:
		_box(Vector3(0, DOUBLE_WHEEL_RADIUS, axle), Vector3(2.18, 0.11, 0.16), _pressed_grille)
	for side: float in [-1.0, 1.0]:
		_build_double_side(side)
		for axle: float in DOUBLE_AXLES:
			_build_double_wheel(side, axle)
	_build_double_wipers()
	DoubleInterior.build(self)


func _build_double_side(side: float) -> void:
	var lower_end := PORTAL_FRONT if side < 0.0 else SIDE_REAR
	var skin := SurfaceTool.new()
	skin.begin(Mesh.PRIMITIVE_TRIANGLES)
	var trim := SurfaceTool.new()
	trim.begin(Mesh.PRIMITIVE_TRIANGLES)
	var cursor := SIDE_FRONT
	for axle: float in DOUBLE_AXLES:
		var start := axle - DOUBLE_ARCH_RADIUS
		_coach_band(skin, side, Vector2(side * SIDE, cursor), Vector2(side * SIDE, start), SIDE_SKIRT, 1.47)
		_wheel_opening(skin, side, axle)
		cursor = axle + DOUBLE_ARCH_RADIUS
	if lower_end > cursor + 0.001:
		_coach_band(skin, side, Vector2(side * SIDE, cursor), Vector2(side * SIDE, lower_end), SIDE_SKIRT, 1.47)
	for end: float in [-1.0, 1.0]:
		var doorway_limit := PORTAL_REAR if side < 0.0 and end > 0.0 else -INF
		_corner_band(skin, side, end, SIDE_SKIRT, 1.46, doorway_limit)
		_corner_band(trim, side, end, 1.46, 1.63, doorway_limit)
		_corner_band(skin, side, end, 1.63, 2.64, doorway_limit)
		_corner_band(skin, side, end, 2.64, 3.18)
		_corner_band(trim, side, end, 3.18, 3.35)
		_corner_band(skin, side, end, 3.35, 4.55)
	_cabin_surface(skin, _paint)
	_cabin_surface(trim, _belt)
	_side_band(side, SIDE_FRONT, lower_end, 1.46, 1.63, _belt, 1.254)
	_side_band(side, SIDE_FRONT, lower_end, 2.54, 2.65, _paint)
	_side_band(side, SIDE_FRONT, SIDE_REAR, PORTAL_HEAD, 3.35, _paint)
	_side_band(side, SIDE_FRONT, SIDE_REAR, 3.18, 3.35, _belt, 1.254)
	_side_band(side, SIDE_FRONT, SIDE_REAR, 4.43, 4.55, _paint)
	_side_band(side, SIDE_FRONT, SIDE_REAR, 4.539, 4.565, _silver_gutter, 1.250)
	_interdeck_pressed_joins(side)
	_side_band(side, SIDE_FRONT, lower_end, 0.416, 0.440, _paint_shadow, 1.254)
	_double_window_row(side, SIDE_FRONT, -3.26, 1.63, 2.55, 1, false)
	_double_window_row(side, -3.26, lower_end, 1.63, 2.55, 7 if side < 0.0 else 8, true)
	_double_window_row(side, SIDE_FRONT, SIDE_REAR, 3.35, 4.44, 9, true)
	if side < 0.0:
		# Painted returns stop exactly at the generated entrance reveal.
		_side_band(side, PORTAL_FRONT - 0.036, PORTAL_FRONT, SIDE_SKIRT, PORTAL_HEAD, _paint, 1.246)
		_box(Vector3(-1.229, 2.673, (PORTAL_FRONT + PORTAL_REAR) * 0.5), Vector3(0.064, 0.032, PORTAL_REAR - PORTAL_FRONT), _silver_gutter)
		_box(Vector3(-1.206, 1.455, PORTAL_FRONT - 0.020), Vector3(0.071, 2.40, 0.039), _paint_shadow)
		_platform_destination()
	else:
		_panel_seam(side, -3.25, 0.93, 0.80, Vector2(0.79, 0.92))
	_livery_oval(Vector3(side * 1.258, 1.104, 0.51), Vector2(0.68, 0.328), side * PI * 0.5)
	for z: float in [-3.27, -0.72, 1.30]:
		_panel_seam(side, z, 0.642, 0.49, Vector2(0.76, 0.26))
	_mirror(side)
	_rivet_rows(side, lower_end)


func _interdeck_pressed_joins(side: float) -> void:
	_side_band(side, SIDE_FRONT + 0.006, SIDE_REAR - 0.006, 2.717, 2.733, _paint_shadow, 1.254)
	for index in 13:
		var z := SIDE_FRONT + 0.39 + index * 0.63
		_box(Vector3(side * 1.256, 2.732, z), Vector3(0.014, 0.018, 0.43), _paint)
		for screw: float in [-0.190, 0.190]:
			_box(Vector3(side * 1.265, 2.732, z + screw), Vector3(0.007, 0.012, 0.013), _grille_metal)
	for z: float in [-3.26, -1.35, 0.54, 2.47, 3.94]:
		_box(Vector3(side * 1.252, 2.957, z), Vector3(0.010, 0.424, 0.010), _paint_shadow)


func _platform_destination() -> void:
	const FORWARD_BADGE := 2.963
	const ROUTE_SIGN := 3.674
	var side_yaw := -PI * 0.5
	_end_plate(Vector3(-1.254, 2.963, FORWARD_BADGE), Vector2(0.272, 0.213), 0.052, _paint_shadow, side_yaw)
	_end_plate(Vector3(-1.262, 2.963, FORWARD_BADGE), Vector2(0.227, 0.166), 0.039, _best_badge, side_yaw)
	_end_plate(Vector3(-1.254, 2.968, ROUTE_SIGN), Vector2(1.025, 0.251), 0.067, _paint_shadow, side_yaw)
	_end_plate(Vector3(-1.263, 2.968, ROUTE_SIGN), Vector2(0.965, 0.202), 0.051, _rear_destination, side_yaw)


func _side_band(side: float, start: float, finish: float, low: float, high: float,
		material: Material, center_x := SIDE) -> void:
	_box(Vector3(side * (center_x - 0.025), (low + high) * 0.5, (start + finish) * 0.5),
		Vector3(0.05, high - low, finish - start), material)


func _corner_band(surface: SurfaceTool, side: float, end: float, low: float, high: float,
		start_z := -INF) -> void:
	var z0 := SIDE_FRONT if end < 0.0 else SIDE_REAR
	var extent := absf((NOSE_Z if end < 0.0 else TAIL_Z) - z0)
	var cut := asin(clampf((start_z - z0) / extent, 0.0, 1.0)) if start_z > z0 else 0.0
	var previous := Vector2(side * (1.03 + 0.22 * cos(cut)), z0 + end * extent * sin(cut))
	for i in range(1, 13):
		var angle := lerpf(cut, PI * 0.5, float(i) / 12.0)
		var current := Vector2(side * (1.03 + 0.22 * cos(angle)), z0 + end * extent * sin(angle))
		_coach_band(surface, side, previous, current, low, high)
		previous = current


func _coach_band(surface: SurfaceTool, side: float, a: Vector2, b: Vector2, low: float, high: float) -> void:
	var points := PackedVector3Array([Vector3(a.x, low, a.y), Vector3(a.x, high, a.y),
		Vector3(b.x, high, b.y), Vector3(b.x, low, b.y)])
	_skin_patch(surface, points, Vector3(side, 0, 0))


func _skin_patch(surface: SurfaceTool, points: PackedVector3Array, facing: Vector3) -> void:
	var n := (points[2] - points[0]).cross(points[1] - points[0]).normalized()
	if n.dot(facing) < 0.0:
		points.reverse()
	var uvs := PackedVector2Array()
	for point: Vector3 in points:
		uvs.append(Vector2((point.z + point.x * 0.23) * 0.5, point.y))
	surface.add_triangle_fan(points, uvs)


func _wheel_opening(surface: SurfaceTool, side: float, axle: float) -> void:
	var edge := SurfaceTool.new()
	edge.begin(Mesh.PRIMITIVE_TRIANGLES)
	var outward := Vector3(side, 0, 0)
	for i in 30:
		var a := PI * (1.0 - float(i) / 30.0)
		var b := PI * (1.0 - float(i + 1) / 30.0)
		var start := Vector3(side * SIDE, DOUBLE_WHEEL_RADIUS + sin(a) * DOUBLE_ARCH_RADIUS, axle + cos(a) * DOUBLE_ARCH_RADIUS)
		var finish := Vector3(side * SIDE, DOUBLE_WHEEL_RADIUS + sin(b) * DOUBLE_ARCH_RADIUS, axle + cos(b) * DOUBLE_ARCH_RADIUS)
		_skin_patch(surface, PackedVector3Array([start, finish, Vector3(finish.x, 1.47, finish.z),
			Vector3(start.x, 1.47, start.z)]), outward)
		var inside := Vector3(side * 0.93, start.y + 0.011, start.z)
		var inside_next := Vector3(side * 0.93, finish.y + 0.011, finish.z)
		_skin_patch(edge, PackedVector3Array([start, inside, inside_next, finish]), Vector3(0, -sin(a), -cos(a)))
		var lip := Vector3(side * 1.263, start.y + 0.024 * sin(a), start.z + 0.024 * cos(a))
		var lip_next := Vector3(side * 1.263, finish.y + 0.024 * sin(b), finish.z + 0.024 * cos(b))
		_skin_patch(surface, PackedVector3Array([start, lip, lip_next, finish]), outward)
	_cabin_surface(edge, _wheelhouse)
	for sign_z: float in [-1.0, 1.0]:
		var baffle_z := axle + sign_z * (DOUBLE_ARCH_RADIUS + 0.043)
		if axle < 0.0 or sign_z < 0.0:
			_box(Vector3(side * 1.08, 0.29, baffle_z), Vector3(0.30, 0.32, 0.024), _rubber)


func _double_window_row(side: float, start: float, finish: float, low: float, high: float,
		count: int, rail: bool) -> void:
	var spacing := (finish - start) / float(count)
	var pier := 0.112 if rail else 0.156
	for index in range(count + 1):
		var z := start + float(index) * spacing
		_side_band(side, maxf(start, z - pier * 0.5), minf(finish, z + pier * 0.5), low, high, _paint)
	for index in count:
		var center := Vector3(side * 1.241, (low + high) * 0.5, start + (float(index) + 0.5) * spacing)
		var dimensions := Vector2(spacing - pier + 0.053, high - low + 0.043)
		_add_window(center, dimensions, side * PI * 0.5, rail, rail)


func _add_window(at: Vector3, dimensions: Vector2, yaw: float, cap: bool, rail: bool,
		interior_trim := false) -> void:
	_side_glass(at, dimensions, yaw, cap, interior_trim)
	if rail:
		var normal := Vector3(sin(yaw), 0.0, cos(yaw))
		for fraction: float in [-0.29, -0.13]:
			var bar := _box(at + Vector3(0, dimensions.y * fraction, 0) + normal * 0.019,
				Vector3(dimensions.x - 0.105, 0.023, 0.021), _steel)
			bar.rotation.y = yaw
		var sash := _box(at + Vector3(0, dimensions.y * 0.031, 0) + normal * 0.020,
			Vector3(dimensions.x - 0.075, 0.031, 0.037), _window_surround)
		sash.rotation.y = yaw


func _panel_seam(side: float, z: float, y: float, latch: float, size: Vector2) -> void:
	_box(Vector3(side * 1.252, y, z), Vector3(0.012, size.y, size.x), _paint_shadow)
	_box(Vector3(side * 1.258, y, z), Vector3(0.013, size.y - 0.021, size.x - 0.026), _paint)
	_box(Vector3(side * 1.270, latch + (y - 0.58), z), Vector3(0.016, 0.027, 0.088), _steel)


func _mirror(side: float) -> void:
	var origin := Vector3(side * 1.211, 2.24, -4.002)
	var mirror := Vector3(side * 1.385, 2.17, -4.147)
	_grab_tube(PackedVector3Array([origin, Vector3(side * 1.335, 2.25, -4.03), mirror + Vector3(0, 0.096, 0)]), 0.014, _steel)
	_box(mirror, Vector3(0.148, 0.233, 0.061), _rubber).rotation.y = side * 0.18
	_box(mirror + Vector3(0, 0, 0.030), Vector3(0.118, 0.206, 0.009), _lamp).rotation.y = side * 0.18


func _rivet_rows(side: float, lower_end: float) -> void:
	var rivets := SurfaceTool.new()
	rivets.begin(Mesh.PRIMITIVE_TRIANGLES)
	for height: float in [1.43, 2.784, 4.487]:
		for i in 37:
			var z := -4.06 + i * 0.225
			if height < 2.66 and z > lower_end - 0.045:
				continue
			var points := PackedVector3Array([Vector3(side * 1.263, height, z)])
			for j in 9:
				var angle := TAU * -side * float(j) / 8.0
				points.append(Vector3(side * 1.251, height + 0.0055 * cos(angle), z + 0.0055 * sin(angle)))
			rivets.add_triangle_fan(points)
	_cabin_surface(rivets, _steel)


func _build_double_roof() -> void:
	var roof := SurfaceTool.new()
	roof.begin(Mesh.PRIMITIVE_TRIANGLES)
	var profile := PackedVector2Array([Vector2(-1.25, 4.54), Vector2(-1.16, 4.608), Vector2(-1.04, 4.653),
		Vector2(-0.82, 4.676), Vector2(-0.49, 4.691), Vector2(0, UPPER_CROWN), Vector2(0.49, 4.691),
		Vector2(0.82, 4.676), Vector2(1.04, 4.653), Vector2(1.16, 4.608), Vector2(1.25, 4.54)])
	var stations := PackedFloat32Array([-4.52, -4.45, -4.36, -4.20, -4.00, -2.51, 0.0, 2.45, 4.03, 4.2, 4.39, 4.52])
	for index in 12:
		stations.append(lerpf(SIDE_REAR, TAIL_Z, sin(PI * float(index) / 24.0)))
	stations.sort()
	for i in range(profile.size() - 1):
		for j in range(stations.size() - 1):
			var a := _double_roof_point(profile[i], stations[j])
			var b := _double_roof_point(profile[i + 1], stations[j])
			var c := _double_roof_point(profile[i + 1], stations[j + 1])
			var d := _double_roof_point(profile[i], stations[j + 1])
			roof.add_triangle_fan(PackedVector3Array([a, b, c, d]))
		for end: float in [-4.52, 4.52]:
			var edge_a := _double_roof_point(profile[i], end)
			var edge_b := _double_roof_point(profile[i + 1], end)
			var c := Vector3(edge_b.x, 4.54, edge_b.z)
			var d := Vector3(edge_a.x, 4.54, edge_a.z)
			roof.add_triangle_fan(PackedVector3Array([edge_a, d, c, edge_b]))
	_cabin_surface(roof, _roof_silver)
	_roof_shoulder_returns(stations)


func _roof_shoulder_returns(stations: PackedFloat32Array) -> void:
	# Close the seam between the tapered rear crown and the wider sidewall shoulders.
	var closure := SurfaceTool.new()
	closure.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side: float in [-1.0, 1.0]:
		for i in range(stations.size() - 1):
			if stations[i] < 4.03 - 0.001:
				continue
			var a := _double_roof_point(Vector2(side * SIDE, 4.54), stations[i])
			var b := _double_roof_point(Vector2(side * SIDE, 4.54), stations[i + 1])
			a -= Vector3(side * 0.008, 0.005, 0.0)
			b -= Vector3(side * 0.008, 0.005, 0.0)
			var outer_a := _rear_roof_wall_join(a, side)
			var outer_b := _rear_roof_wall_join(b, side)
			if a == outer_a and b == outer_b:
				continue
			var edge := PackedVector3Array([a])
			if a != outer_a:
				edge.append(outer_a)
			edge.append(outer_b)
			if b != outer_b:
				edge.append(b)
			_skin_patch(closure, edge, Vector3.UP)
	_cabin_surface(closure, _roof_silver)


func _rear_roof_wall_join(edge: Vector3, side: float) -> Vector3:
	var angle := asin(clampf((edge.z - SIDE_REAR) / (TAIL_Z - SIDE_REAR), 0.0, 1.0))
	var wall := 1.03 + 0.22 * cos(angle) + 0.001
	if wall <= absf(edge.x):
		return edge
	return Vector3(side * wall, 4.545, edge.z)


func _double_roof_point(point: Vector2, z: float) -> Vector3:
	var taper := smoothstep(4.08, 4.53, absf(z))
	return Vector3(point.x * (1.0 - 0.161 * taper), point.y - 0.021 * taper, z)


func _end_band(z: float, low: float, high: float, material: Material,
		left := -1.035, right := 1.035) -> void:
	_box(Vector3((left + right) * 0.5, (low + high) * 0.5, z - signf(z) * 0.022),
		Vector3(right - left, high - low, 0.044), material)


func _end_window_row(z: float, low: float, high: float, rails: bool) -> void:
	var yaw := PI if z < 0.0 else 0.0
	for edges: Vector2 in [Vector2(-1.035, -1.001), Vector2(-0.074, 0.074), Vector2(1.001, 1.035)]:
		_end_band(z, low, high, _paint, edges.x, edges.y)
	for side: float in [-1.0, 1.0]:
		_add_window(Vector3(side * 0.537, (low + high) * 0.5, z - signf(z) * 0.002),
			Vector2(0.963, high - low + 0.028), yaw, rails, rails, z > 0.0)


func _build_double_nose() -> void:
	_end_band(NOSE_Z, 0.44, 1.550, _paint)
	_end_band(NOSE_Z - 0.004, 1.46, 1.543, _belt)
	var chevron := SurfaceTool.new()
	chevron.begin(Mesh.PRIMITIVE_TRIANGLES)
	_skin_patch(chevron, PackedVector3Array([Vector3(-1.033, 1.462, NOSE_Z - 0.006),
		Vector3(1.033, 1.462, NOSE_Z - 0.006), Vector3(0, 0.564, NOSE_Z - 0.006)]), Vector3.FORWARD)
	_cabin_surface(chevron, _belt)
	_end_window_row(NOSE_Z, 1.55, 2.53, false)
	_end_band(NOSE_Z, 2.53, 3.35, _paint)
	_end_band(NOSE_Z - 0.010, 3.181, 3.341, _belt)
	_end_window_row(NOSE_Z, 3.35, 4.43, true)
	_end_band(NOSE_Z, 4.43, 4.55, _paint)
	for side: float in [-1.0, 1.0]:
		_box(Vector3(side * 0.535, 1.770, NOSE_Z - 0.019), Vector3(0.903, 0.035, 0.027), _window_surround)
		_sealed_beam(Vector3(side * 0.815, 0.708, NOSE_Z - 0.012), 0.108)
		_disc(Vector3(side * 0.984, 0.959, NOSE_Z - 0.013), 0.046, _indicator, -1.0)
		_disc(Vector3(side * 0.983, 0.847, NOSE_Z - 0.013), 0.032, _lamp, -1.0)
		for i in 7:
			_box(Vector3(side * 0.825, 1.155 + i * 0.037, NOSE_Z - 0.012), Vector3(0.319, 0.012, 0.022), _pressed_grille)
	_front_route_housings()
	_end_plate(Vector3(0, 1.005, NOSE_Z - 0.014), Vector2(1.15, 0.798), 0.12, _pressed_grille)
	_end_plate(Vector3(0, 1.006, NOSE_Z - 0.023), Vector2(1.04, 0.689), 0.096, _grille_shadow)
	for i in 16:
		var y := 0.705 + i * 0.039
		var half_width := lerpf(0.26, 0.49, minf(1.0, i * 0.118))
		var center := minf(half_width, 1.033 * (y - 0.564) / (1.462 - 0.564))
		_box(Vector3(0, y, NOSE_Z - 0.034), Vector3(center * 2.0, 0.016, 0.025), _belt)
		if half_width > center + 0.002:
			for side: float in [-1.0, 1.0]:
				_box(Vector3(side * (half_width + center) * 0.5, y, NOSE_Z - 0.034),
					Vector3(half_width - center, 0.016, 0.025), _paint)
	for side: float in [-1.0, 1.0]:
		var ferrule := _box(Vector3(side * 0.099, 1.028, NOSE_Z - 0.049), Vector3(0.048, 0.333, 0.021), _silver_gutter)
		ferrule.rotation.z = side * 0.44
	_box(Vector3(0, 0.959, NOSE_Z - 0.049), Vector3(0.180, 0.037, 0.023), _silver_gutter)
	_box(Vector3(0, 0.438, NOSE_Z - 0.007), Vector3(2.17, 0.105, 0.088), _roof_silver)
	_end_plate(Vector3(0.826, 0.548, NOSE_Z - 0.029), Vector2(0.244, 0.143), 0.014, _tail_registration)


func _front_route_housings() -> void:
	var press := SurfaceTool.new()
	press.begin(Mesh.PRIMITIVE_TRIANGLES)
	_skin_patch(press, PackedVector3Array([Vector3(-1.024, 2.763, NOSE_Z - 0.007),
		Vector3(1.024, 2.763, NOSE_Z - 0.007), Vector3(0.955, 2.593, NOSE_Z - 0.041),
		Vector3(-0.955, 2.593, NOSE_Z - 0.041)]), Vector3.FORWARD)
	_skin_patch(press, PackedVector3Array([Vector3(-0.955, 2.593, NOSE_Z - 0.041),
		Vector3(0.955, 2.593, NOSE_Z - 0.041), Vector3(1.025, 2.558, NOSE_Z - 0.006),
		Vector3(-1.025, 2.558, NOSE_Z - 0.006)]), Vector3.FORWARD)
	_cabin_surface(press, _paint)
	_end_plate(Vector3(0.240, 2.984, NOSE_Z - 0.014), Vector2(0.789, 0.279), 0.066, _paint_shadow)
	_end_plate(Vector3(0.240, 2.984, NOSE_Z - 0.026), Vector2(0.743, 0.230), 0.053, _destination_sign)
	_end_plate(Vector3(-0.564, 2.984, NOSE_Z - 0.014), Vector2(0.313, 0.287), 0.065, _paint_shadow)
	_end_plate(Vector3(-0.564, 2.984, NOSE_Z - 0.026), Vector2(0.271, 0.237), 0.051, _front_number)


func _build_double_tail() -> void:
	_end_band(TAIL_Z, 0.47, 1.46, _paint)
	_end_band(TAIL_Z, 1.46, 1.63, _belt)
	_end_window_row(TAIL_Z, 1.63, 2.54, false)
	_end_band(TAIL_Z, 2.54, 3.35, _paint)
	_end_band(TAIL_Z + 0.004, 3.181, 3.341, _belt)
	_end_window_row(TAIL_Z, 3.35, 4.43, false)
	_end_band(TAIL_Z, 4.43, 4.55, _paint)
	for y: float in [2.696, 2.748]:
		_box(Vector3(0, y, TAIL_Z + 0.007), Vector3(2.059, 0.014, 0.015), _paint_shadow)
	_end_plate(Vector3(0.819, 1.161, TAIL_Z + 0.023), Vector2(0.247, 0.169), 0.017, _tail_registration)
	for side: float in [-1.0, 1.0]:
		_end_plate(Vector3(side * 0.822, 0.975, TAIL_Z + 0.012), Vector2(0.369, 0.157), 0.024, _sash_metal)
		_disc(Vector3(side * 0.712, 0.975, TAIL_Z + 0.007), 0.045, _lamp, 1.0)
		_disc(Vector3(side * 0.822, 0.975, TAIL_Z + 0.007), 0.045, _brake, 1.0)
		_disc(Vector3(side * 0.930, 0.975, TAIL_Z + 0.007), 0.045, _indicator, 1.0)
		_disc(Vector3(side * 0.901, 0.698, TAIL_Z + 0.013), 0.029, _brake, 1.0)
	_box(Vector3(0, 0.465, TAIL_Z + 0.006), Vector3(2.12, 0.095, 0.085), _roof_silver)


func _end_plate(at: Vector3, size: Vector2, radius: float, material: Material, yaw := NAN) -> void:
	var points := PackedVector3Array([Vector3.ZERO])
	var uvs := PackedVector2Array([Vector2(0.5, 0.5)])
	var contour := _rounded_outline(size, radius)
	contour.append(contour[0])
	for point: Vector2 in contour:
		points.append(Vector3(point.x, point.y, 0))
		uvs.append(Vector2(0.5 + point.x / size.x, 0.5 - point.y / size.y))
	var panel := SurfaceTool.new()
	panel.begin(Mesh.PRIMITIVE_TRIANGLES)
	panel.add_triangle_fan(points, uvs)
	panel.generate_normals()
	var mesh := MeshInstance3D.new()
	mesh.mesh = panel.commit()
	mesh.material_override = material
	mesh.position = at
	mesh.rotation.y = (PI if at.z < 0.0 else 0.0) if is_nan(yaw) else yaw
	add_child(mesh)


func _disc(at: Vector3, radius: float, lens: Material, face: float) -> void:
	for layer in 2:
		var disc := CylinderMesh.new()
		disc.top_radius = radius if layer == 0 else radius - 0.010
		disc.bottom_radius = disc.top_radius
		disc.height = 0.022 if layer == 0 else 0.012
		disc.radial_segments = 32
		disc.rings = 0
		var piece := MeshInstance3D.new()
		piece.mesh = disc
		piece.material_override = _steel if layer == 0 else lens
		piece.position = at + Vector3(0.0, 0.0, face * (0.011 + layer * 0.014))
		piece.rotation.x = PI * 0.5
		add_child(piece)


func _build_double_wheel(side: float, axle: float) -> void:
	_wheel(Vector3(side * 1.10, DOUBLE_WHEEL_RADIUS, axle), side)
	var wheel := get_child(get_child_count() - 1) as Node3D
	wheel.scale = Vector3(1, DOUBLE_WHEEL_RADIUS / WHEEL_RADIUS, DOUBLE_WHEEL_RADIUS / WHEEL_RADIUS)
	if axle > 0.0:
		# The rear assembly includes the paired inner tire but shares one axle pivot.
		for i in 3:
			var inboard := (wheel.get_child(i) as MeshInstance3D).duplicate() as MeshInstance3D
			inboard.position.x -= side * 0.31
			wheel.add_child(inboard)


func _build_double_wipers() -> void:
	Wipers.build(self)
	var delta := Vector3(0, 2.55 - Wipers.PIVOTS[0].y, -4.533 - Wipers.PIVOTS[0].z)
	get_node("WiperMounts").position += delta
	for id: StringName in Wipers.WIPERS:
		var arm := get_node(NodePath(String(id))) as Node3D
		arm.position += delta
