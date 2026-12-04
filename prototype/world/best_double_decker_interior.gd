extends RefCounted
## Two-deck fitout for the classic BEST coach, drawn in coach-local metres.

const SurfaceDetail := preload("res://world/arrival_bus_surface_detail.gd")
const Lettering := preload("res://startup/art/NotoSansDevanagari.ttf")
const LOWER_DECK := 0.78
const UPPER_DECK := 2.77
const STAIR_FRONT := 1.05
const STAIR_BACK := 3.55
const HATCH_BACK := 3.99
const STAIR_LEFT := 0.12
const STAIR_RIGHT := 1.22
const STAIR_WIDTH := STAIR_RIGHT - STAIR_LEFT
const STAIR_CENTER := (STAIR_LEFT + STAIR_RIGHT) * 0.5
const STEPS := 10
const RUN := (STAIR_BACK - STAIR_FRONT) / STEPS
const RISE := (UPPER_DECK - LOWER_DECK) / STEPS
const ENTRY_FRONT := 2.91
const ENTRY_BACK := 4.34

var _surfaces: Dictionary[Material, SurfaceTool] = {}
var _unit_box := BoxMesh.new()
var _mint: StandardMaterial3D
var _liner: StandardMaterial3D
var _floor: StandardMaterial3D
var _tread: StandardMaterial3D
var _vinyl: StandardMaterial3D
var _reserved: StandardMaterial3D
var _metal: StandardMaterial3D
var _rubber: StandardMaterial3D
var _brass: StandardMaterial3D
var _amber: StandardMaterial3D
var _lens: StandardMaterial3D
var _instrument_ink: StandardMaterial3D
var _needle: StandardMaterial3D
var _enamel: StandardMaterial3D
var _gear: StandardMaterial3D


static func build(root: Node3D) -> void:
	var interior := new()
	interior._make_finishes()
	interior._decks()
	interior._rear_bulkheads()
	interior._stairs()
	interior._seats()
	interior._saloon_fittings()
	interior._driver_station()

	var mesh := ArrayMesh.new()
	mesh.resource_name = "BESTDoubleDeckerInterior"
	for surface: SurfaceTool in interior._surfaces.values():
		surface.commit(mesh)
	var visual := MeshInstance3D.new()
	visual.name = "TwoDeckInterior"
	visual.mesh = mesh
	root.add_child(visual)


func _make_finishes() -> void:
	_mint = _finish("Sage painted steel", "779383", 0.57, 0.12)
	SurfaceDetail.apply(_mint, SurfaceDetail.Kind.PAINT)
	_liner = _finish("Warm cream headliner", "d9d8c6", 0.62, 0.17)
	_floor = _finish("Ribbed brushed aluminium floor", "797b72", 0.65, 0.38)
	SurfaceDetail.apply(_floor, SurfaceDetail.Kind.FLOOR)
	_tread = _finish("Embossed entry and stair tread", "91928b", 0.73, 0.48)
	SurfaceDetail.apply(_tread, SurfaceDetail.Kind.DIAMOND_PLATE)
	_vinyl = _finish("Dark petrol seat vinyl", "264245", 0.54, 0.0)
	_reserved = _finish("Oxblood priority seat vinyl", "663e3b", 0.58, 0.0)
	for seat: StandardMaterial3D in [_vinyl, _reserved]:
		SurfaceDetail.apply(seat, SurfaceDetail.Kind.UPHOLSTERY)
	_metal = _finish("Polished grab rail steel", "aaaead", 0.32, 0.62)
	_rubber = _finish("Black rubber edge trim", "262928", 0.74, 0.0)
	_brass = _finish("Aged bronze hardware", "9e8050", 0.52, 0.56)
	_amber = _finish("Yellow stair handrails", "ba9b41", 0.51, 0.19)
	_lens = _finish("Ivory fluorescent diffuser", "e5e0c2", 0.32, 0.0)
	_lens.emission_enabled = true
	_lens.emission = Color("eee5bd")
	_lens.emission_energy_multiplier = 0.20
	_instrument_ink = _finish("Instrument ticks and screen print", "e9e1c7", 0.58, 0.05)
	_needle = _finish("Red instrument needles", "d0573c", 0.47, 0.0)
	_enamel = _finish("Pressed driver cab enamel", "749181", 0.54, 0.17)
	SurfaceDetail.apply(_enamel, SurfaceDetail.Kind.CAB_ENAMEL)
	_gear = _finish("Dark blue gear knob", "325775", 0.38, 0.0)


