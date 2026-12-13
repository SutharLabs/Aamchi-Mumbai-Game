# Ranwar / Hill Road layer stack review: L0 greybox → L1..L5 (QA)

Reviewer: amg-qa-playtest. This review verifies and reports only. No layer script (`L*_*.py`, `common.py`, `build_layers.py`), source, asset, texture or tracked game file was changed. Everything this review wrote is under [`review/`](review/) plus this file, all git-ignored.

## Waiver
- The Hill Road greybox lock (`docs/workflows/GREYBOX_LOCK.md`) is still **unsigned** (rows pending field confirmation). The user instructed the layer pass anyway, so the L1..L5 stack is a **non-destructive preview** on top of the OSM greybox, and this review judges it as one.
- `git status --porcelain | Measure-Object` reported **150** entries after the review (the pre-existing baseline). Nothing was staged, committed or pushed.

## Build identity and evidence type
- **Blender** 5.3.0 (hash `02f0899d78e3`). **Unreal** 5.8.4-58902052 (headless Interchange import). Seed 20261127.
- **Render nodes:** `epyc24` (24 CPU) and `xeon32` (32 CPU). Both report the hostname `cisco-virtual-machine` in the stats. Cycles at 40% of 3511 px (1404×940 top_down, 1920×800 street cameras).

| Stacked run | Node | Start | Wall time | Stats |
|---|---|---|---|---|
| L0 greybox | epyc24 | 23:39 | 57 s | [stats-L0.json](out/stats-L0.json) |
| L1 (s1) | epyc24 | 00:12 | 62 s | [stats-L1.json](out/stats-L1.json) |
| L1+L2 (s2) | epyc24 | 00:13 | 75 s | [stats-L2.json](out/stats-L2.json) |
| L1..L3 (s3) | xeon32 | 00:27 | 170 s | [stats-L3.json](out/stats-L3.json) |
| L1..L4 (s4) | epyc24 | 00:15 | 94 s | [stats-L4.json](out/stats-L4.json) |
| L1..L5 day (s5) | xeon32 | 00:30 | 224 s | [stats-L5.json](out/stats-L5.json) |
| L1..L5 dusk (s5n) | xeon32 | 00:24 | 177 s | [stats-L5_night.json](out/stats-L5_night.json) |

No tracebacks or errors in any `remote-run.log` (only the CUEW warning). The per-layer `LAYER {json}` info dict is identical across every stacked run that contains that layer, so the stacked evidence is self-consistent. All layer scripts were last modified before 00:12:42, before the first stacked run.

| File | SHA-256 (first 12) |
|---|---|
| common.py | `6aa8f4180b91` |
| build_layers.py | `2bcc5ee9d023` |
| L1_ground.py | `067fec157a63` |
| L2_facades.py | `aa9a4d728908` |
| L3_props.py | `8c82e780f5d0` |
| L4_life.py | `ade139ec3ff4` |
| L5_light.py | `0e3649f24082` |
| ranwar-greybox.blend | `062489a8e567` |
| scene.json / kits.json | `6d70b0cfb69c` / `01028c3b0a17` |
| ranwar-L5.blend / ranwar-L5_night.blend | `8fcda12ba49d` / `252c5b1fbb4d` |
| ranwar-L5.glb (95,767,556 B) | `24c9af168c00` |

Full list: [review/identity.json](review/identity.json).

**Evidence kinds, kept apart:**
- *Rendered (desktop, render nodes):* Blender Cycles stills in `out/L0..L5`, `out/L5_night`. Judged visually through the panels below.
- *Headless Blender data checks (this machine):* [`review/dump_blend.py`](review/dump_blend.py) dumps of `ranwar-greybox.blend`, `ranwar-L5.blend`, `ranwar-L5_night.blend`, then [`layout.py`](review/layout.py), [`scale.py`](review/scale.py), [`overlap.py`](review/overlap.py) (BVH mesh intersection), [`panels.py`](review/panels.py) (pixel top-down alignment).
- *Headless Unreal import:* [ue-L0.json](out/ue-L0.json), [ue-L5.json](out/ue-L5.json). Import only; no frame was drawn.
- **No Godot run, no frame timing, no package and no Android device result is claimed.** Every performance statement below is a risk estimate from scene data.

**Reproduce** (from `review/`):
`& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup ..\out\ranwar-L5.blend --python dump_blend.py -- dump-L5.json` (same for the greybox and night files), then `uv run --no-project --with pillow --with numpy python -X utf8 <layout|scale|overlap|panels|identity>.py`.

## Verdict
**Overall: PASS WITH DEFECTS (preview).** The stack did not move the map. All 1,814 greybox objects are present at identical transforms with unchanged mesh data, every superseded object has a replacement at the same position, and the top-down render is pixel-aligned with the greybox. The landmarks read correctly against the study photos. There is no S1. The defects are one S2 performance risk (unmeasured), a group of S3 craft and clipping issues, and the inherited sparseness of the greybox tree data, which no layer fixes.

| Layer | Verdict | Why |
|---|---|---|
| L1 ground | **PASS WITH DEFECTS** | Materials only on ground/streets plus 3 new decal objects; budget fine. Markings sit 5–10 mm above asphalt and coplanar with footways (z-fight risk in game engines) (D5) |
| L2 facades/roofs | **PASS WITH DEFECTS** | 449 buildings painted, landmark colours right. 1.01M tris in 9 merged objects with no LOD (D1), gable patch (D11), missing St Andrew's jali (D13) |
| L3 props/vegetation | **PASS WITH DEFECTS** | 518 trees and 243 lamps at exact positions; 0 props in buildings or on carriageway. Leaf-card shards (D6), bench inside St Andrew's (D4), crowns ~25% wider than spec (D9), bare Ranwar lanes (D10) |
| L4 life | **PASS WITH DEFECTS** | 203 vehicles / 224 people (in range), all tagged, 0 in footprints, 0 vehicles off carriageway. Undersized autos (D2), 2 pedestrians inside props (D3), auto queue at St Peter's (D12) |
| L5 light | **PASS WITH DEFECTS** | Day sun/sky solar-correct for 1 Feb 16:30 IST. Dusk lights only 32 of 243 lamps; lanes unlit, heavy blue cast (D7) |
| Driver / evidence | **PASS WITH DEFECTS** | `.blend` image paths absolute to the render node and unpacked (D8); stale test evidence (D14) |

