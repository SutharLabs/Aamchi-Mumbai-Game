extends RefCounted
## Group the lit segments of a cabin-facing fare-meter readout into one mesh.

const BodyMesh := preload("res://vehicle/vehicle_body_mesh.gd")
const DIGITS := [
	0b0111111, 0b0000110, 0b1011011, 0b1001111, 0b1100110,
	0b1101101, 0b1111101, 0b0000111, 0b1111111, 0b1101111,
]
const SEGMENTS := [
	Vector2(0.0, 0.46), Vector2(0.245, 0.235), Vector2(0.245, -0.235),
	Vector2(0.0, -0.46), Vector2(-0.245, -0.235), Vector2(-0.245, 0.235),
	Vector2.ZERO,
]


static func segments(parent: Node3D, label: String, digits: String, center: Vector3,
		digit_height: float, lit: Material) -> void:
	const DIGIT_ADVANCE := 0.68
	const DOT_ADVANCE := 0.23
	var advance := 0.0
	for character: String in digits:
		advance += DOT_ADVANCE if character == "." else DIGIT_ADVANCE
	var x := -0.5 * advance * digit_height
	var boxes: Array[Array] = []
	for character: String in digits:
		if character == ".":
			boxes.append([center + Vector3(x + 0.04 * digit_height, -0.46 * digit_height, 0),
				Vector3(0.085, 0.085, 0.024) * digit_height])
			x += DOT_ADVANCE * digit_height
			continue
		var mask: int = DIGITS[character.to_int()]
		for index in SEGMENTS.size():
			if mask & (1 << index):
				var offset: Vector2 = SEGMENTS[index] * digit_height
				var horizontal := index % 3 == 0
				var size := Vector3(0.40, 0.07, 0.024) if horizontal else Vector3(0.074, 0.35, 0.024)
				boxes.append([center + Vector3(x + DIGIT_ADVANCE * digit_height * 0.5 + offset.x, offset.y, 0),
					size * digit_height])
		x += DIGIT_ADVANCE * digit_height
	var preview := BodyMesh.detail_boxes(parent, label, boxes, lit)
	preview.set_meta(&"fare_preview", true)