func _decks() -> void:
	_deck(-1.22, 1.22, -4.47, ENTRY_FRONT, LOWER_DECK)
	_deck(-0.81, 1.22, ENTRY_FRONT, ENTRY_BACK, LOWER_DECK)
	_deck(-1.22, 1.22, ENTRY_BACK, 4.47, LOWER_DECK)
	_deck(-1.22, 1.22, -4.47, STAIR_FRONT, UPPER_DECK)
	_deck(-1.22, STAIR_LEFT, STAIR_FRONT, HATCH_BACK, UPPER_DECK)
	_deck(-1.22, 1.22, HATCH_BACK, 4.47, UPPER_DECK)
	# Thin ceiling panels underside the deck. The hatch also clears the approach behind the stairs.
	_ceiling(-1.16, 1.16, -4.43, STAIR_FRONT, 2.691)
	_ceiling(-1.16, STAIR_LEFT, STAIR_FRONT, HATCH_BACK, 2.691)
	_ceiling(-1.16, 1.16, HATCH_BACK, 4.43, 2.691)
	_ceiling(-0.81, 0.81, -4.39, 4.40, 4.654)
	_inner_panels(-1.198, -4.13, ENTRY_FRONT - 0.040, LOWER_DECK, 1.49)
	_inner_panels(1.198, -4.13, 4.15, LOWER_DECK, 1.49)
	for x: float in [-1.198, 1.198]:
		_inner_panels(x, -4.14, 4.15, UPPER_DECK, 3.28)
	for level: float in [LOWER_DECK, UPPER_DECK]:
		var front := -3.10 if level == LOWER_DECK else -4.33
		var curb_end := ENTRY_FRONT if level == LOWER_DECK else 4.36
		_channel(-1.177, level + 0.034, front, curb_end, _mint)
		if level == LOWER_DECK:
			_channel(1.177, level + 0.034, front, 4.36, _mint)
		else:
			_channel(1.177, level + 0.034, front, STAIR_FRONT, _mint)
			_channel(1.177, level + 0.034, HATCH_BACK, 4.36, _mint)
		for x: float in [-1.11, 1.11]:
			var y := level + 0.020
			var z := front
			while z < 4.36:
				if x > 0.0 or level == UPPER_DECK or z < ENTRY_FRONT:
					if not (level == UPPER_DECK and x > 0.0 and z >= STAIR_FRONT and z < HATCH_BACK):
						_discs(Vector3(x, y, z), 0.005, 0.005, _metal, Basis.IDENTITY, 8)
				z += 0.36


func _deck(left: float, right: float, front: float, rear: float, height: float) -> void:
	_box(Vector3((left + right) * 0.5, height - 0.038, (front + rear) * 0.5),
		Vector3(right - left, 0.076, rear - front), _floor)


func _rear_bulkheads() -> void:
	# Solid inside faces meet the decks and the opaque edge of each rear sash.
	# The liner sits behind the side boarding opening and outside the clear glass area.
	const INNER_TAIL := 4.463
	for panel: Vector3 in [Vector3(LOWER_DECK - 0.018, 1.630, 2.072),
			Vector3(UPPER_DECK - 0.018, 3.350, 2.072)]:
		_box(Vector3(0, (panel.x + panel.y) * 0.5, INNER_TAIL),
			Vector3(panel.z, panel.y - panel.x, 0.025), _mint)
		_box(Vector3(0, panel.y - 0.015, INNER_TAIL - 0.013),
			Vector3(panel.z, 0.030, 0.021), _metal)
	_box(Vector3(0, 2.617, INNER_TAIL), Vector3(2.072, 0.162, 0.025), _liner)
	_box(Vector3(0, 4.494, INNER_TAIL), Vector3(2.072, 0.138, 0.025), _liner)
	_box(Vector3(0, 4.591, INNER_TAIL - 0.041), Vector3(1.58, 0.067, 0.063), _liner)


func _inner_panels(x: float, front: float, rear: float, deck: float, top: float) -> void:
	# The pressed interior liner finishes below the sash and behind the passenger envelope.
	var length := rear - front
	var count := ceili(length / 1.43)
	var section := length / count
	var bottom := deck + 0.022
	var height := top - bottom
	for panel in count:
		var z := front + (panel + 0.5) * section
		_box(Vector3(x, (top + bottom) * 0.5, z), Vector3(0.006, height, section - 0.003), _mint)
		for fraction: float in [-0.46, 0.46]:
			_discs(Vector3(x - signf(x) * 0.0035, top - 0.032, z + fraction * section),
				0.0044, 0.0025, _metal, Basis(Vector3.BACK, PI / 2.0), 8)
	_box(Vector3(x - signf(x) * 0.010, top - 0.010, (front + rear) * 0.5),
		Vector3(0.022, 0.022, length), _liner)


