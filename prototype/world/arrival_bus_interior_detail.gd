extends RefCounted
## A visual-only fitout for the classic single-deck coach. All coordinates are coach-local metres.

const LETTERING := preload("res://startup/art/NotoSansDevanagari.ttf")
const SurfaceDetail := preload("res://world/arrival_bus_surface_detail.gd")
const SEAT_ROWS := [-1.53, -0.64, 0.25, 1.14, 2.03, 2.92, 3.79]
const OVERHEAD_RAIL_Y := 2.818
const STEERING_CENTER := Vector3(0.82, 1.638, -3.937)
const STEERING_TILT := -1.06
const STEERING_RADIUS := 0.230
const STEERING_RIM_RADIUS := 0.0185
# Antialiased masks for आपत्कालीन निर्गम, दांडा पकडा and राखीव आसन. Shaped with
# the existing Noto Sans Devanagari font through FreeType/RAQM for headless export.
const MARATHI_MASK_PNG := (
	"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"
)

var _surfaces: Dictionary[Material, SurfaceTool] = {}
var _unit_box := BoxMesh.new()
var _steel: StandardMaterial3D
var _safety: StandardMaterial3D
var _rubber: StandardMaterial3D
var _upholstery: StandardMaterial3D
var _priority: StandardMaterial3D
var _enamel: StandardMaterial3D
var _seat_frame_paint: StandardMaterial3D
var _black_tube: StandardMaterial3D
var _cab_yellow: StandardMaterial3D
var _cab_lower_paint: StandardMaterial3D
var _gear_blue: StandardMaterial3D


static func build(coach: Node3D, _floor: StandardMaterial3D, steel: StandardMaterial3D,
		safety: StandardMaterial3D, rubber: StandardMaterial3D, upholstery: StandardMaterial3D,
		priority: StandardMaterial3D, _headliner: StandardMaterial3D) -> void:
	var interior := new()
	interior._steel = steel
	interior._safety = safety
	interior._rubber = rubber
	interior._upholstery = upholstery
	interior._priority = priority
	interior._seat_frame_paint = StandardMaterial3D.new()
	interior._seat_frame_paint.albedo_color = Color("7b9e89")
	interior._seat_frame_paint.roughness = 0.67
	SurfaceDetail.apply(interior._seat_frame_paint, SurfaceDetail.Kind.PAINT)
	interior._black_tube = StandardMaterial3D.new()
	interior._black_tube.albedo_color = Color("202728")
	interior._black_tube.roughness = 0.46
	interior._black_tube.metallic = 0.22
	interior._cab_yellow = StandardMaterial3D.new()
	interior._cab_yellow.albedo_color = Color("c4a225")
	interior._cab_yellow.roughness = 0.54
	SurfaceDetail.apply(interior._cab_yellow, SurfaceDetail.Kind.CAB_ENAMEL)
	interior._cab_lower_paint = StandardMaterial3D.new()
	interior._cab_lower_paint.albedo_color = Color("b89523")
	interior._cab_lower_paint.roughness = 0.63
	SurfaceDetail.apply(interior._cab_lower_paint, SurfaceDetail.Kind.CAB_FOOTWELL)
	interior._gear_blue = StandardMaterial3D.new()
	interior._gear_blue.albedo_color = Color("316182")
	interior._gear_blue.roughness = 0.45
	interior._enamel = interior._print_atlas()
	interior._passenger_seats()
	interior._saloon_fittings()
	interior._driver_station()
	var mesh := ArrayMesh.new()
	mesh.resource_name = "ClassicBESTInterior"
	for surface: SurfaceTool in interior._surfaces.values():
		surface.commit(mesh)
	var visual := MeshInstance3D.new()
	visual.name = "ClassicInteriorDetail"
	visual.mesh = mesh
	coach.add_child(visual)


func _passenger_seats() -> void:
	# The continuous benches retain the established curb-side and road-side clearance envelopes.
	var curb_cushion := _pad(Vector3(0.552, 0.405, 0.086), 0.028, 0.011)
	var curb_back := _pad(Vector3(0.551, 0.405, 0.044), 0.020, 0.008)
	var road_cushion := _pad(Vector3(0.614, 0.405, 0.086), 0.028, 0.011)
	var road_back := _pad(Vector3(0.613, 0.405, 0.044), 0.020, 0.008)
	for z: float in SEAT_ROWS:
		var cover := _priority if z < -1.0 else _upholstery
		_bench(-0.84, z, 0.59, curb_cushion, curb_back, cover)
		_bench(0.819, z, 0.652, road_cushion, road_back, cover)


