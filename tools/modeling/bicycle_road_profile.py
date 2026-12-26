"""Calculate the utility roadster's single-speed gameplay handling profile."""

import json
from math import fsum
from pathlib import Path


SPECIFICATIONS = (Path(__file__).resolve().parents[2]
                  / "assets/generated/licensed-ranwar-vehicles/specifications.json")
RIDER_KG = 72.0
RIDER_CENTER = (-0.15, 1.04, 0.0)


def unreal_cm(center):
    forward, up, right = center
    return [round(value * 100, 4) for value in (forward, right, up)]


def build_bicycle_road_profile(manifest):
    spec = json.loads(SPECIFICATIONS.read_text(encoding="utf-8"))["vehicles"]["indian-bicycle"]
    front = manifest["parts"]["FrontWheel"]["pivot_gltf_m"]
    rear = manifest["parts"]["RearWheel"]["pivot_gltf_m"]
    mass = float(spec["mass_kg"])
    # Assembly mass budgets approximate steel tubing, hardware and pneumatic tires.
    # Positions use the exchange axes, with the two wheel centers taken from the mesh.
    groups = (
        ("Steel frame, rigid fork and stand", 7.8, (-0.04, 0.52, 0.0)),
        ("Front wheel and tire", 2.4, front),
        ("Rear wheel and tire", 2.7, rear),
        ("Crank, pedals and drivetrain", 1.8, (-0.16, 0.32, 0.03)),
        ("Rear rack and mudguard", 0.95, (-0.63, 0.67, 0.0)),
        ("Front mudguard and stays", 0.55, (0.54, 0.56, 0.0)),
        ("Handlebar and brake controls", 1.1, (0.24, 0.86, 0.0)),
        ("Sprung saddle and seatpost", 0.9, (-0.27, 0.83, 0.0)),
    )
    scale = mass / fsum(group[1] for group in groups)
    dry_center = [round(fsum(weight * position[axis] for _, weight, position in groups)
                        * scale / mass, 6) for axis in range(3)]
    occupied_mass = mass + RIDER_KG
    occupied_center = [round((bike * mass + rider * RIDER_KG) / occupied_mass, 6)
                       for bike, rider in zip(dry_center, RIDER_CENTER, strict=True)]
    return {
        "mass_reference": spec["reference"],
        "basis": ("Hero Jet SS Gold 28T reference for 18.2 kg curb mass and rigid roadster layout. "
                  "Component masses, seated rider center, speed and shock response are game estimates."),
        "dry_mass_kg": mass,
        "rider_mass_kg": RIDER_KG,
        "dry_center_gltf_m": dry_center,
        "rider_center_gltf_m": list(RIDER_CENTER),
        "dry_center_unreal_cm": unreal_cm(dry_center),
        "rider_center_unreal_cm": unreal_cm(RIDER_CENTER),
        "speed_limit_kph": spec["speed_kph"],
        "reverse_limit_kph": spec["reverse_kph"],
        "launch_acceleration_mps2": spec["launch_mps2"],
        "brake_deceleration_mps2": spec["brake_mps2"],
        "dry_grip": spec["grip"],
        "front_brake_share": 0.68,
        "max_rider_power_w": 190.0,
        "rolling_resistance": 0.008,
        "drag_area_m2": 0.60,
        "max_curb_rise_m": 0.075,
        "saddle_frequency_hz": 4.5,
        "saddle_damping_ratio": 0.82,
        "saddle_travel_m": 0.024,
        "tire_deflection_m": 0.014,
        "reference_occupied_mass_kg": occupied_mass,
        "reference_occupied_center_gltf_m": occupied_center,
        "reference_static_front_share": round((occupied_center[0] - rear[0]) / (front[0] - rear[0]), 5),
        "assembly_mass_budget": [
            {"assembly": name, "mass_kg": round(weight * scale, 3), "center_gltf_m": list(position)}
            for name, weight, position in groups
        ],
    }