func _ceiling(left: float, right: float, front: float, rear: float, height: float) -> void:
	var x := (left + right) * 0.5
	_box(Vector3(x, height, (front + rear) * 0.5), Vector3(right - left, 0.014, rear - front), _liner)
	var z := front + 0.48
	while z < rear - 0.12:
		_box(Vector3(x, height - 0.008, z), Vector3(right - left - 0.045, 0.004, 0.021), _metal)
		z += 0.79


func _stairs() -> void:
	_boarding_tread(-1.30, -1.10, 0.26, 0.0)
	_boarding_tread(-1.10, -0.87, 0.52, 0.26)
	_boarding_tread(-0.87, -0.81, LOWER_DECK, 0.52)
	# The old platform has a folded jamb, a narrow black seal and exposed fixings.
	for z: float in [ENTRY_FRONT - 0.020, ENTRY_BACK + 0.016]:
		_box(Vector3(-1.242, 1.593, z), Vector3(0.027, 2.006, 0.027), _metal)
		_box(Vector3(-1.225, 1.598, z), Vector3(0.016, 2.018, 0.016), _rubber)
		for y: float in [0.692, 1.204, 1.723, 2.220, 2.482]:
			_discs(Vector3(-1.259, y, z), 0.006, 0.005, _metal, Basis(Vector3.BACK, PI / 2.0), 8)
	for z: float in [3.00, 4.25]:
		var x := -1.17
		_tube([Vector3(x, 0.59, z), Vector3(x, 1.66, z),
			Vector3(x + 0.045, 1.75, z), Vector3(x + 0.10, 1.76, z)], 0.016, _amber)
		_discs(Vector3(x, 0.59, z), 0.036, 0.015, _metal, Basis.IDENTITY, 10)
		_discs(Vector3(x + 0.1, 1.76, z), 0.030, 0.022, _rubber,
			Basis(Vector3.BACK, PI / 2.0), 10)
	for i in STEPS:
		var top := LOWER_DECK + (i + 1) * RISE
		var center := STAIR_BACK - (i + 0.5) * RUN
		var nosing := center + RUN * 0.5 - 0.019
		_box(Vector3(STAIR_CENTER, top - 0.022, center), Vector3(STAIR_WIDTH, 0.044, RUN), _tread)
		_box(Vector3(STAIR_CENTER, top - RISE * 0.5, nosing + 0.005),
			Vector3(STAIR_WIDTH - 0.006, RISE - 0.006, 0.028), _mint)
		_box(Vector3(STAIR_CENTER, top - 0.0105, nosing),
			Vector3(STAIR_WIDTH + 0.002, 0.024, 0.036), _metal)
		for x: float in [0.18, 1.15]:
			_discs(Vector3(x, top + 0.001, nosing), 0.007, 0.004, _brass, Basis.IDENTITY, 8)
		for groove in 3:
			var z := nosing - 0.023 - groove * 0.014
			_box(Vector3(STAIR_CENTER, top + 0.0004, z),
				Vector3(STAIR_WIDTH - 0.076, 0.001, 0.006), _rubber)

	# Inside stringer follows the stair, while the upper deck guard protects the same cutout.
	for x: float in [0.137, 1.180]:
		var rear := Vector3(x, LOWER_DECK + 0.80, STAIR_BACK + 0.12)
		var front := Vector3(x, UPPER_DECK + 0.80, STAIR_FRONT)
		_tube([rear + Vector3(0, -0.13, 0.06), rear, front, front + Vector3(0, 0, -0.19)],
			0.018, _amber, 10)
		for i: int in [0, 3, 6, 9]:
			var top := LOWER_DECK + (i + 1) * RISE
			var z := STAIR_BACK - (i + 0.59) * RUN
			var rail_y := lerpf(front.y, rear.y, (z - front.z) / (rear.z - front.z))
			_tube([Vector3(x, top, z), Vector3(x, rail_y, z)], 0.013, _mint)
			_discs(Vector3(x, top + 0.007, z), 0.027, 0.014, _metal, Basis.IDENTITY, 9)
	_guard(Vector3(0.083, UPPER_DECK, STAIR_FRONT + 0.035), Vector3(0.083, UPPER_DECK, HATCH_BACK))
	_guard(Vector3(0.083, UPPER_DECK, HATCH_BACK), Vector3(1.168, UPPER_DECK, HATCH_BACK))
	_plate("PLEASE HOLD THE RAIL", Vector3(1.161, 1.6, 3.81), 0.33, Basis(Vector3.UP, -PI / 2.0))
	_plate("UPPER DECK", Vector3(1.157, 3.732, 1.49), 0.28, Basis(Vector3.UP, -PI / 2.0))


