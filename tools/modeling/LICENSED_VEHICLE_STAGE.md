# Licensed vehicle staging

Run `stage_licensed_vehicle.py` with Blender 5.3. It converts the checked CC BY GLBs from the local intake into per-part exchange meshes. `licensed_vehicle_profiles.json` pins each source file and records its wheel assemblies, any steering pivot and any intentional art changes. Keep the original intake and its `DOWNLOADS.json` available when rebuilding. The profile IDs are the output folder names.

```powershell
$intake = 'C:/path/to/sketchfab-intake'
$blender = 'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
& $blender -b -t 4 --factory-startup --disable-autoexec --python-exit-code 1 `
  --python tools/modeling/stage_licensed_vehicle.py -- `
  --intake $intake --output builds/local/licensed-vehicle-exchange-review `
  hindustan-ambassador pulsar-135-ls-2 bhushan-rickshaw tata-nano
```

Use a new output directory for revisions. The tool publishes an asset folder after its exports and receipt are complete. A receipt identifies the creator, source listing, source license, source hash and each generated file hash. Carry that attribution and the recorded modifications with the model when it is distributed.

## Parts and coordinates

`Vehicle.glb` is the full assembly with named pivots and one GLB mesh per moving part. Each separate part file has one mesh with its material primitives and embedded textures. The assembly is for inspection and interchange. The part files can be placed directly using the pivots in `vehicle.json`.

- GLB coordinates use +X forward, +Y up and +Z right in metres. The root is between the axles at tire contact height for assets with separate wheels.
- `pivot_gltf_m` and `pivot_unreal_cm` are absolute from the vehicle root. Unreal uses +X forward, +Y right and +Z up in centimetres. The standalone part vertices are relative to their own pivot.
- In the assembly, the `FrontWheel` node is parented to `Fork` when a fork exists. Its node translation is relative to the fork. The receipt continues to give its absolute position.
- Wheels roll about the lateral axis. `steering_axis_gltf` and `steering_axis_unreal` give the steering-axis direction in each coordinate system. Use `dimensions_m.body_width` in a collision profile when it is available. Overall width includes attachments such as mirrors.
- `rig_ready` indicates complete wheel pivots and, for a two- or three-wheeler, a separate steering assembly. Reimport and pose checks can confirm the mesh rig. Driving, boarding and seated character fit require the gameplay test.
- `parked_only` preserves the existing assembly pose. Its wheel parts, if present, are available for further preparation.

## Extending a profile

Identify visible, complete objects and connected islands in the pinned source before assigning the wheel or fork. Use `component_halves` only where a plane falls entirely in the gap between authored islands. Exact component roots use minimum mesh vertex indices from a Blender import with `merge_vertices=False`. The source hash check protects this mapping across source changes.

Review a new exchange at its neutral pose and with steering posed. Check tire contact, wheel clearance, body proportions and textures against the source. For reductions, verify the visual outline and material boundaries at the intended viewing distance. The tool checks triangle targets and bounding box drift. Keep exact trim identity separate from source revisions or an adaptation such as a right-hand-drive cabin or Mumbai livery.

When updating the appearance of an existing material, put its exact exported slot name in `reviewed_finish_slots` on that part receipt. Unreal keeps some existing material instances during a geometry reimport. The fleet importer binds these reviewed slots to fresh instances built from the approved GLB, and verifies that each slot was rebound.

### Live two-wheeler profiles

The Activa 6G, Yamaha RX100, Pulsar 135 LS and Classic 350 each carry a physics and instrument record. Use [two_wheeler_load_profiles.py](two_wheeler_load_profiles.py) to update assembly estimates against documented kerb weight and its fuel fill. Fuel density is in kg/L and component material densities are in kg/m³. Preserve the model origin when placing each axle, rider, tank and assembly centre. Check the computed dry, reference-fill and occupied loads before changing how the vehicle responds.

Keep each moving speed or fuel needle at its own pivot. Place odometer and LCD anchors in the fork frame. Give each LCD fuel segment and warning lens its own material slot when the trim has those features. The rigid-skinned Activa keeps its needle transforms in [activa_6g_instruments.json](../../assets/generated/mumbai-honda-activa-6g/activa_6g_instruments.json), authored in the neutral model frame. [Native preprocessing](../../unreal/Tools/build_activa_6g_visuals.py) subtracts the verified steering pivot, and the Godot mount compensates for the same bone's rest transform.

Stage only the newly reviewed production assemblies with the project-stage command. Run the licensed fleet and Activa gameplay checks in Godot, followed by the Windows `AamchiMumbai.Ranwar.TwoWheelerInstruments` and `AamchiMumbai.Ranwar.TwoWheelerGameplay` automation. Exercise both wheels, full steering, speed and distance, an empty tank, stopped refilling and the parked pose. Capture the same side under fixed lighting to compare each pair of panels with the same paint finish.

```powershell
python prototype/vehicle/stage_licensed_fleet.py --project-vehicle yamaha-rx100 `
  --project-vehicle pulsar-135-ls-2 --project-vehicle royal-enfield-classic-350
```

