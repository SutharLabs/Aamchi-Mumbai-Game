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

Production dimensions used for reference include the [Bajaj Pulsar 135 LS manual](https://www.bajajauto.com/pdf/pulsar_135.pdf#page=3), [Mahindra Thar brochure](https://auto.mahindra.com/on/demandware.static/-/Sites-amc-Library/default/dw1a6fc272/brochure/Thar-Brochure-2025-NEW.pdf#page=19), [Bajaj RE specifications](https://www.bajajauto.com/three-wheelers/re/specifications) and [Royal Enfield Classic 350 specifications](https://www.royalenfield.com/content/dam/open-pdf/royal-enfield-classic-350-technical-specifications-india-eng.pdf#page=12). The receipt reports the dimensions measured on each exchange.
