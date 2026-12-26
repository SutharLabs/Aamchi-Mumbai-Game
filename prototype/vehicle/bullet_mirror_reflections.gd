extends Node
## Two rear-view cameras using the authored glass faces and the seated rider's eye.

const REFLECTION_LAYER := 1 << 19
const UPDATE_INTERVAL := 1.0 / 24.0
const GLASS_SLOTS := ["MirrorGlassLeft", "MirrorGlassRight"]

class Lens:
	var surface_index: int
	var center: Vector3
	var normal: Vector3
	var camera: Camera3D
	var target: SubViewport
	var material: StandardMaterial3D
	var parked_override: Material

var _fork: MeshInstance3D
var _lenses: Array[Lens] = []
var _rig: Skeleton3D
var _head_index := -1
var _fork_layers := 1
var _next_lens := 0
var _until_update := 0.0


func _init(fork: MeshInstance3D, records: Array) -> void:
	name = "BulletMirrorReflections"
	_fork = fork
	for record: Variant in records:
		if not record is Dictionary or record.get("slot") not in GLASS_SLOTS:
			continue
		var center := _fork_vector(record.get("center_fork_unreal_cm")) * 0.01
		var normal := _fork_vector(record.get("normal_fork_unreal"))
		if not center.is_finite() or center.length() > 1.0 or not normal.is_finite() \
				or not is_equal_approx(normal.length_squared(), 1.0):
			continue
		for surface in fork.mesh.get_surface_count():
			var finish := fork.mesh.surface_get_material(surface)
			if finish == null or finish.resource_name != record["slot"]:
				continue
			var lens := Lens.new()
			lens.surface_index = surface
			lens.center = center
			lens.normal = normal
			_lenses.append(lens)
			break


func _ready() -> void:
	set_process(false)


func set_rider(active: bool, rig: Skeleton3D) -> void:
	if OS.has_feature("mobile") or DisplayServer.get_name() == "headless" or _lenses.size() != 2:
		return
	if active == is_processing():
		return
	if not active:
		set_process(false)
		_fork.layers = _fork_layers
		for lens in _lenses:
			lens.target.render_target_update_mode = SubViewport.UPDATE_DISABLED
			_fork.set_surface_override_material(lens.surface_index, lens.parked_override)
		return
	_head_index = rig.find_bone("Head")
	if _head_index < 0:
		return
	_rig = rig
	_fork_layers = _fork.layers
	# The imported fork is a single mesh. Its own captures cannot sample the glass again.
	_fork.layers = REFLECTION_LAYER
	for lens in _lenses:
		if lens.target == null:
			_create_target(lens)
		lens.parked_override = _fork.get_surface_override_material(lens.surface_index)
		_fork.set_surface_override_material(lens.surface_index, lens.material)
		_refresh(lens)
	_next_lens = 0
	_until_update = UPDATE_INTERVAL
	set_process(true)


func _process(delta: float) -> void:
	_until_update -= delta
	if _until_update > 0.0:
		return
	# Stagger the lenses to avoid two additional scene renders on a frame.
	_until_update = UPDATE_INTERVAL
	_refresh(_lenses[_next_lens])
	_next_lens = 1 - _next_lens


func _create_target(lens: Lens) -> void:
	lens.target = SubViewport.new()
	lens.target.name = "LeftReflection" if lens.center.z < 0.0 else "RightReflection"
	lens.target.size = Vector2i(128, 128)
	lens.target.world_3d = _fork.get_world_3d()
	lens.target.gui_disable_input = true
	lens.target.positional_shadow_atlas_size = 0
	lens.target.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(lens.target)
	lens.camera = Camera3D.new()
	lens.camera.fov = 58.0
	lens.camera.near = 0.06
	lens.camera.far = 65.0
	lens.camera.cull_mask &= ~REFLECTION_LAYER
	lens.target.add_child(lens.camera)
	lens.camera.make_current()
	lens.material = StandardMaterial3D.new()
	lens.material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	lens.material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR
	lens.material.albedo_color = Color(0.91, 0.94, 0.97)
	lens.material.albedo_texture = lens.target.get_texture()


func _refresh(lens: Lens) -> void:
	var eye := _rig.to_global(_rig.get_bone_global_pose(_head_index).origin + Vector3(0.0, 0.09, -0.06))
	var glass := _fork.to_global(lens.center)
	var normal := (_fork.global_basis * lens.normal).normalized()
	var rear_view := (glass - eye).normalized().bounce(normal)
	var lens_up := _fork.global_basis.y.normalized()
	lens.camera.look_at_from_position(glass + normal * 0.008, glass + rear_view, lens_up)
	lens.target.render_target_update_mode = SubViewport.UPDATE_ONCE


static func _fork_vector(values: Variant) -> Vector3:
	# The export's Unreal X/Y/Z pivot coordinates are GLTF X/Z/Y before the chassis yaw.
	if not values is Array or values.size() != 3:
		return Vector3.INF
	for value: Variant in values:
		if not (value is float or value is int):
			return Vector3.INF
	return Vector3(float(values[0]), float(values[2]), float(values[1]))
