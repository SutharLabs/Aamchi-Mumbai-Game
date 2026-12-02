extends RefCounted
## Low painted kerbs and paired lanterns within the mapped Hill Road islands.

const Surfaces := preload("res://world/ranwar_surface_materials.gd")
const CURB_BASE := 0.004
const APRON_HEIGHT := 0.012
const KERB_PAINT_LENGTH := 0.58
const SEPARATOR_HALF_WIDTH := 0.25
const SEPARATOR_RISE := 0.13
const SEPARATOR_PROFILE_STEPS := 10
const SEPARATOR_NOSE_LENGTH := 0.60
const LAMP_HEIGHT := 6.25
const FOOT_RADIUS := 0.14
const PAINT_DARK := Color("33352f")
const PAINT_YELLOW := Color("c49a43")


static func add_to(parent: Node3D, layout: Dictionary, asphalt: Material) -> PackedVector3Array:
	_add_separator_apron(parent, layout["eastbound"], layout["westbound"],
		float(layout["median_separator_apron_width_m"]), asphalt)
	var paint := StandardMaterial3D.new()
	Surfaces.apply_box(paint, "curb")
	paint.albedo_color = Color.WHITE
	paint.vertex_color_use_as_albedo = true
	var metal := StandardMaterial3D.new()
	metal.albedo_color = Color("747d79")
	metal.metallic = 0.52
	metal.roughness = 0.56
	var glass := StandardMaterial3D.new()
	glass.albedo_color = Color("dbd3ab")
	glass.roughness = 0.32
	var luminaires := PackedVector3Array()
	for polygon: Array in layout["median_polygons"]:
		var outline := PackedVector2Array()
		for point: Array in polygon:
			outline.append(Vector2(float(point[0]), float(point[1])))
		var start := outline[0].y
		var end := start
		for point: Vector2 in outline:
			start = minf(start, point.y)
			end = maxf(end, point.y)
		_add_separator(parent, outline, start, end, paint)
		for station: Variant in layout["median_lamp_stations_z_m"]:
			var z := float(station)
			var position := _centre_at(outline, z)
			if not position.is_finite():
				continue
			# Keep the footing within the reserved island, clear of both lanes.
			var supported := true
			for cardinal in [Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN]:
				if not Geometry2D.is_point_in_polygon(position + cardinal * (FOOT_RADIUS + 0.07), outline):
					supported = false
			if not supported:
				continue
			var before := _centre_at(outline, z - 0.45)
			var after := _centre_at(outline, z + 0.45)
			if not before.is_finite() or not after.is_finite():
				continue
			var along := (after - before).normalized()
			var across := Vector3(along.y, 0.0, -along.x)
			luminaires.append_array(_add_lamp(parent, position, across, paint, metal, glass))
	return luminaires


static func _add_separator_apron(parent: Node3D, eastbound: Array, westbound: Array, width: float,
		asphalt: Material) -> void:
	var first := maxf(float(eastbound.back()[1]), float(westbound.back()[1]))
	var last := minf(float(eastbound.front()[1]), float(westbound.front()[1]))
	var stations := {first: true, last: true}
	for path: Array in [eastbound, westbound]:
		for point: Array in path:
			var z := float(point[1])
			if first < z and z < last:
				stations[z] = true
	var breaks := stations.keys()
	breaks.sort()
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var previous := PackedVector2Array()
	for z: float in breaks:
		var centre := (_lane_x_at(eastbound, z) + _lane_x_at(westbound, z)) * 0.5
		var next := PackedVector2Array([Vector2(centre - width * 0.5, z), Vector2(centre + width * 0.5, z)])
		if not previous.is_empty():
			for point: Vector2 in [previous[0], previous[1], next[1], previous[0], next[1], next[0]]:
				surface.set_normal(Vector3.UP)
				surface.set_uv(point)
				# Meet both wearing surfaces from just below, with no raised road collision.
				surface.add_vertex(Vector3(point.x, APRON_HEIGHT, point.y))
		previous = next
	surface.index()
	surface.set_material(asphalt)
	var apron := MeshInstance3D.new()
	apron.name = "HillRoadSeparatorApron"
	apron.mesh = surface.commit()
	parent.add_child(apron)