func _bench(x: float, z: float, width: float, cushion: Mesh, back: Mesh, vinyl: Material) -> void:
	var frame_width := width - 0.033
	var back_basis := Basis(Vector3.RIGHT, 0.035)
	var back_center := Vector3(x, 1.460, z + 0.169)
	_append(cushion, vinyl, Vector3(x, 1.260, z), Basis(Vector3.RIGHT, PI / 2.0))
	_append(back, vinyl, back_center, back_basis)
	for offset: float in [-0.213, 0.213]:
		_box(back_center + back_basis * Vector3(0, offset, 0.006), Vector3(frame_width, 0.019, 0.041),
			_seat_frame_paint, back_basis)
	for side: float in [-1.0, 1.0]:
		var frame_x := x + side * frame_width * 0.5
		_box(back_center + back_basis * Vector3(frame_x - x, 0, 0.006), Vector3(0.025, 0.445, 0.043),
			_seat_frame_paint, back_basis)
		var foot := 1.05 if absf(z - 2.96) < 0.46 and absf(frame_x) > 0.79 else 0.902
		_tube([Vector3(frame_x, foot, z + 0.132), Vector3(frame_x, 1.172, z + 0.154),
			Vector3(frame_x, 1.214, z + 0.091), Vector3(frame_x, 1.214, z - 0.158),
			Vector3(frame_x, 1.166, z - 0.179), Vector3(frame_x, foot, z - 0.144)], 0.013,
			_seat_frame_paint)
		_box(Vector3(frame_x, foot + 0.006, z - 0.013), Vector3(0.030, 0.012, 0.333), _seat_frame_paint)
		_box(Vector3(frame_x, 1.675, z + 0.183), Vector3(0.030, 0.019, 0.032), _steel)
	_tube([Vector3(x - frame_width * 0.5, 1.675, z + 0.183),
		Vector3(x - frame_width * 0.5, 1.701, z + 0.183),
		Vector3(x - frame_width * 0.5 + 0.015, 1.722, z + 0.183),
		Vector3(x - frame_width * 0.5 + 0.039, 1.735, z + 0.183),
		Vector3(x + frame_width * 0.5 - 0.039, 1.735, z + 0.183),
		Vector3(x + frame_width * 0.5 - 0.015, 1.722, z + 0.183),
		Vector3(x + frame_width * 0.5, 1.701, z + 0.183),
		Vector3(x + frame_width * 0.5, 1.675, z + 0.183)], 0.012, _black_tube, 7)
	_box(Vector3(x, 1.217, z - 0.182), Vector3(frame_width, 0.018, 0.030), _seat_frame_paint)


func _saloon_fittings() -> void:
	for side: float in [-1.0, 1.0]:
		var x := side * 0.547
		_tube([Vector3(x, OVERHEAD_RAIL_Y, -2.61), Vector3(x, OVERHEAD_RAIL_Y, 3.90)],
			0.012, _black_tube, 8)
		for z: float in [-2.59, -1.63, -0.58, 0.45, 1.51, 2.54, 3.55, 3.89]:
			_tube([Vector3(x, OVERHEAD_RAIL_Y, z), Vector3(x, 2.916, z),
				Vector3(side * 0.59, 3.019, z)], 0.009, _steel)
		for z: float in [-2.38, -1.55, -0.73, 0.11, 0.98, 1.81, 2.68, 3.51]:
			_grab_handle(x, z + (0.10 if side < 0.0 else 0.0))
		for index in SEAT_ROWS.size():
			if index % 2 == (1 if side < 0.0 else 0):
				_upright(side, SEAT_ROWS[index] + 0.194)
	# Conductor bell and pull line are fixed on the far-right rail, clear of the standing aisle.
	_tube([Vector3(0.76, 2.75, -2.38), Vector3(0.75, 2.71, 0.38), Vector3(0.76, 2.75, 3.83)],
		0.0065, _safety)
	for z: float in [-2.38, 3.83]:
		_tube([Vector3(0.76, 2.75, z), Vector3(0.76, 3.024, z)], 0.009, _steel)
	_tube([Vector3(0.76, 2.73, -2.34), Vector3(0.76, 2.53, -2.34)], 0.007, _rubber)
	_disc(Vector3(0.76, 2.78, -2.38), 0.052, 0.034, _steel, Basis.IDENTITY, 12)
	_box(Vector3(0.76, 2.52, -2.34), Vector3(0.025, 0.059, 0.024), _safety)
	_decal(Vector3(1.155, 2.811, 3.80), Vector2(0.36, 0.104), Rect2(0.515, 0.025, 0.464, 0.213),
		_enamel, Basis(Vector3.UP, -PI / 2.0))
	_decal(Vector3(-1.155, 2.811, -2.69), Vector2(0.34, 0.101), Rect2(0.515, 0.282, 0.464, 0.207),
		_enamel, Basis(Vector3.UP, PI / 2.0))
	_seat_tag(0.671, -1.336)
	_seat_tag(-0.671, -0.446)


func _upright(side: float, z: float) -> void:
	var base_x := side * (0.594 if side < 0.0 else 0.547)
	var rail_x := side * 0.547
	_tube([Vector3(base_x, 0.901, z), Vector3(base_x, 2.666, z),
		Vector3(base_x, 2.731, z - 0.012), Vector3(base_x, 2.780, z - 0.047),
		Vector3(rail_x, OVERHEAD_RAIL_Y, z - 0.11)], 0.016, _safety, 10)
	_disc(Vector3(base_x, 0.911, z), 0.027, 0.019, _black_tube, Basis.IDENTITY, 8)
	_disc(Vector3(base_x, 1.699, z), 0.023, 0.076, _black_tube, Basis.IDENTITY, 8)


