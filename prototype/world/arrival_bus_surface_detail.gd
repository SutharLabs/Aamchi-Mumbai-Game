extends RefCounted
## Original repeatable surface maps for the BEST coach. All channels are baked
## into ImageTextures so the ordinary StandardMaterial3D exports through glTF.

enum Kind { PAINT, RUBBER, UPHOLSTERY, FLOOR, TREAD, DIAMOND_PLATE, CAB_ENAMEL, CAB_FOOTWELL, SEALED_BEAM }

const FLOOR_METRES_PER_REPEAT := Vector2(0.96, 1.60)
const DIAMOND_PLATE_METRES_PER_REPEAT := 0.64
const SURFACE_NAMES := ["Coach enamel", "Moulded rubber", "Creased seat vinyl", "Ribbed aluminium deck",
	"Tyre tread", "Stippled aluminium treadplate", "Cab enamel", "Scuffed cab panel", "Fluted lamp glass"]
const NORMAL_STRENGTH := [0.18, 0.29, 0.56, 0.61, 0.92, 0.77, 0.40, 0.47, 0.68]
static var _maps: Dictionary = {}
static var _cab_box: ArrayMesh


static func apply(material: StandardMaterial3D, kind: Kind) -> void:
	if not _maps.has(kind):
		_maps[kind] = _bake(kind)
	var maps: Array[ImageTexture] = _maps[kind]
	material.albedo_texture = maps[0]
	material.roughness_texture = maps[1]
	material.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
	material.normal_enabled = true
	material.normal_texture = maps[2]
	material.normal_scale = NORMAL_STRENGTH[kind]


static func cab_panel_box() -> ArrayMesh:
	# The original six BoxMesh faces share an atlas. Map each face to the whole
	# cab texture, preserving its vertex normals and tangents across the fold.
	if _cab_box:
		return _cab_box
	var arrays := BoxMesh.new().get_mesh_arrays()
	var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var lower_by_face: Dictionary[Vector3, Vector2] = {}
	var upper_by_face: Dictionary[Vector3, Vector2] = {}
	for index in range(uvs.size()):
		var face := normals[index].round()
		var point := uvs[index]
		var lower: Vector2 = lower_by_face.get(face, point)
		var upper: Vector2 = upper_by_face.get(face, point)
		lower_by_face[face] = lower.min(point)
		upper_by_face[face] = upper.max(point)
	for index in range(uvs.size()):
		var face := normals[index].round()
		var lower := lower_by_face[face]
		uvs[index] = (uvs[index] - lower) / (upper_by_face[face] - lower)
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	_cab_box = ArrayMesh.new()
	_cab_box.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return _cab_box


static func _bake(kind: Kind) -> Array[ImageTexture]:
	var cab := kind == Kind.CAB_ENAMEL or kind == Kind.CAB_FOOTWELL
	var width := 128 if kind in [Kind.RUBBER, Kind.SEALED_BEAM] else 256
	var height := 128
	if cab:
		width = 512
		height = 256
	var albedo := Image.create_empty(width, height, false, Image.FORMAT_RGB8)
	var roughness := Image.create_empty(width, height, false, Image.FORMAT_RGB8)
	var normal := Image.create_empty(width, height, false, Image.FORMAT_RGB8)
	var elevation := PackedFloat32Array()
	elevation.resize(width * height)
	var rng := RandomNumberGenerator.new()
	rng.seed = 20261129 + int(kind) * 1087
	var streak_dimensions := Vector2i(15, 15)
	match kind:
		Kind.PAINT: streak_dimensions = Vector2i(31, 7)
		Kind.UPHOLSTERY: streak_dimensions = Vector2i(9, 19)
		Kind.FLOOR: streak_dimensions = Vector2i(51, 7)
		Kind.CAB_ENAMEL, Kind.CAB_FOOTWELL: streak_dimensions = Vector2i(57, 37)
	var cloud := _lattice(rng, Vector2i(7, 6))
	var streak := _lattice(rng, streak_dimensions)
	for y in range(height):
		for x in range(width):
			var uv := Vector2((x + 0.5) / width, (y + 0.5) / height)
			var mottling := _noise(cloud, Vector2i(7, 6), uv)
			var wear := _noise(streak, streak_dimensions, uv)
			var surface := _sample(kind, uv, mottling, wear, rng.randf())
			var dusty := 0.018 * (1.0 - surface.x) if kind == Kind.PAINT else 0.0
			albedo.set_pixel(x, y, Color(surface.x + dusty, surface.x, surface.x - dusty))
			roughness.set_pixel(x, y, Color(surface.y, surface.y, surface.y))
			elevation[y * width + x] = surface.z

	for y in range(height):
		var above := posmod(y - 1, height) * width
		var below := posmod(y + 1, height) * width
		for x in range(width):
			var left := elevation[y * width + posmod(x - 1, width)]
			var right := elevation[y * width + posmod(x + 1, width)]
			var slope := Vector3(left - right, elevation[below + x] - elevation[above + x], 1.0).normalized()
			normal.set_pixel(x, y, Color(slope.x * 0.5 + 0.5, slope.y * 0.5 + 0.5, slope.z * 0.5 + 0.5))
	return [
		_texture(albedo, SURFACE_NAMES[kind] + " base colour"),
		_texture(roughness, SURFACE_NAMES[kind] + " roughness"),
		_texture(normal, SURFACE_NAMES[kind] + " normal", true),
	]


