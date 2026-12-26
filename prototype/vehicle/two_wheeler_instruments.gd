extends Node
## Reads authored 3D dial, LCD and warning-lens bindings in the steered art frame.

const SEGMENT_MASKS := [63, 6, 91, 79, 102, 109, 125, 7, 127, 111]
const DEFAULT_ODOMETER_INK := Color("25221d")

var _needle: Node3D
var _needle_rest: Basis
var _needle_axis: Vector3
var _maximum_kph := 0.0
var _sweep := 0.0
var _speed_kph := 0.0
var _speed_marker: Node3D
var _marker_start: Vector3
var _marker_travel: Vector3
var _fuel_needle: Node3D
var _fuel_needle_rest: Basis
var _fuel_needle_axis: Vector3
var _fuel_needle_sweep := 0.0
var _shown_fuel_fraction := -1.0
var _parked_numerals: Node3D
var _digits: Array[Label3D] = []
var _shown_tenths := -1
var _odometer_units_per_km := 10
var _low_fuel_lamp: StandardMaterial3D
var _speed_segments: Array[MeshInstance3D] = []
var _shown_speed := -1
var _fuel_meter: MeshInstance3D
var _fuel_slots: Array[int] = []
var _fuel_bar_start_litres: Array[float] = []
var _fuel_on: Array[Material] = []
var _fuel_off: Array[Material] = []
var _shown_fuel_bars := -1
var _generated_fuel_bars: Array[MeshInstance3D] = []


func _init(fork: Node3D, data: Dictionary, instrument_name := "TwoWheelerInstruments") -> void:
	name = instrument_name
	var speed_pose: Variant = data.get("speed_needle_pose")
	var fuel_pose: Variant = data.get("fuel_needle_pose")
	var needle := fork.find_child("SpeedometerNeedle", true, false) as Node3D
	var needle_axis := _unit_vector(data.get("needle_axis_gltf"))
	var sweep := _number(data.get("needle_sweep_degrees_gltf"), -300.0, 300.0)
	var maximum := _number(data.get("max_speed_kph"), 70.0, 200.0)
	if needle == null and speed_pose is Dictionary:
		needle = _build_needle(fork, speed_pose, "SpeedometerNeedle")
		needle_axis = _unit_vector(speed_pose.get("axis_gltf"))
		sweep = _number(speed_pose.get("sweep_degrees_gltf"), -300.0, 300.0)
	_maximum_kph = maximum if is_finite(maximum) else 180.0
	if needle != null and needle_axis.is_finite() and is_finite(sweep) and not is_zero_approx(sweep):
		_needle = needle
		_needle_rest = needle.basis
		_needle_axis = needle_axis
		_sweep = deg_to_rad(sweep)
	var marker_pose: Variant = data.get("speed_marker_pose")
	if marker_pose is Dictionary:
		var travel := _position_vector(marker_pose.get("travel_gltf_m"))
		if travel.is_finite() and travel.length() >= 0.005 and travel.length() <= 0.35:
			var pointer: Dictionary = marker_pose.duplicate()
			var center := _position_vector(pointer.get("center_gltf_m"))
			var tip := _position_vector(pointer.get("tip_gltf_m"))
			var normal := (tip - center).cross(travel).normalized()
			if normal.is_finite() and normal.length_squared() > 0.5:
				# The marker's front normal faces the driver's eye at glTF -X.
				if normal.x > 0.0:
					normal = -normal
				pointer["axis_gltf"] = [normal.x, normal.y, normal.z]
				_speed_marker = _build_needle(fork, pointer, "SpeedometerMarker")
				_marker_start = center
				_marker_travel = travel

	var fuel_needle := fork.find_child("FuelGaugeNeedle", true, false) as Node3D
	var fuel_axis := _unit_vector(data.get("fuel_needle_axis_gltf"))
	var fuel_sweep := _number(data.get("fuel_needle_sweep_degrees_gltf"), -300.0, 300.0)
	if fuel_needle == null and fuel_pose is Dictionary:
		fuel_needle = _build_needle(fork, fuel_pose, "FuelGaugeNeedle")
		fuel_axis = _unit_vector(fuel_pose.get("axis_gltf"))
		fuel_sweep = _number(fuel_pose.get("sweep_degrees_gltf"), -300.0, 300.0)
	if fuel_needle != null and fuel_axis.is_finite() and is_finite(fuel_sweep) and not is_zero_approx(fuel_sweep):
		_fuel_needle = fuel_needle
		_fuel_needle_rest = fuel_needle.basis
		_fuel_needle_axis = fuel_axis
		_fuel_needle_sweep = deg_to_rad(fuel_sweep)

	_set_up_odometer(fork, data)
	_set_up_speed_display(fork, data)
	_set_up_fuel_lamp(fork, String(data.get("fuel_lamp_material", "")))
	_set_up_fuel_bars(fork, data)
	if _fuel_slots.is_empty():
		_set_up_generated_fuel_bars(fork, data)
	update_readout(0.0, 0.0, false, 0.0, 1.0)