func _seat_tag(x: float, z: float) -> void:
	var plaque := Vector3(x, 2.662, z - 0.075)
	_box(plaque, Vector3(0.212, 0.080, 0.009), _black_tube)
	_box(plaque + Vector3(0, 0.050, 0), Vector3(0.024, 0.034, 0.018), _steel)
	_tube([plaque + Vector3(0, 0.062, 0), Vector3(x * 0.815, OVERHEAD_RAIL_Y, z - 0.10)],
		0.006, _steel)
	var label := Rect2(0.515, 0.553, 0.464, 0.255)
	_decal(plaque + Vector3(0, 0, 0.005), Vector2(0.212, 0.080), label, _enamel, Basis.IDENTITY)
	_decal(plaque - Vector3(0, 0, 0.005), Vector2(0.212, 0.080), label, _enamel, Basis(Vector3.UP, PI))


func _grab_handle(x: float, z: float) -> void:
	_box(Vector3(x, OVERHEAD_RAIL_Y - 0.012, z), Vector3(0.035, 0.040, 0.032), _steel)
	_tube([Vector3(x, OVERHEAD_RAIL_Y - 0.028, z), Vector3(x, OVERHEAD_RAIL_Y - 0.058, z)],
		0.009, _black_tube)
	var loop: PackedVector3Array = []
	for index in 12:
		var angle := TAU * float(index) / 12.0
		var drop := (1.0 - cos(angle)) * 0.5
		loop.append(Vector3(x, OVERHEAD_RAIL_Y - 0.054 - 0.237 * drop,
			z + sin(angle) * (0.023 + 0.054 * drop)))
	_tube(loop, 0.008, _black_tube, 4, true)


func _driver_station() -> void:
	var driver_seat := Vector3(0.82, 1.25, -3.76)
	_append(_pad(Vector3(0.46, 0.433, 0.108), 0.049, 0.018, true), _upholstery,
		driver_seat, Basis(Vector3.RIGHT, PI / 2.0))
	_append(_pad(Vector3(0.46, 0.477, 0.094), 0.045, 0.016, true), _upholstery,
		driver_seat + Vector3(0, 0.22, 0.172), Basis(Vector3.RIGHT, 0.10))
	_box(driver_seat + Vector3(0, -0.216, 0), Vector3(0.24, 0.26, 0.22), _rubber)
	_box(driver_seat + Vector3(0, -0.332, 0), Vector3(0.34, 0.023, 0.34), _steel)
	_tube([driver_seat + Vector3(-0.13, -0.10, -0.17), driver_seat + Vector3(-0.21, -0.10, -0.20)],
		0.009, _steel)
	_box(driver_seat + Vector3(-0.219, -0.10, -0.20), Vector3(0.043, 0.019, 0.026), _rubber)
	_inner_cab_panels()
	_instrument_cluster()
	_driver_overhead_fittings()
	_steering_wheel()
	for x: float in [0.676, 0.795, 0.915]:
		_tube([Vector3(x, 1.22, -4.255), Vector3(x, 1.028, -4.06)], 0.013, _steel)
		var pedal := Vector3(x, 1.024, -4.044)
		var pedal_basis := Basis(Vector3.RIGHT, -0.40)
		_box(pedal, Vector3(0.071, 0.064, 0.024), _rubber, pedal_basis)
		for y: float in [-0.014, 0.0, 0.014]:
			_decal(pedal + pedal_basis * Vector3(0, y, 0.013), Vector2(0.060, 0.005),
				Rect2(0, 0, 1, 1), _steel, pedal_basis)
	_cab_levers()
	_cab_partition()


func _driver_overhead_fittings() -> void:
	# The hardwired switch strip is bolted above the driver's sliding side glass.
	const MOUNT := Vector3(1.136, 2.725, -3.566)
	_box(MOUNT, Vector3(0.025, 0.135, 0.495), _cab_yellow)
	_box(MOUNT - Vector3(0.018, 0, 0), Vector3(0.018, 0.087, 0.394), _rubber)
	for index in 7:
		var switch_z := MOUNT.z - 0.149 + index * 0.048
		_box(Vector3(1.104, 2.722, switch_z), Vector3(0.016, 0.032, 0.028), _steel)
		_box(Vector3(1.093, 2.719, switch_z), Vector3(0.015, 0.020, 0.019), _black_tube)
	_tube([Vector3(1.147, 2.748, -3.326), Vector3(1.149, 2.746, -3.225),
		Vector3(1.149, 2.754, -3.139)], 0.005, _black_tube)


