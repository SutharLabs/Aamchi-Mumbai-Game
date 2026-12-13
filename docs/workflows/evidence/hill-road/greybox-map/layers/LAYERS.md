# Ranwar & Hill Road: layered model (L1–L5)

This is the record of the layer pass over the L0 greybox ([GREYBOX_MAP.md](../GREYBOX_MAP.md)). The method that any area can follow is in [AREA_RECREATION.md](../../../../AREA_RECREATION.md), and the review is in [LAYER_REVIEW.md](LAYER_REVIEW.md).

**Preview status, 28 November 2026.** The post-gate-fix day stack is the v1 development-map footprint. Game integration requires a signed greybox lock, no open S1/S2 review items, and a passing Godot performance check.

## Method

- Every layer is a Python module `L<n>_*.py` that `build_layers.py` runs, in name order, on a copy of the L0 `.blend`. Layer 2 has two modules: `L2_facades.py` and `L2_gates.py`.
- Layers are additive. Greybox geometry is never moved or deleted. When a layer replaces an object (a tree, a lamp, a wall run), `supersede()` hides the original and the stats exclude it.
- One background agent owns each layer and works against its budget. A separate review agent, which built no layer, checks the stack.
- Everything is seeded with seed 20261127, so a rebuild gives the same scene.
- The render-node commands use xeon32 for day and epyc24 for dusk. Use Blender locally if the nodes are unavailable.
- An Unreal 5.8 headless import (`ue_import_check.py`) proves the GLB loads with its materials.

```powershell
# from docs\workflows\evidence\hill-road
powershell -File greybox-map\layers\remote_layer.ps1 -Upto 5 -Node xeon32 -Name s5b -Tag L5             # day stack + GLB
powershell -File greybox-map\layers\remote_layer.ps1 -Upto 5 -Node epyc24 -Name s5nb -Tag L5_night -Extra "--night --no-export"
# rerun either line with -Collect (exit 4 = still running)
```

## Stacked result (`out/stats-L5.json`, built on xeon32)

| Module | Added objects | Added triangles | Added materials | Added draw-call proxy | Images | Budget | Build time |
|---|---:|---:|---:|---:|---:|---|---:|
| L0 greybox (base) | 1,800 | 126,095 | 44 | 2,249 | 0 | – | – |
| L1 `L1_ground.py` | +5 | +5,564 | +0 (15 reused or swapped) | +10 | +17 | 300k / 15 | 1.5 s |
| L2 `L2_facades.py` | +233 | +1,020,474 | +6 | +236 | +10 | 1.2M / 40 / 400 | 8.8 s |
| L2 `L2_gates.py` | +32 | +12,740 | +3 | +105 | 0 | 80k / 8 / 150 | 3.3 s |
| L3 `L3_props.py` | −55 (instances replace the greybox) | +660,587 | +17 | +1,085 | +7 | 1.0M / 20 / 1500 | 5.0 s |
| L4 `L4_life.py` | +431 | +101,376 | +2 | +431 | +1 | 400k / 16 / 1200 | 3.8 s |
| L5 `L5_light.py` | 0 | 0 | 0 | 0 | 0 | < 20 s per camera | 2.4 s |
| **Total** | **2,446** (1,665 instanced, 883 unique meshes) | **1,926,836** | **72** | **4,116** | **35** (74 MB RGBA8 with mips) | | |

- The GLB is 92.1 MiB and exported in 5.3 s. The refreshed xeon32 day job (build, export, 13 Cycles cameras) took 227.4 s, with 10.8–19.8 s per camera.
- The refreshed [dusk stack](out/stats-L5_night.json) ran on epyc24 in 124.3 s. It rendered 13 cameras at 19:00 IST in 6.2–12.0 s per camera, with 249 street-lamp pools. It reports the same geometry and access-point counts as the day stack.
- Largest collections by triangles: `L2_Facades` 1.02M (32 culling tiles, each with a LOD1 that switches at 120 m), `L3_Trees` 554k (518 trees), `L3_Props` 124k, `L4_People` 65k.
- The [identity check](review/layout-L5-identity.json) found all 1,814 original greybox objects in the current day scene. Their local transforms and mesh geometry checksums match the base dump.

## Unreal 5.8 import (`out/ue-L5.json`)

| Check | Result |
|---|---|
| Import | UE 5.8.4 Interchange scene import into `/Game/Ranwar/L5` in 91.7 s on the clean scratch retry. The script took 202.0 s with zero errors. |
| Assets | 915 StaticMesh, 72 MaterialInstanceConstant (50 with textures), 73 Texture2D, 1 World |
| Level | `/Game/Ranwar/L5/Map_L5`, with 2,478 static-mesh actors |
| Extent | 650.8 × 916.4 × 61.1 m, the same as the Blender scene |
| Triangles | 375,683 unique **Nanite fallback** triangles across 915 Nanite-enabled meshes. The Blender stats above record the source triangles. |

The [retry log](out/ue-L5-retry.log) records 33 warnings, including 32 facade LOD name warnings and one asset-renaming notice. The log also records degenerate tangent bases on some meshes. Verify LOD pairing and shading in a rendered DirectX 11 test before integration. The older import report is archived as [pre-gate-fix evidence](out/ue-L5-pre-gate-fix.json).

## Godot 4.7.2 on Iris Xe