## Layout fidelity (headless + pixel)
| Check | Result | Evidence |
|---|---|---|
| Greybox objects present in L5 | 1,814 / 1,814; max loc/rot/scale delta **0**; mesh geometry changed **0** | [layout.json](review/layout.json) `A_greybox_objects` |
| Buildings | 450 in scene.json; 449 OSM objects all visible; way 511064344 (St Peter's) is represented by its landmark kit | `A_buildings` |
| Material swaps (allowed) | Ground 27/27, Grass 5/5, Streets 3/3, Buildings 443/443, Landmarks 18/18, Kits 27/28 | `A_greybox_objects` |
| Superseded objects | 1,276 newly hidden, all with `superseded_by=L3`; 0 hidden without the tag | same |
| L3 trees vs scene.json | 518 trees, XY delta **0.000 m** (p95 and max). Crown half-extent / `crown_r` p50 1.22, p95 1.38, max 1.41. Top height / greybox p50 1.016, max 1.12 (+1.03 m) | `B_trees` |
| L3 lamps | 243 / 243 replaced, matrix delta 0 | `C_lamps` |
| L4 vs footprints | 0 centres and 0 oriented-box corners inside building footprints; cars/autos/bus centres off carriageway **0**; scooters off carriageway 0; 45 pedestrians on carriageway (plausible for Mumbai, flagged only) | `D_life` |
| L4 tags | 0 missing `npc_role`/`spawn`/`heading_deg`; 0 heading vs facing mismatches | `D_life` |
| L3 ground props | 70; 0 in buildings, 0 on carriageway; 306 roof props all over footprints | `F_L3_props` |
| Mesh interpenetration (BVH, 497 dynamic vs 2,062 static) | 3 real hits (D3, D4); others are feet touching paving or bins touching bins | [overlap.json](review/overlap.json) |
| Top-down pixel alignment L0↔L5 | Global phase-correlation shift **(0, 0)**; 51/52 confident tiles 0 px (one edge tile −2 px at peak 0.17 = noise); footprint-outline best offset (0, −1) px for both L0 and L5 at 0.625 m/px | [topdown.json](review/topdown.json), [panel](review/panel-topdown-L0-vs-L5.jpg) |

Note: in the saved `ranwar-L5.blend`, `matrix_world` is stale (no translation) on the 1,276 hidden superseded objects. Their loc/rot/scale are unchanged, so the comparison uses those. Informational (D15).

![top-down L0 vs L5: renders, edge overlay, difference heatmap](review/panel-topdown-L0-vs-L5.jpg)

The heatmap shows change only in materials and vegetation, not in position. Against the study mosaic the footprints and roads line up, but the satellite view is far greener: the canopy over Ranwar, St Andrew's and the Vaidya edge is much denser than the 514 greybox trees ([panel](review/panel-topdown-vs-study-map.jpg); crops: [St Peter's](review/panel-topdown-crop-st_peters.jpg), [St Andrew's](review/panel-topdown-crop-st_andrews.jpg), [Vaidya](review/panel-topdown-crop-vaidya.jpg)).

## Reference match (study photo / L0 / L5)
Panels follow `sv_compare.py`: study photo over the L0 render over the L5 render, same camera from `kits.json`, with the same column guides. sv03 has no camera in `kits.json`.

| Camera | Panel | Matches | Mismatches |
|---|---|---|---|
| sv01 St Peter's from Hill Road | [panel-sv-sv01](review/panel-sv-sv01_st_peters.jpg), crops [church](review/crop-L5-sv01-church.jpg), [autos](review/crop-L5-sv01-autos.jpg) vs [photo](review/crop-photo-sv01-autos.jpg) | Dark-green hall with brown roof, cream wall with black railing, cream tower with grey-blue dome, araucaria and palms in the right places | About 8 autos nose to tail along the hall kerb where the photo has 2 (D12); light-green gable triangle on the left building (D11); big tree and palms behind the hall missing (inherited data); L1 zebras at the junction not in the photo |
| sv02 St Andrew's gate | [panel-sv-sv02](review/panel-sv-sv02_st_andrews_gate.jpg), [crown crop](review/crop-L5-sv02-crown.jpg) | White pylons, red-brown low wall base, paved approach, church white behind | No arch or "SAINT ANDREW CHURCH" lintel between the inner pylons (L0 kit, D16); no white jali lattice (D13); detached leaf triangles around the crown (D6) |
| sv04 St Paul's Rd south | [panel-sv-sv04](review/panel-sv-sv04_st_pauls_rd_south.jpg), [crown crop](review/crop-L5-sv04-crown.jpg) | Road alignment, St Andrew's red wall on the right, yellow-black kerbs | Photo is under a dense canopy; model has a few trees. Near-left block is a tall balcony slab where the photo sees trees (OSM heights, inherited) |
| sv05 Vaidya ground east | [panel-sv-sv05](review/panel-sv-sv05_vaidya_ground.jpg) | Earth maidan colour, tree line on the far edge, tall block on the right, red gate shelter | Model sky is clear blue; photo is hazy grey-white (S4, L5 look choice) |
| sv06 garden edge | [panel-sv-sv06](review/panel-sv-sv06_vaidya_garden_edge.jpg) | Curved planted edge, fence line, lamp mast | Photo has a tall dense hedge and large trees; model has a flat green strip and low crowns (D10 / inherited) |
| sv07 fence and gate | [panel-sv-sv07](review/panel-sv-sv07_vaidya_fence_gate.jpg) | Fence run, gate shelter and mast positions agree | Fence is black where the photo shows rust-brown railing on a masonry plinth (S4, D13); canopy much sparser |
| top_down vs study map | [panel](review/panel-topdown-vs-study-map.jpg) | Footprints and roads align | Canopy density (inherited); L5 haze washes the overhead view (S4) |

Landmark summary: **St Peter's** correct (cream, grey-blue domes, dark-green hall, brown roof, black railing). **St Andrew's** correct (off-white, terracotta roof; see `out/L5/render-st_andrews_aerial.png`). **Vaidya playground** pitch, fence, gate shelter, garden edge and tree positions correct; the planting is too thin and too low. **Hill Road** frontage reads, with shop units from L2. **Ranwar lanes** read as clean pastel walk-ups with no lane clutter (D10).

## Per-layer progression
Panels: [sv01](review/panel-layers-sv01_st_peters.jpg), [st_peters_aerial](review/panel-layers-st_peters_aerial.jpg), [vaidya_playground](review/panel-layers-vaidya_playground.jpg), [ranwar_core](review/panel-layers-ranwar_core.jpg), [sv02](review/panel-layers-sv02_st_andrews_gate.jpg) (L0..L5, dusk and the photo).

- **L0→L1:** asphalt, pavers, kerb paint, lawn, maidan, pitch, zebras and lane markings. No geometry moved. No z-fighting is visible in Cycles, but the 5–10 mm offsets are a risk in game depth buffers (D5).
- **L1→L2:** building and landmark colours, windows, balconies, shop units, doors. L2 recolours greybox trees only where they are still visible; L3 then hides those trees, which is intended. Regressions: none. New issues: the gable patch (D11).
- **L2→L3:** trees, lamps, roof tanks, benches, bins, feeders, signals. Every replacement sits on its greybox position. Regressions: none. New issues: leaf shards (D6), the bench inside St Andrew's (D4), wider crowns (D9).
- **L3→L4:** vehicles, pedestrians, cricketers, vendors. Regressions: two pedestrians inside L3 props (D3). The L4 self-check tests only buildings, not L3 props.
- **L4→L5:** sun, sky, AgX and haze. Day is a clear improvement. Regressions: none by day; dusk issues in D7.

## Dusk (L5_night, 19:00 IST)
[panel-dusk](review/panel-dusk.jpg). Sun at −7.4°, sky strength 0.04, exposure +7.77 EV, lamp emission 0.037, **32 pool lights for 243 lamps** (`pool_source` L3).
- Lamp heads read as small dots. Pools show on Hill Road and at the St Peter's frontage only. In the oblique view a single string of warm pools along Hill Road is the only artificial light.
- Ranwar lanes, the Vaidya ground and St Andrew's are unlit. The whole frame carries a saturated blue cast; a 19:00 Mumbai sky in February is a hazier violet-orange near the horizon.
- No blown highlights, no fireflies, sky clean.

## Scale (headless, from [scale.json](review/scale.json))
| Item | Measured | Target | Result |
|---|---|---|---|
| Pedestrian | 1.56–1.75 m, p50 1.65 | 1.6–1.8 m | OK |
| Cricketer | 1.53–1.73 m | 1.6–1.8 m | Low end slightly short |
| Auto rickshaw | **2.37 L** × 1.32 W × 1.74 H m | 2.6–2.8 L, 1.7–1.9 H | **Short by ~0.25 m (D2)** |
| Parked car | 3.83–4.48 L × 1.68–1.74 W × 1.45–1.52 H | 3.6–4.6 L | OK |
| Bus | 11.06 × 2.60 × 3.05 m | 11–12 m | OK |
| Scooter | 1.71–1.96 m L | ~1.8 m | OK |
| Vendor cart | 2.45 × 2.0 × 2.5 m | — | Plausible |
| Lamp pole | 6.17 / 7.17 / 8.17 / 9.17 m (n 21/68/60/61); bracket lamps 4.67 m (n 33) | 7–9 m | 21 poles at 6.2 m (heights from scene.json) |
| Door | 2.15 m H × 0.72 m W (p50) | 2.0–2.2 m | OK |
| Storey (window pitch) | p50 2.97 m (1.98–3.89) | ~3 m | OK (L2 `FLOOR` 3.05) |
| Trees | raintree/banyan tops p50 ~6.5–7 m | real Mumbai rain trees 15–25 m | Low (inherited from scene.json `crown_y`) |

## Budgets and performance
| Layer | Δ objects | Δ tris | Δ materials (new) | Δ draw proxy | Budget | Result |
|---|---|---|---|---|---|---|
| L1 | +3 | +4,858 | 0 (15 new) | +5 | +300k / ≤15 | PASS (materials at the limit) |
| L2 | +9 | +1,012,930 | +11 (36 new) | +9 | +1.2M / ≤40 / +≤400 | PASS |
| L3 | −139 | +617,837 | +14 | +965 | +1.0M / ≤20 / +≤1,500 | PASS |
| L4 | +427 | +100,356 | +2 | +427 | +400k / ≤16 / +≤1,200 | PASS |
| L5 | 0 | 0 | 0 | 0 | — | PASS |

L4 population: 203 vehicles and 224 people by role (the vendor role's 6 objects are 3 carts + 3 people; L4 itself reports 206 / 221). Both inside 120–220 and 150–300.

| Total | L0 | L5 |
|---|---|---|
| Objects | 1,800 | 2,100 |
| Triangles | 126,095 | **1,862,076** |
| Materials | 44 | 71 |
| Draw-call proxy | 2,249 | **3,655** |
| Images / texture memory | 0 / 0 MB | 33 / 68.6 MB |
| GLB | — | **91.3 MB** |

**Unreal 5.8.4 import:** L5 took 212.6 s and produced 2,101 actors, 619 static meshes, 70 MICs (53 textured), 79 Texture2D. L0 took 21.8 s, 533 meshes, 44 MICs. Interchange enabled **Nanite on all 619 meshes**, so `mesh_triangles_unique` is Nanite fallback (the L2 facade meshes fall back to ~252 triangles from ~1M). That is not geometry loss, but any non-Nanite target (Unreal mobile/ES3.1, Godot) gets no LOD from this import.

**Godot 4.7.2 Compatibility, 720p Low (p95 ≤ 33.3 ms, ≤ 2 GB): risk HIGH, unmeasured.** The draw-call proxy is 3,655 against 368–555 draws measured for the prototype L5 views on the Iris Xe ([ART_LAYER_PASS](../../ART_LAYER_PASS.md)). The 1.01M L2 facade triangles sit in 9 merged map-wide objects, so frustum culling cannot drop them and there is no LOD. 518 trees with leaf cards add overdraw. Texture memory (68.6 MB) and the 91 MB GLB are fine for the 2 GB working set. Android: higher risk again.

## Licence and provenance
- [tex/SOURCES.md](tex/SOURCES.md) covers all 14 non-generated files in `tex/` (asphalt, clay_tile, concrete, gravel, hill_road_pavers, plaster, rainwear_asphalt, timber, weathered_paint and their normals: CC0, Poly Haven / ambientCG). The 19 `gen_L1..L4_*` files are covered by its "Generated textures (ours)" rule (seeded `gen_texture()`, base seed 20261127).
- No image or material in `ranwar-L5.blend` references `reference/`, `street-view` or Google imagery ([layout.json](review/layout.json) `H_reference_used` = []). Study photos were used only in the review panels, labelled "study only".
- The `.blend` image paths are absolute to the render node (`/root\motion\projects\_scratch\amg-layers-xeon32-s5\...\tex\*.jpg`) and are not packed, so this machine opens the file untextured (D8). The GLB embeds its images.

## Defects
Severity: S1 blocker, S2 major, S3 minor, S4 cosmetic.

| ID | Owner | Sev | Evidence | What's wrong | Expected (reference) | Suggested fix (not applied) |
|---|---|---|---|---|---|---|
| D1 | L2 (+driver export) | S2 | stats-L2/L5, ue-L5.json | 1.01M facade tris in 9 map-wide merged objects, no LOD; total 1.86M tris, draw proxy 3,655; Nanite-only fallback in Unreal | Godot Compatibility 720p Low p95 ≤ 33.3 ms on the Iris Xe; prototype ran 368–555 draws | Split L2 facades into per-block chunks with 2 LODs (or baked impostor for far rows) and re-measure |
| D2 | L4 | S3 | scale.json | Auto rickshaws 2.37 m long, 1.32 m wide | Bajaj RE ~2.63 L × 1.30 W × 1.70 H m; target 2.6–2.8 m | Scale the auto template to 2.65 m length |
| D3 | L4 | S3 | overlap.json; L4_pedestrian_0239 in L3_bench_3_0 (Blender −48.2, −112.3), L4_pedestrian_0377 in L3_bin_04_green (138.1, −9.1) | Pedestrians placed inside L3 props (69–70 tri-pairs) | Nothing intersects; L4 self-check should test L3 props | Add L3 prop bounds to the L4 spawn rejection test |
| D4 | L3 | S3 | overlap.json; L3_bench_3_1 at (−56.7, −169.8) | Bench intersects the St Andrew's church wall | Bench clear of the kit (sv02 approach) | Reject bench spots inside kit meshes, not only building footprints |
| D5 | L1 | S3 | layout.json `G_L1` | Markings z 0.050, carriageway 0.040, patches 0.045, manholes 0.047; footways also 0.050, coplanar with markings | No z-fight in Godot/Unreal depth at 100+ m | Use decals/polygon offset or ≥ 2 cm separation, and never coplanar with footways |
| D6 | L3 | S3 | [crop sv02](review/crop-L5-sv02-crown.jpg), [crop sv04](review/crop-L5-sv04-crown.jpg) | Detached leaf-card triangles float around faceted crowns and read as dark shards | Soft leafy silhouettes (sv02, sv04 photos) | Give cards an alpha leaf texture and keep them on the crown hull, or drop them |
| D7 | L5 | S3 | [panel-dusk](review/panel-dusk.jpg), LAYER info | Dusk: 32 pool lights for 243 lamps; lanes, Vaidya and St Andrew's unlit; strong blue cast | Every lit street readable at 19:00; warm sodium/LED pools; hazier horizon | Pool every lamp (or a baked/proxy light per lamp for the game port) and warm the horizon |
| D8 | driver (build_layers / common) | S3 | layout.json `H_images` | `.blend` images use absolute node paths and are unpacked; opens untextured here | A portable `.blend` | Pack images or make paths relative to the `.blend` before saving |
| D9 | L3 | S4 | layout.json `B_trees` | Crowns ~25% wider than `crown_r` (p50 1.22×, max 1.41×) | Crown matches scene.json spec | Scale crown templates to `crown_r` |
| D10 | L3 / L4 | S3 | [panel-layers-ranwar_core](review/panel-layers-ranwar_core.jpg), sv06 | Ranwar lanes and the Vaidya edge are bare: no pots, bikes, signs, wires, hedges; one pedestrian in the lane | Dense lane clutter and hedging in the references (sv06, study mosaic) | Add lane dressing in L3 and lane NPCs in L4 within the remaining budget |
| D11 | L2 | S4 | [crop sv01](review/crop-L5-sv01-autos.jpg) | Light-green triangular gable on the left hall building | Same dark green as the wall (sv01 photo) | Assign the wall material to the gable faces |
| D12 | L4 | S4 | [crop L5](review/crop-L5-sv01-autos.jpg) vs [crop photo](review/crop-photo-sv01-autos.jpg) | About 8 autos nose to tail along the St Peter's hall kerb | 2 autos at the kerb (sv01) | Cap parked autos per kerb segment |
| D13 | L2 | S4 | sv02, sv04, sv07 panels | No white jali lattice on the St Andrew's wall; Vaidya fence black, not rust-brown on a masonry plinth | sv02/sv04 jali; sv07 rust railing | Add a jali material on the wall cap; recolour the Vaidya iron |
| D14 | tooling | S4 | identity.json | test_L3 and test_L5_night ran before their scripts' last edit; stats-test_L4/L5/L5_night overwritten by local no-render runs | Test evidence matches its script hash | Re-run the isolated tests or delete them; record the script hash in stats |
| D15 | driver | S4 | dump-L5.json | Stale `matrix_world` on 1,276 hidden superseded objects in the saved file | Consistent matrices for exporters | `view_layer.update()` before save |
| D16 | L0 kit (inherited) | S3 | [panel-sv-sv02](review/panel-sv-sv02_st_andrews_gate.jpg) | St Andrew's gate has pylons but no arch or "SAINT ANDREW CHURCH" lintel | Arched white gate with lettering (sv02) | Add the arch to the gate kit (or an L2 kit swap) |

Inherited, not a layer defect: tree count and heights (514 trees, rain trees ~7 m), the missing large tree behind the St Peter's hall, OSM building heights in sv04. They need a data pass on `scene.json`.

## Questions for the human
1. Is the clear-blue day sky intended over the hazy grey of the photos (sv05)?
2. Should the canopy be densified in the greybox data, or by an extra L3 pass?
3. What draw-call target should L2 chunking aim for (prototype L5 ran 368–555)?

## Next settling check
1. On this machine (Iris Xe), import `out/ranwar-L5.glb` into Godot 4.7.2 Compatibility, capture the plan, aerial, sv01 and ranwar_core views at 1280×720 Low with vsync off, and record median/p95 ms, draw calls and working set (rendered desktop evidence; keep it apart from these Cycles stills).
2. After D1–D8 are fixed, re-run the stacked builds and then `layout.py`, `overlap.py` and `panels.py` from `review/`. The pass bar: max transform delta 0, top-down shift (0, 0), 0 BVH hits outside feet contacts, auto length 2.6–2.8 m, and every lamp lit at dusk.

## Re-review (stacked L5, after fixes)

Reviewed 28-11-2026 against `out/ranwar-L5.blend` / `.glb` / `stats-L5.json` (built 08:36–08:40) and `out/L5_night` (08:25). No layer code was changed. New evidence, all in `review/`:

| File | What |
|---|---|
| `access_audit.py` → `access-r2.json` | Every access point checked: owner visible, door on the facade, outward normal, rays for anything within 1.5 m in front, solid surface within 4 m, road in front; gate opening rays (5 × 3 per gate), wall beside, aprons; ring scan every 0.5 m along each enclosure (real openings classified gate / door / unregistered); St Peter's turf edges seen from outside |
| `closeups.py` → `closeup-*.png` | Workbench close-ups of the gates and enclosure walls named below |
| `layout_r2.py` → `layout-r2.json` | `layout.py` re-run on `dump-L5-r2.json` / `scale-r2.json` |
| `dump-L5-r2.json`, `dump-L5_night-r2.json`, `scale-r2.json`, `overlap-r2.json` | Fresh dumps of the new blends |

### Verdict: **PASS WITH DEFECTS**

12 of the 16 defects are fixed, 2 are partial and 2 are open (one of them is cleanup). Access is consistent: door kinds follow typology everywhere, and 446 of 449 visible buildings have a door. The gate layer still has errors where it meets the kits: two kit gates are walled shut, the St Andrew's church compound has no opening, and the St Peter's turf is closed by a solid 3 m wall that hides the L3 chain-link. These are S2/S3 and block the walkable playtest of those three sites, but nothing is S1. Godot performance is still unmeasured, and the draw-call proxy went up (4,100).

### D1–D16 status

| ID | Status | Evidence |
|---|---|---|
| D1 | PARTIAL | L2 facades now 232 objects in 32 tiles of 100 m (max 82k / median 32.5k tris per tile) plus 32 LOD1 cards (56k tris, switch at 120 m, `hide_render`). The draw proxy rose 3,655 → 4,100, the LOD1 switch has to be rebuilt as `visibility_range` on Godot import, and no Godot measurement exists yet (see D24) |
| D2 | FIXED | `scale-r2.json`: 36 autos all 2.65 × 1.32 × 1.80 m |
| D3 | FIXED | `overlap-r2.json`: 3 BVH hits, all feet on kit paving / pitch strip (`L4_pedestrian_0189`, `L4_cricketer_0190/0191`); `layout-r2.json` E: 0 L4 × L3 clips |
| D4 | FIXED | No L3 bench or prop in the overlap hits |
| D5 | FIXED | L1 `decal_check`: markings 0.03 m above the carriageway, 0 faces within 2 cm; `layout-r2` G_L1 markings 0.07–0.12, carriageway 0.04, footways 0.05. Residual risk: markings, patches and manholes all start at z 0.07, so a marking crossing a patch may z-fight at range (L1 reports 0 samples under 2 cm, not seen in renders) |
| D6 | FIXED | Textured crowns, no floating shards in [sv02](out/L5/render-sv02_st_andrews_gate.png), [sv07](out/L5/render-sv07_vaidya_fence_gate.png), [ranwar_core](out/L5/render-ranwar_core.png) |
| D7 | FIXED | `stats-L5_night.json`: 249/249 lamp pools, 3,500 K, 66 W, warm pools on Hill Road ([night st_peters_hill_road](out/L5_night/render-st_peters_hill_road.png)). Some areas are still dark because no lamp exists there (ranwar_core foreground, Vaidya ground): see D27 |
| D8 | FIXED | `layout-r2` H_images: 35/35 images packed |
| D9 | FIXED | Crown half-extent / `crown_r` = 1.00 for all 518 trees (p05–max) |
| D10 | PARTIAL | L3 lane props: pots 28, drums 11, clotheslines 9, garlands 11. ranwar_core now shows a clothesline and a three-wheeler. Still no parked bikes, signs or overhead wires, few lane NPCs, and 12 pots/drums sit on the carriageway (D25) |
| D11 | FIXED | `hall_gable_faces` 2. The Workbench (material colour) [close-up](review/closeup-stpeters_turf_edge_low.png) shows the gable the same dark green as the wall; the lighter triangle in sv01 is sun on the gable, not a material |
| D12 | FIXED | 3 autos at the St Peter's stand; [sv01](out/L5/render-sv01_st_peters.png) shows 2 autos and a scooter |
| D13 | FIXED | 26 jali panels on the St Andrew's wall (sv02); the Vaidya railing is rust (sv07) |
| D14 | OPEN (cleanup) | `ranwar-L5_night.blend` (08:25) and its renders predate `site_st_peters.json` (08:27). `test_L1` (08:03, `L1_ground.py` 08:04) and `test_L3` (08:20, `L3_props.py` 08:22) predate their scripts. `ranwar-L1..L4.blend` and `stats-L1..L4.json` are from 00:12–00:30, before every fix. There are 6 `.blend1` files in `out/`. Re-run the night build, then delete or re-run the stale tests and per-layer files |
| D15 | OPEN | All 1,278 hidden superseded objects have `superseded_by`, but 1,276 still carry an identity `matrix_world` in the saved file (e.g. `tree_000_trunk`: location (198.6, 150, 0), matrix_world identity). Fix as before: `view_layer.update()` before saving, or delete superseded objects in the export copy |
| D16 | FIXED | `L2_st_andrews_gate` arch present ([sv02](out/L5/render-sv02_st_andrews_gate.png)) |

### Access audit (`review/access-r2.json`)

596 access points: 566 doors and 30 gates (27 L2 instances + 3 kit gates).

| Check | Result |
|---|---|
| Visible buildings with a door | 446 / 449. Without a door: Marry Grotto shrine (by rule), ways 255362193 (T2, −52.1, −520.9) and 255362205 (T3, −74.5, −515.8), which are nested inside way 255362022 |
| Doors per building | 1 door 331, 2 doors 113, 3 doors 2. Roles: main 449, side 94, second 23 |
| Door kind vs typology | 0 violations. T1/T3/T7/T8/T10 building_door; T2 shop_stair 80 + building 85; T4 society 147 + shop_stair 82; T5 shop_stair 5 + society 7; T6 shop_stair 28 + building 4; T9/kits landmark. Widths constant per kind (1.0 / 1.1 / 1.8 / landmark 2.0–5.2 m) |
| Door geometry | Owner hidden 0, normal wrong 0, front point inside another building 0. Door mesh found by the probe ray on 563 facades + 2 kits; 1 door has a tree in the way (see below). 1 door more than 0.3 m off its edge: St Peter's kit landmark door (38.28, −384.46), 0.36 m |
| Doors blocked within 1.5 m | **13**: lamp 4, building 4, wall 2, tree 1, person 1, kit 1 (list under D22) |
| Doors facing a solid surface | **4 within 2 m**, 63 at 2–4 m (28 buildings, 28 facades, 4 walls, 3 kits): mostly narrow side passages |
| Road or path in front | ≤ 5 m 357, ≤ 15 m 111, ≤ 30 m 26, > 30 m 14, **none within 60 m: 58** (53 main doors, 34 of them T2) |
| Enclosures with a wall or fence | 30 scanned. **Saint Andrew's church compound (OSM 192598442): 100% walled, 0 openings, no gate** (D18). All others have at least one gate in a real opening, except open sites that need none (Marry Grotto, places of worship 1225441925 / 1421889446, St Joseph's Convent International, entered by doors or a host gate) |
| Gates whose opening is walled | **2**: St Peter's frontage church gate (12.24, −410.34), all 15 rays hit `L2_gate_walls` 2.95–3.05 m behind it; Vaidya playground kit gate (307.07, −451.13), all 15 rays hit a wall 2.39 m away (D17) |
| Gate aprons blocked | St Andrew's arch: `L3_tree_408_peepal` 0.38 m in front, its trunk in the middle of the opening (D19). St Peter's frontage: its own kit trim (fine) |
| Gates with a wall on only one side | 13: ends of runs and corners, the St Peter's kit gate (trees beside it), and 2 free-standing `garden_gate`s (by design) |
| Unregistered openings in walls | Holy Family 3 (10 / 5.5 / 4.5 m), Mumbai Educational Trust 1 (3 m), St Joseph's Convent 1 (6.5 m), St Joseph's Chapel 1 (5 m), St Andrew's cemetery 1 (1 m), Vaidya playground 11 (1.5–12.5 m, all on the edge shared with the garden), Vaidya garden 12 (28% walled). St Stanislaus has a **73 m stretch along Hill Road with no wall** around (19.2, −286.4) ([close-up](review/closeup-st_stanislaus_gap.png)) (D21) |
| Ring-scan false negative | The parking ring (pitch 511074894) scanned 0 openings, but the [close-up](review/closeup-stpeters_parking_gate.png) shows the service gate (23.96, −410.53) open with leaves in place. Not a defect |

### St Peter's playground vs the user satellite

Compared [satellite](../../reference/user/st-peters-playground-satellite.png) with [aerial](out/L5/render-st_peters_aerial.png), [top-down](out/L5/render-top_down.png), [sv01](out/L5/render-sv01_st_peters.png) and the close-ups.

| Feature | Satellite | Model (L5) | Match |
|---|---|---|---|
| Turf | Green hockey turf with D-circles at both ends, long axis near N–S, St Peters Rd along its east edge | Synturf 56 × 77 m, long axis 6.5° E of N, 110 hockey lines, St Peters Rd east | Yes |
| Turf placement | Tree band and parking between the turf and the church, school dirt ground to the west | Same order; the hall wing reaches 6 m into the turf's north end (known, `site_st_peters.json`) | Partial |
| Goals | Not resolvable | 2 hockey goals, N and S ends | Plausible |
| Floodlights | Not resolvable | 6 masts (seen behind the hall in sv01); not lit at dusk (D27) | Unverified |
| Turf boundary | Thin see-through fence line | Solid 3 m green panel wall (`L2_gate_walls`) 0.02–0.31 m outside the L3 chain-link; seen from outside, the wall is hit first on 11 of 12 edge samples (the 12th is the gate) | **No: the known issue is confirmed** (D20) |
| Parking | Open lot with bay lines between the graveyard and the turf | Walled lot, 7 bay lines, 3 cars, service gate open; it runs about 10 m further west in the image (known) | Partial |
| Basketball court | South edge, below the school block | Court lines (175) and 2 hoops south of the school wing | Yes |
| Cemetery | Between church and parking, next to Hill Rd | 56 L1 plots, 50/56 L3 headstones, about 5 m off OSM (known) | Yes (6 headstones missing) |
| West-edge trees | Row along the turf's west edge, band to the north | 7 L3 site trees on the west edge | Yes |
| School ground | Brown dirt ground west of the turf | Dirt maidan present ([overview](out/L5/render-oblique_overview.png)) | Yes |
| Gates | Not resolvable | Turf `playground_gate_17` on the west edge (opening clear); parking service gate open; Hill Road church frontage kit gate walled shut 3 m behind ([close-up](review/closeup-stpeters_frontage_gate.png)) | Partial (D17) |

### Budgets (`stats-L5.json`)

| Layer | Triangles (budget) | Materials (budget) | Draw proxy (budget) | Status |
|---|---|---|---|---|
| L1 | 5,564 (300k) | 15 new (15) | +10 | OK, materials at the limit |
| L2 facades | 1,020,474 + 56k LOD1 hidden | 32 new | +236 (400) | OK |
| L2 gates | 11,052 (80k) | 3 (8) | +89 (150) | OK |
| L2 total | ~1.03M (1.2M) | 35 (40) | +325 (400 + 150) | OK |
| L3 | 660,587 (1.0M); trees 553,903 | +17 in scene, 20 listed (20) | +1,085 (1,500) | OK, materials at the limit |
| L4 | 101,376 (400k) | +2 (16) | +431 (1,200) | OK |
| L5 | 0 | 0 | 0 | OK; 249 pool lights at dusk |
| **Scene** | **1,925,148** | **72** | **4,100** | Every layer is in budget, but the total is a risk |

**Godot risk: high.** The proxy of 4,100 is 7–11 times the 368–555 draws the prototype measured on the Iris Xe. It is the L0 base of 2,249 plus the layer deltas: L3 +1,085 net (518 trees and 243 lamps as separate multi-material instances replace the greybox ones), L4 +431 (one draw per vehicle or person) and L2 +325. Godot Compatibility does not batch these, and 249 dynamic omni lights at dusk exceed its per-object light limits. See D24.

### Visual review

Day (16:30): no black or missing textures, no floating objects, no z-fighting seen. The lanes read well ([ranwar_core](out/L5/render-ranwar_core.png)), and the St Andrew's arch and jali read ([sv02](out/L5/render-sv02_st_andrews_gate.png)).
- Problems: the peepal trunk stands in the middle of the St Andrew's arch (sv02). The St Peter's frontage portico has a wall slab behind it ([close-up](review/closeup-stpeters_frontage_gate.png)). The turf edge is a solid green wall ([close-up](review/closeup-stpeters_turf_edge_low.png)).
- Notes: traffic-signal backs read as black boards (sv01). The two wicket openings beside the St Andrew's arch read as black slabs (sv02); check whether these are closed dark-iron leaves or missing geometry. The ground plane ends in a white void at the map edge ([st_andrews_aerial](out/L5/render-st_andrews_aerial.png), inherited).

Dusk (19:00): warm lamp pools, AgX, no blown highlights. The ranwar_core foreground ([night](out/L5_night/render-ranwar_core.png)) and the Vaidya ground ([night sv05](out/L5_night/render-sv05_vaidya_ground.png)) are near black because no lamp stands there. The St Peter's floodlights are not lit. The night renders predate the last site edit (D14).

### New defects

| ID | Owner | Sev | Evidence | What's wrong | Suggested fix (not applied) |
|---|---|---|---|---|---|
| D17 | L2_gates | S2 | `access-r2.json` `gates_opening_blocked`; [close-up](review/closeup-stpeters_frontage_gate.png) | Two kit gates are walled shut by walls that L2 rebuilt: the St Peter's Hill Road frontage gate (12.24, −410.34), with the St Stanislaus wall 3 m behind it, and the Vaidya playground kit gate (307.07, −451.13), with a wall 2.4 m away | Feed kit access points (`src: kit`) into the L2 opening cutter, and never rebuild a wall run across a kit gate's 4 m apron |
| D18 | L2_gates (+ kit) | S2 | Ring 192598442: 100% walled, 0 openings; landmark door (−55.83, 126.96) faces an `L2_gate_walls` wall 1.94 m away | The Saint Andrew's church compound cannot be entered: the arch opens into the cemetery ring, and the shared wall has no gap | Cut a gate in the church/cemetery shared wall facing the arch, or merge the two rings into one enclosure (user decision 3) |
| D19 | L3 | S3 | `L3_tree_408_peepal` 0.38 m in front of the arch; sv02 | A tree trunk stands in the main St Andrew's gate opening; L3 kept 16 trees near access points | Apply the 1.5 m gate/door keep-out to trees, or move the tree 3 m to the side (user decision 4) |
| D20 | L2_gates + L3 | S3 | `turf_edges`: wall hit first 11/12; [close-up](review/closeup-stpeters_turf_edge_low.png) | St Peter's turf: a solid 3 m L2 wall hides the L3 chain-link; the satellite shows a see-through fence | Add the turf ring to L2 `open_rings` (no solid wall) and let L3's chain-link plus a green net own the edge, or have L3 supersede that wall segment |
| D21 | L2_gates | S3 | Ring scan gaps; [close-up](review/closeup-st_stanislaus_gap.png) | Unregistered openings: St Stanislaus has 73 m of Hill Road frontage with no wall (19.2, −286.4); Holy Family 3 gaps (10 / 5.5 / 4.5 m); MET 3 m; St Joseph's Convent 6.5 m; St Joseph's Chapel 5 m; 11 gaps on the Vaidya playground/garden edge | Close each gap or register it as a gate with a kind; rebuild the St Stanislaus Hill Road wall unless the frontage is really open (decision 9) |
| D22 | L3 (lamps, trees), L2_facades, L4 | S3 | `access-r2.json` doors | 13 doors blocked within 1.5 m. Lamps: `L3_lamp_097` 0.94 m in front of the 357472071 shop door (256.98, −70.75); `L3_lamp_207` 0.66 m in front of the 360448444 society door (94.25, 52.59); `L3_lamp_036` 1.01 m from 545621118 (−3.0, −395.13); `L3_lamp_145` 1.36 m from 255363739 (−46.46, −196.05). Tree: `L3_tree_245_badam` 0.28 m in front of the 356446067 side door (16.75, −536.11). Walls: 255362025 second door (100.16, −346.0) and 1236536844 side door (289.53, −324.25), with `L2_gate_walls` 1.3 m away. Buildings 1.2–1.5 m in front: 792086691, 792086722, 913464156, 1019698313. Others: shrine kit in front of 792086722 (80.5, −129.34); `L4_pedestrian_0224` in front of 792086713. Facing a wall within 2 m: 255362025 main (95.51, −352.25), 913464174 (283.5, −328.97), St Andrew's church door | L3: test lamp/tree spots against the door aprons (1.5 m × door width + 1 m). L2_facades: skip edges with another building or wall within 2 m. L2_gates: keep walls 2 m clear of doors. L4: keep spawns out of door aprons |
| D23 | L2_facades (+ L1 paths) | S3 | `door_road_gap_hist` | 58 doors (53 main, 34 on T2) have no road or footway within 60 m in front; another 14 are more than 30 m away. These are backs of blocks or inner plots | Choose the main door edge by its distance to the nearest road, not only by street-frontage length, or add L1 courtyard paths to the doors that remain |
| D24 | driver (export) + L3 + L5 | S2 | Draw proxy 4,100; 249 pool lights | Too many draw calls and lights for Godot Compatibility on the Iris Xe (the prototype ran 368–555) | Make sure the 1,278 hidden superseded objects never reach the GLB; export L3 trees and lamps as MultiMesh per species; merge L4 parked vehicles per tile; port dusk lamps as an emissive texture plus a few real lights near the camera. Then measure in Godot (earlier next-check step 1) |
| D25 | L3 | S4 | `layout-r2` F | 12 pots/drums sit on the carriageway (`L3_pots_000`, `L3_drums_001`, …); 9 clotheslines are not over a footprint (they span lanes, which may be intended) | Snap lane props to the footway/plinth edge |
| D26 | L4 | S4 | `layout-r2` D | 57 pedestrians stand on the carriageway; 45 L4 objects sit inside kit bounding boxes (St Peter's frontage, traffic signal), with no real intersection in the BVH test | Fine for a living street; cap carriageway walkers per segment if playtests find it cluttered |
| D27 | L5 (night) | S3 | [night ranwar_core](out/L5_night/render-ranwar_core.png), [night sv05](out/L5_night/render-sv05_vaidya_ground.png) | The 6 turf floodlights are unlit at 19:00; the Vaidya ground and the ranwar_core foreground are near black | Light the turf masts in the night preset; add lane bracket lamps in L3 at ranwar_core, or a moon/sky fill |
| D28 | L2 (kit) / data | S4 | `doors_off_edge`; `buildings_without_door` | The St Peter's kit door is 0.36 m off its edge; 2 nested buildings (inside way 255362022) have no door | Snap the kit door to the kit footprint; give nested buildings a courtyard door or document them as annexes |

### Decisions needed from the user

1. **Side doors:** keep the 94 side doors (`SIDE_GAP` 5 m)? 86 of them are within 5 m of a road, so they read well, but they make 94 buildings two-door. The alternative is side doors only on corner plots or T2/T4 shops.
2. **St Peter's turf edge:** replace the L2 3 m solid wall with L3 chain-link and a green net, as in the satellite (D20)?
3. **St Andrew's:** should the church and cemetery be one compound behind the arch, or should the church compound get its own gate (D18)?
4. **Trees at entrances:** are the 16 real trees kept near access points (including the peepal in the arch) true to the site, or should L3 move them (D19)?
5. **Far gates:** accept gates up to 42 m from a road (Peace Heaven, `school_gate_13`, `playground_gate_18`), or have L1 add footpaths?
6. **Open gardens:** are the 2 free-standing garden gates and the Vaidya garden at 28% walled acceptable as an open garden?
7. **Draw-call target** for Godot (earlier question 3), now that the proxy is 4,100: measure first, or cap it now (for example ≤ 1,500)?
8. **Night:** should the St Peter's floodlights and the Vaidya ground be lit at 19:00 (D27)?
9. **St Stanislaus:** is the 73 m Hill Road frontage open in reality, or walled (D21)?

### Next settling check (re-review)

Fix D17, D18, D20 and D24, re-run the day and night stacked builds, then from `review/` run `access_audit.py` (target: 0 gates walled shut, 0 walled enclosures without an opening, blocked doors ≤ 3), `layout_r2.py`, `overlap.py` and `closeups.py`, and measure the GLB in Godot on the Iris Xe.

### Gate fixes after re-review (D17-D21)

Code changes are in `L2_gates.py`, `L3_props.py` and `review/access_audit.py`. The seed is unchanged (20261127) and no greybox geometry was moved or deleted: edited kit objects are superseded by `L2_kit_*` copies.

- **D17 (kit gates walled shut).**
  - Every kit gate now feeds the wall cutter, and no rebuilt wall run may cross a kit gate's 4 m apron on either side. The cuts: St Peter's frontage 4.5 m, St Andrew's 0.59 m, Vaidya 4.72 m.
  - The Vaidya kit modelled its gate as a closed 3.8 m iron leaf. The leaf island is dropped from a superseded copy (`L2_kit_vaidya_ground_iron`), and two leaves swung open replace it (`L2_gate_kit_vaidya_ground_leaves`). The hedge bed is cut across the apron.
  - `kit_gates_wall_within_6m` = 0.
- **D18 (St Andrew's).**
  - A church_gate with `internal=true` is cut into the church/cemetery wall on the line from the arch to the door, at (-55.85, 124.89).
  - The landmark door at (-55.83, 126.96) no longer faces a wall within 4 m.
- **D19 (tree in an apron).**
  - L3 tests trees against the gate aprons: gate width + 1 m, 3 m deep on each side.
  - `L3_tree_408_peepal` moved 2.3 m along the wall, from (-55.5, 88.3) to (-57.79, 88.54). The move is recorded in `moved_from_access` and in `orig_xy`.
- **D20 (St Peter's turf).**
  - Wall pieces on the turf fence lines are a 0.6 m plinth (9 pieces). The 434.6 m total includes overlapping runs on the same line.
  - From outside, every turf edge first hits `L3_site_fence_*`, and edge 3 first hits the turf gate.
- **D21 (unregistered openings).**
  - `registered()` now requires an access point inside the gap (within w/2 + 1.5 m), not just near it. Gaps inside a kit gate's apron count as that gate's approach.
  - Registered: Holy Family campus gates of 7.0 m (a road entrance next to the 3 m service gate), 4.5 m and 5.0 m, all with models; and an MET school_gate of 3 m, no model, because it has no wall end on either side.
  - Vaidya: the shared playground/garden edge is the kit's continuous bar railing, and the old "11 gaps" were rays slipping between 0.025 m bars. One garden_gate was cut in the railing bay nearest the middle of the edge, at (273.17, -444.39), 2.84 m wide. Its rails, bars and plinth were removed and the bed was cut.
  - Left: MET 2 m (closing it would cross a road), and the St Stanislaus 73 m frontage (user decision).
- **Audit patches** (noted in the header):
  - internal gates are probed 2.5 m + clearance inward;
  - new `wall_within_6m` and `gates_wall_within_6m`;
  - ring-scan samples inside a visible footprint count as building;
  - lateral and fan rays (0.02 m) make bar railings read as closed;
  - flat surfacing below 0.1 m does not block an apron.

| Audit (`review/access-r2.json`) | Before | After |
|---|---|---|
| Gates | 30 | 36 |
| Gates with blocked opening (walled shut) | 2 | 0 |
| Walled enclosures without an open gate | 1 (St Andrew's) | 0 |
| Gate aprons blocked | 3 (incl. peepal) | 0 |
| Doors facing solid within 2 m | 4 | 3 |
| Doors blocked | 13 | 13 |
| Kit gates with a wall within 6 m | (not measured) | 0 |

The 36 gates by kind:

| Kind | Before | After |
|---|---|---|
| church_gate | 2 | 3 (2 kit + 1 internal) |
| playground_gate | 9 | 9 (1 kit) |
| school_gate | 4 | 5 (1 no model) |
| service_gate | 7 | 7 |
| campus_gate | 2 | 5 |
| cemetery_gate | 2 | 2 |
| society_gate | 2 | 2 |
| garden_gate | 2 | 3 (1 no model) |

stats-L5 (xeon32): 1,926,836 triangles, 72 materials, draw-call proxy 4,116, GLB 92.1 MB. The budgets hold:

| Layer delta | Triangles | Materials | Draws |
|---|---|---|---|
| L2 gates | +12,740 (14,956 in L2_Gates) | 3 | +105 |
| L3 | 660,587 | 17 | 1,085 |

Renders: [sv02](out/L5/render-sv02_st_andrews_gate.png), [St Peter's aerial](out/L5/render-st_peters_aerial.png), [sv07](out/L5/render-sv07_vaidya_fence_gate.png).

**Remaining:**
- The St Stanislaus 73 m frontage needs a user decision.
- St Peter's Church ring (511064344) still shows ring-scan gaps. That ring is nested in the campus and skipped on purpose.
- St Joseph's Chapel shows a 4.5 m gap, but its ring has no wall (wall_cover 0.0). The gap is the space between Rahat Manzil and building 1225441923, and its free-standing garden_gate on Bazar Road is clear.
- The Vaidya garden's 3 m grass tip at (233.9, -432.2) belongs to an unwalled park with a 130 m open frontage.
- Five gates have a wall within 6 m: the MET gap gate faces a wall 2.8 m out (a service lane), and four older gates have parallel walls 4.7 to 5.9 m out.
- Three landmark doors face walls within 2 m, at (-21.66, -484.91), (95.51, -352.25) and (100.16, -346.0).

#### Verification against the final day and dusk outputs

On 28 November 2026, the [fresh day audit](review/access-L5.json) confirmed 602 registered access points, zero walled-shut gates, zero walled enclosures without an open gate and zero blocked gate aprons. St Andrew's internal gate cleared all 15 gate rays. The enclosure ring scan still classifies the perimeter as wall. Confirm walkable passage during the engine playtest. D22 still has 13 blocked doors and three landmark doors facing a wall within 2 m.

The [layout identity check](review/layout-L5-identity.json) found no missing original greybox objects and zero local-transform or geometry-checksum changes across 1,814 objects. The 13-camera [dusk refresh](out/stats-L5_night.json) matched the day geometry counts. The St Peter's frontage, St Andrew's arch and Vaidya gates were reviewed in the refreshed renders. The Ranwar core foreground and playing surfaces remain dark in the dusk preset (D27).

The [Iris Xe Godot benchmark](review/godot-l5/GODOT_L5.md) passed the 2 GB working-set threshold at 706.2 MiB and exceeded the 33.3 ms p95 frame-time threshold in three of four views. D24 remains open at S2. The review verdict remains **PASS WITH DEFECTS** for the preview.

The [Unreal 5.8.4 scratch import](out/ue-L5.json) saved the refreshed scene with 915 Nanite-enabled static meshes and 2,478 static-mesh actors. The [log](out/ue-L5-retry.log) records zero errors and 33 warnings. Check the facade LOD naming and tangent diagnostics during the rendered Unreal acceptance pass.