func update_readout(speed_kph: float, odometer_m: float, low_fuel: bool, delta: float,
		fuel_fraction := 1.0, fuel_l := INF) -> void:
	var target := clampf(speed_kph, 0.0, _maximum_kph)
	if _needle != null or _speed_marker != null:
		var displayed := lerpf(_speed_kph, target, 1.0 - exp(-14.0 * delta)) if delta > 0.0 else target
		if absf(displayed - target) < 0.02:
			displayed = target
		if not is_equal_approx(displayed, _speed_kph):
			_speed_kph = displayed
			if _needle != null:
				_needle.basis = _needle_rest * Basis(_needle_axis, _sweep * _speed_kph / _maximum_kph)
			if _speed_marker != null:
				_speed_marker.position = _marker_start + _marker_travel * (_speed_kph / _maximum_kph)
	if not _speed_segments.is_empty():
		_speed_kph = target
		_update_speed_segments(roundi(target))
	if not _digits.is_empty():
		var count := _digits.size()
		var reading := posmod(floori(odometer_m * _odometer_units_per_km / 1000.0 + 0.00001), int(pow(10, count)))
		if reading != _shown_tenths:
			_shown_tenths = reading
			var text := str(reading).pad_zeros(count)
			if _parked_numerals != null:
				_parked_numerals.visible = reading == 0
			for i in count:
				_digits[i].visible = reading != 0 or _parked_numerals == null
				_digits[i].text = text.substr(i, 1)
	if _low_fuel_lamp != null and _low_fuel_lamp.emission_enabled != low_fuel:
		_low_fuel_lamp.emission_enabled = low_fuel
	var fraction := clampf(fuel_fraction, 0.0, 1.0)
	if _fuel_needle != null and not is_equal_approx(fraction, _shown_fuel_fraction):
		_shown_fuel_fraction = fraction
		_fuel_needle.basis = _fuel_needle_rest * Basis(_fuel_needle_axis, _fuel_needle_sweep * fraction)
	if not _fuel_slots.is_empty():
		var bars := ceili(fraction * _fuel_slots.size())
		if is_finite(fuel_l) and not _fuel_bar_start_litres.is_empty():
			bars = 0
			for threshold in _fuel_bar_start_litres:
				if fuel_l >= threshold:
					bars += 1
		if bars != _shown_fuel_bars:
			_shown_fuel_bars = bars
			for index in _fuel_slots.size():
				_fuel_meter.set_surface_override_material(_fuel_slots[index],
					_fuel_on[index] if index < bars else _fuel_off[index])
	elif not _generated_fuel_bars.is_empty():
		var bars := ceili(fraction * _generated_fuel_bars.size())
		if bars != _shown_fuel_bars:
			_shown_fuel_bars = bars
			for index in _generated_fuel_bars.size():
				_generated_fuel_bars[index].visible = index < bars


