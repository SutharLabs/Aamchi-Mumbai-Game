extends "res://vehicle/phase1_two_wheeler.gd"
## Prepared motorcycle or scooter with the shared seated rider and measured wheel pivots.


func _init(prepared: LicensedVehicleVisual) -> void:
	super()
	_mount_licensed_visual(prepared, lean_visual)
	name = "LicensedTwoWheeler"
	exit_side_offset = 1.02
	follow_distance = 5.6
	max_curb_rise = 0.175
	max_lean_radians = deg_to_rad(29.0)
	var dimensions := prepared.dimensions
	var width := minf(dimensions.x, 0.77)
	_build_collision(Vector3(width, dimensions.y + 0.30, dimensions.z),
		Vector3.UP * (dimensions.y * 0.5 - 0.35))
	var step_through: bool = prepared.profile.get("family") == "Scooter"
	var pedal: bool = prepared.profile.get("pedal", false)
	_cockpit.position = Vector3(0.0, dimensions.y - 0.53, -prepared.wheelbase * 0.33)
	_grip_half_width = width * 0.42
	_build_rider(Vector3(0, dimensions.y * 0.73 - 0.50, prepared.wheelbase * 0.10),
		Vector3(width * 0.24, -0.18, -0.12 if step_through else 0.07), step_through)
	if pedal:
		max_curb_rise = 0.12


func set_driver_active(active: bool) -> void:
	super.set_driver_active(active)
	chassis_mass = float(licensed_visual.profile["mass_kg"]) + (72.0 if active else 0.0)