func _instrument_cluster() -> void:
	var pod_basis := Basis(Vector3.RIGHT, -0.36)
	var pod_center := Vector3(0.83, 1.507, -4.181)
	_append(_pad(Vector3(0.645, 0.295, 0.170), 0.045, 0.020, true), _cab_yellow,
		pod_center + Vector3(0, -0.024, -0.034), pod_basis)
	_append(_pad(Vector3(0.59, 0.255, 0.158), 0.037, 0.021, true), _rubber, pod_center, pod_basis)
	_decal(pod_center + pod_basis.z * 0.0795, Vector2(0.495, 0.195),
		Rect2(0.017, 0.029, 0.472, 0.397), _enamel, pod_basis)
	# The needle faces sit behind individual pressed metal rings in the angled pod.
	for gauge: Vector3 in [Vector3(73, 53, 32), Vector3(152, 53, 30),
			Vector3(212, 43, 13), Vector3(212, 77, 13)]:
		var at := Vector2((gauge.x - 8.704) * 0.002048 - 0.2475,
			0.0975 - (gauge.y - 7.424) * 0.001919)
		var ring: PackedVector3Array = []
		for index in 24:
			var angle := TAU * float(index) / 24.0
			var offset := Vector2(cos(angle) * 0.002048, sin(angle) * 0.001919) * gauge.z
			ring.append(pod_center + pod_basis * Vector3(at.x + offset.x, at.y + offset.y, 0.083))
		_tube(ring, 0.0029, _steel, 5, true)
	for x: float in [-0.22, 0.22]:
		for y: float in [-0.077, 0.076]:
			_cab_screw(pod_center + pod_basis * Vector3(x, y, 0.080), pod_basis)
	_tube([Vector3(1.025, 1.437, -4.097), Vector3(1.063, 1.421, -4.084),
		Vector3(1.074, 1.337, -4.045), Vector3(1.043, 1.302, -4.035)], 0.006, _rubber)
	_box(Vector3(1.066, 1.386, -4.072), Vector3(0.023, 0.026, 0.018), _steel)


func _cab_partition() -> void:
	_tube([Vector3(0.52, 0.902, -3.38), Vector3(0.52, 1.61, -3.38),
		Vector3(0.57, 1.66, -3.38), Vector3(1.155, 1.66, -3.38)], 0.019, _steel, 9)
	_tube([Vector3(0.53, 1.31, -3.38), Vector3(1.155, 1.31, -3.38)], 0.013, _steel, 8)
	_box(Vector3(0.52, 0.911, -3.38), Vector3(0.072, 0.020, 0.079), _steel)
	# The hand pull returns into two brackets on the existing divider upright.
	for y: float in [1.306, 1.578]:
		_box(Vector3(0.52, y, -3.37), Vector3(0.039, 0.040, 0.032), _steel)
	_tube([Vector3(0.52, 1.306, -3.359), Vector3(0.52, 1.326, -3.331),
		Vector3(0.52, 1.352, -3.316), Vector3(0.52, 1.532, -3.316),
		Vector3(0.52, 1.558, -3.331), Vector3(0.52, 1.578, -3.359)], 0.012, _black_tube, 10)
	_box(Vector3(0.846, 1.103, -3.394), Vector3(0.582, 0.376, 0.021), _black_tube)
	_append(_pad(Vector3(0.522, 0.218, 0.018), 0.026, 0.007), _cab_lower_paint,
		Vector3(0.846, 1.165, -3.380))
	for x: float in [0.606, 1.086]:
		_cab_screw(Vector3(x, 1.234, -3.369), Basis.IDENTITY)
	var minimum := Vector2(0.553, 1.314)
	var maximum := Vector2(1.153, 1.898)
	for x: float in [minimum.x, maximum.x]:
		_box(Vector3(x, 1.606, -3.395), Vector3(0.026, 0.605, 0.036), _steel)
	for y: float in [minimum.y, maximum.y]:
		_box(Vector3(0.853, y, -3.395), Vector3(0.612, 0.026, 0.035), _steel)
	# Open expanded metal; each diagonal ends in the frame rather than in mid-air.
	for direction: float in [-0.60, 0.60]:
		for index in 14:
			var intercept := minimum.x - 0.365 + float(index) * 0.104
			var t0 := (minimum.x - intercept) / direction
			var t1 := (maximum.x - intercept) / direction
			var begin := maxf(0.0, minf(t0, t1))
			var end := minf(maximum.y - minimum.y, maxf(t0, t1))
			if end - begin > 0.015:
				var z := -3.394 + signf(direction) * 0.0018
				_tube([Vector3(intercept + direction * begin, minimum.y + begin, z),
					Vector3(intercept + direction * end, minimum.y + end, z)], 0.0038, _steel, 5)


