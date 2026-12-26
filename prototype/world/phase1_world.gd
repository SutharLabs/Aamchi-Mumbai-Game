extends Node3D
## Deterministic present-day traversal blockout, not a surveyed current Bandra model.
## Modern OSM-derived polylines: see README.md and layout.json beside this script.

const RanwarFrontage := preload("res://world/ranwar_frontage.gd")
const RanwarMappedBuildings := preload("res://world/ranwar_mapped_buildings.gd")
const RanwarLaneFinish := preload("res://world/ranwar_lane_finish.gd")
const RanwarSurfaceMaterials := preload("res://world/ranwar_surface_materials.gd")
const RanwarStreetDetail := preload("res://world/ranwar_street_detail.gd")
const RanwarVisualChunks := preload("res://world/ranwar_visual_chunks.gd")
const RanwarV1Area := preload("res://world/ranwar_v1_area.gd")
const StPetersApproach := preload("res://world/st_peters_approach.gd")
const StPetersShelter := preload("res://world/st_peters_shelter.gd")
const RanwarStopDressing := preload("res://world/ranwar_stop_dressing.gd")
const RanwarArrivalGreenery := preload("res://world/ranwar_arrival_greenery.gd")
const ArrivalFrontage := preload("res://world/ranwar_arrival_frontage.gd")
const HillRoadFrontage := preload("res://world/ranwar_hill_road_frontage.gd")
const BackgroundFacade := preload("res://world/ranwar_background_facade.gd")
const RoofProps := preload("res://world/ranwar_roof_props.gd")
const HillRoadGround := preload("res://world/ranwar_hill_road_ground.gd")
const HillRoadMedian := preload("res://world/ranwar_hill_road_median.gd")
const MeenaHillRoad := preload("res://world/meena_hill_road.gd")
const BandraFacilities := preload("res://world/bandra_facilities.gd")
const BandraLandmarks := preload("res://world/bandra_landmarks.gd")
const RanwarDistrictEdges := preload("res://world/ranwar_district_edges.gd")
const RanwarParking := preload("res://world/ranwar_parking.gd")
const PAAN_SHOP := preload("res://world/props/indian_street_shop.glb")
# From OSM way 511064344, with a simplified forecourt along Hill Road.
const ST_PETERS_FRONT := Vector3(27.5, 0.0, -362.6)
const ST_PETERS_LOT := Rect2(22.6, -375.3, 31.0, 25.4)
const V1_EXTENT := Rect2(-205.87, -681.16, 588.35, 861.58)
const DEFAULT_TO_V1 := true
# The existing generated building at the opposite end of the shelter alley.
const STOP_FRONTAGE_POSITION := Vector3(33.91, 0.0, -329.31)
const HILL_ROAD_SHUTTER_LOT := Vector3(-13.35, 0.0, -414.37)
const SHOP_LABELS: Array[String] = [
	"MOBILE REPAIRS", "PARCEL DESK", "GROCERY & DAILY NEEDS", "PRINT & COPY",
	"LOCAL CAFE", "CYCLE SERVICE", "FRESH PRODUCE", "LAUNDRY"
]
const GROCERY_FRONTAGE := 2

const ORIGIN := Vector2(72.8260536, 19.0546940)
const EAST_METERS := 105220.0
const NORTH_METERS := 111320.0
const AXIS_FORWARD := Vector2(0.99347, 0.11401)
const PLAYER_START := Vector3(0.0, 0.5, 5.0)
const VEHICLE_START := Vector3(0.0, 0.55, 0.0)
const RICKSHAW_START := Vector3(-3.4, 0.55, 0.0)
const MOTORCYCLE_START := Vector3(-6.2, 0.55, 1.0)
const SCOOTER_START := Vector3(-8.7, 0.55, 1.5)
const SIDEWALK_WIDTH := 2.3
const SIDEWALK_HEIGHT := 0.12
const ROAD_WIDTHS: Array[float] = [14.0, 10.0, 8.0, 8.0]
const V1_ROAD_WIDTHS: Array[float] = [6.5, 7.0, 6.0, 6.0]
const V1_HILL_LAYOUT_PATH := "res://world/areas/ranwar_v1/hill-road.json"
const V1_VAIDYA_LAYOUT_PATH := RanwarV1Area.VAIDYA_LAYOUT_PATH
const V1_CARRIAGEWAY_LABELS := ["", "StPetersRoadCarriageway", "WarodaEastCarriageway", "WarodaWestCarriageway"]
const SIDEWALK_END_GAP := 9.0
const V1_HILL_STOP_BEFORE := 29.0
const V1_HILL_STOP_AFTER := 4.0
const RanwarLaneGraph := preload("res://world/ranwar_lane_graph.gd")
# Directions relative to ROAD_SOURCE, based on the bundled OSM snapshot tags.
const AMBIENT_DIRECTIONS: Array[int] = [
	RanwarLaneGraph.REVERSE, RanwarLaneGraph.BOTH, RanwarLaneGraph.REVERSE, RanwarLaneGraph.BOTH,
]
const ROAD_NAMES: Array[String] = ["Hill Road", "St Peter's Road", "Waroda Road east", "Waroda Road west"]
const ROAD_SOURCE: Array = [
	[Vector2(72.8260536,19.0546940), Vector2(72.8278068,19.0547279), Vector2(72.8283741,19.0547747), Vector2(72.8294289,19.0549497), Vector2(72.8300536,19.0550739), Vector2(72.8308263,19.0552115)],
	[Vector2(72.8308263,19.0552115), Vector2(72.8307538,19.0546559), Vector2(72.8306910,19.0541219), Vector2(72.8306934,19.0539441), Vector2(72.8307258,19.0537922)],
	[Vector2(72.8307258,19.0537922), Vector2(72.8302674,19.0537625), Vector2(72.8297316,19.0537443), Vector2(72.8293725,19.0538226), Vector2(72.8286970,19.0540686), Vector2(72.8284513,19.0541089)],
	[Vector2(72.8284513,19.0541089), Vector2(72.8275960,19.0541387), Vector2(72.8273395,19.0541344), Vector2(72.8269875,19.0541631), Vector2(72.8266270,19.0542347), Vector2(72.8264071,19.0543412), Vector2(72.8260753,19.0546043), Vector2(72.8260536,19.0546940)]
]
const GULLY_SOURCE: Array[Vector2] = [Vector2(72.8275960,19.0541387), Vector2(72.8276071,19.0542799), Vector2(72.8276677,19.0544493), Vector2(72.8277695,19.0546053), Vector2(72.8278068,19.0547279)]
# OSM Nagrana Lane way 31217220 in the reviewed Ranwar v1 game frame, Waroda to Hill Road.
const V1_GULLY_XZ: Array[Vector2] = [
	Vector2(79.92, -154.18), Vector2(64.43, -157.14), Vector2(61.30, -159.73),
	Vector2(46.43, -165.62), Vector2(36.50, -172.16), Vector2(30.39, -178.24),
	Vector2(17.28, -183.70),
]