The [scratch benchmark](review/godot-l5/GODOT_L5.md) loaded the post-gate-fix GLB at 1280 × 720 on Low with the Compatibility renderer and 10:30 daylight. The full preview loaded in 7.97 s and peaked at 740,483,072 bytes of process working set. Three of the four tested views missed the 33.3 ms p95 gate.

| View | p95 frame time | p95 draw calls |
|---|---:|---:|
| St Peter's / Hill Road | 50.53 ms | 1,966 |
| St Andrew's gate | 34.99 ms | 215 |
| Vaidya gate | 15.04 ms | 438 |
| Moving Hill Road camera | 45.62 ms | 2,470 |

Each view used 60 warm-up frames and 240 measured frames. D24 remains open. The isolated preview loads the full GLB with no game loader, visibility ranges or gameplay systems.

## Access points (entrances and gates)

The user reported that building entrances and gates to public spaces were missing or inconsistent. This was fixed in two modules, which share the helpers at the end of `common.py`. Every access point is stored in `scene["access_points"]` and exported as glTF scene extras, ready for NPC navigation and spawn logic.

| Module | Kind | Count |
|---|---|---:|
| L2 facades | building door (step, hood, frame) | 207 |
| | shop stair (shutter-front shops raised over the street) | 195 |
| | society entrance (housing society blocks) | 154 |
| | landmark door (church, school, hall) | 10 |
| | of which second entrances on long or corner buildings | 23 |
| | of which side doors, `entrance="side"` (**needs a decision**; `SIDE_GAP=0` disables them) | 94 |
| L2 gates | playground 9, service 7, school 5, campus 5, church 3, garden 3, cemetery 2, society 2 | 36 |
| **Total** | | **602** |

- There are 8 instanced gate styles (`STYLE` in `L2_gates.py`), chosen by the land use of the enclosure (`KIND_OF`):

  | Style | Look |
  |---|---|
  | society | 4 m sliding gate, wicket and name board |
  | school and campus | 5 m double gate under an arch board |
  | church | 4 m double gate with cross finials |
  | playground | 2.5 m rust-mesh gate and wicket |
  | cemetery | 2.5 m double gate |
  | garden | 1.8 m green double gate |
  | service | 3.5 m closed gate |

  Kit gates already built for St Peter's, St Andrew's and Vaidya are registered as access points, not duplicated.
- The wall builder superseded `boundary_walls_and_fences` and rebuilt 35 wall runs with 33 cuts. Its coverage check found a gate, host gate or door for all 26 public open spaces. The facade builder records three door exceptions: the open-front grotto and two overlapping OSM ways.
- The [D17–D21 review](LAYER_REVIEW.md#gate-fixes-after-re-review-d17-d21) compares the previous 566 doors and 30 gates (596 access points) with 566 doors and 36 gates after the fixes. The [fresh audit against `ranwar-L5.blend`](review/access-L5.json) found zero walled-shut gates, zero walled enclosures without an open gate and zero blocked gate aprons. St Andrew's now has a clear arch approach and an internal church gate. L3 moved the peepal 2.3 m and recorded its original position in `orig_xy`.

## St Peter's playground (`site_st_peters.json`)

The site is modelled from the user's satellite image (study only). Placement uses the OSM polygons: #25 is the turf, #26 the parking (tagged as a pitch in OSM), #17 the cemetery, and #22 and #21 the earth grounds. OSM has no court.

| Feature | Layer | Model |
|---|---|---|
| Synthetic hockey turf, about 56 × 77 m, heading 6.5° | L1 | Generated turf texture with hockey line decals |
| Parking, 20 bays | L1 | Painted bays on concrete |
| Basketball court, 17 × 26 m, slate blue | L1 + L3 | Slab with court lines, 2 hoops |
| Cemetery | L1 + L3 | Path grid; 50 of the 56 graves in the site JSON placed |
| Goals and nets | L3 | 2 |
| Floodlights | L3 | 6 masts |
| West-edge trees | L3 | 7 |
| Turf fence | L2 + L3 | 0.6 m plinth with 259 m of chain-link and a turf gate gap |
| Gates | L2 gates | Frontage kit gate with a wall cut, turf gate at (41.8, −431.8), parking service gate at (24.0, −410.5), and school gate access to the court |
| Players | L4 | 6 hockey, 3 basketball |

## Licences

- Geometry © OpenStreetMap contributors, ODbL.
- Textures are CC0 copies listed in `tex/SOURCES.md`, or `gen_*` maps generated here from the seed.
- The Google, Street View, MapaPlan and user images were used only to study and measure. They were never traced, textured or shipped.

## Open issues and decisions

The latest review verdict is **PASS WITH DEFECTS**. The [handoff decision list](../../../../HANDOFF_CODEX.md#decisions-needed-from-the-user) records the preview defaults awaiting user input.

- **D21** leaves the 73 m St Stanislaus frontage open pending a real-world or user decision. The MET gate looks across a service lane toward a wall 2.8 m away.
- **D22** still has 13 blocked door aprons and three landmark doors facing a wall within 2 m. The 94 side doors are provisionally kept.
- **D23** still has 58 doors without a road or footway within 60 m. The farthest gate, Peace Heaven, is 42 m from a road.
- **D24** remains open after the Iris Xe measurement. The 4,116 full-scene draw-call proxy and the measured camera draw calls are different counters. Per-tile L3 batching and L2 LOD selection are candidates for the integration pass.
- **D27** tracks the dark core foreground at dusk and the lighting choices for the playgrounds and lanes.