func _inner_cab_panels() -> void:
	# Pressed steel pieces cross the scuttle, then turn at the knee line into the footwell.
	for edge: Vector2 in [Vector2(-1.047, -0.282), Vector2(-0.275, 0.478), Vector2(0.485, 1.047)]:
		var front := -4.058 if edge.x < -0.50 else -4.031
		var fold := -4.052 if edge.x < -0.50 else front - 0.009
		var upper := PackedVector2Array([Vector2(1.545, -4.452), Vector2(1.482, -4.393),
			Vector2(1.452, -4.134), Vector2(1.438, fold), Vector2(1.385, front)])
		_folded_cab_sheet(edge, upper, _cab_yellow)
		_folded_cab_sheet(edge, PackedVector2Array([Vector2(1.385, front), Vector2(1.241, front),
			Vector2(1.201, -4.056), Vector2(1.111, -4.055)]), _cab_lower_paint)
	for x: float in [-0.278, 0.481]:
		_folded_cab_sheet(Vector2(x - 0.0045, x + 0.0045), PackedVector2Array([Vector2(1.543, -4.452),
			Vector2(1.480, -4.393), Vector2(1.450, -4.134), Vector2(1.436, -4.056)]), _black_tube)
		_box(Vector3(x, 1.287, -4.034), Vector3(0.011, 0.188, 0.009), _black_tube)
	var lid_basis := Basis(Vector3.RIGHT, -1.46)
	_inspection_cover(Vector3(-0.603, 1.474, -4.267), lid_basis)
	_cab_switch_panel(Vector3(0.029, 1.473, -4.242), lid_basis)
	var lower_hatch := Vector3(-0.570, 1.310, -4.052)
	_append(_pad(Vector3(0.425, 0.140, 0.013), 0.024, 0.006), _cab_yellow, lower_hatch)
	for x: float in [-0.177, 0.177]:
		for y: float in [-0.047, 0.047]:
			_cab_screw(lower_hatch + Vector3(x, y, 0.007), Basis.IDENTITY)
	_box(lower_hatch + Vector3(0, 0.029, 0.007), Vector3(0.085, 0.012, 0.009), _steel)
	# Window reveals retain separate folded liners, rubber glass seals and visible screw heads.
	_box(Vector3(0, 1.561, -4.445), Vector3(2.256, 0.075, 0.023), _cab_yellow)
	_box(Vector3(0, 2.669, -4.447), Vector3(2.256, 0.105, 0.016), _cab_yellow)
	for x: float in [-1.105, 0.0, 1.105]:
		_box(Vector3(x, 2.112, -4.450), Vector3(0.094, 1.150, 0.015), _cab_yellow)
		for y: float in [1.626, 2.587]:
			_cab_screw(Vector3(x, y, -4.441), Basis.IDENTITY)
	for z: float in [-4.171, -3.622, -2.856]:
		_box(Vector3(1.229, 1.919, z), Vector3(0.034, 1.363, 0.062), _cab_yellow)
	for y: float in [1.265, 2.594]:
		_box(Vector3(1.224, y, -3.521), Vector3(0.035, 0.071, 1.329), _cab_yellow)


func _folded_cab_sheet(edge: Vector2, profile: PackedVector2Array, material: Material) -> void:
	var distances := PackedFloat32Array([0.0])
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for index in profile.size() - 1:
		distances.append(distances[-1] + profile[index].distance_to(profile[index + 1]))
	var length := distances[-1]
	for index in profile.size() - 1:
		var start := profile[index]
		var end := profile[index + 1]
		var normal := Vector3(0, end.y - start.y, start.x - end.x).normalized()
		var corners := PackedVector3Array([Vector3(edge.x, start.x, start.y),
			Vector3(edge.y, start.x, start.y), Vector3(edge.y, end.x, end.y), Vector3(edge.x, end.x, end.y)])
		var uv := PackedVector2Array([Vector2(0, distances[index] / length), Vector2(1, distances[index] / length),
			Vector2(1, distances[index + 1] / length), Vector2(0, distances[index + 1] / length)])
		for corner: int in [0, 1, 2, 0, 2, 3]:
			surface.set_normal(normal)
			surface.set_uv(uv[corner])
			surface.add_vertex(corners[corner])
	surface.index()
	_append(surface.commit(), material, Vector3.ZERO)


func _inspection_cover(at: Vector3, basis: Basis) -> void:
	_append(_pad(Vector3(0.557, 0.213, 0.014), 0.026, 0.006), _black_tube, at, basis)
	_append(_pad(Vector3(0.545, 0.202, 0.015), 0.024, 0.006), _cab_yellow, at + basis.z * 0.008, basis)
	_box(at + basis * Vector3(-0.047, -0.01, 0.017), Vector3(0.256, 0.136, 0.007), _rubber, basis)
	for index in 6:
		var y := -0.068 + float(index) * 0.020
		var slat := basis * Basis(Vector3.RIGHT, -0.24)
		_box(at + basis * Vector3(-0.047, y, 0.024), Vector3(0.247, 0.013, 0.005), _cab_yellow, slat)
	for x: float in [-0.188, 0.188]:
		_box(at + basis * Vector3(x, 0.088, 0.020), Vector3(0.048, 0.036, 0.008), _steel, basis)
		_tube([at + basis * Vector3(x - 0.024, 0.091, 0.026),
			at + basis * Vector3(x + 0.024, 0.091, 0.026)], 0.005, _steel)
		_cab_screw(at + basis * Vector3(x, -0.078, 0.0155), basis)


func _cab_switch_panel(at: Vector3, basis: Basis) -> void:
	_append(_pad(Vector3(0.303, 0.108, 0.019), 0.016, 0.006), _black_tube, at, basis)
	for i in 4:
		var x := -0.081 + i * 0.043
		_box(at + basis * Vector3(x, -0.006, 0.013), Vector3(0.025, 0.035, 0.010), _steel, basis)
		_box(at + basis * Vector3(x, -0.004, 0.022), Vector3(0.018, 0.025, 0.011), _rubber,
			basis * Basis(Vector3.RIGHT, 0.25 if i % 2 == 0 else -0.25))
	_disc(at + basis * Vector3(0.116, 0.016, 0.014), 0.011, 0.008, _safety,
		basis * Basis(Vector3.RIGHT, PI / 2.0), 12)
	_cab_screw(at + basis * Vector3(-0.125, -0.031, 0.010), basis)
	_cab_screw(at + basis * Vector3(0.124, -0.031, 0.010), basis)