var lane_graph: RanwarLaneGraph
var district_edges := RanwarDistrictEdges.new()
var spawn_at_arrival := false
var build_v1_foundation := false
var enable_facade_windows := false
var hill_median_luminaires := PackedVector3Array()
var force_legacy_area := false
var _roads: Array[PackedVector3Array] = []
var _gully := PackedVector3Array()
var hill_road_layout: Dictionary = {}
var vaidya_layout: Dictionary = {}
var v1_parking_layout: Dictionary = {}
var _lots: Array[Vector3] = []
var _materials: Dictionary = {}
var _visual_chunks: RanwarVisualChunks
var _v1_area: RanwarV1Area
var _meena_lot := Rect2()
var _arrival_position := PLAYER_START
var _arrival_yaw := 0.0
var _waroda_cross_position := Vector3.ZERO
var mapped_buildings := RanwarMappedBuildings.new()


func _ready() -> void:
	_select_area()
	var v1_foundation := build_v1_foundation or uses_v1_area()
	_build_materials()
	if not v1_foundation:
		_box("GroundSurface", Vector3(90,-0.50,-245), Vector3(420,1,700), "ground", false)
	var ground := StaticBody3D.new()
	ground.name = "Ground"
	var floor_shape := CollisionShape3D.new()
	floor_shape.shape = WorldBoundaryShape3D.new()
	ground.add_child(floor_shape)
	add_child(ground)
	for path: Array in ROAD_SOURCE:
		var points := PackedVector3Array()
		for coordinate: Vector2 in path:
			points.append(_project(coordinate))
		_roads.append(points)
	if v1_foundation:
		for point in V1_GULLY_XZ:
			_gully.append(Vector3(point.x, 0.0, point.y))
	else:
		for coordinate in GULLY_SOURCE:
			_gully.append(_project(coordinate))
	var widths := road_widths()
	var route_lines := _roads.duplicate()
	if v1_foundation:
		var layout: Variant = JSON.parse_string(FileAccess.get_file_as_string(V1_HILL_LAYOUT_PATH))
		if layout is Dictionary:
			hill_road_layout = layout
		if hill_road_layout.is_empty():
			push_error("Ranwar v1 requires its mapped Hill Road carriageways.")
			return
		if build_v1_foundation or (_v1_area != null and _v1_area.has_vaidya_extension):
			vaidya_layout = _load_vaidya_layout()
		route_lines[0] = hill_road_points(hill_road_layout["westbound_loop"])
	lane_graph = RanwarLaneGraph.new(route_lines, widths, AMBIENT_DIRECTIONS)
	_build_roads(widths, v1_foundation)
	if v1_foundation:
		route_lines[0] = hill_road_points(hill_road_layout["westbound"])
		route_lines.append(hill_road_points(hill_road_layout["eastbound"]))
		widths = widths.duplicate()
		widths.append(float(hill_road_layout["width_m"]))
	RanwarStreetDetail.add_to(self, route_lines, widths, _materials["asphalt"], _materials["frontage_kit"])
	if not v1_foundation:
		_build_gully()
	_build_footway_bollards(v1_foundation)
	if not v1_foundation:
		_build_recovery_yard()
		_build_st_peters()
		_build_meena_hill_road()
	_build_arrival_stop(v1_foundation)
	_build_waroda_cross()
	if not v1_foundation:
		_visual_chunks = RanwarVisualChunks.new()
		_visual_chunks.name = "BackgroundFrontageVisuals"
		add_child(_visual_chunks)
	mapped_buildings.name = "MappedBuildings"
	mapped_buildings.configure(_materials["frontage_kit"], v1_foundation)
	add_child(mapped_buildings)
	var visual_focus := _arrival_position if spawn_at_arrival else recovery_position()
	if _v1_area != null:
		add_child(_v1_area)
		if enable_facade_windows:
			_v1_area.build_facade_windows(mapped_buildings.entrances)
		_v1_area.start(visual_focus)
	elif not build_v1_foundation:
		RoofProps.add_to(self)
		_build_frontages()
		_visual_chunks.start("--stream-visual-chunks" in OS.get_cmdline_user_args(), visual_focus)
	_build_vehicle_bays(v1_foundation)
	_build_boundary(V1_EXTENT if v1_foundation else RanwarDistrictEdges.EXTENT)
	_build_markers()


func _select_area() -> void:
	var args := OS.get_cmdline_user_args()
	if build_v1_foundation or force_legacy_area or "--area=legacy" in args:
		return
	if not DEFAULT_TO_V1 and "--area=v1" not in args:
		return
	var candidate := RanwarV1Area.new()
	var parking_layout := RanwarParking.load_v1_layout()
	if not parking_layout.is_empty() and candidate.load_tiles():
		_v1_area = candidate
		v1_parking_layout = parking_layout
	else:
		candidate.free()
		push_warning("Ranwar v1 assets are unavailable. Using the legacy district.")


func _load_vaidya_layout() -> Dictionary:
	var file := FileAccess.open(V1_VAIDYA_LAYOUT_PATH, FileAccess.READ)
	if file == null or file.get_length() > 262144:
		return {}
	var layout: Variant = JSON.parse_string(file.get_as_text())
	if not layout is Dictionary or layout.get("schema_version") != 1:
		return {}
	var east: Variant = layout.get("east_boundary")
	if not east is Array or east.size() < 3 or east.size() > 40:
		return {}
	var previous_z := V1_EXTENT.position.y
	for point: Variant in east:
		if not _valid_layout_point(point) or float(point[0]) < V1_EXTENT.end.x - 0.01 \
				or float(point[1]) <= previous_z or float(point[1]) >= V1_EXTENT.end.y:
			return {}
		previous_z = float(point[1])
	if not is_equal_approx(float(east[0][0]), V1_EXTENT.end.x) \
			or not is_equal_approx(float(east[-1][0]), V1_EXTENT.end.x):
		return {}
	for key in ["roads", "footways"]:
		var routes: Variant = layout.get(key, [])
		if not routes is Array or routes.size() > 64:
			return {}
		for route: Variant in routes:
			if not route is Dictionary or not route.get("points") is Array or route["points"].size() < 2:
				return {}
			for point: Variant in route["points"]:
				if not _valid_layout_point(point):
					return {}
	var gates: Variant = layout.get("gates")
	if not gates is Array or gates.size() > 12:
		return {}
	for gate: Variant in gates:
		if not gate is Dictionary or not gate.get("label") is String \
				or not _valid_layout_point(gate.get("center")) or not _valid_layout_point(gate.get("outside")) \
				or float(gate.get("width_m", 0.0)) < 1.0 or float(gate["width_m"]) > 24.0:
			return {}
	return layout


