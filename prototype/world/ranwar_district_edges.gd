extends Node3D
## Collision and safe return for the single loaded Ranwar district.

const EXTENT := Rect2(-108.0, -584.0, 394.0, 678.0)
const MIN_BODY_HEIGHT := -8.0
const GATE_NOTICE_RANGE := 14.0
const MAX_BANDRA_OUTLINE_POINTS := 256
const BANDRA_EDGE_TOLERANCE := 0.005
const VAIDYA_SIGHTLINE_START := -344.0
const VAIDYA_SIGHTLINE_END := -222.0
const ROAD_SEGMENT_CENTER_HEIGHT := -0.015
const ROAD_SEGMENT_HEIGHT := 0.056
const ROAD_SEGMENT_OVERHANG := 0.04
const ROAD_SIGN_FONT := preload("res://startup/art/NotoSansDevanagari.ttf")
# Connected, mapped continuations from the bundled OSM extract. The work
# barriers are fictional. The current drivable circuit ends at the junctions.
const STUBS := [
	{"name": "Hill Road westbound", "road": 0, "last": false, "width": 14.0,
		"points": [Vector2(72.8260148, 19.0546913), Vector2(72.8254941, 19.0546550)]},
	{"name": "Hill Road eastbound", "road": 0, "last": true, "width": 14.0,
		"points": [Vector2(72.8311525, 19.0552664), Vector2(72.8311922, 19.0552731)]},
	{"name": "Chapel Road", "road": 1, "last": true, "width": 8.0,
		"points": [Vector2(72.8306278, 19.0536914), Vector2(72.8304821, 19.0535767)]},
	{"name": "Bazar Road", "road": 1, "last": true, "width": 8.0,
		"points": [Vector2(72.8310345, 19.0539173), Vector2(72.8314724, 19.0539897)]},
]

var gate_positions := PackedVector3Array()
var _extent := EXTENT
var _east_boundary := PackedVector2Array()
var _bandra_outline := PackedVector2Array()
var playable_outline := PackedVector2Array()
var _tracked_actor: CharacterBody3D
var _safe_pose := Transform3D(Basis.IDENTITY, Vector3.INF)
var _wall := _material(Color("8a7465"))
var _concrete := _material(Color("b7ada1"))
var _reflector := _material(Color("b8432c"))
var _marking := _material(Color("d9d4c3"))


func configure(roads: Array[PackedVector3Array], project: Callable, asphalt: Material, extent := EXTENT,
		hill_road: Dictionary = {}, vaidya: Dictionary = {}, bandra_outline := PackedVector2Array()) -> void:
	name = "DistrictEdges"
	_extent = extent
	if not vaidya.is_empty():
		for point: Array in vaidya["east_boundary"]:
			_east_boundary.append(Vector2(float(point[0]), float(point[1])))
	if _valid_bandra_outline(bandra_outline):
		_bandra_outline = bandra_outline
	_build_perimeter(not hill_road.is_empty())
	for stub: Dictionary in STUBS:
		if not hill_road.is_empty() and int(stub["road"]) == 0:
			continue
		if not vaidya.is_empty() and stub["name"] == "Chapel Road":
			continue
		var road: PackedVector3Array = roads[stub["road"]]
		var previous := road[-1] if stub["last"] else road[0]
		var direction := Vector3.ZERO
		var width: float = stub["width"]
		# Ranwar v1 carries Bazar Road as mapped pavement clipped to the buildings.
		var use_mapped_bazar: bool = not hill_road.is_empty() and stub["name"] == "Bazar Road"
		for coordinate: Vector2 in stub["points"]:
			var next: Vector3 = project.call(coordinate)
			var outgoing := (next - previous).normalized()
			if not use_mapped_bazar:
				if stub["name"] == "Bazar Road" and direction != Vector3.ZERO:
					_add_bazar_road_join(previous, direction, outgoing, width, asphalt)
				_add_road_segment(previous, next, width, asphalt)
			direction = outgoing
			previous = next
		if not use_mapped_bazar:
			_add_road_segment(previous, previous + direction * 15.0, width, asphalt)
			_add_gate(stub["name"], previous, direction, width)
	for gate: Dictionary in hill_road.get("gates", []):
		_add_layout_gate(gate, float(hill_road["width_m"]))
	for gate: Dictionary in vaidya.get("gates", []):
		_add_layout_gate(gate, float(gate["width_m"]))