static func _sample(kind: Kind, uv: Vector2, mottling: float, wear: float, grain: float) -> Vector3:
	match kind:
		Kind.PAINT:
			var grime := smoothstep(0.46, 0.83, mottling * 0.52 + wear * 0.48)
			var rub := smoothstep(0.60, 0.92, wear) * smoothstep(0.28, 0.60, 1.0 - mottling)
			return Vector3(0.989 - grime * 0.094 + rub * 0.010 - grain * 0.008,
				0.79 + grime * 0.19 + rub * 0.017, (grain - 0.5) * 0.06 + wear * 0.04)
		Kind.RUBBER:
			var scuff := smoothstep(0.45, 0.88, wear * 0.62 + mottling * 0.38)
			return Vector3(0.83 + scuff * 0.12 + grain * 0.026, 0.86 + scuff * 0.11, grain * 0.16 + wear * 0.09)
		Kind.UPHOLSTERY:
			var polish := smoothstep(0.46, 0.81, mottling)
			var warp := mottling * 2.25 + wear * 0.72 + sin(TAU * (2.0 * uv.x + uv.y)) * 0.14
			var seam := _phase(12.0 * uv.y + warp)
			var broken := smoothstep(0.43, 0.76, wear) * smoothstep(0.30, 0.59, 1.0 - mottling)
			var groove := (1.0 - smoothstep(0.02, 0.079, seam)) * broken
			var lip := (1.0 - smoothstep(0.060, 0.19, seam)) * broken
			var height := 0.40 * lip - 0.64 * groove + (grain - 0.5) * 0.063
			return Vector3(0.954 - groove * 0.074 + polish * 0.023 - grain * 0.019,
				0.95 - polish * 0.34 + groove * 0.06, height)
		Kind.FLOOR:
			# U crosses the deck and V follows the coach, giving an even 53 mm pitch.
			var crest := 1.0 - smoothstep(0.15, 0.37, _phase(18.0 * uv.x))
			var oxidation := smoothstep(0.38, 0.80, mottling * 0.77 + wear * 0.23)
			var scratches := smoothstep(0.61, 0.91, wear) * smoothstep(0.43, 0.71, mottling)
			return Vector3(0.87 + crest * 0.076 - oxidation * 0.12 + scratches * 0.044,
				0.77 + oxidation * 0.18 - crest * 0.13 - scratches * 0.08,
				crest * 0.83 + wear * 0.10 + grain * 0.032)
		Kind.TREAD:
			var across := absf(uv.y - 0.5)
			var wiggle := sin(TAU * 28.0 * uv.x) * 0.010
			var longitudinal := minf(absf(across - 0.125 - wiggle), absf(across - 0.300 + wiggle))
			var shoulder := smoothstep(0.117, 0.225, across)
			var ribs := _phase(28.0 * uv.x + across * 3.4 + 0.16 * signf(uv.y - 0.5))
			var block := smoothstep(0.007, 0.023, longitudinal) * lerpf(1.0,
				smoothstep(0.038, 0.115, ribs), shoulder)
			return Vector3(0.49 + block * 0.42 + wear * 0.06, 0.97 - block * 0.094,
				block * 1.40 + grain * 0.06)
		Kind.DIAMOND_PLATE:
			var coord := uv * 10.0
			var cell := Vector2(fposmod(coord.x, 1.0) - 0.5, fposmod(coord.y, 1.0) - 0.5)
			var direction := 1.0 if (floori(coord.x) + floori(coord.y)) % 2 == 0 else -1.0
			var along := absf((cell.x + cell.y * direction) * 0.7071)
			var across := (cell.x - cell.y * direction) * 0.7071
			var line := minf(absf(across), absf(absf(across) - 0.158))
			var bar := (1.0 - smoothstep(0.023, 0.056, line)) * (1.0 - smoothstep(0.23, 0.325, along + absf(across) * 0.33))
			var age := smoothstep(0.33, 0.80, wear * 0.48 + mottling * 0.52)
			return Vector3(0.90 + bar * 0.072 - age * 0.12, 0.81 - bar * 0.095 + age * 0.14,
				bar * 0.84 + grain * 0.042)
		Kind.CAB_ENAMEL, Kind.CAB_FOOTWELL:
			return _cab_sample(uv, mottling, wear, grain, kind == Kind.CAB_FOOTWELL)
		Kind.SEALED_BEAM:
			var flute := cos(TAU * (19.0 * uv.x + 0.26 * uv.y))
			var lower_prisms := smoothstep(0.42, 0.67, uv.y) * cos(TAU * 8.0 * uv.y)
			var age := smoothstep(0.38, 0.84, mottling * 0.71 + wear * 0.29)
			return Vector3(0.88 + flute * 0.039 + lower_prisms * 0.021 - age * 0.11,
				0.24 + age * 0.114, flute * 0.22 + lower_prisms * 0.14 + grain * 0.025)
	return Vector3(1.0, 1.0, 0.0)