func _valid_layout_point(point: Variant) -> bool:
	if not point is Array or point.size() != 2:
		return false
	for value: Variant in point:
		if not (value is float or value is int) or not is_finite(float(value)) or absf(float(value)) > 2000.0:
			return false
	return true


func map_road_geometry() -> Array[PackedVector3Array]:
	var roads := _roads.duplicate()
	for key in ["roads", "footways"]:
		for route: Dictionary in vaidya_layout.get(key, []):
			roads.append(hill_road_points(route["points"]))
	return roads


func uses_v1_area() -> bool:
	return _v1_area != null


func recovery_position() -> Vector3:
	return RanwarParking.anchor(v1_parking_layout, "recovery") if uses_v1_area() else PLAYER_START


func road_widths() -> Array[float]:
	return V1_ROAD_WIDTHS if build_v1_foundation or uses_v1_area() else ROAD_WIDTHS


static func hill_road_points(coordinates: Array) -> PackedVector3Array:
	var points := PackedVector3Array()
	for point: Array in coordinates:
		points.append(Vector3(float(point[0]), 0.0, float(point[1])))
	return points



func visual_residency_stats() -> Dictionary:
	if _v1_area != null:
		return _v1_area.stats()
	return _visual_chunks.stats() if _visual_chunks != null else {}


func set_facade_night_amount(value: float) -> void:
	if _v1_area != null:
		_v1_area.set_facade_night_amount(value)


func arrival_position() -> Vector3:
	return _arrival_position


func arrival_yaw() -> float:
	return _arrival_yaw


func building_entrances() -> Array[Dictionary]:
	if _v1_area == null:
		return mapped_buildings.entrances
	var entrances := mapped_buildings.entrances.duplicate()
	for point: Dictionary in _v1_area.access_points:
		var kind: String = point["kind"]
		var owner: String = point["owner"]
		if not kind.ends_with("_door") or not owner.is_valid_int():
			continue
		var way := owner.to_int()
		if RanwarMappedBuildings.OPEN_SHOPS.has(way):
			continue
		var threshold := Vector3(float(point["x"]), 0.0, float(point["z"]))
		var bearing := deg_to_rad(float(point["heading_deg"]))
		var outward := Vector3(-sin(bearing), 0.0, -cos(bearing))
		entrances.append({
			"osm_way": way, "name": "Ranwar building %d" % way, "kind": kind,
			"threshold": threshold, "outside": threshold + outward, "inside": threshold - outward,
			"playable": false,
		})
	return entrances


func area_access_points() -> Array[Dictionary]:
	return _v1_area.access_points.duplicate(true) if _v1_area != null else []


func facility_markers() -> Array[Dictionary]:
	var markers: Array[Dictionary] = []
	for site: Dictionary in BandraFacilities.SITES:
		markers.append({
			"id": site["id"], "label": site["label"], "kind": site["kind"],
			"position": _project(site["coordinate"]), "playable": site["playable"],
		})
	return markers


func landmark_markers() -> Array[Dictionary]:
	var markers: Array[Dictionary] = []
	for site: Dictionary in BandraLandmarks.SITES:
		var position := _project(site["coordinate"])
		if site["id"] == &"waroda_cross":
			position = _waroda_cross_position
		markers.append({
			"id": site["id"], "label": site["label"], "kind": site["kind"],
			"position": position, "playable": site["playable"],
		})
	return markers


func sea_link_route() -> PackedVector3Array:
	var route := PackedVector3Array()
	for coordinate: Vector2 in BandraLandmarks.SEA_LINK_ROUTE:
		route.append(_project(coordinate))
	return route


static func map_north_up(point: Vector3) -> Vector2:
	return Vector2(point.x * AXIS_FORWARD.y - point.z * AXIS_FORWARD.x,
		point.x * AXIS_FORWARD.x + point.z * AXIS_FORWARD.y)


func _project(coordinate: Vector2) -> Vector3:
	var relative := coordinate - ORIGIN
	var local_meters := Vector2(relative.x * EAST_METERS, relative.y * NORTH_METERS)
	return Vector3(local_meters.x * AXIS_FORWARD.y - local_meters.y * AXIS_FORWARD.x, 0.0, -local_meters.dot(AXIS_FORWARD))


func practice_pedestrian_path(side: float) -> PackedVector3Array:
	var start := _roads[0][0]
	var forward := (_roads[0][1] - start).normalized()
	var across := Vector3(-forward.z, 0.0, forward.x)
	var path_start := start + across * side * ((ROAD_WIDTHS[0] + SIDEWALK_WIDTH) * 0.5)
	# The gully-mouth clearance leaves the eastern frontage at ground level.
	path_start.y = SIDEWALK_HEIGHT if side < 0.0 else 0.0
	var near := path_start + forward * 11.0
	var far := path_start + forward * 28.0
	return PackedVector3Array([near, far] if side > 0.0 else [far, near])


func _build_materials() -> void:
	var colors := {
		"ground": Color("ad9d81"), "asphalt": Color("42484d"),
		"paving": Color("aba699"), "curb": Color("dad1b9"),
		"paint": Color("d3bd78"), "barrier": Color("c9993e"),
		"roof": Color("885d4c"), "dark": Color("28383e"),
		"cream": Color("d9c9a7"), "ochre": Color("bd9f66"),
		"mint": Color("93aba0"), "rose": Color("b58e83"),
		"blue": Color("879da9"), "gully": Color("8b8980"),
		"bay": Color("344247"), "bay_cyan": Color("32d7d2"),
		"white_paint": Color("f1ede2"), "stop_red": Color("823c37")
	}
	for key: String in colors:
		var material := StandardMaterial3D.new()
		material.albedo_color = colors[key]
		material.roughness = 1.0
		RanwarSurfaceMaterials.apply_box(material, key)
		_materials[key] = material
	_materials["frontage_kit"] = RanwarSurfaceMaterials.make_batch()


