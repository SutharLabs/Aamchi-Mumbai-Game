"""Shared calibration inputs for the revised Indian two-wheelers."""

from math import fsum


DENSITY = {"steel": 7850, "cast aluminium": 2700, "cast iron": 7200,
           "tire rubber": 1150, "ABS plastic": 1050, "seat foam": 65,
           "copper": 8960, "lead": 11340, "service oil": 870}
PETROL_KG_PER_L = .745

# Component positions use front / right / up, in cm from the ground-level model origin.
# The group budgets include cavities and voids in the chassis, tires and castings.
COMPONENTS = {
    "yamaha-rx100": (
        ("engine and gearbox", 26, (-1, 0, 35), ("cast aluminium", "steel", "cast iron")),
        ("steel frame and stand", 14, (-9, 0, 51), ("steel",)),
        ("front fork and controls", 12, (43, 0, 63), ("steel", "cast aluminium")),
        ("front wheel and drum", 9, (62, 0, 29.21), ("steel", "cast aluminium", "tire rubber")),
        ("rear wheel and drum", 9.5, (-62, 0, 29.845), ("steel", "tire rubber")),
        ("rear suspension and chain drive", 8, (-44, 0, 37), ("steel",)),
        ("tank shell and mounts", 4.4, (4, 0, 75), ("steel",)),
        ("exhaust and heat shield", 4.5, (-11, 15, 25), ("steel",)),
        ("seat, covers and mudguards", 6.5, (-29, 0, 66), ("steel", "seat foam", "ABS plastic")),
        ("electrical parts and service fluids", 3.6, (-21, 0, 51), ("lead", "copper", "service oil")),
    ),
    "pulsar-135-ls-2": (
        ("engine and gearbox", 35, (-3, 0, 39), ("cast aluminium", "steel", "cast iron")),
        ("steel frame, crash tabs and stand", 18, (-7, 0, 51), ("steel",)),
        ("fork, headlight and controls", 12, (44, 0, 68), ("steel", "cast aluminium", "ABS plastic")),
        ("front alloy wheel and disc", 10, (65, 0, 30.24), ("cast aluminium", "steel", "tire rubber")),
        ("rear alloy wheel and drum", 11, (-68, 0, 30.31), ("cast aluminium", "steel", "tire rubber")),
        ("swingarm, shocks and chain drive", 10, (-44, 0, 41), ("steel",)),
        ("tank shell and mounts", 5, (2, 0, 80), ("steel",)),
        ("exhaust and heat shield", 6, (-17, 16, 29), ("steel",)),
        ("seat, fairings and rear lamp", 6.5, (-26, 0, 67), ("seat foam", "ABS plastic", "steel")),
        ("battery, loom and service fluids", 4.5, (-22, 0, 53), ("lead", "copper", "service oil")),
    ),
    "royal-enfield-classic-350": (
        ("engine and gearbox", 59, (-2, 0, 42), ("cast aluminium", "steel", "cast iron")),
        ("steel frame and stands", 26, (-9, 0, 54), ("steel",)),
        ("fork, casquette and controls", 20, (46, 0, 69), ("steel", "cast aluminium")),
        ("front spoke wheel and disc", 15, (69.5, 0, 32.23), ("steel", "tire rubber", "cast aluminium")),
        ("rear spoke wheel and disc", 16, (-69.5, 0, 32.76), ("steel", "tire rubber", "cast aluminium")),
        ("swingarm, shocks and chain drive", 10.5, (-45, 0, 41), ("steel",)),
        ("tank shell and mounts", 6.5, (7, 0, 81), ("steel",)),
        ("exhaust and silencer", 8.3, (-15, 17, 28), ("steel",)),
        ("seats, mudguards and side covers", 13, (-31, 0, 59), ("steel", "seat foam", "ABS plastic")),
        ("battery, loom and service fluids", 7.7, (-21, -8, 53), ("lead", "copper", "service oil")),
    ),
    "honda-activa-6g-dlx": (
        ("engine, CVT and rear unit", 27, (-45, -8, 31), ("cast aluminium", "steel", "cast iron")),
        ("underbone frame and stand", 19, (-3, 0, 37), ("steel",)),
        ("telescopic fork and bar controls", 11, (43, 0, 62), ("steel", "cast aluminium")),
        ("front wheel and drum", 8.2, (63, 0, 23.34), ("steel", "tire rubber")),
        ("rear wheel and drum", 7.8, (-63, 0, 21.7), ("steel", "tire rubber")),
        ("body panels and lamps", 11.4, (-4, 0, 61), ("ABS plastic", "copper")),
        ("seat, storage tub and mounts", 6.4, (-33, 0, 69), ("seat foam", "ABS plastic", "steel")),
        ("tank shell and filler", 3.2, (-56, 0, 61), ("steel",)),
        ("exhaust and guarding", 5.3, (-53, 14, 27), ("steel",)),
        ("battery, loom and service fluids", 4.7, (3, 0, 53), ("lead", "copper", "service oil")),
    ),
}