static func _lane_x_at(path: Array, z: float) -> float:
	for index in range(path.size() - 1):
		var a: Array = path[index]
		var b: Array = path[index + 1]
		if b[1] <= z and z <= a[1] and a[1] != b[1]:
			return lerpf(float(a[0]), float(b[0]), (z - a[1]) / (b[1] - a[1]))
	return NAN


static func _add_separator(parent: Node3D, outline: PackedVector2Array, first: float, last: float,
		paint: Material) -> void:
	var concrete := SurfaceTool.new()
	concrete.begin(Mesh.PRIMITIVE_TRIANGLES)
	var origin := _centre_at(outline, (first + last) * 0.5)
	var courses := ceili((last - first) / KERB_PAINT_LENGTH)
	var length := (last - first) / courses
	var nose_samples := [first + 0.12, first + 0.27, first + 0.43, first + SEPARATOR_NOSE_LENGTH,
		last - SEPARATOR_NOSE_LENGTH, last - 0.43, last - 0.27, last - 0.12]
	for course in courses:
		var from := first + course * length
		var to := first + (course + 1) * length
		var slices := PackedFloat32Array([from])
		for sample: float in nose_samples:
			if from + 0.001 < sample and sample < to - 0.001:
				slices.append(sample)
		slices.append(to)
		var finish := 0.89 + float((course * 37) % 11) * 0.012
		var color := (PAINT_YELLOW if course % 2 == 0 else PAINT_DARK) * Color(finish, finish, finish)
		var previous := _separator_slice(outline, from, origin, first, last)
		for index in range(1, slices.size()):
			var following := _separator_slice(outline, slices[index], origin, first, last)
			for band in SEPARATOR_PROFILE_STEPS:
				for vertex: Vector3 in [previous[band], previous[band + 1], following[band + 1],
						previous[band], following[band + 1], following[band]]:
					concrete.set_color(color)
					concrete.set_uv(Vector2(vertex.z, vertex.x + vertex.y))
					concrete.add_vertex(vertex)
			previous = following
	concrete.generate_normals()
	concrete.index()
	concrete.set_material(paint)
	_add_median_body(parent, "HillRoadMedianSeparator", concrete.commit(), Vector3(origin.x, 0.0, origin.y))


static func _separator_slice(outline: PackedVector2Array, z: float, origin: Vector2,
		first: float, last: float) -> PackedVector3Array:
	# Shallow rounded shoulders and a longer nose keep the wheel trace on
	# walkable faces as it crosses the curb from either carriageway.
	var end_distance := minf(z - first, last - z)
	var progress := clampf(end_distance / SEPARATOR_NOSE_LENGTH, 0.0, 1.0)
	var edges := _crossing_at(outline, clampf(z, first + 0.001, last - 0.001))
	var half := minf(SEPARATOR_HALF_WIDTH, absf(edges.y - edges.x) * 0.47)
	var width := half * lerpf(0.04, 1.0, sqrt(progress))
	var rise := SEPARATOR_RISE * half / SEPARATOR_HALF_WIDTH * smoothstep(0.0, 1.0, progress)
	var centre := (edges.x + edges.y) * 0.5
	var points := PackedVector3Array()
	for band in range(SEPARATOR_PROFILE_STEPS + 1):
		var across := lerpf(-1.0, 1.0, float(band) / SEPARATOR_PROFILE_STEPS)
		var lift := rise * (1.0 + cos(PI * across)) * 0.5
		points.append(Vector3(centre - origin.x + width * across, CURB_BASE + lift, z - origin.y))
	return points


static func _add_median_body(parent: Node3D, name: String, mesh: ArrayMesh, origin: Vector3) -> void:
	var body := StaticBody3D.new()
	body.name = name
	body.position = origin
	parent.add_child(body, true)
	_add_visual(body, mesh)
	var shape := CollisionShape3D.new()
	shape.shape = mesh.create_trimesh_shape()
	body.add_child(shape)


static func _centre_at(outline: PackedVector2Array, z: float) -> Vector2:
	var edges := _crossing_at(outline, z)
	return Vector2((edges.x + edges.y) * 0.5, z) if edges.is_finite() else Vector2.INF