func _boarding_tread(left: float, right: float, top: float, previous: float) -> void:
	var center := (left + right) * 0.5
	var z := (ENTRY_FRONT + ENTRY_BACK) * 0.5
	var length := 1.35
	_box(Vector3(center, (top + previous) * 0.5 - 0.006, z),
		Vector3(right - left, top - previous - 0.012, length), _mint)
	_box(Vector3(center, top - 0.012, z), Vector3(right - left, 0.024, length), _tread)
	_box(Vector3(left + 0.013, top - 0.0085, z), Vector3(0.026, 0.020, length), _metal)
	for along: float in [-0.61, -0.26, 0.26, 0.61]:
		_discs(Vector3(left + 0.027, top + 0.001, z + along), 0.006, 0.004, _brass,
			Basis.IDENTITY, 8)


func _guard(start: Vector3, finish: Vector3) -> void:
	_tube([start + Vector3.UP * 0.88, finish + Vector3.UP * 0.88], 0.017, _metal, 10)
	_tube([start + Vector3.UP * 0.42, finish + Vector3.UP * 0.42], 0.014, _mint)
	var spans := ceili(start.distance_to(finish) / 0.59)
	for i in spans + 1:
		var base := start.lerp(finish, float(i) / spans)
		_tube([base, base + Vector3.UP * 0.88], 0.015, _mint, 8)
		_discs(base + Vector3.UP * 0.006, 0.033, 0.012, _metal, Basis.IDENTITY, 9)


func _seats() -> void:
	var cushion := _pad(Vector3(0.337, 0.392, 0.071), 0.035)
	var back := _pad(Vector3(0.337, 0.399, 0.043), 0.031)
	for z: float in [-2.19, -1.28, -0.37, 0.54, 1.45, 2.36]:
		_bench(-0.905, LOWER_DECK, z, cushion, back, _reserved if z == -2.19 else _vinyl, 0.86)
		if z < 0.91:
			_bench(0.841, LOWER_DECK, z, cushion, back, _vinyl)
	for z: float in [-3.78, -2.91, -2.05, -1.18, -0.31, 0.56, 1.43, 2.30, 3.17]:
		_bench(-0.871, UPPER_DECK, z, cushion, back, _vinyl)
		if z < 0.23:
			_bench(0.871, UPPER_DECK, z, cushion, back, _vinyl)


func _bench(x: float, deck: float, z: float, cushion: Mesh, back: Mesh, vinyl: Material,
		width_scale := 1.0) -> void:
	var tilt := Basis(Vector3.RIGHT, 0.055)
	var scale := Basis.from_scale(Vector3(width_scale, 1, 1))
	var inset := tilt * Basis.from_scale(Vector3(width_scale * 0.92, 0.86, 0.26))
	var seat_back := Vector3(x, deck + 0.677, z + 0.166)
	for offset: float in [-0.174, 0.174]:
		_append(cushion, vinyl, Vector3(x + offset * width_scale, deck + 0.477, z - 0.043),
			Basis(Vector3.RIGHT, PI / 2.0) * scale)
		_append(back, vinyl, seat_back + Vector3.RIGHT * offset * width_scale, tilt * scale)
		_append(back, vinyl, seat_back + tilt * Vector3(offset * width_scale, 0.015, 0.046), inset)
	_box(seat_back + Vector3(0, 0, 0.027), Vector3(0.685 * width_scale, 0.396, 0.018), _mint, tilt)
	_box(Vector3(x, deck + 0.430, z - 0.038), Vector3(0.675 * width_scale, 0.026, 0.373), _mint)
	for side: float in [-1.0, 1.0]:
		var leg_x := x + side * 0.296 * width_scale
		_tube([Vector3(leg_x, deck + 0.011, z - 0.214), Vector3(leg_x, deck + 0.330, z - 0.187),
			Vector3(leg_x, deck + 0.425, z - 0.108), Vector3(leg_x, deck + 0.425, z + 0.162),
			Vector3(leg_x, deck + 0.012, z + 0.190)], 0.014, _mint)
		for foot: float in [-0.214, 0.190]:
			_box(Vector3(leg_x, deck + 0.010, z + foot), Vector3(0.058, 0.020, 0.076), _mint)
			_discs(Vector3(leg_x, deck + 0.021, z + foot + 0.019), 0.006, 0.005, _metal,
				Basis.IDENTITY, 8)
	var h := deck + 0.921
	var sweep := 0.310 * width_scale
	_tube([Vector3(x - sweep, h - 0.079, z + 0.196), Vector3(x - sweep + 0.008, h - 0.021, z + 0.196),
		Vector3(x - sweep + 0.042, h, z + 0.196), Vector3(x + sweep - 0.042, h, z + 0.196),
		Vector3(x + sweep - 0.008, h - 0.021, z + 0.196), Vector3(x + sweep, h - 0.079, z + 0.196)],
		0.011, _rubber, 8)
	for offset: float in [-0.306, 0.306]:
		_discs(seat_back + Vector3(offset * width_scale, -0.12, 0.038), 0.008, 0.006, _metal,
			Basis(Vector3.RIGHT, PI / 2.0), 8)