func _valid_bandra_outline(outline: PackedVector2Array) -> bool:
	var count := outline.size()
	if count < 3 or count > MAX_BANDRA_OUTLINE_POINTS:
		return false
	# The open chain replaces part of the existing south edge, from right to left.
	# Its interior vertices can extend beyond the original rectangle.
	var baseline := _extent.end.y
	var first := outline[0]
	var last := outline[-1]
	var tolerance := BANDRA_EDGE_TOLERANCE
	if not is_equal_approx(first.y, baseline) or not is_equal_approx(last.y, baseline) \
			or not (_extent.position.x < last.x and last.x < first.x and first.x < _extent.end.x):
		return false
	var reaches_outward := false
	for index in count:
		var point := outline[index]
		if not point.is_finite() or point.y < baseline - tolerance:
			return false
		if absf(point.y - baseline) <= tolerance and (point.x < last.x or point.x > first.x):
			return false
		if index > 0 and point.distance_squared_to(outline[index - 1]) <= tolerance * tolerance:
			return false
		reaches_outward = reaches_outward or point.y > baseline + tolerance
	if not reaches_outward:
		return false
	for index in count - 1:
		var a := outline[index]
		var b := outline[index + 1]
		for other in range(index + 2, count - 1):
			var c := outline[other]
			var d := outline[other + 1]
			if Geometry2D.segment_intersects_segment(a, b, c, d) != null:
				return false
			# Segment intersections exclude collinear overlaps. Reject those too.
			if Geometry2D.get_closest_point_to_segment(a, c, d).distance_squared_to(a) <= tolerance * tolerance \
					or Geometry2D.get_closest_point_to_segment(b, c, d).distance_squared_to(b) <= tolerance * tolerance \
					or Geometry2D.get_closest_point_to_segment(c, a, b).distance_squared_to(c) <= tolerance * tolerance \
					or Geometry2D.get_closest_point_to_segment(d, a, b).distance_squared_to(d) <= tolerance * tolerance:
				return false
	var perimeter := PackedVector2Array([_extent.position, Vector2(_extent.end.x, _extent.position.y), _extent.end])
	perimeter.append_array(outline)
	perimeter.append(Vector2(_extent.position.x, baseline))
	return not Geometry2D.triangulate_polygon(perimeter).is_empty()


func _add_layout_gate(gate: Dictionary, width: float) -> void:
	var p: Array = gate["center"]
	var q: Array = gate["outside"]
	var point := Vector3(float(p[0]), 0.0, float(p[1]))
	var outside := Vector3(float(q[0]), 0.0, float(q[1]))
	_add_gate(gate["label"], point, (outside - point).normalized(), width)


func playable_extent() -> Rect2:
	var result := _extent
	for point: Vector2 in _east_boundary:
		result = result.expand(point)
	for point: Vector2 in _bandra_outline:
		result = result.expand(point)
	return result


func _inside(plane: Vector2, margin := 0.0) -> bool:
	if playable_outline.is_empty():
		return _extent.grow(-margin).has_point(plane)
	if not Geometry2D.is_point_in_polygon(plane, playable_outline):
		return false
	for index in playable_outline.size():
		var a := playable_outline[index]
		var b := playable_outline[(index + 1) % playable_outline.size()]
		var nearest := Geometry2D.get_closest_point_to_segment(plane, a, b)
		if nearest.distance_squared_to(plane) < margin * margin:
			return false
	return true


func notice_at(position: Vector3) -> String:
	if not position.is_finite():
		return ""
	for gate: Vector3 in gate_positions:
		if Vector2(gate.x - position.x, gate.z - position.z).length_squared() < GATE_NOTICE_RANGE ** 2:
			return "Road closed. Turn back toward Ranwar."
	if not _inside(Vector2(position.x, position.z), 5.0):
		return "Ranwar ends here. Follow the streets back."
	return ""


func clear_checkpoint() -> void:
	_tracked_actor = null
	_safe_pose.origin = Vector3.INF


func recovery_pose(actor: CharacterBody3D, fallback: Transform3D) -> Transform3D:
	if actor != _tracked_actor:
		clear_checkpoint()
		_tracked_actor = actor
	var pose := actor.global_transform
	var position := pose.origin
	var plane := Vector2(position.x, position.z)
	if not pose.is_finite() or position.y < MIN_BODY_HEIGHT or not _inside(plane):
		return _safe_pose if _safe_pose.origin.is_finite() else fallback
	if position.y >= -0.1 and (actor.is_on_floor() or (not _safe_pose.origin.is_finite() and position.y <= 0.8)):
		if _inside(plane, 1.8):
			_safe_pose = pose
	return Transform3D(Basis.IDENTITY, Vector3.INF)