func _box(label: String, at: Vector3, size: Vector3, material_name: String, solid: bool = false, rotation_y: float = 0.0) -> Node3D:
	var root: Node3D
	if solid:
		root = StaticBody3D.new()
	else:
		root = Node3D.new()
	root.name = label
	root.position = at
	root.rotation.y = rotation_y
	add_child(root)
	var mesh_instance := MeshInstance3D.new()
	var box_mesh := BoxMesh.new()
	box_mesh.size = size
	mesh_instance.mesh = box_mesh
	mesh_instance.material_override = _materials[material_name]
	root.add_child(mesh_instance)
	if solid:
		_add_box_collision(root, size)
	return root


func _add_box_collision(body: Node3D, size: Vector3) -> void:
	var collision := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	collision.shape = shape
	body.add_child(collision)


func _strip(label: String, from: Vector3, to: Vector3, width: float, height: float, top: float, material_name: String, solid: bool) -> void:
	var delta := to - from
	var middle := (from + to) * 0.5
	middle.y = top - height * 0.5
	_box(label, middle, Vector3(width,height,delta.length() + 0.12), material_name, solid, atan2(delta.x,delta.z))


func _build_roads(widths: Array[float], v1_foundation: bool) -> void:
	for road_index in range(_roads.size()):
		var points: PackedVector3Array = _roads[road_index]
		var width := widths[road_index]
		if v1_foundation:
			if road_index == 0:
				_build_v1_hill_road()
			else:
				_build_v1_carriageway(points, width, V1_CARRIAGEWAY_LABELS[road_index])
			continue
		for index in range(points.size() - 1):
			var from: Vector3 = points[index]
			var to: Vector3 = points[index + 1]
			var length := from.distance_to(to)
			var along := (to-from).normalized()
			# Keep a single collision floor under the road to avoid catching on mesh seams.
			_strip("Road",from,to,width,0.03,0.015,"asphalt",false)
			if length > 20.0:
				_build_roadside_walkways(from + along * SIDEWALK_END_GAP, to - along * SIDEWALK_END_GAP, width)
			if width >= 10.0:
				var distance := 5.0
				while distance < length-4.0:
					_strip("CenterDash",from+along*distance,from+along*minf(distance+3.0,length),0.14,0.008,0.024,"white_paint",false)
					distance += 10.0
		# Junction pads cover small polyline corner gaps without a navigation mesh.
		for point: Vector3 in points:
			_box("Junction",point+Vector3(0,-0.004,0),Vector3(width,0.032,width),"asphalt",false)


func _build_roadside_walkways(start: Vector3, end: Vector3, width: float, both_sides: bool = true) -> void:
	var along := (end - start).normalized()
	var across := Vector3(-along.z, 0.0, along.x)
	for side: float in [-1.0, 1.0]:
		if side > 0.0 and not both_sides:
			continue
		var offset := across * side * ((width + SIDEWALK_WIDTH) * 0.5)
		var midpoint := (start + end) * 0.5 + offset
		if _distance_to_path(midpoint, _gully) < start.distance_to(end) * 0.5 + 2.0:
			continue
		_strip("Sidewalk", start + offset, end + offset, SIDEWALK_WIDTH, SIDEWALK_HEIGHT, SIDEWALK_HEIGHT, "paving", true)
		var edge := across * side * (width * 0.5 + 0.12)
		_strip("Curb", start + edge, end + edge, 0.22, 0.14, 0.14, "curb", true)


func _build_v1_carriageway(points: PackedVector3Array, width: float, label: String) -> void:
	var path := PackedVector2Array()
	for point in points:
		path.append(Vector2(point.x, point.z))
	# Match the mapped road width through bends. The v1 area supplies clipped sidewalks.
	var outlines := Geometry2D.offset_polyline(path, width * 0.5, Geometry2D.JOIN_ROUND, Geometry2D.END_ROUND)
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for outline in outlines:
		for index in Geometry2D.triangulate_polygon(outline):
			var point := outline[index]
			surface.set_normal(Vector3.UP)
			surface.set_uv(point)
			surface.add_vertex(Vector3(point.x, 0.015, point.y))
	surface.index()
	var carriageway := MeshInstance3D.new()
	carriageway.name = label
	carriageway.mesh = surface.commit()
	carriageway.material_override = _materials["asphalt"]
	add_child(carriageway)


func _build_v1_hill_road() -> void:
	var width := float(hill_road_layout["width_m"])
	_build_v1_carriageway(hill_road_points(hill_road_layout["westbound"]), width, "HillRoadWestbound")
	_build_v1_carriageway(hill_road_points(hill_road_layout["eastbound"]), width, "HillRoadEastbound")
	for connector: Dictionary in hill_road_layout["junction_connectors"]:
		_build_v1_carriageway(hill_road_points(connector["points"]), float(connector["width_m"]),
			"HillRoadLink%d" % int(connector["osm_way"]))
	var layby: Dictionary = hill_road_layout["stop_layby"]
	_build_v1_carriageway(hill_road_points(layby["points"]), float(layby["width_m"]), "HillRoadBestLayby")
	hill_median_luminaires = HillRoadMedian.add_to(self, hill_road_layout, _materials["asphalt"])


func _build_gully() -> void:
	var finish := SurfaceTool.new()
	finish.begin(Mesh.PRIMITIVE_TRIANGLES)
	finish.set_smooth_group(-1)
	for index in range(_gully.size()-1):
		_strip("NagranaFootway",_gully[index],_gully[index+1],2.4,0.03,0.025,"gully",false)
		var direction: Vector3 = (_gully[index+1]-_gully[index]).normalized()
		var across := Vector3(-direction.z,0,direction.x)
		var start_across := _gully_paving_corner(index, across)
		var end_across := _gully_paving_corner(index + 1, across)
		var distance := 0.0
		var length: float = _gully[index].distance_to(_gully[index+1])
		while distance < length:
			var part_end := minf(distance+2.0,length)
			var panel_start := _gully[index] + direction * distance
			var panel_end := _gully[index] + direction * part_end
			# Clip walls out of the driving carriageways at both mouths.
			if _outside_carriageway(panel_start.lerp(panel_end, 0.5), 2.0):
				var panel_start_across := start_across if is_zero_approx(distance) else across
				var panel_end_across := end_across if is_equal_approx(part_end, length) else across
				RanwarLaneFinish.add_panel(finish, panel_start, panel_end, across, panel_start_across, panel_end_across)
				for side: float in [-1.0,1.0]:
					_strip("GullyWall",panel_start+across*side*1.55,panel_end+across*side*1.55,0.35,1.4,1.4,"cream",true)
			distance = part_end
	finish.generate_normals()
	finish.index()
	var finish_mesh := MeshInstance3D.new()
	finish_mesh.name = "NagranaPavingAndWallFinish"
	finish_mesh.mesh = finish.commit()
	finish_mesh.material_override = _materials["frontage_kit"]
	add_child(finish_mesh)