func _saloon_fittings() -> void:
	for lower: bool in [true, false]:
		var deck := LOWER_DECK if lower else UPPER_DECK
		var ceiling := 2.680 if lower else 4.641
		var forward := -2.73 if lower else -4.15
		for side: float in [-1.0, 1.0]:
			var x := side * (0.718 if lower else 0.690)
			var end := 2.74 if lower and side < 0.0 else 1.00 if side > 0.0 else 4.19
			_tube([Vector3(x, ceiling - 0.157, forward), Vector3(x, ceiling - 0.157, end)],
				0.013, _metal, 10)
			for offset: float in [0.34, 1.37, 2.40, 3.43, 4.47, 5.51, 6.54]:
				var z := forward + offset
				if z >= end:
					break
				_box(Vector3(x, ceiling - 0.162, z), Vector3(0.033, 0.057, 0.036), _rubber)
				_tube([Vector3(x, ceiling - 0.157, z), Vector3(x + side * 0.042, ceiling - 0.039, z),
					Vector3(x + side * 0.09, ceiling - 0.019, z)], 0.010, _mint)
				if lower:
					_tube([Vector3(x, ceiling - 0.187, z), Vector3(x - 0.044, ceiling - 0.266, z),
						Vector3(x - 0.033, ceiling - 0.347, z), Vector3(x + 0.035, ceiling - 0.347, z),
						Vector3(x + 0.043, ceiling - 0.266, z), Vector3(x, ceiling - 0.187, z)],
						0.009, _rubber, 7)
			var side_x := side * 1.182
			_channel(side_x, deck + 0.73, -4.21 if not lower else -2.50, end, _metal)
			_channel(side_x, deck + 1.09, -4.20 if not lower else -2.49, end, _mint)
		var lamps := [-2.35, -0.80, 0.78, 2.37, 3.78] if lower else [-3.64, -2.11, -0.57, 0.98, 2.53, 3.98]
		for z: float in lamps:
			_light(Vector3(-0.55 if lower else -0.37, ceiling - 0.015, z))
	_plate("EMERGENCY EXIT", Vector3(-1.165, 4.483, 3.79), 0.39, Basis(Vector3.UP, PI / 2.0))
	_plate("RESERVED", Vector3(-1.166, 2.486, -2.05), 0.242, Basis(Vector3.UP, PI / 2.0))
	_tube([Vector3(-0.93, 2.582, -2.49), Vector3(-0.94, 2.549, 0.51),
		Vector3(-0.94, 2.569, 2.79)], 0.0045, _amber, 7)
	_discs(Vector3(-0.94, 2.552, 2.78), 0.043, 0.054, _brass, Basis.IDENTITY, 14)
	_tube([Vector3(-0.94, 2.531, 2.78), Vector3(-0.94, 2.411, 2.78)], 0.005, _rubber)


func _light(at: Vector3) -> void:
	_box(at, Vector3(0.124, 0.021, 0.461), _metal)
	_append(_pad(Vector3(0.097, 0.433, 0.018), 0.021), _lens, at - Vector3.UP * 0.010,
		Basis(Vector3.RIGHT, PI / 2.0))
	for z: float in [-0.215, 0.215]:
		_discs(at + Vector3(0, -0.010, z), 0.006, 0.006, _rubber, Basis.IDENTITY, 8)