func _cab_screw(at: Vector3, basis: Basis) -> void:
	_disc(at, 0.0062, 0.0036, _steel, basis * Basis(Vector3.RIGHT, PI / 2.0), 8)
	_decal(at + basis.z * 0.0022, Vector2(0.0068, 0.0015), Rect2(0, 0, 1, 1), _rubber, basis)


func _cab_levers() -> void:
	var knob := Vector3(0.593, 1.561, -3.642)
	_box(Vector3(0.568, 0.937, -3.657), Vector3(0.076, 0.062, 0.105), _rubber)
	_tube([Vector3(0.568, 0.944, -3.657), Vector3(0.571, 1.233, -3.657),
		Vector3(0.588, 1.471, -3.647), knob - Vector3(0, 0.022, 0)], 0.009, _steel, 10)
	_append(_pad(Vector3(0.054, 0.058, 0.054), 0.026, 0.019, true), _gear_blue, knob)
	var brake_lever := Vector3(0.347, 1.561, -4.084)
	_box(Vector3(0.292, 1.446, -4.213), Vector3(0.059, 0.031, 0.065), _black_tube)
	_tube([Vector3(0.292, 1.452, -4.213), Vector3(0.306, 1.527, -4.127), brake_lever],
		0.009, _cab_yellow, 8)
	_tube([brake_lever, brake_lever + Vector3(0.064, 0.009, 0.018)], 0.014, _rubber, 10)


func _steering_wheel() -> void:
	var plane := Basis(Vector3.RIGHT, STEERING_TILT)
	var axle := plane.z
	var column_basis := plane * Basis(Vector3.RIGHT, PI / 2.0)
	var ring: PackedVector3Array = []
	for index in 48:
		var angle := TAU * float(index) / 48.0
		var rim := Vector3(STEERING_RADIUS * cos(angle), STEERING_RADIUS * sin(angle), 0)
		ring.append(STEERING_CENTER + plane * rim)
	_tube(ring, STEERING_RIM_RADIUS, _rubber, 11, true)
	# The fixed jacket and its stepped shaft are concentric with the rim and seat.
	_disc(STEERING_CENTER - axle * 0.274, 0.035, 0.306, _steel, column_basis, 16)
	_disc(STEERING_CENTER - axle * 0.381, 0.060, 0.026, _steel, column_basis, 14)
	_disc(STEERING_CENTER - axle * 0.089, 0.028, 0.128, _steel, column_basis, 14)
	_disc(STEERING_CENTER - axle * 0.035, 0.045, 0.028, _black_tube, column_basis, 14)
	var spoke := _pad(Vector3(0.181, 0.045, 0.028), 0.015, 0.007, true)
	for angle: float in [0.10, PI - 0.10, -PI / 2.0]:
		var radial := Basis(Vector3.BACK, angle)
		var center := STEERING_CENTER + plane * (radial.x * 0.136 - Vector3.BACK * 0.011)
		_append(spoke, _steel, center, plane * radial)
	_disc(STEERING_CENTER - axle * 0.006, 0.053, 0.041, _black_tube, column_basis, 20)
	_append(_pad(Vector3(0.098, 0.075, 0.017), 0.024, 0.005, true), _rubber,
		STEERING_CENTER + axle * 0.020, plane)
	_disc(STEERING_CENTER + axle * 0.030, 0.018, 0.0035, _black_tube, column_basis, 14)
	var stalk_start := STEERING_CENTER - axle * 0.136
	var stalk_end := stalk_start + Vector3(-0.174, -0.006, -0.012)
	_tube([stalk_start, stalk_end], 0.007, _steel, 10)
	_append(_pad(Vector3(0.059, 0.023, 0.027), 0.008, 0.005, true), _rubber, stalk_end)


func _print_atlas() -> StandardMaterial3D:
	# Opaque original enamel graphics baked together to retain one texture and material section.
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="512" height="256">'
	svg += '<rect width="512" height="256" fill="#292d2e"/>'
	svg += '<rect x="11" y="9" width="237" height="96" rx="12" fill="#171d20" stroke="#656767" stroke-width="3"/>'
	for dial: Array in [[73, 53, 32, 0.78], [152, 53, 30, 0.28], [212, 43, 13, 0.58], [212, 77, 13, 0.68]]:
		svg += _dial(Vector2(dial[0], dial[1]), dial[2], dial[3])
	for index in 4:
		var color := ["#924434", "#a0762e", "#7b8d51", "#68452f"][index] as String
		svg += '<rect x="%d" y="90" width="8" height="5" rx="1" fill="%s"/>' % [113 + 12 * index, color]
	svg += '<rect x="266" y="8" width="234" height="53" rx="2" fill="#d4cbb2" stroke="#a34e44" stroke-width="2"/>'
	svg += _outlined_label("EMERGENCY EXIT", Vector2(383, 45), Vector2(193, 12), "#8a302d")
	svg += '<rect x="266" y="73" width="234" height="52" rx="2" fill="#d9cfb7" stroke="#88715f" stroke-width="2"/>'
	svg += _outlined_label("PLEASE HOLD THE RAIL", Vector2(383, 110), Vector2(205, 12), "#454037")
	svg += '<rect x="265" y="142" width="235" height="65" rx="3" fill="#30576a" stroke="#aa9871" stroke-width="2"/>'
	svg += '<rect x="266" y="188" width="233" height="18" fill="#b99b55"/>'
	svg += _outlined_label("RESERVED SEAT", Vector2(383, 196), Vector2(201, 10), "#343b3b")
	var raster := Image.new()
	if raster.load_svg_from_string(svg + "</svg>") != OK:
		push_error("Could not rasterize the classic BEST interior markings.")
		return _rubber
	_paint_marathi_labels(raster)
	return _image_finish(raster, 0.71)