func _build_footway_bollards(v1_foundation: bool) -> void:
	# Physical filters reinforce the on-foot-only route; clear gap is 1.1 m.
	for endpoint: int in [0,_gully.size()-1]:
		var point: Vector3 = _gully[endpoint]
		var inside: Vector3 = _gully[1] if endpoint == 0 else _gully[_gully.size()-2]
		var direction := (inside-point).normalized()
		var across := Vector3(-direction.z,0,direction.x)
		var inset := 7.0 if endpoint == 0 else 10.0
		for side: float in [-1.0,1.0]:
			_box("FootwayBollard",point+direction*inset+across*side*0.7+Vector3(0,0.5,0),
				Vector3(0.3,1.0,0.3),"barrier",true,atan2(direction.x,direction.z) if v1_foundation else 0.0)


func _gully_paving_corner(index: int, across: Vector3) -> Vector3:
	if index == 0 or index == _gully.size() - 1:
		return across
	var approach := (_gully[index] - _gully[index - 1]).normalized()
	var departure := (_gully[index + 1] - _gully[index]).normalized()
	var direction := (approach + departure).normalized()
	var corner := Vector3(-direction.z, 0.0, direction.x)
	return corner / maxf(0.75, corner.dot(across))


func _build_recovery_yard() -> void:
	_box("RecoveryYard",Vector3(-28,-0.015,-32),Vector3(48,0.05,82),"asphalt",false)
	# Separate handling ramp: 1.2 m rise over 15 m, deck, and matching descent.
	var ramp_angle := atan2(1.2,15.0)
	var ramp_up := _box("SlopeUp",Vector3(-31,0.52,-35.5),Vector3(7,0.16,sqrt(226.44)),"paving",true)
	ramp_up.rotation.x = ramp_angle
	_box("SlopeDeck",Vector3(-31,1.12,-47),Vector3(7,0.16,8),"paving",true)
	var ramp_down := _box("SlopeDown",Vector3(-31,0.52,-58.5),Vector3(7,0.16,sqrt(226.44)),"paving",true)
	ramp_down.rotation.x = -ramp_angle
	_box("ImpactWall",Vector3(-50,0.7,-68),Vector3(7,1.4,0.8),"barrier",true)
	_box("CurbTest",Vector3(-11,0.11,-45),Vector3(0.4,0.22,8),"curb",true)
	_label("HANDLING YARD",Vector3(-31,3,-10))
	_label("SLOPE / CURB / RECOVERY",Vector3(-31,3,-26))


func _distance_to_path(point: Vector3, path: PackedVector3Array) -> float:
	var result := INF
	for index in range(path.size()-1):
		result = minf(result,point.distance_to(Geometry3D.get_closest_point_to_segment(point,path[index],path[index+1])))
	return result


func _outside_carriageway(point: Vector3, margin: float) -> bool:
	for road_index in range(_roads.size()):
		if _distance_to_path(point,_roads[road_index]) < ROAD_WIDTHS[road_index]*0.5+margin:
			return false
	return true


func _is_free_lot(point: Vector3, radius: float) -> bool:
	if point.x < 5.0 and point.z > -85.0:
		return false
	for road_index in range(_roads.size()):
		if _distance_to_path(point,_roads[road_index]) < ROAD_WIDTHS[road_index]*0.5+radius+2.5:
			return false
	if _distance_to_path(point,_gully) < radius+4.0:
		return false
	for existing: Vector3 in _lots:
		if existing.distance_to(point) < radius+10.0:
			return false
	return true


func _build_st_peters() -> void:
	var church := StPetersApproach.create(_materials["frontage_kit"])
	church.position = ST_PETERS_FRONT
	church.rotation.y = PI * 0.5
	add_child(church)


func _build_waroda_cross() -> void:
	var reference := _project(BandraLandmarks.WARODA_CROSS)
	var road := _roads[3]
	var curb := road[0]
	for index in range(road.size() - 1):
		var candidate := Geometry3D.get_closest_point_to_segment(reference, road[index], road[index + 1])
		if reference.distance_squared_to(candidate) < reference.distance_squared_to(curb):
			curb = candidate
	var outward := (reference - curb).normalized()
	# Keep the mapped side of Waroda Road and clear the authored wider carriageway and footpath.
	_waroda_cross_position = curb + outward * (ROAD_WIDTHS[3] * 0.5 + SIDEWALK_WIDTH + 0.92)
	var cross := Node3D.new()
	cross.name = "WarodaWaysideCross"
	cross.position = _waroda_cross_position
	cross.rotation.y = atan2(outward.x, outward.z)
	add_child(cross)
	var parts := [
		["Platform", Vector3(0, 0.10, 0), Vector3(1.45, 0.20, 1.18), "paving", true],
		["Foot", Vector3(0, 0.31, 0), Vector3(1.13, 0.22, 0.94), "curb", false],
		["Pedestal", Vector3(0, 0.78, 0), Vector3(0.75, 0.72, 0.65), "cream", true],
		["PedestalCap", Vector3(0, 1.15, 0), Vector3(0.91, 0.12, 0.78), "curb", false],
		["Shaft", Vector3(0, 1.93, 0), Vector3(0.21, 1.44, 0.20), "cream", false],
		["Arms", Vector3(0, 2.29, 0), Vector3(1.08, 0.20, 0.20), "cream", false],
	]
	for part: Array in parts:
		_box(part[0], cross.transform * part[1], part[2], part[3], part[4], cross.rotation.y).reparent(cross)