func _driver_station() -> void:
	var seat_x := 0.610
	var seat_z := -3.36
	_box(Vector3(seat_x, 0.928, seat_z), Vector3(0.293, 0.288, 0.305), _enamel)
	_box(Vector3(seat_x, 1.068, seat_z), Vector3(0.413, 0.053, 0.400), _rubber)
	_append(_pad(Vector3(0.463, 0.424, 0.078), 0.039), _vinyl,
		Vector3(seat_x, 1.132, seat_z), Basis(Vector3.RIGHT, PI / 2.0))
	_append(_pad(Vector3(0.446, 0.459, 0.063), 0.042), _vinyl,
		Vector3(seat_x, 1.398, seat_z + 0.182), Basis(Vector3.RIGHT, 0.13))
	_box(Vector3(seat_x, 1.397, seat_z + 0.215), Vector3(0.397, 0.402, 0.014), _mint,
		Basis(Vector3.RIGHT, 0.13))
	_tube([Vector3(0.916, 1.12, -3.454), Vector3(0.976, 1.17, -3.430),
		Vector3(0.990, 1.17, -3.371)], 0.011, _metal)

	# The stamped surround and raised black dial housing sit separately from the engine shroud.
	_box(Vector3(0.622, 1.383, -4.270), Vector3(1.025, 0.19, 0.311), _enamel)
	_box(Vector3(0.601, 1.251, -4.312), Vector3(0.949, 0.155, 0.263), _mint)
	_box(Vector3(-0.42, 1.020, -3.982), Vector3(0.882, 0.443, 0.856), _enamel)
	_box(Vector3(-0.42, 1.244, -3.960), Vector3(0.831, 0.017, 0.757), _rubber)
	_box(Vector3(-0.42, 1.262, -3.960), Vector3(0.810, 0.016, 0.726), _enamel)
	for x: float in [-0.77, -0.073]:
		for z: float in [-4.273, -3.668]:
			_discs(Vector3(x, 1.273, z), 0.009, 0.007, _metal, Basis.IDENTITY, 10)
	for vent in 11:
		_box(Vector3(-0.619 + vent * 0.041, 1.279, -3.995),
			Vector3(0.024, 0.011, 0.258), _rubber)
	var dial_plane := Basis(Vector3.RIGHT, -0.65)
	var dial_at := Vector3(0.578, 1.491, -4.137)
	_append(_pad(Vector3(0.49, 0.196, 0.052), 0.032), _rubber, dial_at, dial_plane)
	var gauges := [[-0.118, 0.016, 0.068, 0.37], [0.032, 0.010, 0.056, 0.53],
		[0.142, 0.030, 0.033, 0.72], [0.142, -0.045, 0.026, 0.43]]
	for gauge: Array in gauges:
		var face := dial_at + dial_plane * Vector3(gauge[0], gauge[1], 0.031)
		_gauge(face, dial_plane, gauge[2], gauge[3])
	for i in 5:
		var x := 0.865 + i * 0.042
		_box(Vector3(x, 1.473, -4.171), Vector3(0.029, 0.021, 0.041), _rubber, dial_plane)
		_box(Vector3(x, 1.489, -4.168), Vector3(0.016, 0.014, 0.022),
			_needle if i == 0 else _brass if i == 1 else _metal, dial_plane)
	for x: float in [0.479, 0.672, 0.856]:
		_box(Vector3(x, 0.893, -4.111), Vector3(0.059, 0.022, 0.102), _rubber,
			Basis(Vector3.RIGHT, -0.48))
		_tube([Vector3(x, 0.808, -4.218), Vector3(x, 0.893, -4.111)], 0.008, _metal)
	_steering_wheel(Vector3(0.611, 1.548, -3.829))
	_tube([Vector3(0.218, 0.798, -3.542), Vector3(0.221, 1.163, -3.555),
		Vector3(0.239, 1.349, -3.587)], 0.009, _metal)
	_discs(Vector3(0.239, 1.363, -3.587), 0.031, 0.043, _gear, Basis.IDENTITY, 14)
	_driver_bulkhead()


func _driver_bulkhead() -> void:
	_box(Vector3(0.832, 1.020, -3.084), Vector3(0.645, 0.445, 0.053), _enamel)
	for x: float in [0.502, 1.159]:
		_tube([Vector3(x, 0.794, -3.084), Vector3(x, 2.645, -3.084)], 0.021, _mint, 9)
	var lower_corner := Vector3(0.525, 1.266, -3.08)
	var upper_corner := Vector3(1.145, 2.486, -3.08)
	for i in 12:
		var start_y := lower_corner.y + 0.104 * float(i)
		var rise := minf(0.62, upper_corner.y - start_y)
		if rise <= 0.002:
			break
		_tube([Vector3(lower_corner.x, start_y, lower_corner.z),
			Vector3(lower_corner.x + rise, start_y + rise, lower_corner.z)], 0.005, _metal, 6)
		_tube([Vector3(upper_corner.x, start_y, lower_corner.z + 0.008),
			Vector3(upper_corner.x - rise, start_y + rise, lower_corner.z + 0.008)], 0.005, _metal, 6)
	for y: float in [lower_corner.y, upper_corner.y]:
		_tube([Vector3(lower_corner.x, y, -3.081), Vector3(upper_corner.x, y, -3.081)],
			0.017, _mint, 8)
	_tube([Vector3(0.40, 0.793, -3.168), Vector3(0.40, 1.461, -3.168),
		Vector3(0.47, 1.540, -3.139), Vector3(0.49, 1.540, -3.084)], 0.016, _amber, 10)


