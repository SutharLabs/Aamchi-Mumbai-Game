"""Calibrated mass budget for the Indian-market Bullet 350 BS6 UCE kick-start model."""

from math import fsum


KERB_MASS_KG = 186.0
KERB_FUEL_FRACTION = 0.90
FUEL_CAPACITY_L = 13.5
FUEL_DENSITY_KG_PER_L = 0.745
RIDER_MASS_KG = 75.0

# Ground-centered vehicle axes in centimetres: +X ahead, +Y right, +Z up.
# Weigh the assembly groups, using representative constituent densities for
# their materials. Bored castings, hollow sections and inflated tyres are
# already allowed for in the mass estimates.
COMPONENTS = (
    ("engine and gearbox", 57.3, (-3.0, 0.0, 42.0), ("cast aluminium", "steel", "cast iron")),
    ("frame, stands and brackets", 24.3, (-5.0, 0.0, 55.0), ("steel",)),
    ("fork, triple clamps, controls and nacelle", 18.2, (47.0, 0.0, 70.0), ("steel", "cast aluminium")),
    ("front tyre, tube, rim, hub, spokes and rotor", 14.5, (69.75, 0.0, 32.5), ("tyre rubber", "steel", "cast aluminium")),
    ("rear tyre, tube, rim, hub, spokes and drum", 15.6, (-69.75, 0.0, 32.5), ("tyre rubber", "steel", "cast aluminium")),
    ("swingarm, rear springs and final drive", 9.7, (-45.0, 0.0, 40.0), ("steel",)),
    ("header and silencer", 8.1, (-17.0, 18.0, 29.0), ("steel",)),
    ("empty tank and mounting hardware", 6.4, (7.0, 0.0, 83.0), ("steel",)),
    ("battery, airbox and side covers", 8.3, (-22.0, -9.0, 56.0), ("lead", "steel", "ABS plastic")),
    ("seat, seat pan and seat mounting", 4.0, (-52.0, 0.0, 80.0), ("steel", "seat foam")),
    ("mudguards, stays and tail lighting", 6.1, (-27.0, 0.0, 61.0), ("steel", "ABS plastic")),
    ("wiring, tools and smaller fasteners", 2.1, (5.0, 0.0, 60.0), ("copper", "steel", "ABS plastic")),
)

MATERIAL_DENSITY_KG_PER_M3 = {
    "steel": 7850, "cast aluminium": 2700, "cast iron": 7200,
    "tyre rubber": 1150, "lead": 11340, "ABS plastic": 1050,
    "seat foam": 65, "copper": 8960, "service oils": 870,
}


def build_physics_manifest():
    """Return estimates and the inputs shared by the Unreal and Godot runtime models."""
    dry_mass = KERB_MASS_KG - KERB_FUEL_FRACTION * FUEL_CAPACITY_L * FUEL_DENSITY_KG_PER_L
    service_fluids = dry_mass - fsum(component[1] for component in COMPONENTS)
    # Allocate the remaining budget to approximate wet-sump, fork and brake fluids.
    components = COMPONENTS + (("engine, fork and brake fluids", service_fluids, (11.0, 0.0, 38.0), ("service oils",)),)
    dry_center = [
        round(fsum(mass * center[axis] for _, mass, center, _ in components) / dry_mass, 5)
        for axis in range(3)
    ]
    return {
        "design": "Royal Enfield Bullet 350 Standard Black BS6 UCE, kick-start",
        "source": "https://www.royalenfield.com/content/dam/royal-enfield/india/motorcycles/bullet/bullet-350/specifications/bullet-350-ks.pdf#page=2",
        "fuel_density_source": "https://iea-amf.org/content/fuel_information/diesel_gasoline/fuel_properties",
        "basis": "Factory kerb mass at 90% fuel and oil; component masses, centers, material densities and brake bias are modelling estimates.",
        "kerb_mass_kg": KERB_MASS_KG,
        "curb_fuel_fraction": KERB_FUEL_FRACTION,
        "dry_mass_kg": round(dry_mass, 5),
        "dry_center_unreal_cm": dry_center,
        "fuel_capacity_l": FUEL_CAPACITY_L,
        "fuel_density_kg_per_l": FUEL_DENSITY_KG_PER_L,
        "fuel_center_empty_unreal_cm": [8.0, 0.0, 73.5],
        "fuel_center_full_unreal_cm": [7.0, 0.0, 83.0],
        "rider_mass_kg": RIDER_MASS_KG,
        "rider_center_unreal_cm": [-24.0, 0.0, 102.0],
        "front_brake_share": 0.72,
        "material_density_kg_per_m3": MATERIAL_DENSITY_KG_PER_M3,
        "components": [
            {"assembly": name, "mass_kg": round(mass, 5), "center_unreal_cm": center, "materials": materials}
            for name, mass, center, materials in components
        ],
    }