func _build_arrival_stop(v1_foundation: bool) -> void:
	var anchor := _project(BandraFacilities.ARRIVAL)
	var hill_road := _roads[0]
	var center := hill_road[0]
	var along := Vector3.FORWARD
	var segment := 0
	for index in range(hill_road.size() - 1):
		var nearest := Geometry3D.get_closest_point_to_segment(anchor, hill_road[index], hill_road[index + 1])
		if nearest.distance_squared_to(anchor) < center.distance_squared_to(anchor):
			center = nearest
			along = (hill_road[index + 1] - hill_road[index]).normalized()
			segment = index
	var church_side := Vector3(-along.z, 0.0, along.x)
	var curb_edge := ROAD_WIDTHS[0] * 0.5
	# Preserve legacy arrival position/yaw so RanwarStreet -> RanwarV1 gameplay anchors remain exact.
	var shelter := center + church_side * (curb_edge + SIDEWALK_WIDTH + 1.05) - along * 3.9
	var shelter_yaw := atan2(-church_side.x, -church_side.z)
	var west := -along
	_arrival_position = center + church_side * (curb_edge + SIDEWALK_WIDTH * 0.5) - along * 1.1
	_arrival_position.y = SIDEWALK_HEIGHT + 0.35
	_arrival_yaw = atan2(-west.x, -west.z)

	if v1_foundation:
		# Align St. Peter's curb and continuous broad church-side pavement flush with the true
		# straight OSM Hill Road westbound carriageway (no artificial 3.8 m asphalt bulge!).
		var wb_pts: PackedVector3Array = hill_road_points(hill_road_layout["westbound"])
		var wb_seg := 0
		var wb_center := wb_pts[0]
		for i in range(wb_pts.size() - 1):
			var q := Geometry3D.get_closest_point_to_segment(anchor, wb_pts[i], wb_pts[i + 1])
			if q.distance_squared_to(anchor) < wb_center.distance_squared_to(anchor):
				wb_center = q
				wb_seg = i
		var wb_start := wb_pts[wb_seg]
		var wb_end := wb_pts[wb_seg + 1]
		var wb_along := (wb_end - wb_start).normalized()
		var wb_church := Vector3(-wb_along.z, 0.0, wb_along.x)
		if wb_church.dot(church_side) < 0.0:
			wb_along = -wb_along
			wb_church = -wb_church
			var tmp := wb_start
			wb_start = wb_end
			wb_end = tmp
		var wb_curb_edge := float(hill_road_layout["width_m"]) * 0.5
		var wb_len := wb_start.distance_to(wb_end)
		var wb_at := wb_start.distance_to(wb_center)
		var wb_first := maxf(4.0, wb_at - 44.0)
		var wb_last := minf(wb_len - 4.0, wb_at + 46.0)
		if wb_last > wb_first:
			var stop_start := wb_start + wb_along * wb_first
			var stop_end := wb_start + wb_along * wb_last
			var v1_walk_w := 6.6
			var offset := wb_church * (wb_curb_edge + v1_walk_w * 0.5)
			_strip("Sidewalk", stop_start + offset, stop_end + offset, v1_walk_w,
				SIDEWALK_HEIGHT, SIDEWALK_HEIGHT, "paving", true)
			var curb := wb_church * (wb_curb_edge + 0.12)
			_strip("Curb", stop_start + curb, stop_end + curb, 0.22, 0.14, 0.14, "curb", true)
			# Smooth single-bevel sloped end ramps feathering flush from SIDEWALK_HEIGHT down to road level (zero double lip!)
			var ramp_len := 3.2
			var ramp_pitch := atan2(SIDEWALK_HEIGHT, ramp_len)
			var ramp_diag := sqrt(ramp_len * ramp_len + SIDEWALK_HEIGHT * SIDEWALK_HEIGHT)
			var ramp_thick := 0.04
			for ramp_dir: float in [-1.0, 1.0]:
				var r0 := stop_start if ramp_dir < 0.0 else stop_end
				var r1 := r0 + wb_along * (ramp_dir * ramp_len)
				var r_delta := r1 - r0
				var r_yaw := atan2(r_delta.x, r_delta.z)
				var r_mid := (r0 + r1) * 0.5 + offset
				r_mid.y = SIDEWALK_HEIGHT * 0.5 - ramp_thick * 0.5
				var r_slab := _box("SidewalkRamp", r_mid, Vector3(v1_walk_w, ramp_thick, ramp_diag), "paving", true, r_yaw)
				r_slab.rotation.x = ramp_pitch
				var rc_mid := (r0 + r1) * 0.5 + curb
				rc_mid.y = SIDEWALK_HEIGHT * 0.5 - ramp_thick * 0.5
				var rc_slab := _box("CurbRamp", rc_mid, Vector3(0.22, ramp_thick, ramp_diag), "curb", true, r_yaw)
				rc_slab.rotation.x = ramp_pitch
		HillRoadGround.add_to(self, wb_start, wb_end, wb_center, wb_curb_edge, _materials, true)
		RanwarArrivalGreenery.add_to(self, shelter, along, church_side, _materials["frontage_kit"])
		return

	HillRoadGround.add_to(self, hill_road[segment], hill_road[segment + 1], center, curb_edge, _materials, false)
	var deck_top := SIDEWALK_HEIGHT
	_box("StPetersStopPlatform", shelter + Vector3.UP * (deck_top * 0.5), Vector3(5.0, deck_top, 2.30), "paving", true, shelter_yaw)
	var bench := shelter + church_side * 0.49
	for end: float in [-1.0, 1.0]:
		var post := shelter + along * (2.08 * end) + church_side * 0.69
		_box("StPetersStopPost", post + Vector3.UP * 1.31, Vector3(0.12, 2.5, 0.12), "dark", true, shelter_yaw)
		var leg := bench + along * (1.20 * end) + Vector3.UP * 0.31
		_box("StPetersStopBenchLeg", leg, Vector3(0.12, 0.42, 0.35), "dark", false, shelter_yaw)
	_box("StPetersStopBenchSeat", bench + Vector3.UP * 0.57, Vector3(2.97, 0.12, 0.50), "curb", true, shelter_yaw)
	_box("StPetersStopBack", shelter + church_side * 0.70 + Vector3.UP * 1.60,
		Vector3(4.18, 1.65, 0.10), "dark", true, shelter_yaw)
	StPetersShelter.add_kit(self, shelter, shelter_yaw, _materials["frontage_kit"])
	StPetersShelter.add_curb_detail(self, shelter, shelter_yaw, _materials["frontage_kit"])
	RanwarStopDressing.add_to(self, shelter, along, church_side, _materials["frontage_kit"])
	RanwarArrivalGreenery.add_to(self, shelter, along, church_side, _materials["frontage_kit"])
	# The existing ground plane supports this flush, visual-only apron behind the shelter.
	_box("StPetersPavedApron", shelter + church_side * 1.69, Vector3(6.4, 0.018, 1.45),
		"paving", false, shelter_yaw)
	var fascia := _box("StPetersStopFascia", shelter - church_side * 1.01 + Vector3.UP * 2.34,
		Vector3(4.85, 0.39, 0.08), "stop_red", false, shelter_yaw)
	StPetersShelter.add_sign_face(fascia, 0.044, Vector2(4.76, 0.354), StPetersShelter.FASCIA_SIGN)
	# A small sign on the shelter end makes the stop legible from the arrival position.
	var end_sign := _box("StPetersStopSign", shelter + along * 2.1 + Vector3.UP * 1.88,
		Vector3(1.45, 0.35, 0.07), "stop_red", false, atan2(along.x, along.z))
	StPetersShelter.add_sign_face(end_sign, 0.039, Vector2(1.36, 0.30), StPetersShelter.END_SIGN)