func _build_perimeter(v1: bool) -> void:
	var middle := _extent.get_center()
	var end := _extent.end
	# The v1 scene supplies the visible compound walls. Keep the exact
	# movement limits without drawing a second district-sized masonry layer.
	var perimeter_surface: Material = null if v1 else _wall
	_solid_box(self, "WestCompoundWall", Vector3(_extent.position.x, 1.25, middle.y), Vector3(1.0, 2.5, _extent.size.y + 1.0), perimeter_surface)
	if not _east_boundary.is_empty() or not _bandra_outline.is_empty():
		playable_outline = PackedVector2Array([_extent.position, Vector2(end.x, _extent.position.y)])
		playable_outline.append_array(_east_boundary)
		playable_outline.append(end)
		playable_outline.append_array(_bandra_outline)
		playable_outline.append(Vector2(_extent.position.x, end.y))
	if not _east_boundary.is_empty():
		_east_edge_span("EastCompoundWallNorth", _extent.position.y - 0.5, _east_boundary[0].y, perimeter_surface)
		_east_edge_span("EastCompoundWallSouth", _east_boundary[-1].y, end.y + 0.5, perimeter_surface)
		for index in range(1, _east_boundary.size()):
			var a := _east_boundary[index - 1]
			var b := _east_boundary[index]
			var delta := b - a
			var center := (a + b) * 0.5
			_solid_box(self, "VaidyaPerimeter%d" % index, Vector3(center.x, 1.25, center.y),
				Vector3(0.55, 2.5, delta.length() + 0.25), perimeter_surface, atan2(delta.x, delta.y))
	elif v1:
		_east_edge_span("EastCompoundWallNorth", _extent.position.y - 0.5, VAIDYA_SIGHTLINE_START)
		_east_edge_span("EastCompoundWallSouth", VAIDYA_SIGHTLINE_END, end.y + 0.5)
		_east_edge_span("VaidyaSightlineBoundary", VAIDYA_SIGHTLINE_START, VAIDYA_SIGHTLINE_END)
	else:
		_east_edge_span("EastCompoundWall", _extent.position.y - 0.5, end.y + 0.5, _wall)
	_solid_box(self, "NorthCompoundWall", Vector3(middle.x, 1.25, _extent.position.y), Vector3(_extent.size.x, 2.5, 1.0), perimeter_surface)
	if _bandra_outline.is_empty():
		_solid_box(self, "SouthCompoundWall", Vector3(middle.x, 1.25, end.y), Vector3(_extent.size.x, 2.5, 1.0), perimeter_surface)
		return
	var perimeter := PackedVector2Array([end])
	perimeter.append_array(_bandra_outline)
	perimeter.append(Vector2(_extent.position.x, end.y))
	for index in range(1, perimeter.size()):
		var a := perimeter[index - 1]
		var b := perimeter[index]
		var delta := b - a
		var center := (a + b) * 0.5
		_solid_box(self, "BandraPerimeter%d" % index, Vector3(center.x, 1.25, center.y),
			Vector3(1.0, 2.5, delta.length() + 1.0), perimeter_surface, atan2(delta.x, delta.y))


func _east_edge_span(label: String, from_z: float, to_z: float, appearance: Material = null) -> void:
	_solid_box(self, label, Vector3(_extent.end.x, 1.25, (from_z + to_z) * 0.5),
		Vector3(1.0, 2.5, to_z - from_z), appearance)


func _add_road_segment(from: Vector3, to: Vector3, width: float, asphalt: Material) -> void:
	var delta := to - from
	var direction := delta.normalized()
	var yaw := atan2(direction.x, direction.z)
	var asphalt_position := (from + to) * 0.5 + Vector3.UP * ROAD_SEGMENT_CENTER_HEIGHT
	var strip_length := delta.length() + ROAD_SEGMENT_OVERHANG * 2.0
	var strip := _box(self, "RoadContinuation", asphalt_position, Vector3(width, ROAD_SEGMENT_HEIGHT, strip_length), asphalt)
	strip.rotation.y = yaw
	if width > 10.0:
		for offset: int in range(6, floori(delta.length()) - 2, 8):
			var dash := _box(self, "LaneMarking", from + direction * float(offset) + Vector3.UP * 0.02,
				Vector3(0.13, 0.009, 2.2), _marking)
			dash.rotation.y = yaw


