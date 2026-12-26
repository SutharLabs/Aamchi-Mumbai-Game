# Phase 1 arcade vehicles

## Drivable Honda Activa 6G DLX

The petrol scooter in Ranwar’s practice bay and fleet uses the corrected 2020 Honda Activa 6G. Approach it on foot and use the normal Interact control. The walking, driving, brake, dismount, and recovery controls are shared with the rest of the fleet. [Activa model and rig](../../assets/generated/mumbai-honda-activa-6g/README.md)

The paired Godot and Unreal drivetrains use the 107 kg scooter with a nominal 75 kg rider, 1,260 mm wheelbase, 8.79 N·m at 5,250 rpm, and 5.73 kW at 8,000 rpm. The dry-road calibration targets the DLX road-test acceleration and braking distances. The 85 km/h ceiling is a gameplay target based on period performance and later published model data. The slow reverse input is a foot-paddling assist for parking. [Honda launch brochure](https://deccanhonda.in/wp-content/uploads/2021/01/573-Activa-6G.pdf#page=9) · [Honda owner’s manual drivetrain ratios](https://s3-ap-southeast-1.amazonaws.com/assetsin.izmocars.com/userfiles/104202/Manual/Manual%20pdf/Activa_6G__K0PA__English.pdf#page=98) · [ZigWheels DLX road test](https://www.zigwheels.com/reviews-advice/reviews/honda-activa-6g-road-test-review-fuel-efficiency-comfort-features-and-more/45996/) · [BikeWale speed listing](https://www.bikewale.com/honda-bikes/activa-6g/)

Front and rear wheels roll from their own contact travel and use the 233.4 mm and 217 mm authored rolling radii. The steering rig retains Honda’s 27.5° caster and 72 mm trail. Its low-speed range is ±44.9396° at the shaft and is calibrated to a 1.96 m radius at the upright front tyre’s contact centre. At walking pace on dry pavement the scooter follows the rear axle’s rolling arc. The steering range progressively decreases with speed, and the tyres can slide when grip runs out. The chassis follows the road on its upright collision proxy. Steering, pace, available tyre grip, and braking determine sideslip and visible lean. A low grip surface can be tested with the `tire_grip` collider metadata in Godot or the Activa grip setting on the Unreal pawn. Normal impact speed, the relative vehicle mass, and the hit direction drive the recoil and condition loss. Hard impacts can tip the scooter into a short slide, and the stop-and-release recovery restores its riding pose. Godot projects local body scuffs. Unreal can deform the side panel after a severe strike. [Steering dimensions and audit](../../assets/generated/mumbai-honda-activa-6g/DIMENSION-AUDIT.md#steering) · [Godot Activa controller](activa_6g.gd) · [Native Activa drivetrain](../../unreal/Source/MumbaiPilot/RanwarActivaDynamics.h)

Run the focused Godot check from the repository root. The matching Unreal development automation is `AamchiMumbai.Ranwar.ActivaGameplay`. It uses the Ranwar v1 game map with `Activa6GProfile` imported.

```powershell
$editor = '.toolchain/godot-4.7.2-stable/Godot_v4.7.2-stable_win64_console.exe'
& $editor --headless --path prototype --fixed-fps 60 --script res://tests/activa_gameplay_smoke.gd
```

## Shared Phase 1 controller

`phase1_car.gd`, `phase1_rickshaw.gd`, `phase1_motorcycle.gd`, and `phase1_scooter.gd` construct the procedural fleet bodies and collision shapes. They share movement, reset and input through `phase1_vehicle.gd`. The motorcycle, Activa and electric scooter share rider geometry and posing through `phase1_two_wheeler.gd`.

The vehicles face local **−Z**. A spawn origin around **y = 0.55 m** places the chassis just above a flat road at y = 0. The car uses a 1.64 × 0.92 × 3.80 m collider centered at local y = −0.04 m. The roof and other fine details use separate render geometry.

API:

- `set_driver_active(bool)`: enables controls. Disabling stops drive torque and parks the drivetrain.
- `set_controls(throttle: float, steering: float, brake: bool)`: throttle -1 reverse / +1 forward; steering -1 left / +1 right. Values are finite-checked and clamped. Input mapping and touch UI belong to the caller.
- `get_speed_mps() -> float`: absolute horizontal speed.
- `condition_percent() -> int`: returns current chassis condition, with 100 for an undamaged vehicle.
- `impacted(vehicle, collider, closing_speed)`: reports an energetic contact. The impact point, normal and horizontal pre-contact movement are available on the vehicle during the signal.
- `reset_to(Transform3D)`: zeros motion and controls and restores the vehicle's condition. It preserves the supplied heading while restoring upright orientation. The caller supplies an unobstructed grounded pose. Invalid transforms are rejected. The latest reset pose becomes the fall-recovery pose.
- `vehicle_label: String`, `exit_side_offset: float`, and `follow_distance: float`: integration properties for prompts, safe exit placement, and chase-camera distance. Car values are `Car`, 1.48 m, 6.9 m; auto values are `Auto-rickshaw`, 1.30 m, 6.2 m.
- `is_two_wheeler: bool`: false on the car/auto, true on motorcycle/scooter. The two-wheeler class exposes `rider: Node3D`, `lean_visual: Node3D`, and `max_lean_radians: float` for integration and observable checks.

Physics layers use **1** for the world, **2** for the walking player and **4** for every vehicle. Vehicles use mask **1|2|4**, so they collide with parked vehicles too. The caller disables the walking player's collision while driving. Ground and exit raycasts should exclude the vehicle or use only the world layer.

Initial tuning: 18 m/s forward (64.8 km/h), 5 m/s reverse, 8 m/s² acceleration, 16 m/s² braking, 2.8 m/s² coasting drag. Steering is speed-scaled, softer at high speed, reversed while backing, and disabled at rest/in air. Gravity, floor snap, and `move_and_slide()` provide grounded collision without a drivetrain/suspension simulation. A fall below y=-25 returns to the last known reset pose.

Positive throttle travels along local −Z and right steering turns toward local +X. Backing reverses the steering response. A frontal collision removes retained forward speed, vehicle reset clears motion, and deactivation parks the vehicle. The shared controller uses an upright collision body for each of the four families. The hatchback's seat and steering wheel are on vehicle-local +X, the driver's right when facing forward. Exiting checks that side first and uses the other side when it has clearance. The rickshaw, motorcycle and scooter put their handlebar controls on the centerline.

## Curb handling

The original chassis stopped at the vertical face of an ordinary curb. The shared controller now checks a short lookahead during grounded travel. A nearby static-world face can trigger an upward sweep, a sweep across the edge, and a downward sweep onto a supported surface. The full chassis stays subject to clearance checks, with a maximum rise of 25 cm and a 28 cm floor snap for descents. A tall wall, a blocked landing, a low ceiling or a peer vehicle stays solid. The chase camera eases the height change across the step. [Godot motion sweeps](https://docs.godotengine.org/en/stable/classes/class_physicsbody3d.html#class-physicsbody3d-method-test-move) · [Godot floor snap](https://docs.godotengine.org/en/stable/classes/class_characterbody3d.html#class-characterbody3d-property-floor-snap-length)

The regression route crosses the existing 14 cm Hill Road curb and returns to ground level. The handling yard provides a 22 cm reverse crossing, a low-overhang test fixture and a solid wall. The yard ramp remains part of the smoke test. An automated drive also completed a lap through all 21 Ranwar road waypoints. [World layout](../world/README.md) · [Playtest guide](../README.md)

## Crash damage

Hard contacts use the component of relative velocity closing along the collision normal. A hit can reduce acceleration, maximum speed and steering authority. When a moving car hits another vehicle, the controller gives the struck chassis a short, mass-weighted push. Normal curb steps and parking-speed contacts keep the vehicle's condition intact.

The hatchback has independently deformable front, rear and side panels. An impact can dent the body, leave scuffs, or knock out the lamp nearest a heavily crumpled end. Front and rear crumpling also shorten the solid hull at that end. Side damage can pull the steering. The damage lasts until recovery, which restores the body, lamps, collision shape and handling. The rickshaw and motorcycle share the base condition model and retain rigid exterior geometry. The Honda uses the direction-dependent impact, fall, and scuff behavior described above.

The controller remains an upright, low-cost simulation with a boxed hull and bounded impact motion. It uses the engine's collision point and normal to choose a response. [Godot collision data](https://docs.godotengine.org/en/stable/classes/class_kinematiccollision3d.html)

```powershell
& $editor --headless --path prototype --fixed-fps 60 --quit-after 1800 --script res://tests/vehicle_damage_smoke.gd
```

## Current vehicle art

The render meshes use original shaped profiles, rounded tires, fitted glazing and separate paint, rubber, fabric or metal surfaces. Review them against the [visual direction](../../docs/ASSET_PRODUCTION_PLAN.md#visual-direction-and-review).

- **Car.** A tall urban hatchback with a crowned roof, shaped arches, sloped glass, a right-hand-drive cabin and a 2.43 m visual wheelbase. The detailed exterior adds wiper assemblies, sill trim, a lower intake grille, layered lamps, interior trim and fictional Mumbai West registration. Bumper inserts follow collision deformation. [Maruti Suzuki WagonR shape and proportions](https://www.marutisuzuki.com/arena/wagon-r)
- **Auto-rickshaw.** An open-sided passenger auto with a curved yellow canopy, round cowl, visible bench and a 1.99 m visual wheelbase. The canopy includes tie straps and seams, and the rear adds cooling louvers and mudflaps. Entering it shows the seated player. [Bajaj RE India](https://www.bajajauto.com/three-wheelers/re) · [Bajaj open-sided RE brochure](https://www.bajajauto.com/en-co/-/media/globalbajajauto/common-media/brochure/3wheelers/bajaj-re-4s-petrol-without-door-xl-brochure.pdf)
- **Motorcycle and scooter.** The motorcycle has an exposed engine, shaped fuel tank, seat seams and twin rear dampers. The scooter has a curved rear shell, rear spring and a ribbed step-through floorboard. Both use steering-linked front components and a skinned helmeted rider with hand placement tied to the grips. [Hero Splendor+](https://www.heromotocorp.com/en-in/motorcycles/splendor-plus.html) · [Suzuki Access](https://www.suzukimotorcycle.co.in/product-details/all-new-access-125-bluetooth-enabled/features)

The fleet shares rounded tire shoulders and rotating hub hardware. The motorcycle and scooter also show steering-linked switch housings and cables, brake hardware, and fictional Mumbai West rear plates. The stationary GLB export combines materials into sections and excludes riders. It contains 7,906 triangles in 15 sections for the hatchback, 8,124 in 12 for the rickshaw, 8,962 in 13 for the motorcycle and 6,906 in 12 for the scooter. Reproduce with [`export_ranwar_vehicles.gd`](../../unreal/Tools/export_ranwar_vehicles.gd).

The design uses unbranded procedural meshes. The Iris Xe review covered front, side and rear or three-quarter views. Populated-scene and minimum-device performance still require measurement.

`ranwar_fleet.gd` provides `create(kind: StringName)` for `hatch`, `sedan`, `suv`, `mpv`, `rickshaw`, `commuter`, `classic`, `roadster`, `scrambler`, `scooter`, and `electric_scooter`. The sedan, SUV and MPV have separate cabin silhouettes and share the right-hand-drive cabin, chassis and damage behavior. The classic, roadster and scrambler use different body sections and lighting while keeping the rider rig. The electric scooter uses a floor battery tray, apron headlight and motor swingarm. [Manufacturer reference and asset decisions](../../research/OPEN_MODEL_CATALOGUE.md#contemporary-ranwar-fleet-reference-and-reuse-decisions--23-november-2026)

## Baseline controller receipt — 22 November 2026

Godot 4.7.2 standard console passed `--check-only` on this script. An isolated headless floor/wall fixture passed at fixed rendering cadences of 30 and 60 with the same physics rate. At both cadences: 180 forward ticks reached z=-33.9000 m and 18.0 m/s; braking stopped within 9.9756 m; reverse capped at 5.0 m/s with opposite yaw response; right steering moved toward +X; a wall centered at z=-8 stopped the car center at z=-5.5733. Upright/zero-velocity reset, non-finite control rejection, fall recovery, and parking on driver deactivation passed. The temporary harness is under `.toolchain/car_contract_check.gd` and is not a runtime dependency.

These checks exercise the standalone movement contract, not the final neighborhood, rendered appearance, slope handling, Android touch controls, or minimum-device frame pacing. Those need the integrated prototype and real devices.

## Phase 1 vehicle comparison — 22 November 2026

The development PC ran the project's arcade car and the stock Godot Easy Vehicle Physics arcade setup in separate instances of the same isolated Jolt fixture. The fixture contained a flat road, a 14 cm step with a flat top and a rigid 2 m wall. Both cars kept their normal collider and tuning. Braking began at approximately 7 m/s and ended at or below 0.25 m/s. After braking, the reverse command remained held for two seconds. A separate curb trial approached at approximately 7–7.4 m/s and continued through the descent. Three fresh starts each tested sustained throttle against the wall. [Pinned upstream arcade scene](https://github.com/DAShoe1/Godot-Easy-Vehicle-Physics/blob/c392257f54f6ca537dc10bc5badad0c060f18982/addons/gevp/scenes/arcade_car.tscn)

| Controller | Physics rate | Time to ~7 m/s | Brake travel | Reverse travel in 2 s | Peak body-root rise over the curb | Wall runs contained |
|---|---:|---:|---:|---:|---:|---:|
| Project arcade | 60 Hz | 0.90 s | 1.68 m | 8.40 m | 13.1 cm | 3/3 |
| Raycast demo | 60 Hz | 1.80 s | 2.68 m | 2.48 m | 46.0 cm | 3/3 |
| Raycast demo | 120 Hz | 1.65 s | 2.57 m | 2.70 m | 50.3 cm | 3/3 |

All three configurations cleared the step and returned to street level. The measured body-root rise includes the rigid-body response to the step, measured relative to each car's settled starting height. The different brake and reverse distances include the controllers' default tuning and the raycast demo's automatic reverse gear selection. These results compare the current implementations in one car fixture.

| Controller and rate | Callback median / p95 at 30 fixed FPS | Callback median / p95 at 60 fixed FPS | Average callback work per simulated second at 60 fixed FPS |
|---|---:|---:|---:|
| Project arcade, 60 Hz | 56 / 109 µs | 46 / 78 µs | 3.11 ms |
| Raycast demo, 60 Hz | 73 / 118 µs | 69 / 121 µs | 4.90 ms |
| Raycast demo, 120 Hz | 81 / 144 µs | 72 / 123 µs | 9.86 ms |

These measurements used Godot 4.7.2 on the Intel i5-1145G7 Windows 11 development PC with 16 GB RAM. Each cell summarizes three headless runs with fixed 30 or 60 frame cadence. The handling observations matched across both cadences and repeats. Each run recorded approximately 1,400 controller callbacks at 60 Hz and 2,900 at 120 Hz. The timing table brackets each vehicle's original physics callback and reports the median of the per-run statistics. Jolt solver time is outside this particular callback timer.

A separate headless straight-drive check sampled Godot's whole-engine physics monitor under a 60 FPS cap. The monitor publishes the largest tick in each one-second window, including the physics server step. Across nine sampled windows per configuration, the medians of these peaks were 0.09 ms for an empty 60 Hz fixture, 0.73 ms for the arcade car at 60 Hz, 0.96 ms for the raycast car at 60 Hz, and 0.95 ms for the raycast car at 120 Hz. The largest arcade and 120 Hz raycast readings were 31.98 ms and 10.84 ms. These wall-clock peaks varied on the shared desktop. Use them as an isolated diagnostic, with the callback table above for controller work and a populated route run for actual performance. [Godot 4.7.2 monitor implementation](https://github.com/godotengine/godot/blob/4.7.2-stable/main/main.cpp#L4675-L4762)

**Controller decision.** Keep the shared 60 Hz arcade controller for the four Phase 1 vehicles. In this fixture it reached the target speed sooner, stopped in less distance, followed the step at roughly its physical height, and took less callback time. The raycast demo's suspension and drivetrain could be retuned for a future car-only evaluation. Device runs, the populated route, and handling feedback still require their own measurements.

The local harness and raw logs are in the ignored `.toolchain/phase1-handling-comparison/` folder. The comparison used the pinned c392257f54f6ca537dc10bc5badad0c060f18982 archive with SHA-256 df7343e129ba109c0bfec8faa9849f095597369ab927b5756bf0fd5a5964fb3d. The fixture retained the archived MIT notice. The upstream README recommends at least 120 physics ticks per second and notes that tick rate changes handling. [Pinned MIT notice](https://raw.githubusercontent.com/DAShoe1/Godot-Easy-Vehicle-Physics/c392257f54f6ca537dc10bc5badad0c060f18982/LICENSE) · [Upstream setup guidance](https://raw.githubusercontent.com/DAShoe1/Godot-Easy-Vehicle-Physics/c392257f54f6ca537dc10bc5badad0c060f18982/README.md)

## Contemporary auto-rickshaw

The second original study has a black body, yellow canopy, visibly open side entrances, a driver seat/handlebar, a rear bench, one steered front wheel and two rear wheels. It has no manufacturer badge or copied mesh/texture. Its whole-cabin collider is **1.30 × 1.65 × 2.70 m**, centered at local y=0.325, with local bottom -0.50 and top 1.15. A y=0.55 spawn puts its roof near 1.70 m above the road; the wheels use a 2.0 m front/rear spacing.

Gameplay tuning is intentionally forgiving: 13 m/s forward, 3.5 m/s reverse, 5.8 m/s² acceleration, 12 m/s² braking, and 3.3 m/s² coasting deceleration. It turns more sharply at low speed than the car, softens steering toward maximum speed, cannot pivot while stationary, and remains upright through the kinematic controller. These are **gameplay targets**, not measured Bajaj performance or a three-wheel suspension/rollover simulation.

### Reference evidence checked 22 November 2026

- [Bajaj RE official model page](https://www.bajajauto.com/three-wheelers/re) supplies contemporary passenger-auto imagery and variant information. The search-indexed [specification subpage](https://www.bajajauto.com/three-wheelers/re/specifications) reports 2,635 × 1,300 × 1,700 mm / 2,000 mm wheelbase, but direct retrieval returned 404 during this check. Those indexed values are a reference lead awaiting a selected-variant brochure, not independently verified dimensions of this generic model. The 2.70 m collision length above is a deliberate prototype target.
- [Mumbai airport operator transport guidance](https://csmia-mumbai.adaniairports.com/en/airport-facilities/transport) describes metered autos in Mumbai's suburbs, reaching Bandra west and Sion centrally. This supports a suburban/Bandra context; precise boundary-road permissions still need separate validation.

The model is an original generic contemporary Mumbai auto study. It is not an exact RE replica, a survey, a licensed branded model, or proof of the final reference vehicle's proportions/materials. No reference image was copied into the game. Contemporary references follow the user's latest setting choice; the older period-specific note above describes the earlier car receipt only.

### Shared-controller / auto check receipt

All three scripts pass Godot 4.7.2 `--check-only`. The existing standalone car contract still passes after extraction: 18.0 m/s forward, approximately 9.9756 m braking distance, correct steering/reverse, frontal-wall stop, reset and recovery. The current base preserves the integrated prototype's seam fix: grounded vertical velocity is zero and `floor_constant_speed` is not forced on.

The auto contract passes at fixed 30 and 60 rendering cadences with identical results: 180 forward ticks reach z=-24.5392 m at 13.0 m/s; braking stops in 6.9333 m; reverse caps at 3.5 m/s; right steering moves toward +X. A parked car at z=-12 blocks the auto at z=-8.74955 without moving the parked car. Three-wheel/one-steered-wheel count, upright reset, finite-control rejection, fall recovery, and parking pass. Temporary harness: `.toolchain/rickshaw_contract_check.gd`. Integrated route/ramp/entry-exit tests and actual Windows/Android device performance are separate evidence.

## Original contemporary motorcycle and scooter controllers

These baseline vehicles face local −Z and spawn at y = 0.55 m. The shared controller handles steering and wheel rotation. The visible body and rider lean into the turn while the collision body stays upright. Both vehicles have a slow backward maneuver for parking.

| Vehicle | Collider width × height × length (center Y) | Forward / reverse limit | Acceleration / braking | Visual lean cap | Exit / camera distance |
|---|---|---|---|---|---|
| Motorcycle | 0.74 × 1.88 × 2.05 m (0.44 m) | 20 / 2 m/s | 8.8 / 15 m/s² | 22° | 1.05 / 5.9 m |
| Scooter | 0.70 × 1.90 × 1.90 m (0.45 m) | 14 / 1.8 m/s | 6.8 / 13 m/s² | 16° | 1.00 / 5.6 m |

Both colliders cover the seated rider and extend down to local y = −0.50 m. The motorcycle uses an exposed engine, fuel tank, narrow seat, larger wheels and footpegs. The scooter has smaller wheels, an enclosed rear body, low floorboard and front leg shield. Motorcycle steering softens at speed. The scooter is tuned for tight low-speed turns. The table records prototype handling and collision dimensions.

Each vehicle shows its helmeted rider while `driver_active`. The motorcycle rider straddles the tank with feet on the pegs. The scooter rider sits upright with both feet forward on the floorboard. Hands follow the steering grips. The prototype switches directly between the seated and walking poses. Reset immediately zeros visual lean. Parking eases the vehicle back upright.

### Two-wheeler references checked 22 November 2026

- The Splendor+ informed the red motorcycle's proportions and exposed-engine layout. The manufacturer lists a 2,000 mm length, 720 mm width, 1,052 mm vehicle height, 785 mm saddle height and 1,236 mm wheelbase. [Hero Splendor+ specifications](https://www.heromotocorp.com/en-in/motorcycles/splendor-plus.html)
- The Access informed the blue scooter's step-through layout and smaller wheels. The manufacturer lists a 1,835 mm length, 680 or 690 mm width by variant, 1,155 mm vehicle height and 1,260 mm wheelbase. [Suzuki Access specifications](https://www.suzukimotorcycle.co.in/product-details/all-new-access-125-bluetooth-enabled/features)

Both models are original, unbranded procedural interpretations. Production model selection still needs current Bandra reference evidence.

### Baseline two-wheeler check receipt

All three new scripts pass Godot 4.7.2 parse checks. An isolated constructor/tree check confirms each concrete vehicle attaches its visual/rider tree, sets `is_two_wheeler`, starts with its rider hidden, and frees without orphaned nodes/resources. Constructors call `super()` explicitly through the inheritance chain.

The standalone movement and presentation checks passed at fixed 30 and 60 frame cadences. The motorcycle reached 20.0 m/s, stopped in 13.17 m and showed 21.60° of lean during the steering check. The scooter reached 14.0 m/s, stopped in 7.42 m and showed 15.71° of lean. The tests also covered front steering, wheel roll, parking assist, rider visibility, upright collision, reset and rejection of non-finite inputs. The local harness is `.toolchain/two_wheeler_contract_check.gd`.

Front and side renders on the Iris Xe development PC showed both riders facing forward with their hands on the controls and legs in their intended poses. The local captures are in `.toolchain/two-wheeler-preview/`. Minimum-device frame pacing, Android hardware testing and production rider animation remain open.

## Licensed vehicle variants

At an eligible parked car, auto-rickshaw, motorcycle, or scooter bay, use **Y**, **D-pad Right**, or the touch **Next model** button. The usual interact control enters the selected vehicle. Parked bays keep their position and loan key when switching. The game checks space around the bay before placing another vehicle.

Reviewed vehicles also park directly along Hill Road, St Peter’s Road, Waroda Road and the east Bandra extension. The Godot source scene and Unreal map installer read the same curbside layout. Godot loads nearby parked vehicles as the player approaches and retains vehicles that have been driven or damaged. The Unreal playtest also uses the existing Bandstand approach sites. [Ranwar parking layout](../world/areas/ranwar_v1/parking.json)

To update prepared variants, run the staging script from the game root with the latest approved exchange directories in priority order.

    python -B prototype/vehicle/stage_licensed_fleet.py builds/local/licensed-vehicle-exchange-localized builds/local/licensed-vehicle-exchange-v2

Godot imports the staged assemblies under `vehicle/models/licensed`. The associated `fleet.json` records specifications, author, attribution, and the verified assembly digest for each enabled vehicle. The staging script uses exchanges marked `rig_ready`. It checks each assembly against its receipt before copying. Use the normal editor asset import after staging.

The prepared controller reads the vehicle’s chassis mass, speed, brake force, grip, wheelbase and wheel radii. Steering and braking share available tyre grip, and wheel rotation follows actual road travel. A supporting collision body’s `tire_grip` metadata can set surface traction. A value of 1.0 represents dry pavement.