static func _crossing_at(outline: PackedVector2Array, z: float) -> Vector2:
	var crossings := PackedFloat32Array()
	for index in outline.size():
		var a := outline[index]
		var b := outline[(index + 1) % outline.size()]
		if minf(a.y, b.y) <= z and z < maxf(a.y, b.y):
			crossings.append(lerpf(a.x, b.x, (z - a.y) / (b.y - a.y)))
	return Vector2(crossings[0], crossings[1]) if crossings.size() == 2 else Vector2.INF


static func _add_lamp(parent: Node3D, point: Vector2, across: Vector3,
		paint: Material, metal: Material, glass: Material) -> PackedVector3Array:
	var body := StaticBody3D.new()
	body.name = "HillRoadMedianLight"
	body.position = Vector3(point.x, APRON_HEIGHT, point.y)
	parent.add_child(body, true)
	var fixture := SurfaceTool.new()
	fixture.begin(Mesh.PRIMITIVE_TRIANGLES)
	_tube(fixture, Vector3.ZERO, Vector3.UP * 0.12, FOOT_RADIUS, 0.105)
	fixture.set_material(paint)
	var mesh := fixture.commit()
	fixture.begin(Mesh.PRIMITIVE_TRIANGLES)
	_tube(fixture, Vector3.UP * 0.075, Vector3.UP * LAMP_HEIGHT, 0.086, 0.043)
	var cap := Vector3.UP * (LAMP_HEIGHT - 0.17)
	var head := BoxMesh.new()
	head.size = Vector3(0.38, 0.09, 0.27)
	var axes := Basis(across, Vector3.UP, across.cross(Vector3.UP))
	var lens_positions := PackedVector3Array()
	for sign_x: float in [-1.0, 1.0]:
		var elbow := cap + across * (0.24 * sign_x) + Vector3.UP * 0.075
		var end := cap + across * (0.83 * sign_x) + Vector3.UP * 0.23
		_tube(fixture, cap, elbow, 0.043, 0.039)
		_tube(fixture, elbow, end, 0.039, 0.030)
		var head_middle := end + across * (0.14 * sign_x)
		fixture.append_from(head, 0, Transform3D(axes, head_middle))
		lens_positions.append(head_middle - Vector3.UP * 0.047)
	fixture.set_material(metal)
	fixture.commit(mesh)
	fixture.begin(Mesh.PRIMITIVE_TRIANGLES)
	var lens := BoxMesh.new()
	lens.size = Vector3(0.31, 0.012, 0.22)
	var sources := PackedVector3Array()
	for local: Vector3 in lens_positions:
		fixture.append_from(lens, 0, Transform3D(axes, local))
		var light := SpotLight3D.new()
		light.position = local - Vector3.UP * 0.045
		light.rotation.x = -PI / 2.0
		light.spot_range = 17.0
		light.spot_angle = 62.0
		light.light_color = Color("fff0c8")
		light.light_energy = 0.0
		body.add_child(light)
		light.add_to_group(&"hill_road_median_lights")
		sources.append(body.position + light.position)
	fixture.set_material(glass)
	fixture.commit(mesh)
	_add_visual(body, mesh)
	var blocker := BoxShape3D.new()
	blocker.size = Vector3(0.19, 2.25, 0.19)
	var shape := CollisionShape3D.new()
	shape.shape = blocker
	shape.position.y = blocker.size.y * 0.5
	body.add_child(shape)
	return sources


static func _tube(st: SurfaceTool, a: Vector3, b: Vector3, base: float, tip: float) -> void:
	var segment := CylinderMesh.new()
	segment.bottom_radius = base
	segment.top_radius = tip
	segment.height = a.distance_to(b)
	segment.radial_segments = 10
	segment.rings = 1
	var up := (b - a).normalized()
	var right := up.cross(Vector3.FORWARD).normalized()
	var rotation := Basis(right, up, right.cross(up))
	st.append_from(segment, 0, Transform3D(rotation, (a + b) * 0.5))


static func _add_visual(body: StaticBody3D, mesh: ArrayMesh) -> void:
	var visual := MeshInstance3D.new()
	visual.mesh = mesh
	body.add_child(visual)
