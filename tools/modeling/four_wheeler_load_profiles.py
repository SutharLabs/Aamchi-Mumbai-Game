"""Calibrate four-wheeler mass from trim specifications and assembly budgets."""

from math import fsum


MATERIAL_DENSITY = {
    "steel": 7850, "cast iron": 7200, "aluminium": 2700, "rubber": 1150,
    "glass": 2500, "ABS": 1050, "polyurethane foam": 65, "polyethylene": 950,
    "copper": 8960, "lead": 11340, "oil and coolant": 1000,
}

# Positions and tank bounds are in cm from the model's ground plane, front/right/up.
# Weights are informed assembly budgets, including castings, brackets and hardware.
# Approximate port/starboard offsets include powertrain and battery asymmetry.
ASSEMBLIES = (
    ("engine and transmission", ("cast iron", "aluminium", "steel", "oil and coolant")),
    ("body structure, floor and exterior steel", ("steel", "aluminium", "ABS")),
    ("doors, tailgate and exterior glass", ("steel", "glass", "rubber", "ABS")),
    ("front axle, suspension, steering and brakes", ("steel", "cast iron", "aluminium", "rubber")),
    ("rear axle, suspension and brakes", ("steel", "cast iron", "rubber")),
    ("front wheels and tires", ("steel", "aluminium", "rubber")),
    ("rear wheels and tires", ("steel", "aluminium", "rubber")),
    ("seats, dashboard and cabin trim", ("steel", "polyurethane foam", "ABS")),
    ("fuel tank shell, pump and straps", ("steel", "polyethylene", "rubber")),
    ("battery, lamps and wiring", ("lead", "copper", "ABS", "glass")),
    ("radiator, cooling, intake and exhaust", ("aluminium", "steel", "oil and coolant")),
    ("spare wheel, cargo deck or vehicle tools", ("steel", "rubber")),
)

# Each tuple follows ASSEMBLIES in order: unscaled weight followed by assembly center.
BUDGETS = {
    "mahindra-thar": (
        (270, (88, 2, 61)), (480, (-10, 0, 57)), (193, (-25, 0, 105)), (155, (135, 0, 43)),
        (159, (-104, 0, 44)), (69, (135, 0, 43)), (69, (-104, 0, 43)), (119, (-19, 0, 83)),
        (16, (-53, -24, 46)), (30, (100, -25, 81)), (52, (50, 7, 47)), (47, (-174, 0, 98)),
    ),
    "hindustan-ambassador": (
        (223, (116, 1, 57)), (375, (-7, 0, 58)), (138, (-22, 0, 94)), (78, (126, 0, 32)),
        (86, (-126, 0, 34)), (33, (126, 0, 33)), (33, (-126, 0, 33)), (92, (-29, 0, 78)),
        (11, (-153, -24, 44)), (18, (123, -28, 65)), (37, (53, 6, 36)), (19, (-160, 18, 55)),
    ),
    "tata-nano": (
        (88, (-105, -8, 38)), (186, (1, 0, 53)), (79, (0, 0, 89)), (32, (113, 0, 26)),
        (50, (-113, 0, 26)), (24, (113, 0, 24)), (27, (-113, 0, 24)), (79, (2, 0, 68)),
        (6, (22, 32, 30)), (13, (100, -18, 51)), (24, (-80, -8, 35)), (13, (126, 0, 49)),
    ),
    "premier-padmini-taxi": (
        (157, (103, 1, 50)), (271, (-7, 0, 51)), (108, (-13, 0, 90)), (60, (117, 0, 30)),
        (69, (-117, 0, 31)), (29, (117, 0, 30)), (29, (-117, 0, 30)), (75, (-24, 0, 68)),
        (9, (-151, -13, 44)), (16, (114, -27, 59)), (32, (47, 7, 36)), (17, (-159, 18, 48)),
    ),
    "ertiga-tour-m": (
        (169, (137, 8, 55)), (375, (-3, 0, 61)), (143, (-23, 0, 104)), (92, (135, 0, 33)),
        (71, (-139, 0, 33)), (33, (135, 0, 31)), (33, (-139, 0, 31)), (127, (-31, 0, 80)),
        (10, (-110, 0, 35)), (17, (141, -31, 68)), (42, (60, -6, 42)), (18, (-182, 0, 31)),
    ),
    "tata-ace-gold": (
        (144, (73, 0, 46)), (199, (-7, 0, 48)), (96, (117, 0, 102)), (85, (92, 0, 29)),
        (105, (-118, 0, 31)), (30, (92, 0, 29)), (30, (-118, 0, 29)), (46, (121, 0, 94)),
        (10, (-40, -52, 40)), (16, (62, 29, 38)), (38, (54, 14, 39)), (120, (-68, 0, 75)),
    ),
    "wagonr-taxi": (
        (115, (120, 9, 51)), (251, (-4, 0, 55)), (106, (-14, 0, 97)), (60, (122, 0, 28)),
        (50, (-122, 0, 28)), (27, (122, 0, 27)), (27, (-122, 0, 27)), (75, (-12, 0, 80)),
        (7, (-72, 7, 32)), (14, (104, -28, 58)), (32, (48, -4, 37)), (15, (-155, 0, 39)),
    ),
}