func _paint_marathi_labels(raster: Image) -> void:
	var mask := Image.new()
	if mask.load_png_from_buffer(Marshalls.base64_to_raw(MARATHI_MASK_PNG)) != OK:
		push_error("Could not load the Marathi BEST interior lettering masks.")
		return
	for y in mask.get_height():
		var ink := Color("8a302d")
		if y >= 120:
			ink = Color("e8e4d6")
		elif y >= 53:
			ink = Color("833b37")
		for x in mask.get_width():
			var opacity := mask.get_pixel(x, y).r
			if opacity > 0.0:
				raster.set_pixel(x + 275, y + 11, raster.get_pixel(x + 275, y + 11).lerp(ink, opacity))


func _dial(center: Vector2, radius: float, reading: float) -> String:
	var svg := '<circle cx="%.1f" cy="%.1f" r="%.1f" stroke="#9b9c8d" stroke-width="2" fill="#282d2e"/>' % [
		center.x, center.y, radius]
	for tick in 11:
		var angle := lerpf(2.39, 7.03, float(tick) / 10.0)
		var direction := Vector2(cos(angle), sin(angle))
		var outside := center + direction * (radius - 4.0)
		var inside := center + direction * (radius - (8.0 if tick % 2 == 0 else 6.0))
		svg += '<path d="M%.1f %.1fL%.1f %.1f" stroke="#e4dcbd" stroke-width="1"/>' % [
			outside.x, outside.y, inside.x, inside.y]
	var angle := lerpf(2.39, 7.03, reading)
	var tip := center + Vector2(cos(angle), sin(angle)) * (radius - 5.0)
	svg += '<path d="M%.1f %.1fL%.1f %.1f" stroke="#dc6949" stroke-width="1.8"/>' % [
		center.x, center.y, tip.x, tip.y]
	return svg + '<circle cx="%.1f" cy="%.1f" r="2.4" fill="#b6b5a8"/>' % [center.x, center.y]


func _outlined_label(label: String, at: Vector2, maximum: Vector2, ink: String) -> String:
	var lettering := TextMesh.new()
	lettering.font = LETTERING
	lettering.font_size = 36
	lettering.depth = 0.0
	lettering.curve_step = 3.0
	lettering.text = label
	var bounds := lettering.get_aabb()
	if bounds.size.x <= 0.0 or bounds.size.y <= 0.0:
		return ""
	var fit := minf(maximum.x / bounds.size.x, maximum.y / bounds.size.y)
	var center := Vector2(bounds.get_center().x, bounds.get_center().y)
	var corners := lettering.get_faces()
	var paths := PackedStringArray()
	for index in range(0, corners.size(), 3):
		var a := at + (Vector2(corners[index].x, corners[index].y) - center) * Vector2(fit, -fit)
		var b := at + (Vector2(corners[index + 1].x, corners[index + 1].y) - center) * Vector2(fit, -fit)
		var c := at + (Vector2(corners[index + 2].x, corners[index + 2].y) - center) * Vector2(fit, -fit)
		if (b - a).cross(c - a) < 0.0:
			var swap := b
			b = c
			c = swap
		paths.append("M%.2f %.2fL%.2f %.2fL%.2f %.2fZ" % [a.x, a.y, b.x, b.y, c.x, c.y])
	return '<path fill="%s" d="%s"/>' % [ink, "".join(paths)]


func _image_finish(image: Image, roughness: float) -> StandardMaterial3D:
	image.generate_mipmaps()
	var finish := StandardMaterial3D.new()
	finish.roughness = roughness
	finish.albedo_texture = ImageTexture.create_from_image(image)
	return finish


func _append(mesh: Mesh, material: Material, at: Vector3, basis := Basis.IDENTITY) -> void:
	if not _surfaces.has(material):
		var surface := SurfaceTool.new()
		surface.begin(Mesh.PRIMITIVE_TRIANGLES)
		surface.set_material(material)
		_surfaces[material] = surface
	_surfaces[material].append_from(mesh, 0, Transform3D(basis, at))


func _box(at: Vector3, size: Vector3, material: Material, basis := Basis.IDENTITY) -> void:
	var mesh: Mesh = SurfaceDetail.cab_panel_box() if material in [_cab_yellow, _cab_lower_paint] else _unit_box
	_append(mesh, material, at, basis * Basis.from_scale(size))


func _disc(at: Vector3, radius: float, height: float, material: Material, basis: Basis,
		segments: int) -> void:
	var cylinder := CylinderMesh.new()
	cylinder.height = height
	cylinder.top_radius = radius
	cylinder.bottom_radius = radius
	cylinder.radial_segments = segments
	cylinder.rings = 0
	_append(cylinder, material, at, basis)