func _set_up_odometer(fork: Node3D, data: Dictionary) -> void:
	var marker := fork.find_child("OdometerNumerals", true, false) as Node3D
	var normal := _unit_vector(data.get("odometer_normal_gltf"))
	var up := _unit_vector(data.get("odometer_up_gltf"))
	var spacing := _number(data.get("odometer_digit_spacing_m"), 0.001, 0.020)
	var height := _number(data.get("odometer_glyph_height_m"), 0.001, 0.020)
	var digit_count := _number(data.get("odometer_digit_count", 6), 4.0, 8.0)
	var units := _number(data.get("odometer_units_per_kilometre", 10), 1.0, 100.0)
	var center := _position_vector(data.get("odometer_center_gltf_m", data.get("odometer_center_fork_gltf_m")))
	if (not normal.is_finite() or not up.is_finite() or absf(normal.dot(up)) >= 0.01
			or not is_finite(spacing + height + digit_count + units) or (marker == null and not center.is_finite())):
		return
	var backing := fork
	if marker != null:
		backing = marker.get_parent() as Node3D
		center = marker.position
		if marker is MeshInstance3D or not marker.find_children("*", "MeshInstance3D", true, false).is_empty():
			_parked_numerals = marker
	_odometer_units_per_km = int(units)
	var right := up.cross(normal).normalized()
	var face := Basis(right, normal.cross(right), normal)
	var midpoint := (digit_count - 1.0) * 0.5
	const FONT_SIZE := 96
	var glyph_width := ThemeDB.fallback_font.get_string_size("0", HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE).x
	var pixel_size := minf(height / 70.0, spacing * 0.86 / maxf(glyph_width, 1.0))
	for i in int(digit_count):
		var digit := Label3D.new()
		digit.name = "OdometerDigit%d" % i
		digit.text = "0"
		digit.font_size = FONT_SIZE
		digit.outline_size = 0
		digit.pixel_size = pixel_size
		digit.modulate = _color(data.get("odometer_color_rgb", data.get("odometer_ink_rgb")), DEFAULT_ODOMETER_INK)
		digit.double_sided = false
		digit.visible = false
		digit.transform = Transform3D(face, center + normal * 0.00010 + right * spacing * (float(i) - midpoint))
		backing.add_child(digit)
		_digits.append(digit)


func _set_up_speed_display(fork: Node3D, data: Dictionary) -> void:
	var center := _position_vector(data.get("digital_speed_center_gltf_m", data.get("digital_speed_center_fork_gltf_m")))
	var normal := _unit_vector(data.get("digital_speed_normal_gltf"))
	var up := _unit_vector(data.get("digital_speed_up_gltf"))
	var height := _number(data.get("digital_speed_glyph_height_m"), 0.001, 0.050)
	if not (center.is_finite() and normal.is_finite() and up.is_finite() and is_finite(height)) \
			or absf(normal.dot(up)) >= 0.01:
		return
	var lcd := Node3D.new()
	lcd.name = "DigitalSpeed"
	var right := up.cross(normal).normalized()
	lcd.transform = Transform3D(Basis(right, normal.cross(right), normal), center + normal * 0.00016)
	fork.add_child(lcd)
	var ink := StandardMaterial3D.new()
	ink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ink.albedo_color = _color(data.get("digital_speed_color_rgb", data.get("digital_speed_ink_rgb")), Color("17261e"))
	var width := height * 0.57
	var thickness := height * 0.10
	var horizontal := _segment_mesh(width * 0.76, thickness)
	var vertical := _segment_mesh(height * 0.40, thickness)
	var centers := [
		Vector2(0, height * 0.45), Vector2(width * 0.47, height * 0.225), Vector2(width * 0.47, -height * 0.225),
		Vector2(0, -height * 0.45), Vector2(-width * 0.47, -height * 0.225), Vector2(-width * 0.47, height * 0.225),
		Vector2.ZERO,
	]
	for digit in 3:
		for piece in 7:
			var segment := MeshInstance3D.new()
			var flat := piece == 0 or piece == 3 or piece == 6
			segment.mesh = horizontal if flat else vertical
			segment.material_override = ink
			segment.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var point: Vector2 = centers[piece]
			segment.position = Vector3(point.x + (digit - 1) * width * 1.25, point.y, 0.0)
			segment.rotation.z = 0.0 if flat else PI * 0.5
			lcd.add_child(segment)
			_speed_segments.append(segment)