### Utility Roadster Bicycle

Run [rig_indian_bicycle.py](rig_indian_bicycle.py) against the [pinned pre-rig exchange](../../assets/generated/fleet-workshop-20261215/two-wheelers/indian-bicycle/original). It exports seven pivot-local parts, their shared GLB assembly, a Blender rig and the checked receipt. The front wheel follows the fork. The pedals follow the crank at opposed spindle positions and counterrotate to keep their decks level. The receipt records the gear ratio and the pedal deck contact in both engine coordinate systems.

```powershell
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 `
  --python tools/modeling/rig_indian_bicycle.py -- `
  assets/generated/fleet-workshop-20261215/two-wheelers/indian-bicycle/original `
  builds/local/bicycle-rig-review
```

Scrub the **steer_degrees** and **crank_degrees** properties on the Body in the saved Blender file. After reviewing the mesh and pivots, promote the approved exchange to `assets/generated/licensed-ranwar-vehicles/indian-bicycle` and run `python prototype/vehicle/stage_licensed_fleet.py --project-vehicle indian-bicycle`. Godot uses the assembled GLB with shared materials. Unreal imports the pivot-local parts. The Godot `res://tests/bicycle_ride_smoke.gd` and Unreal `AamchiMumbai.Ranwar.BicycleGameplay` checks exercise cadence, foot contact and freewheeling.

[bicycle_road_profile.py](bicycle_road_profile.py) builds the shared handling record. It combines estimated component centers with measured axle positions and an estimated seated rider center. Both engines use the imported mass and center to distribute grip between the axles during acceleration and braking. The powered speed limit, drag, tire deflection and sprung-saddle response are gameplay estimates calibrated for the rigid roadster.

### Yamaha RX100 revision

Use [rework_yamaha_rx100.py](rework_yamaha_rx100.py) for the Indian RX100 chassis and fork revision. It accepts the reviewed previous RX100 exchange as input and writes a new directory containing the body, fork, two wheels, moving speedometer needle, parked odometer digits, assembled GLB, Blender scene and verified manifest. The checked pre-revision source is the RX100 vehicle folder in commit `bda1a6274acd607c3032be649fb4a1182e47fad1`. The script checks its input hashes before using the source mesh island mapping. Carry the original CC BY credit into the new manifest, then compare the old and new models at neutral and full steering. Verify the new gauge face and its meter sweep in the exported assembly and after importing the rig. [Yamaha India parts catalogue](https://safexbikes.com/parts_catalog/yamaha%20rx100.pdf) · [RX100 owner's handbook](https://www.manualslib.com/manual/4061043/Yamaha-Rx100.html?page=65)

The receipt reports the dimensions measured on each exchange. [Bajaj Pulsar 135 LS BS IV](https://www.bajajauto.com/pdf/pulsar_135.pdf#page=3) · [Mahindra Thar](https://auto.mahindra.com/on/demandware.static/-/Sites-amc-Library/default/dw1a6fc272/brochure/Thar-Brochure-2025-NEW.pdf#page=19) · [Bajaj RE](https://www.bajajauto.com/three-wheelers/re/specifications) · [Royal Enfield Classic 350 BS6 UCE dual ABS](https://www.royalenfield.com/content/dam/royal-enfield/india/motorcycles/classic/classic-350/dual-channel/specifications/classic-350-dual-channel.pdf#page=2)