func _build_meena_hill_road() -> void:
	var footprint := PackedVector3Array()
	for coordinate: Vector2 in MeenaHillRoad.FOOTPRINT_LON_LAT:
		var point := _project(coordinate)
		var ground := Vector2(point.x, point.z)
		if footprint.is_empty():
			_meena_lot.position = ground
		else:
			_meena_lot = _meena_lot.expand(ground)
		footprint.append(point)
	add_child(MeenaHillRoad.create(footprint, _materials["frontage_kit"]))


func _build_frontages() -> void:
	var palette: Array[String] = ["cream","ochre","mint","rose","blue"]
	var building_count := 0
	var inner_lane_count := 0
	var gallery_placed := false
	for road_index in range(_roads.size()):
		var points: PackedVector3Array = _roads[road_index]
		for index in range(points.size()-1):
			var from: Vector3 = points[index]
			var to: Vector3 = points[index+1]
			var along := (to-from).normalized()
			var across := Vector3(-along.z,0,along.x)
			var distance := 12.0
			while distance < from.distance_to(to)-7.0:
				for side: float in [-1.0,1.0]:
					var point := from+along*distance+across*side*(ROAD_WIDTHS[road_index]*0.5+13.0)
					if not _is_free_lot(point,8.0):
						continue
					_lots.append(point)
					# Preserve subsequent frontage placement and variant order at reserved landmark lots.
					var lot_center := Vector2(point.x, point.z)
					if ST_PETERS_LOT.grow(10.0).has_point(lot_center) or _meena_lot.grow(7.0).has_point(lot_center):
						building_count += 1
						continue
					var tall: bool = road_index == 0 and building_count % 3 == 0
					var height := 11.0 if tall else 5.5+float(building_count%3)*1.5
					var angle := atan2(along.x,along.z)
					if mapped_buildings.overlaps_placeholder(point, angle):
						building_count += 1
						continue
					var wall_color := palette[building_count % palette.size()]
					var hill_sample := building_count < SHOP_LABELS.size()
					var mouth_distance := point.distance_to(_gully[0])
					var inner_lane_sample := road_index == 3 and inner_lane_count < 4 and mouth_distance < 85.0
					if hill_sample or inner_lane_sample:
						var storefront := hill_sample and (tall or building_count % 2 == 0)
						var photo_gallery := inner_lane_sample and not storefront and not gallery_placed and mouth_distance < 65.0
						_add_ranwar_frontage(point, side, angle, height, wall_color, storefront, building_count, photo_gallery)
						gallery_placed = gallery_placed or photo_gallery
						if inner_lane_sample:
							inner_lane_count += 1
					else:
						var near_arrival := road_index == 0 and point.distance_squared_to(_arrival_position) < 112.0 * 112.0
						_add_background_frontage(point, -across * side, angle, height, wall_color,
							building_count if near_arrival else -1)
					building_count += 1
				distance += 24.0


func _frontage_body(point: Vector3, angle: float, height: float) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = "Frontage"
	body.position = point + Vector3.UP * height * 0.5
	body.rotation.y = angle
	add_child(body)
	_add_box_collision(body, Vector3(12, height, 13))
	return body


func _add_background_frontage(point: Vector3, outward: Vector3, angle: float, height: float, wall_name: String,
		arrival_variant: int) -> void:
	# The collider remains resident in both visual modes.
	var body := _frontage_body(point, angle, height)
	var beside_shelter := point.distance_squared_to(STOP_FRONTAGE_POSITION) < 0.04
	if not beside_shelter:
		body.set_meta(&"ranwar_background_lot", {"point": point, "height": height, "yaw": angle,
			"adapted_front": arrival_variant >= 0})
	if beside_shelter:
		var fittings := ArrivalFrontage.create(_materials["frontage_kit"], height)
		fittings.position.y = -height * 0.5
		body.add_child(fittings)
		_visual_chunks.register_box(point, "Facade", point + Vector3.UP * height * 0.5, Vector3(12, height, 13), angle, _materials[wall_name])
		_visual_chunks.register_box(point, "RoofCap", point + Vector3.UP * (height + 0.15), Vector3(12.6, 0.3, 13.6), angle, _materials["roof"])
		var canopy := point + outward * 6.52 + Vector3.UP * 2.65
		_visual_chunks.register_box(point, "Porch", canopy, Vector3(1.2, 0.14, 8.4), angle, _materials["dark"])
	else:
		var basis := Basis(Vector3.UP, angle)
		var paint := (_materials[wall_name] as StandardMaterial3D).albedo_color
		var seed_value := absi(roundi(point.x * 7.0) + roundi(point.z * 11.0))
		var factory := BackgroundFacade.create.bind(height, paint, _materials["frontage_kit"], basis.inverse() * outward,
			seed_value, arrival_variant >= 0)
		_visual_chunks.register_generated_mesh(point, "Facade", Transform3D(basis, body.position), factory)
	if arrival_variant >= 0 and not beside_shelter:
		var front := Transform3D(Basis(Vector3.UP, atan2(outward.x, outward.z)), point + outward * 6.01)
		var use_textured_shutter := point.distance_squared_to(HILL_ROAD_SHUTTER_LOT) < 0.04
		var mesh := HillRoadFrontage.create(height, arrival_variant, _materials["frontage_kit"], use_textured_shutter)
		_visual_chunks.register_mesh(point, "HillRoadStreetFront", front, mesh)