func _update_speed_segments(value: int) -> void:
	value = clampi(value, 0, 999)
	if value == _shown_speed:
		return
	_shown_speed = value
	var text := str(value)
	var left := 3 - text.length()
	for digit in 3:
		var mask: int = 0 if digit < left else SEGMENT_MASKS[text.substr(digit - left, 1).to_int()]
		for piece in 7:
			_speed_segments[digit * 7 + piece].visible = (mask & (1 << piece)) != 0


func _set_up_generated_fuel_bars(mount: Node3D, data: Dictionary) -> void:
	var center := _position_vector(data.get("fuel_display_center_gltf_m"))
	var normal := _unit_vector(data.get("fuel_display_normal_gltf"))
	var up := _unit_vector(data.get("fuel_display_up_gltf"))
	var width := _number(data.get("fuel_display_width_m"), 0.004, 0.15)
	var height := _number(data.get("fuel_display_height_m"), 0.001, 0.04)
	var count := _number(data.get("fuel_bar_count"), 2.0, 12.0)
	if not (center.is_finite() and normal.is_finite() and up.is_finite() and is_finite(width + height + count)) \
			or absf(normal.dot(up)) >= 0.01:
		return
	var display := Node3D.new()
	display.name = "FuelBars"
	var right := up.cross(normal).normalized()
	display.transform = Transform3D(Basis(right, normal.cross(right), normal), center + normal * 0.0002)
	mount.add_child(display)
	var ink := StandardMaterial3D.new()
	ink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ink.albedo_color = _color(data.get("fuel_display_color_rgb"), Color("efa43a"))
	var pitch := width / count
	var half_width := pitch * 0.40
	var half_height := height * 0.5
	var mesh := _plane_mesh([Vector3(-half_width, -half_height, 0), Vector3(-half_width, half_height, 0),
			Vector3(half_width, half_height, 0), Vector3(half_width, -half_height, 0)], Vector3.BACK)
	for index in int(count):
		var bar := MeshInstance3D.new()
		bar.name = "FuelBar%d" % (index + 1)
		bar.mesh = mesh
		bar.material_override = ink
		bar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		bar.position.x = (index + 0.5) * pitch - width * 0.5
		display.add_child(bar)
		_generated_fuel_bars.append(bar)


func _set_up_fuel_lamp(fork: Node3D, slot: String) -> void:
	if slot.is_empty() or not fork is MeshInstance3D:
		return
	var dial := fork as MeshInstance3D
	var index := _find_surface(dial, slot)
	if index >= 0:
		var material := dial.get_active_material(index) as StandardMaterial3D
		_low_fuel_lamp = material.duplicate() as StandardMaterial3D
		_low_fuel_lamp.emission = Color("ff980f")
		_low_fuel_lamp.emission_energy_multiplier = 2.5
		_low_fuel_lamp.emission_enabled = false
		dial.set_surface_override_material(index, _low_fuel_lamp)


func _set_up_fuel_bars(fork: Node3D, data: Dictionary) -> void:
	var slots: Variant = data.get("fuel_bar_slots")
	if not fork is MeshInstance3D or not slots is Array or slots.is_empty() or slots.size() > 12:
		return
	var dial := fork as MeshInstance3D
	for slot: Variant in slots:
		var index := _find_surface(dial, String(slot))
		if index < 0 or index in _fuel_slots:
			_fuel_slots.clear()
			_fuel_on.clear()
			_fuel_off.clear()
			return
		var on := dial.get_active_material(index) as StandardMaterial3D
		var off := on.duplicate() as StandardMaterial3D
		off.albedo_texture = null
		off.albedo_color = _color(data.get("fuel_bar_off_rgb"), Color("8d9e8d"))
		off.emission_enabled = false
		_fuel_slots.append(index)
		_fuel_on.append(on)
		_fuel_off.append(off)
	_fuel_meter = dial
	var thresholds: Variant = data.get("fuel_bar_start_litres")
	if thresholds is Array and thresholds.size() == _fuel_slots.size():
		var previous := 0.0
		for threshold: Variant in thresholds:
			var litres := _number(threshold, 0.01, 28.0)
			if not is_finite(litres) or litres <= previous:
				_fuel_bar_start_litres.clear()
				return
			_fuel_bar_start_litres.append(litres)
			previous = litres