# Kerb kg, litres, nominal fuel density, low fuel litres, city km/L, idle L/h,
# fuel center at empty/full, seated driver center and model specification source.
TRIMS = {
    "mahindra-thar": (1760, 57, .835, 8, 11, .95, (-57,-25,36), (-53,-24,46), (-12,38,97),
        "2020 LX 4WD diesel hardtop; kerb mass is a trim estimate.",
        "https://images.autox.com/uploads/cars/brochure/2020/10/mahindra-thar-brochure.pdf#page=19"),
    "hindustan-ambassador": (1200, 54, .835, 6, 11, .75, (-155,-24,33), (-153,-24,44), (-12,34,81),
        "Ambassador Classic 1.5 BS III diesel.",
        "https://sb952effb4c14a0dc.jimcontent.com/download/version/1700345579/module/9690882382/name/Hindustan%20Ambassador%20Specs.pdf#page=2"),
    "tata-nano": (635, 15, .745, 3, 18, .37, (21,32,25), (22,32,31), (11,40,85),
        "Nano LX petrol. The owner's manual identifies the low-fuel threshold at about 3 L.",
        "https://hysonmotors.com/wp-content/uploads/2013/08/Nano-2013-Celebrate2-Awesomeness.pdf#page=1"),
    "premier-padmini-taxi": (895, 38, .745, 5, 10, .64, (-152,-13,36), (-151,-13,44), (-16,34,71),
        "Premier Padmini 1100 petrol taxi, using 895 kg historical kerb mass.",
        "https://manuals.plus/m/8aebbfda434ab0b2b68af450a80c4b8a81a36b56dc4e7248ee1e289ffa3c3848"),
    "ertiga-tour-m": (1190, 45, .745, 6, 15, .58, (-113,0,29), (-110,0,35), (10,37,87),
        "Ertiga Tour M K15C petrol, in the 4,435 mm body configuration.",
        "https://www.marutisuzukicommercial.com/content/dam/msil/commercial/in/en/assets/vehicles/ertiga-tour-m/documents/MS_Ertiga_Tour_M_Leaflet.pdf#page=2"),
    "tata-ace-gold": (935, 30, .835, 4, 16, .53, (-43,-53,32), (-40,-52,41), (92,35,95),
        "Ace Gold Diesel BS6 Phase 2 low deck, unladen. Assembly budget includes the cargo deck.",
        "https://smalltrucks.tatamotors.com/assets/smalltrucks/files/2025-01/ACE%20GOLD%20DIESEL.pdf#page=2"),
    "wagonr-taxi": (810, 32, .745, 4, 17, .43, (-74,7,25), (-72,7,32), (-10,35,83),
        "WagonR Tour H3 petrol. The underlying taxi retains its existing livery and fare meter.",
        "https://marutistoragenew.blob.core.windows.net/msilintiwebpdf/tour/Commercial-Tour-H3%28WagonR%29-leaflet.pdf#page=2"),
}

# Front driven torque share at the default road setting, estimated brake bias,
# and ABS availability for the configured variant. The Thar starts in 2H.
DRIVETRAIN = {
    "mahindra-thar": (0.0, .64, True),
    "hindustan-ambassador": (0.0, .64, False),
    "tata-nano": (0.0, .58, False),
    "premier-padmini-taxi": (0.0, .62, False),
    "ertiga-tour-m": (1.0, .71, True),
    "tata-ace-gold": (0.0, .64, False),
    "wagonr-taxi": (1.0, .68, True),
}


def build_load_profile(model_id):
    (kerb, capacity, density, warning, economy, idle, low_center, full_center,
     driver_center, basis, source) = TRIMS[model_id]
    budget = BUDGETS[model_id]
    front_drive, front_brake, abs_equipped = DRIVETRAIN[model_id]
    # The published kerb weights are normalized against an estimated 90% tank.
    kerb_fuel_fraction = .90
    dry_mass = kerb - kerb_fuel_fraction * capacity * density
    scale = dry_mass / fsum(mass for mass, _ in budget)
    dry_center = [round(fsum(mass * at[axis] * scale for mass, at in budget) / dry_mass, 5)
                  for axis in range(3)]
    components = [
        {"assembly": name, "mass_kg": round(mass * scale, 6), "center_unreal_cm": center,
         "materials": materials}
        for (name, materials), (mass, center) in zip(ASSEMBLIES, budget, strict=True)
    ]
    return {
        "source": source,
        "basis": basis + " Assembly masses, centers, curb fuel fraction and consumption are simulation estimates.",
        "kerb_mass_kg": kerb,
        "curb_fuel_fraction": kerb_fuel_fraction,
        "dry_mass_kg": round(dry_mass, 6),
        "dry_center_unreal_cm": dry_center,
        "fuel_capacity_l": capacity,
        "fuel_density_kg_per_l": density,
        "fuel_center_empty_unreal_cm": low_center,
        "fuel_center_full_unreal_cm": full_center,
        "low_fuel_l": warning,
        "city_km_per_l": economy,
        "idle_l_per_hour": idle,
        "rider_mass_kg": 75,
        "rider_center_unreal_cm": driver_center,
        "front_drive_share": front_drive,
        "front_brake_share": front_brake,
        "has_front_abs": abs_equipped,
        "has_rear_abs": abs_equipped,
        "material_density_kg_per_m3": MATERIAL_DENSITY,
        "components": components,
    }