func _decal(at: Vector3, size: Vector2, region: Rect2, material: Material, basis: Basis) -> void:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var corners := [Vector2(-0.5, 0.5), Vector2(0.5, 0.5), Vector2(0.5, -0.5), Vector2(-0.5, -0.5)]
	for index: int in [0, 1, 2, 0, 2, 3]:
		var corner: Vector2 = corners[index]
		surface.set_normal(Vector3.BACK)
		surface.set_uv(region.position + Vector2(corner.x + 0.5, 0.5 - corner.y) * region.size)
		surface.add_vertex(Vector3(corner.x * size.x, corner.y * size.y, 0))
	surface.index()
	_append(surface.commit(), material, at, basis)


func _pad(size: Vector3, radius: float, bevel: float, bevel_both := false) -> ArrayMesh:
	# Upholstered outside edges retain their contoured profile. The edge under the
	# cushion or behind the seatback panel uses a shared ring along the shell.
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var outline: PackedVector3Array = []
	var normals: PackedVector3Array = []
	var half_size := size * 0.5
	for corner in 4:
		var turn := float(corner) * PI / 2.0
		var signs := Vector2(cos(turn + PI / 4.0), sin(turn + PI / 4.0)).sign()
		for step in 3:
			var angle := turn + float(step) * PI / 4.0
			var normal := Vector3(cos(angle), sin(angle), 0.0)
			normals.append(normal)
			outline.append(Vector3(signs.x * (half_size.x - radius), signs.y * (half_size.y - radius), 0.0)
				+ normal * radius)
	var sections := [[-half_size.z, bevel, -1.0], [-half_size.z + bevel, 0.0, 0.0]]
	if bevel_both:
		sections.append([half_size.z - bevel, 0.0, 0.0])
	sections.append([half_size.z, bevel if bevel_both else 0.0, 1.0 if bevel_both else 0.0])
	for section: Array in sections:
		for index in outline.size():
			var point := outline[index] - normals[index] * float(section[1])
			point.z = section[0]
			var normal := (normals[index] + Vector3.BACK * float(section[2])).normalized()
			_add_vertex(surface, point, normal, size)
	var count := outline.size()
	for plane in sections.size() - 1:
		for index in count:
			var next := (index + 1) % count
			for vertex: int in [plane * count + index, (plane + 1) * count + index, plane * count + next,
					plane * count + next, (plane + 1) * count + index, (plane + 1) * count + next]:
				surface.add_index(vertex)
	for side: float in [-1.0, 1.0]:
		var normal := Vector3.BACK * side
		var cap_base := count * (sections.size() if side < 0.0 else sections.size() + 1)
		var inset := bevel if side < 0.0 or bevel_both else 0.0
		for index in count:
			var point := outline[index] - normals[index] * inset
			point.z = side * half_size.z
			_add_vertex(surface, point, normal, size)
		for index in range(1, count - 1):
			surface.add_index(cap_base)
			surface.add_index(cap_base + index + (1 if side > 0.0 else 0))
			surface.add_index(cap_base + index + (0 if side > 0.0 else 1))
	return surface.commit()


func _add_vertex(surface: SurfaceTool, point: Vector3, normal: Vector3, size: Vector3) -> void:
	surface.set_normal(normal)
	surface.set_uv(Vector2(point.x / size.x + 0.5, 0.5 - point.y / size.y))
	surface.add_vertex(point)


func _tube(points: PackedVector3Array, radius: float, material: Material, segments := 6,
		closed := false) -> void:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var count := points.size()
	var tangents: PackedVector3Array = []
	for index in count:
		var before := (index + count - 1) % count if closed else maxi(index - 1, 0)
		var after := (index + 1) % count if closed else mini(index + 1, count - 1)
		tangents.append((points[after] - points[before]).normalized())
	# A reference away from all tangents prevents the tube section from turning inside out.
	var reference := Vector3.UP
	var best_alignment := 2.0
	for axis: Vector3 in [Vector3.UP, Vector3.RIGHT, Vector3.BACK]:
		var alignment := 0.0
		for forward: Vector3 in tangents:
			alignment = maxf(alignment, absf(axis.dot(forward)))
		if alignment < best_alignment:
			best_alignment = alignment
			reference = axis
	for index in count:
		var forward := tangents[index]
		var side := reference.slide(forward).normalized()
		var up := forward.cross(side)
		for part in segments:
			var angle := TAU * float(part) / float(segments)
			var normal := cos(angle) * side + sin(angle) * up
			surface.set_normal(normal)
			surface.set_uv(Vector2(float(part) / float(segments), float(index) / maxf(float(count - 1), 1.0)))
			surface.add_vertex(points[index] + normal * radius)
	for index in (count if closed else count - 1):
		var next_ring := ((index + 1) % count) * segments
		for part in segments:
			var start := index * segments
			var next_part := (part + 1) % segments
			for vertex: int in [start + part, next_ring + part, start + next_part, start + next_part,
					next_ring + part, next_ring + next_part]:
				surface.add_index(vertex)
	_append(surface.commit(), material, Vector3.ZERO)