func _steering_wheel(center: Vector3) -> void:
	var plane := Basis(Vector3.RIGHT, -1.00)
	var axis := plane.z
	var cylinder_plane := plane * Basis(Vector3.RIGHT, PI / 2.0)
	var outline: PackedVector3Array = []
	var radius := 0.224
	for i in 40:
		var angle := i * TAU / 40.0
		outline.append(center + plane * Vector3(cos(angle) * radius, sin(angle) * radius, 0.0))
	_tube(outline, 0.018, _rubber, 10, true)
	_discs(center - axis * 0.185, 0.028, 0.345, _metal, cylinder_plane, 14)
	_discs(center, 0.057, 0.050, _rubber, cylinder_plane, 20)
	_discs(center + axis * 0.026, 0.028, 0.007, _metal, cylinder_plane, 16)
	for angle: float in [0.08, 2.98, -1.59]:
		var radial := plane * Basis(Vector3.BACK, angle)
		_box(center + radial.x * 0.122, Vector3(0.183, 0.037, 0.024), _metal, radial)


func _gauge(at: Vector3, plane: Basis, radius: float, reading: float) -> void:
	var axle := plane * Basis(Vector3.RIGHT, PI / 2.0)
	_discs(at, radius, 0.010, _metal, axle, 22)
	_discs(at + plane.z * 0.007, radius * 0.87, 0.012, _rubber, axle, 22)
	for i in 11:
		var turn := lerpf(2.33, 7.03, float(i) / 10.0)
		var radial := plane * Basis(Vector3.BACK, turn)
		_box(at + plane.z * 0.014 + radial.x * (radius * 0.73),
			Vector3(radius * 0.16, radius * 0.030, 0.001), _instrument_ink, radial)
	var needle_plane := plane * Basis(Vector3.BACK, lerpf(2.33, 7.03, reading))
	_box(at + plane.z * 0.016 + needle_plane.x * (radius * 0.37),
		Vector3(radius * 0.72, radius * 0.041, 0.002), _needle, needle_plane)


func _plate(text: String, at: Vector3, width: float, facing: Basis) -> void:
	_box(at, Vector3(width, 0.061, 0.009), _rubber, facing)
	var label := TextMesh.new()
	label.font = Lettering
	label.font_size = 42
	label.text = text
	label.depth = 0.0
	label.curve_step = 3.0
	var bounds := label.get_aabb()
	if bounds.size.x > 0.0:
		var fit := (width - 0.028) / bounds.size.x
		_append(label, _instrument_ink, at + facing.z * 0.006 - facing * bounds.get_center() * fit,
			facing.scaled(Vector3.ONE * fit))


func _channel(x: float, y: float, start: float, end: float, finish: Material) -> void:
	_box(Vector3(x, y, (start + end) * 0.5), Vector3(0.038, 0.030, end - start), finish)


func _box(at: Vector3, size: Vector3, material: Material, basis := Basis.IDENTITY) -> void:
	var mesh: Mesh = _unit_box
	if material == _enamel:
		mesh = SurfaceDetail.cab_panel_box()
	elif material == _floor or material == _tread:
		var repeat := SurfaceDetail.FLOOR_METRES_PER_REPEAT if material == _floor \
			else Vector2.ONE * SurfaceDetail.DIAMOND_PLATE_METRES_PER_REPEAT
		mesh = _floor_tile(at, size, repeat)
	_append(mesh, material, at, basis * Basis.from_scale(size))


func _floor_tile(at: Vector3, size: Vector3, repeat: Vector2) -> ArrayMesh:
	var arrays := SurfaceDetail.cab_panel_box().surface_get_arrays(0)
	var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
	for i in vertices.size():
		if absf(normals[i].y) > 0.5:
			var vertex := at + size * vertices[i]
			uvs[i] = Vector2(vertex.x, vertex.z) / repeat
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


func _append(mesh: Mesh, material: Material, at: Vector3, basis := Basis.IDENTITY) -> void:
	if not _surfaces.has(material):
		var surface := SurfaceTool.new()
		surface.begin(Mesh.PRIMITIVE_TRIANGLES)
		surface.set_material(material)
		_surfaces[material] = surface
	_surfaces[material].append_from(mesh, 0, Transform3D(basis, at))