func _add_ranwar_frontage(point: Vector3, side: float, angle: float, height: float, wall_name: String, storefront: bool, variant: int, photo_gallery: bool) -> void:
	var body := _frontage_body(point, angle, height)
	var wall := _materials[wall_name] as StandardMaterial3D
	var visible_frontage := RanwarFrontage.create(height, wall.albedo_color, storefront, variant, _materials["frontage_kit"], photo_gallery)
	visible_frontage.rotation.y = -side * PI * 0.5
	visible_frontage.position.y = -height * 0.5
	body.add_child(visible_frontage)
	if storefront:
		var face_yaw := angle + side * PI * 0.5
		var normal := Vector3(sin(face_yaw), 0, cos(face_yaw))
		_add_shop_label(body, SHOP_LABELS[variant], body.to_local(point + normal * 6.23 + Vector3.UP * 3.13), side * PI * 0.5)
		if variant < 3:
			_add_shop_label(body, "DIGITAL PAYMENTS", body.to_local(point + normal * 6.30 + Vector3.UP * 1.78), side * PI * 0.5, 0.009)
		if variant == GROCERY_FRONTAGE:
			var along_storefront := Vector3(cos(face_yaw), 0, -sin(face_yaw))
			_add_paan_shop(point + normal * 5.1 + along_storefront * 8.6, face_yaw)
	else:
		RanwarFrontage.add_verandah_collisions(body, visible_frontage.transform, variant, photo_gallery)


func _add_paan_shop(at: Vector3, yaw: float) -> void:
	var body := StaticBody3D.new()
	body.name = "SketchfabPaanKiosk"
	body.position = at + Vector3.UP * 0.9
	body.rotation.y = yaw
	var model := PAAN_SHOP.instantiate() as Node3D
	var scale_factor := 0.0028
	var shutter_yaw := Basis(Vector3.UP, -PI * 0.5)
	var author_floor_center := Vector3(44.658, -209.430, 0.0)
	model.transform = Transform3D(shutter_yaw.scaled(Vector3.ONE * scale_factor),
		-(shutter_yaw * author_floor_center) * scale_factor - Vector3.UP * 0.9)
	body.add_child(model)
	add_child(body)
	_add_box_collision(body, Vector3(1.7, 1.8, 2.75))


func _add_shop_label(body: Node3D, caption: String, at: Vector3, yaw: float, pixel_size: float = 0.020) -> void:
	var lettering := Label3D.new()
	lettering.name = "OriginalServiceLettering"
	lettering.text = caption
	lettering.position = at
	lettering.rotation.y = yaw
	lettering.font_size = 40
	lettering.pixel_size = pixel_size
	lettering.modulate = Color("fff6db")
	lettering.outline_size = 3
	body.add_child(lettering)


func _build_vehicle_bays(v1_foundation: bool) -> void:
	_label("RANWAR / BANDRA WEST",Vector3(9.2,3.2,-32.0))
	if v1_foundation:
		return
	# Paint only: preserve a continuous collision floor and all actor spawn clearances.
	_paint_vehicle_bay("CarBay",VEHICLE_START,2.8,5.4,"paint")
	_paint_vehicle_bay("AutoBay",RICKSHAW_START,2.4,4.4,"paint")
	_paint_vehicle_bay("MotorcycleBay",MOTORCYCLE_START,1.8,3.8,"bay_cyan")
	_paint_vehicle_bay("ScooterBay",SCOOTER_START,1.7,3.4,"white_paint")
	# Sparse painted training guide only; no new maneuver obstacles or route changes.
	for index in range(5):
		var z := -8.0-float(index)*3.0
		_strip("PracticeGuide",Vector3(-16,0,z),Vector3(-16,0,z-1.5),0.13,0.008,0.044,"bay_cyan",false)
	_label("LOW SPEED PRACTICE",Vector3(-17.5,2.7,-23.0))


func _paint_vehicle_bay(prefix: String, spawn: Vector3, width: float, length: float, marking: String) -> void:
	var center := Vector3(spawn.x,0.0,spawn.z)
	_box(prefix+"Surface",center+Vector3(0,0.023,0),Vector3(width,0.012,length),"bay",false)
	for side: float in [-1.0,1.0]:
		_box(prefix+"SidePaint",center+Vector3(side*width*0.5,0.034,0),Vector3(0.09,0.012,length),marking,false)
		_box(prefix+"EndPaint",center+Vector3(0,0.034,side*length*0.5),Vector3(width,0.012,0.09),marking,false)
	_strip(prefix+"ArrowShaft",center+Vector3(0,0,0.6),center+Vector3(0,0,-0.8),0.1,0.01,0.044,marking,false)
	_strip(prefix+"ArrowLeft",center+Vector3(0,0,-0.8),center+Vector3(-0.35,0,-0.25),0.1,0.01,0.044,marking,false)
	_strip(prefix+"ArrowRight",center+Vector3(0,0,-0.8),center+Vector3(0.35,0,-0.25),0.1,0.01,0.044,marking,false)


func _build_boundary(extent: Rect2) -> void:
	var bandra_outline := PackedVector2Array()
	if not hill_road_layout.is_empty():
		var bandra: Variant = RanwarV1Area.read_manifest().get("bandra_junction")
		if bandra is Dictionary:
			var outline: Variant = bandra.get("outline_xz")
			if outline is Array and outline.size() <= RanwarDistrictEdges.MAX_BANDRA_OUTLINE_POINTS:
				for point: Variant in outline:
					if not _valid_layout_point(point):
						bandra_outline.clear()
						break
					bandra_outline.append(Vector2(float(point[0]), float(point[1])))
	district_edges.configure(_roads, _project, _materials["asphalt"], extent, hill_road_layout, vaidya_layout,
		bandra_outline)
	add_child(district_edges)


func _label(text: String, at: Vector3) -> void:
	if "--world-debug-labels" not in OS.get_cmdline_user_args():
		return
	var label := Label3D.new()
	label.text = text
	label.position = at
	label.font_size = 48
	label.pixel_size = 0.012
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = false
	label.modulate = Color("fff1c9")
	label.outline_modulate = Color("243138")
	label.outline_size = 10
	add_child(label)


func _build_markers() -> void:
	var names: Array[String] = ["A  HILL / WARODA", "B  ST PETER'S APPROACH", "C  CHAPEL / WARODA", "D  VERONICA APPROACH"]
	for index in range(_roads.size()):
		var offset := Vector3(0,3.5,0) if index > 0 else Vector3(4.0,2.7,-16.0)
		_label(names[index],_roads[index][0]+offset)
	_label("NAGRANA: ON FOOT",_gully[0]+Vector3(0,3,0))
	_label("NAGRANA: ON FOOT",_gully[_gully.size()-1]+Vector3(0,3,0))
