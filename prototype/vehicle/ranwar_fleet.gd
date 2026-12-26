extends RefCounted
## Original contemporary Indian-market vehicle families, sharing the existing drivable rigs.

const Vehicle := preload("res://vehicle/phase1_vehicle.gd")
const Car := preload("res://vehicle/phase1_car.gd")
const Rickshaw := preload("res://vehicle/phase1_rickshaw.gd")
const Motorcycle := preload("res://vehicle/phase1_motorcycle.gd")
const Scooter := preload("res://vehicle/phase1_scooter.gd")
const Activa := preload("res://vehicle/activa_6g.gd")
const LicensedVisual := preload("res://vehicle/licensed_vehicle_visual.gd")
const LicensedTwoWheeler := preload("res://vehicle/licensed_two_wheeler.gd")
const LicensedBicycle := preload("res://vehicle/licensed_bicycle.gd")
const PARKED_VARIANTS := {
	&"hatch": [&"hindustan-ambassador", &"tata-nano", &"mahindra-thar",
		&"premier-padmini-taxi", &"ertiga-tour-m", &"tata-ace-gold"],
	&"rickshaw": [&"bhushan-rickshaw", &"sai-rickshaw"],
	&"commuter": [&"pulsar-135-ls-2", &"yamaha-rx100", &"royal-enfield-classic-350", &"indian-bicycle"],
	&"scooter": [&"tvs-jupiter-grande"],
}


static func create(kind: StringName) -> Vehicle:
	match kind:
		&"hatch":
			return Car.new()
		&"sedan":
			return Car.new(false, Car.BodyStyle.SEDAN)
		&"suv":
			return Car.new(false, Car.BodyStyle.SUV)
		&"mpv":
			return Car.new(false, Car.BodyStyle.MPV)
		&"rickshaw":
			return Rickshaw.new()
		&"commuter":
			return Motorcycle.new()
		&"classic":
			return Motorcycle.new(Motorcycle.BodyStyle.CLASSIC)
		&"roadster":
			return Motorcycle.new(Motorcycle.BodyStyle.ROADSTER)
		&"scrambler":
			return Motorcycle.new(Motorcycle.BodyStyle.SCRAMBLER)
		&"scooter":
			return Activa.new()
		&"electric_scooter":
			return Scooter.new(true)
	push_error("Unknown Ranwar vehicle: %s" % kind)
	return null


static func create_arrival_motorcycle() -> Vehicle:
	var bullet := create_licensed(LicensedVisual.BULLET_350_ID)
	return bullet if bullet != null else create(&"commuter")


static func curbside_available(id: StringName) -> bool:
	return id in [&"activa-6g", &"wagonr-taxi"] or LicensedVisual.exists_for(id)


static func create_curbside(id: StringName) -> Vehicle:
	match id:
		&"activa-6g":
			return create(&"scooter")
		&"wagonr-taxi":
			return create(&"hatch")
	return create_licensed(id)


static func create_licensed(id: StringName) -> Vehicle:
	var prepared := LicensedVisual.try_create(id)
	if prepared == null:
		return null
	match prepared.profile.get("family"):
		"Hatchback", "BestBus":
			return Car.new(false, Car.BodyStyle.SEDAN, prepared)
		"Rickshaw":
			return Rickshaw.new(prepared)
		"Motorcycle", "Scooter":
			return LicensedTwoWheeler.new(prepared)
		"Bicycle":
			return LicensedBicycle.new(prepared)
	prepared.free()
	return null