func _add_bazar_road_join(position: Vector3, incoming: Vector3, outgoing: Vector3, width: float,
		asphalt: Material) -> void:
	var approach := Vector2(incoming.x, incoming.z)
	var departure := Vector2(outgoing.x, outgoing.z)
	var center := Vector2(position.x, position.z)
	var outside := -signf(approach.cross(departure))
	var before := Vector2(-approach.y, approach.x) * (width * 0.5 * outside)
	var after := Vector2(-departure.y, departure.x) * (width * 0.5 * outside)
	var approach_end := center + approach * ROAD_SEGMENT_OVERHANG
	var departure_start := center - departure * ROAD_SEGMENT_OVERHANG
	# Fill the outer wedge between the two existing end caps. Use their
	# exact intersection and asphalt height to keep a flat, joined surface.
	var shared: Variant = Geometry2D.segment_intersects_segment(
		approach_end - before, approach_end + before, departure_start - after, departure_start + after
	)
	if not shared is Vector2:
		return
	var outline := PackedVector2Array([approach_end + before, shared, departure_start + after])
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for index in Geometry2D.triangulate_polygon(outline):
		var point := outline[index]
		surface.set_normal(Vector3.UP)
		surface.set_uv(point)
		surface.add_vertex(Vector3(point.x, position.y + ROAD_SEGMENT_CENTER_HEIGHT + ROAD_SEGMENT_HEIGHT * 0.5, point.y))
	surface.set_material(asphalt)
	var join := MeshInstance3D.new()
	join.name = "BazarRoadAsphaltJoin"
	join.mesh = surface.commit()
	add_child(join)


func _add_gate(label: String, position: Vector3, direction: Vector3, width: float) -> void:
	var gate := Node3D.new()
	gate.name = label.to_pascal_case() + "Gate"
	gate.position = position
	gate.rotation.y = atan2(direction.x, direction.z)
	add_child(gate)
	gate_positions.append(position)
	var barrier_width := width + 1.8
	_solid_box(gate, "ConcreteBarrier", Vector3(0.0, 0.65, 0.0), Vector3(barrier_width, 1.3, 0.7))
	var segments := ceili(barrier_width / 2.5)
	var segment_width := barrier_width / float(segments)
	var slabs := PackedVector3Array()
	var caps := PackedVector3Array()
	var stripes := PackedVector3Array()
	for segment in range(segments):
		var offset := (float(segment) + 0.5) * segment_width - barrier_width * 0.5
		slabs.append(Vector3(offset, 0.56, 0.0))
		caps.append(Vector3(offset, 1.19, 0.0))
		stripes.append(Vector3(offset, 0.78, -0.38))
	_box_instances(gate, "ConcreteSegments", slabs, Vector3(segment_width - 0.04, 1.12, 0.75), _concrete)
	_box_instances(gate, "BarrierCaps", caps, Vector3(segment_width - 0.04, 0.16, 0.62), _concrete)
	_box_instances(gate, "ReflectiveStripes", stripes, Vector3(segment_width * 0.65, 0.23, 0.03), _reflector)
	for side: float in [-1.0, 1.0]:
		_box(gate, "SignPost", Vector3(side * 0.76, 1.63, 0.0), Vector3(0.10, 0.72, 0.10), _wall)
	_box(gate, "ClosureSign", Vector3(0.0, 2.02, 0.0), Vector3(2.75, 0.79, 0.16), _reflector)
	var text := Label3D.new()
	text.text = "रस्ता बंद\nROAD CLOSED"
	text.font = ROAD_SIGN_FONT
	text.font_size = 60
	text.pixel_size = 0.004
	text.outline_size = 0
	text.position = Vector3(0.0, 2.02, -0.087)
	text.rotation.y = PI
	gate.add_child(text)


func _solid_box(parent: Node3D, label: String, position: Vector3, size: Vector3,
		appearance: Material = null, yaw := 0.0) -> void:
	var body := StaticBody3D.new()
	body.name = label
	body.position = position
	body.rotation.y = yaw
	parent.add_child(body)
	var collision := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	collision.shape = shape
	body.add_child(collision)
	if appearance != null:
		_box(body, "Surface", Vector3.ZERO, size, appearance)


func _box(parent: Node3D, label: String, position: Vector3, size: Vector3, appearance: Material) -> MeshInstance3D:
	var instance := MeshInstance3D.new()
	instance.name = label
	instance.position = position
	var mesh := BoxMesh.new()
	mesh.size = size
	mesh.material = appearance
	instance.mesh = mesh
	parent.add_child(instance)
	return instance


func _box_instances(parent: Node3D, label: String, positions: PackedVector3Array,
		size: Vector3, appearance: Material) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	mesh.material = appearance
	var transforms := MultiMesh.new()
	transforms.transform_format = MultiMesh.TRANSFORM_3D
	transforms.mesh = mesh
	transforms.instance_count = positions.size()
	for index in positions.size():
		transforms.set_instance_transform(index, Transform3D(Basis.IDENTITY, positions[index]))
	var instance := MultiMeshInstance3D.new()
	instance.name = label
	instance.multimesh = transforms
	parent.add_child(instance)


func _material(color: Color) -> Material:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = 0.95
	return material