static func _cab_sample(uv: Vector2, mottling: float, wear: float, grain: float, footwell: bool) -> Vector3:
	var to_edge := uv.min(Vector2.ONE - uv)
	var edge := minf(to_edge.x, to_edge.y)
	var fold := smoothstep(0.001, 0.009, edge) * (1.0 - smoothstep(0.013, 0.033, edge))
	# Chipping follows a narrow band at exposed folds. Interrupted longer marks
	# at the lip and the projected ends of screw/latch plates stay much lighter.
	var picked := (1.0 - smoothstep(0.004, 0.022, edge)) * smoothstep(0.51, 0.85, wear)
	var chips := picked * smoothstep(0.42, 0.81, grain * 0.31 + mottling * 0.69)
	var corner := (to_edge - Vector2(0.041, 0.045)).length()
	var fixing_wear := (1.0 - smoothstep(0.010, 0.028, corner)) * smoothstep(0.34, 0.82, wear)
	var recess := (1.0 - smoothstep(0.002, 0.011, edge)) * smoothstep(0.54, 0.91, mottling)
	var scuffs := 0.0
	if footwell:
		var heel := (uv - Vector2(0.54, 0.78)) * Vector2(1.0, 1.85)
		var contact := 1.0 - smoothstep(0.10, 0.33, heel.length())
		var drag := 1.0 - smoothstep(0.018, 0.17, _phase(35.0 * (uv.y + uv.x * 0.19) + mottling * 0.46))
		scuffs = contact * smoothstep(0.36, 0.82, wear) * (0.24 + drag * 0.76)
	var polish := fold * smoothstep(0.36, 0.73, wear)
	var base := 0.997 - chips * 0.25 - fixing_wear * 0.065 - recess * 0.057 - scuffs * 0.24 - grain * 0.006
	var rough := 0.80 + chips * 0.13 + fixing_wear * 0.08 + scuffs * 0.15 - polish * 0.18
	var relief := 0.12 * fold - chips * 0.31 - fixing_wear * 0.073 - scuffs * 0.16 + (grain - 0.5) * 0.030
	return Vector3(base, rough, relief)


static func _phase(value: float) -> float:
	return absf(fposmod(value + 0.5, 1.0) - 0.5)


static func _lattice(rng: RandomNumberGenerator, size: Vector2i) -> PackedFloat32Array:
	var field := PackedFloat32Array()
	field.resize(size.x * size.y)
	for index in range(field.size()):
		field[index] = rng.randf()
	return field


static func _noise(field: PackedFloat32Array, size: Vector2i, uv: Vector2) -> float:
	var coord := uv * Vector2(size)
	var ix := floori(coord.x)
	var iy := floori(coord.y)
	var next_x := (ix + 1) % size.x
	var next_y := (iy + 1) % size.y
	var fx := smoothstep(0.0, 1.0, coord.x - ix)
	var fy := smoothstep(0.0, 1.0, coord.y - iy)
	return lerpf(lerpf(field[iy * size.x + ix], field[iy * size.x + next_x], fx),
		lerpf(field[next_y * size.x + ix], field[next_y * size.x + next_x], fx), fy)


static func _texture(image: Image, title: String, is_normal := false) -> ImageTexture:
	image.generate_mipmaps(is_normal)
	var texture := ImageTexture.create_from_image(image)
	texture.resource_name = title
	return texture