func _discs(at: Vector3, radius: float, height: float, material: Material, basis: Basis,
		segments: int) -> void:
	var cylinder := CylinderMesh.new()
	cylinder.height = height
	cylinder.top_radius = radius
	cylinder.bottom_radius = radius
	cylinder.radial_segments = segments
	cylinder.rings = 0
	_append(cylinder, material, at, basis)


func _tube(points: PackedVector3Array, radius: float, material: Material,
		segments := 8, closed := false) -> void:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var count := points.size()
	var tangents: PackedVector3Array = []
	for index in count:
		var before := (index + count - 1) % count if closed else maxi(index - 1, 0)
		var after := (index + 1) % count if closed else mini(index + 1, count - 1)
		tangents.append((points[after] - points[before]).normalized())
	var reference := Vector3.UP
	var best_alignment := 2.0
	for axis: Vector3 in [Vector3.UP, Vector3.RIGHT, Vector3.BACK]:
		var alignment := 0.0
		for tangent: Vector3 in tangents:
			alignment = maxf(alignment, absf(axis.dot(tangent)))
		if alignment < best_alignment:
			best_alignment = alignment
			reference = axis
	for index in count:
		var forward := tangents[index]
		var side := reference.slide(forward).normalized()
		var up := forward.cross(side)
		for part in segments:
			var angle := part * TAU / segments
			var normal := side * cos(angle) + up * sin(angle)
			surface.set_normal(normal)
			surface.set_uv(Vector2(float(part) / segments, float(index) / (count - 1)))
			surface.add_vertex(points[index] + normal * radius)
	for index in count if closed else count - 1:
		var next := (index + 1) % count
		for part in segments:
			var end := (part + 1) % segments
			var a := index * segments + part
			var b := index * segments + end
			var c := next * segments + part
			var d := next * segments + end
			for vertex: int in [a, b, c, b, d, c]:
				surface.add_index(vertex)
	_append(surface.commit(), material, Vector3.ZERO)


func _pad(size: Vector3, radius: float) -> ArrayMesh:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var outline: PackedVector3Array = []
	var normals: PackedVector3Array = []
	var half_size := size * 0.5
	var bevel := minf(radius * 0.32, half_size.z * 0.62)
	for corner in 4:
		var start := corner * PI / 2.0
		var side := Vector2(cos(start + PI / 4.0), sin(start + PI / 4.0)).sign()
		for step in 4:
			var turn := start + step * PI / 6.0
			var direction := Vector3(cos(turn), sin(turn), 0.0)
			normals.append(direction)
			outline.append(Vector3(side.x * (half_size.x - radius), side.y * (half_size.y - radius), 0.0)
				+ direction * radius)
	var rings := [[-half_size.z, bevel, -1.0], [-half_size.z + bevel, 0.0, 0.0],
		[half_size.z - bevel, 0.0, 0.0], [half_size.z, bevel, 1.0]]
	var count := outline.size()
	for ring: Array in rings:
		for i in count:
			var point := outline[i] - normals[i] * float(ring[1])
			point.z = ring[0]
			_pad_vertex(surface, point, (normals[i] + Vector3.BACK * float(ring[2])).normalized(), size)
	for ring in rings.size() - 1:
		for i in count:
			var next := (i + 1) % count
			for vertex: int in [ring * count + i, (ring + 1) * count + i, ring * count + next,
					ring * count + next, (ring + 1) * count + i, (ring + 1) * count + next]:
				surface.add_index(vertex)
	for side: int in [-1, 1]:
		var base := count * (rings.size() if side < 0 else rings.size() + 1)
		for i in count:
			var point := outline[i] - normals[i] * bevel
			point.z = side * half_size.z
			_pad_vertex(surface, point, Vector3.BACK * side, size)
		for i in range(1, count - 1):
			surface.add_index(base)
			surface.add_index(base + i + (1 if side > 0 else 0))
			surface.add_index(base + i + (0 if side > 0 else 1))
	return surface.commit()


func _pad_vertex(surface: SurfaceTool, point: Vector3, normal: Vector3, size: Vector3) -> void:
	surface.set_normal(normal)
	surface.set_uv(Vector2(point.x / size.x + 0.5, 0.5 - point.y / size.y))
	surface.add_vertex(point)


func _finish(title: String, color: String, roughness: float, metal: float) -> StandardMaterial3D:
	var result := StandardMaterial3D.new()
	result.resource_name = title
	result.albedo_color = Color(color)
	result.roughness = roughness
	result.metallic = metal
	return result