PROFILES = {
    "yamaha-rx100": (103, 1.0, 10.5, 2.0, 35.0, .29, (-4, 0, 73), (0, 0, 81), (-26, 0, 98), .64, False, False,
        "https://www.team-bhp.com/forum/attachments/motorbikes/2458003d1685627399-yamaha-rx100-full-owners-manual-pdf-rx_100_workshop_manual_compressed.pdf#page=74",
        "Workshop weight includes full petrol and oil. Low fuel is a HUD reserve cue."),
    "pulsar-135-ls-2": (122, .90, 8.0, 2.5, 45.0, .27, (1, 0, 75), (4, 0, 85), (-25, 0, 101), .71, False, False,
        "https://www.bajajauto.com/pdf/pulsar_135.pdf#page=3",
        "Published kerb weight and reserve. Reference kerb fuel fraction is estimated."),
    "royal-enfield-classic-350": (195, .90, 13.5, 4.0, 35.0, .35, (5, 0, 75), (7, 0, 84), (-25, 0, 102), .70, True, True,
        "https://www.royalenfield.com/content/dam/royal-enfield/india/motorcycles/classic/classic-350/dual-channel/specifications/classic-350-dual-channel.pdf#page=2",
        "Factory kerb mass includes 90 percent fuel and oil. Low fuel uses the BS6 UCE warning threshold."),
    "honda-activa-6g-dlx": (107, .90, 5.3, 1.2, 45.0, .22, (-57, 0, 57), (-55, 0, 63), (-24, 0, 100), .60, False, False,
        "https://images.autox.com/uploads/bikes/brochure/2020/01/activa-6G-brochure.pdf#page=9",
        "Published kerb mass. Reference kerb fuel fraction is estimated. Red zone of the analog fuel gauge supplies the HUD cue."),
}


def build_load_profile(model_id):
    (kerb, fraction, capacity, warning, economy, idle, low_center, full_center, rider_center,
     braking, front_abs, rear_abs, source, basis) = PROFILES[model_id]
    budget = COMPONENTS[model_id]
    dry = kerb - fraction * capacity * PETROL_KG_PER_L
    scale = dry / fsum(group[1] for group in budget)
    center = [round(fsum(group[1] * scale * group[2][axis] for group in budget) / dry, 5) for axis in range(3)]
    return {
        "source": source,
        "basis": basis + " Assembly mass and centers, consumption and brake share are modeling estimates.",
        "fuel_density_source": "https://bis.gov.in/wp-content/uploads/2022/04/IndianStandardsforpetroleumproducts.pdf#page=43",
        "kerb_mass_kg": kerb,
        "curb_fuel_fraction": fraction,
        "dry_mass_kg": round(dry, 6),
        "dry_center_unreal_cm": center,
        "fuel_capacity_l": capacity,
        "fuel_density_kg_per_l": PETROL_KG_PER_L,
        "fuel_center_empty_unreal_cm": low_center,
        "fuel_center_full_unreal_cm": full_center,
        "low_fuel_l": warning,
        "city_km_per_l": economy,
        "idle_l_per_hour": idle,
        "rider_mass_kg": 75.0,
        "rider_center_unreal_cm": rider_center,
        "front_brake_share": braking,
        "has_front_abs": front_abs,
        "has_rear_abs": rear_abs,
        "material_density_kg_per_m3": DENSITY,
        "components": [{"assembly": name, "mass_kg": round(weight * scale, 6),
                        "center_unreal_cm": at, "materials": materials}
                       for name, weight, at, materials in budget],
    }