static func _find_surface(mesh: MeshInstance3D, slot: String) -> int:
	if mesh.mesh != null:
		for i in mesh.mesh.get_surface_count():
			var material := mesh.get_active_material(i) as StandardMaterial3D
			if material != null and material.resource_name == slot:
				return i
	return -1


static func _build_needle(fork: Node3D, data: Dictionary, node_name: String) -> MeshInstance3D:
	var center := _position_vector(data.get("center_gltf_m"))
	var tip := _position_vector(data.get("tip_gltf_m"))
	var axis := _unit_vector(data.get("axis_gltf"))
	var width := _number(data.get("width_m", 0.0018), 0.0005, 0.009)
	if not center.is_finite() or not tip.is_finite() or not axis.is_finite() or not is_finite(width):
		return null
	var pointer := (tip - center).slide(axis)
	if pointer.length() < 0.003 or pointer.length() > 0.12:
		return null
	var direction := pointer.normalized()
	var side := axis.cross(direction) * width * 0.5
	var tail := -direction * minf(0.005, pointer.length() * 0.17)
	var art := MeshInstance3D.new()
	art.name = node_name
	art.position = center
	art.mesh = _plane_mesh([tail - side, tail + side, pointer + side * 0.26, pointer - side * 0.26], axis)
	var material := StandardMaterial3D.new()
	material.albedo_color = _color(data.get("color_rgb"), Color("ef5130"))
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	art.material_override = material
	art.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	fork.add_child(art)
	return art


static func _segment_mesh(length: float, width: float) -> ArrayMesh:
	var x := length * 0.5
	var y := width * 0.5
	return _plane_mesh([Vector3(-x, 0, 0), Vector3(-x + y, y, 0), Vector3(x - y, y, 0),
		Vector3(x, 0, 0), Vector3(x - y, -y, 0), Vector3(-x + y, -y, 0)], Vector3.BACK)


static func _plane_mesh(points: Array[Vector3], normal: Vector3) -> ArrayMesh:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(1, points.size() - 1):
		for index in [0, i, i + 1]:
			surface.set_normal(normal)
			surface.add_vertex(points[index])
	return surface.commit()


static func _position_vector(value: Variant) -> Vector3:
	if value is Array and value.size() == 3:
		return Vector3(_number(value[0], -3.0, 3.0), _number(value[1], -3.0, 3.0), _number(value[2], -3.0, 3.0))
	return Vector3.INF


static func _unit_vector(value: Variant) -> Vector3:
	if value is Array and value.size() == 3:
		var direction := Vector3(_number(value[0], -1.0, 1.0), _number(value[1], -1.0, 1.0), _number(value[2], -1.0, 1.0))
		if direction.is_finite() and absf(direction.length_squared() - 1.0) < 0.001:
			return direction.normalized()
	return Vector3.INF


static func _color(value: Variant, fallback: Color) -> Color:
	if value is Array and value.size() == 3:
		var rgb := Vector3(_number(value[0], 0.0, 1.0), _number(value[1], 0.0, 1.0), _number(value[2], 0.0, 1.0))
		if rgb.is_finite():
			return Color(rgb.x, rgb.y, rgb.z)
	return fallback


static func _number(value: Variant, low: float, high: float) -> float:
	if (value is int or value is float) and is_finite(float(value)) and float(value) >= low and float(value) <= high:
		return float(value)
	return INF
