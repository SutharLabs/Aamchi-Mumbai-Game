# Recreating an area of the map, layer by layer, with agents

This is the process that produced the Ranwar and Hill Road district, from the first OSM fetch to a reviewed, lit 3D model imported into Unreal. It is written so a Codex (GPT) session, or any other agent, can repeat it on another part of Bandra. Prompts to paste are in [area-recreation/PROMPTS.md](area-recreation/PROMPTS.md). The worked example is [evidence/hill-road/](evidence/hill-road/); its layer record is [LAYERS.md](evidence/hill-road/greybox-map/layers/LAYERS.md) and its review [LAYER_REVIEW.md](evidence/hill-road/greybox-map/layers/LAYER_REVIEW.md).

Read [AGENTS.md](../../AGENTS.md) first. Two of its rules matter here:
- This is **evidence work**, not game source. Everything goes in `docs/workflows/`, which `.git/info/exclude` hides from Git, so `git status --porcelain` must show the same number of lines before and after. Note that count when you start; it was 150 for Hill Road.
- Until the [greybox lock](GREYBOX_LOCK.md) is signed, use the layers as **non-destructive previews** on top of the greybox. Promotion into `prototype/` or `unreal/` is a separate, human-approved task. Record the candidate and installed build evidence separately, as in the [Ranwar playable replacement handoff](HANDOFF_CODEX.md#playable-replacement-28-november-2026).

## The method in one picture

```
 0 brief ─► 1 references ─► 2 stitched map ─► 3 typology ─► 4 greybox L0 ─► 5 landmark kits + Street View match
                                                                                   │
            9 review ◄─ 8 Unreal/Godot import ◄─ 7 access (doors, gates) ◄─ 6 layers L1 ground ─► L2 facades ─► L3 props ─► L4 life ─► L5 light
```

The two approaches from the research are combined:
- **Greybox first** (stages 0–5): layout, scale and sight lines are fixed in grey against references before any colour is added.
- **Layer by layer** (stage 6): each layer is a separate script, owned by one agent, stacked on the frozen greybox. A layer may swap materials on greybox objects, or hide one it replaces, but it never moves or deletes greybox geometry. A layer can therefore be rebuilt or dropped without touching the others, and the review can prove the layout never moved.

## Shared ground rules (all stages)

| Rule | Detail |
|---|---|
| World frame | One frame for the whole game; never change it for a new area. Origin is Waroda Rd node A, lon 72.8260536, lat 19.0546940. Local metres: e = (lon − 72.8260536)·105220, n = (lat − 19.0546940)·111320. Game axes: x = a·e − b·n, z = −(b·e + a·n), with a = 0.11401 and b = 0.99347 (north ≈ −x). Inverse: e = a·x − b·z, n = −b·x − a·z. Blender: `V(x, z, y)` = (x, −z, y). Headings use the Godot convention: 0 faces −Z, 90 faces −X. |
| Determinism | Seed 20261127 everywhere (`rng(tag)` in the layers). No `Date.now`-style inputs, no network inside builds, no cloud generators. |
| Licences | OSM data is ODbL: credit it and keep the date. Google Maps, Street View and MapaPlan images are study-only: look at them and measure from them, but never trace, texture or ship them; store them under `reference/study-maps`, `reference/street-view` and `reference/user`. Commons photos keep their per-file licence (CC BY-SA is study-only here). Textures are CC0 copies (`layers/tex/SOURCES.md`) or seeded generated maps. New third-party assets need a row in `docs/THIRD_PARTY.md` before they can enter the game. |
| Python | `uv run --no-project --with <pkgs> python -X utf8 <script>` from the area folder. Windows PowerShell 5 garbles UTF-8, so do file I/O in Python. |
| Blender | `$blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"`, then `& $blender -b --factory-startup --python <script> -- <args>` |
| Remote nodes | Heavy Cycles renders run on the VPN nodes epyc24 (24 vCPU) and xeon32 (32 vCPU) through MotionGraphics `scripts\remote.ps1`, wrapped by `layers\remote_layer.ps1`. Start a job detached, then poll it; never block on a render. If the nodes are down, run the same command locally. |
| Verify by looking | Every stage ends with renders or sheets that someone has opened and compared with the references. A script printing OK is necessary, but it is not enough. |

## Stage 0: brief and scaffold

Check the [Mumbai development map](city-map/CITY_MAP.md) for the area's current status. When an area is selected, record its footprint and status in the city registry as part of the brief.

1. Pick the area and write down its bounds (a lat/lon box), 2–4 survey anchors (bus stops, road junctions, a landmark corner), the landmarks to model and any photos the user supplies. Mark the connected public walking and driving routes, pedestrian-only links, private/service access, playable boundary and scenery beyond it. The city development map records planning status. The district map and minimap use the active area boundary, eligible routes and current player or objective positions.
2. Scaffold the folder. This copies the pipeline code, keeps the frame, rewrites paths and remote staging names, and writes `AREA.md` with the stage gates:
   ```powershell
   python docs\workflows\area-recreation\tools\new_area.py --area <slug>
   ```
3. Update the area constants in the copied scripts:
   - the OSM file path in `map\georef.py` and `map\osm_detailed_map.py`;
   - `EMIN, EMAX, NMIN, NMAX` in `map\stitch_mosaic.py` and the extents in `map\osm_detailed_map.py`;
   - the screenshot list in `map\georef.py`;
   - the district cameras in `greybox-map\build_greybox.py`;
   - the anchor points in `tools\commons_geo.py`.

   Area-specific code is copied only as `*_example_hill_road.py` for reference. Write fresh `kits.py` and `L*_*.py` files for the new area; the generic parts can be copied from the examples.

## Stage 1: references (agent: amg-reference-scout)

| Step | Command / output |
|---|---|
| Fresh OSM extract with a margin of about 150 m around the bounds | Overpass `(way;node;relation)` query for the bbox, saved as `osm/<area>-wide.osm`. Record `osm_base` (its date); it may be older than the game's snapshot in `assets/maps/reference/`. |
| Commons photos near the anchors | `tools/commons_geo.py` (geosearch, 400 m around each anchor) → candidate list; `tools/fetch_refs.py <out>` downloads the chosen files with licence metadata → `reference/manifest.json` and `contact.jpg` |
| Plan render of the OSM | `tools/osm_plan.py` (set `OSM`, `OUT`, and the centre `CX, CZ`) → `reference/osm-plan.png` |
| Street View and user photos | Saved as study-only files under `reference/street-view/svNN_*.png` and `reference/user/` |

**Gate:** the OSM extract is dated, every photo has a licence and use class (study, typology or shippable), and the anchors are listed.

## Stage 2: stitched top-down map and corrections

Google Maps screenshots (the user takes them at a fixed zoom with the scale bar visible) are georeferenced onto the OSM raster, so they can be compared, but never traced.

```powershell
uv run --no-project --with opencv-python-headless --with numpy python -X utf8 map\georef.py           # matchTemplate on road masks, 0.3-1.2 m/px
uv run --no-project --with opencv-python-headless --with numpy python -X utf8 map\georef_chain.py     # SIFT+RANSAC chain for screens that fail (≥40 inliers, ratio ≥0.3)
uv run --no-project --with opencv-python-headless --with numpy python -X utf8 map\stitch_mosaic.py     # reference/study-maps/google-mosaic*.jpg (0.5 m/px)
uv run --no-project --with matplotlib --with numpy python -X utf8 map\osm_detailed_map.py             # licence-clean detailed maps (ODbL credit on image)
uv run --no-project --with opencv-python-headless --with numpy python -X utf8 map\compare_reference.py # mosaic vs game reference → CORRECTIONS.md inputs
uv run --no-project --with opencv-python-headless --with numpy --with matplotlib python -X utf8 map\street_network.py  # map/street-network.json (widths)
```

**Gate:**
- Every screenshot fits with an RMS under about 2 m.
- The OSM overlay has been viewed.
- `map/CORRECTIONS.md` lists each difference between the game's current reference and the mosaic (road widths, carriageways, missing buildings, offsets) and states which source wins.

For sites with a bend, setback or gate, register the aerial and street views together in the shared world frame. Identify stable controls such as a junction, roof corner, curb tangent and gate pier. Use the aerial or dated mapped footprints to check the plan and street views from at least two bearings to check façade alignment, threshold levels and depth. Record each anchor's reference ID, source date and game coordinates. Keep the source point and any authored offset together. Record features obscured by trees or shadow as estimates where the evidence leaves the alignment or depth uncertain. [Hill Road correction plan](evidence/hill-road/map/CORRECTIONS.md) · [Carmel alignment review](evidence/hill-road/greybox-map/layers/GAME_AREA_BUILD.md#carmel-gate-no-1-alignment-check-1-december-2026)

## Stage 3: typology (what stands where)

`typology\typology.py` classifies every OSM footprint into a building type (T1 cottage to T10; see [TYPOLOGY.md](evidence/hill-road/typology/TYPOLOGY.md)) with a height estimate. It also records open spaces and landmarks, with kind, ground and facing, and tree positions read from the study screenshots, which are used only as density guidance. Then **view** `typology-over-imagery.jpg` and `type-samples.jpg`, and correct the types by hand where the photos disagree.

**Gate:** every footprint has a type and a height, every open space has a kind (garden, play area, pitch, campus, cemetery, forecourt), and the landmarks have their facing direction.

## Stage 4: greybox L0

```powershell
uv run --no-project --with shapely python -X utf8 greybox-map\prep_greybox.py          # scene.json + street-lights.json
uv run --no-project --with opencv-python-headless --with numpy --with shapely python -X utf8 greybox-map\grass.py   # grass.json
& $blender -b --factory-startup --python greybox-map\build_greybox.py -- [--no-render] [--only=top_down,...]
uv run --no-project --with pillow python -X utf8 greybox-map\annotate.py               # labelled top-down
uv run --no-project --with shapely python -X utf8 greybox-map\validate.py              # SCENE_OK
& $blender -b --factory-startup --python greybox-map\validate.py -- --glb               # GLB_OK
```

Outputs: `ranwar-greybox.blend` and `.glb` (glTF Y-up, metres, game x/z, with `osm_way`, `type`, `height_m` and `in_game` extras), plus renders.

**Gate:** SCENE_OK and GLB_OK, the annotated top-down overlays the OSM plan, and the street-level renders read correctly for scale.

## Stage 5: landmark kits from Street View

For each landmark the user cares about, `kits.py` builds a primitive kit (box, roof, cylinder, arch, fence run) inside the landmark's OSM footprint. A kit may replace a building, drop extras, clear walls or clear trees. For each Street View photo it also defines a **match camera**.

1. **Solve the camera pose:**
   - **Heading:** read the compass widget. The red needle points north on screen, so heading = 360 − (the needle's clockwise angle from up).
   - **Eye:** the minimap pin projected into the game frame, at a height of 1.8 m.
   - **Field of view:** check it with two features at known bearings: xn = tan(relative angle) / tan(hfov / 2).
   - Several photos taken from one pano share the same eye.
2. Model each element where the photo puts it: gate recess, arch rise, tower drum, fence line, kiosk, lamp.
3. Render the sv cameras and run `sv_compare.py`, which stacks each photo over its render on the same grid. Iterate until the silhouettes and positions line up.

For a close site, keep a plan view, a front-on view and an oblique view along the approach. Record each camera's position, heading, pitch, field of view and output aspect ratio. Specify horizontal or vertical FOV when transferring the camera between engines. Check the curb, parapet and at least one neighboring landmark in the same frame before adjusting the feature. Repeat the matched gameplay capture from the same pose, preset and clock time after each revision. [Bandra comparison camera record](evidence/hill-road/greybox-map/layers/GAME_AREA_BUILD.md#matched-native-capture-positions)

**Gate:** the sv-compare sheets are accepted. Write the notes in `reference/street-view/STREET_VIEW_NOTES.md`.

## Stage 6: layers L1–L5 (one agent per layer)

Framework files live in `greybox-map/layers/`:
- `common.py`: rules, `rng`, `coll`, `supersede`, `pbr`, `gen_texture`, `box_uv` and the **access-point helpers**.
- `build_layers.py`: the driver. It opens the L0 .blend, runs every `L<n>_*.py` for each layer in name order, packs images, saves, exports the GLB, writes stats and renders.
- `remote_layer.ps1`: stages the inputs to a node, starts the job detached, and collects the results.
- `ue_import_check.py`: the headless Unreal import check.

| Layer | Owner role | Content | Budget (added) |
|---|---|---|---|
| L1 ground | amg-environment-art | Asphalt, pavers, kerbs, markings and zebras (as decals 2–3 cm above the surface, no shadows), patches, manholes, open-space surfaces, sports turf and courts from `site_*.json` | +300k tris, ≤15 materials |
| L2 facades | amg-environment-art | Facade materials by type, windows, balconies, shopfronts, **one consistent entrance per building**, landmark colours, 100 m culling tiles plus a LOD1 per tile | +1.2M tris, ≤40 materials, +≤400 draw calls |
| L2 gates | amg-environment-art | Gate catalogue: openings cut in compound walls; every public open space gets at least one gate; existing kit gates are registered, not duplicated | +80k tris, ≤8 materials, +≤150 draw calls |
| L3 props | amg-environment-art | Trees that replace the greybox trees in the same places, street lamps at their exact transforms, water tanks, tarps, bins, benches, bollards, signals, site furniture (goals, fences, hoops, graves) | +1.0M tris, ≤20 materials, +≤1500 draw calls |
| L4 life | amg-gameplay | Vehicles and people as placeholders tagged `npc_role`, `spawn` and `heading_deg` for NPC spawns | +400k tris, ≤16 materials, +≤1200 draw calls |
| L5 light | amg-lighting-perf | Physical sky, sun for a set date and time (IST), haze, AgX; a `--night` dusk preset with a pool under every lamp | under 20 s per camera on the nodes |

Layer rules, repeated in every agent prompt:
- The agent owns only its file, its `L<n>_*` collections and its name prefix.
- `supersede()` hides a greybox object it replaces; hidden objects are not exported.
- glTF base colour must be a constant or an image, so that Unreal and Godot receive the look.
- Every layer reports a self-check in `ctx["info"]`: counts, overlaps, rejects and its budget use.

Commands, run from the area folder:
```powershell
& $blender -b --factory-startup --python greybox-map\layers\build_layers.py -- --layers=2 --tag=test_L2 --no-render --no-export   # fast data check of one layer
& $blender -b --factory-startup --python greybox-map\layers\build_layers.py -- --upto=4 --tag=test_L4 --no-render --no-export     # stacked check
powershell -File greybox-map\layers\remote_layer.ps1 -Upto 5 -Node xeon32 -Name s5 -Tag L5                                       # full stack on a node
powershell -File greybox-map\layers\remote_layer.ps1 -Upto 5 -Node xeon32 -Name s5 -Tag L5 -Collect                              # exit 4 = running, 0 = collected
```
Use a different `-Name` for each concurrent job. Omit `-Extra` instead of passing an empty string. Other useful driver options: `--only=cam1,cam2`, `--samples=48`, `--pct=60` and `--night`.

### Access points (entrances and gates)

Doors and gates are first-class data, so they stay consistent and later layers keep them clear:

| Kind | Placed by | Style |
|---|---|---|
| `building_door` | L2 facades | Cottages and chawls (T1–T3): timber door, one step, small hood |
| `society_door` | L2 facades | Societies (T4/T5): glazed double door, canopy, 2–3 steps |
| `shop_stair_door` | L2 facades | Shop-front buildings: 1.0–1.2 m stair door at one end of the shop row |
| `landmark_door` | L2 facades | T9 and landmarks; a kit doorway is registered instead of duplicated |
| `society_gate`, `campus_gate`, `school_gate`, `church_gate`, `playground_gate`, `cemetery_gate`, `garden_gate`, `service_gate` | L2 gates | A wall opening is cut (supersede plus rebuild); posts, leaves or an arch by kind |

- `C.add_access(x, z, heading_deg, width, kind, owner, layer)` records each entrance in the scene's `access_points` extras, which are exported to glTF for the game's navigation targets.
- `C.near_access(x, z, clear)` lets later layers keep openings clear: props 1.5 m, parked vehicles 3.0 m, people 0.5 m.
- Place documented entrances on the observed frontage. For unobserved entrances, use the nearest public approach as the typology default. Blocks with a perimeter over 120 m get a second entrance.
- L2 reports `entrances_by_kind` and `buildings_without_entrance`, which must be 0.
- For a gate or forecourt, measure the curb cut, paved depth to the gate, usable opening between leaves, side clearance to plinths and walls, and the width left on the public footway. Check the intended pose and the full sweep of operable leaves at actor height. Trace a clear approach through the threshold and into the first usable interior or yard. Keep any private continuation in its recorded access class.
- If a source footprint or inherited plinth conflicts with an observed recess, record the revised lower-wall line, vertical extent, upper floors and retained footprint. Carry the same adjustment into the collider and runtime access point. Verify that the paving and support continue through the recess. [Carmel gate and forecourt evidence](evidence/hill-road/greybox-map/layers/GAME_AREA_BUILD.md#carmel-forecourt-and-reusable-outdoor-electrical-feeder-pillar-box)

### Site files for special places

When the user supplies a satellite or aerial image of a place, such as the St Peter's hockey turf, parking and basketball court, the L1 agent maps its features onto the OSM polygons and writes `layers/site_<name>.json`. That file holds rectangles, goals, bays, courts, a cemetery grid and fence lines with gate gaps. L1 models the surfaces, L3 the furniture and L4 the players, all from the one JSON, so the layers agree.

### Street-facing art

Build the cues visible from the walking and driving routes first. Establish the building mass, roofline, floor bands and bay rhythm, then place supported awnings, recessed shutters or doors, sashes, railings and the local shop lettering from dated views. Distinguish nearby storefronts by their visible proportions, materials and entrance depth. Use observed district patterns, such as lime plaster, tiled gables, veranda railings and painted walls in Ranwar village, when a background parcel is partly obscured. Label inferred elevations and interior depths and keep temporary street clutter separate from the building. Author original signage and paint finishes and check glass, practical lights and lettering in the target renderer at street height by day and at dusk. [Ranwar village cues](evidence/hill-road/greybox-map/layers/GAME_AREA_BUILD.md#ranwar-village-footage-and-streetscape) · [Wanton House block and frontage](evidence/hill-road/greybox-map/layers/GAME_AREA_BUILD.md#wanton-house-block-and-ferns-mansion) · [Hindi and Marathi text](LOCALIZED_TEXT.md)

## Stage 7: engines

- **Unreal 5.8:** headless import into a scratch project (never the game's `unreal/` project) takes about 7 minutes for the full stack:
  ```powershell
  $env:AMG_GLB="<abs glb>"; $env:AMG_TAG="L5"; $env:AMG_REPORT="<abs json>"
  & "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" C:\Suresh\Software\AMG-UE-Scratch\AMGScratch.uproject -run=pythonscript -script="<abs>\ue_import_check.py" -unattended -nullrhi -nosplash -nosound -stdout
  ```
  - The report lists actors, static meshes, material instances, textures and Nanite state.
  - Interchange enables Nanite by default, so the triangle count it reports is the **Nanite fallback**, not the source mesh.
- **Godot 4.7.2:** load the GLB in the prototype only with the [capture tool](../../.toolchain/agent-tools/hill_road_capture.gd) or a scratch scene. The frame-time gate is p95 ≤ 33.3 ms at 720p Low and a working set ≤ 2 GB (amg-lighting-perf).

## Stage 8: review (agent: amg-qa-playtest)

A separate agent that did not build any layer checks the stack and writes `layers/LAYER_REVIEW.md` plus `layers/review/`:
- **Layout identity:** a dump of every greybox object's transform from the L0 and final .blend files; the delta must be 0. A top-down image diff must show a (0, 0) px shift. Tree XY positions and lamp transforms must be unchanged.
- **Scale:** vehicles, people, doors, lamps and trees against real dimensions.
- **Overlap:** people and vehicles inside props or buildings, props in walls or openings, gates blocked.
- **Matched panels:** each layer's renders beside the study photos from the same camera, by day and at dusk.
- **Budgets:** triangles, materials, draw-call proxy and texture memory per layer, plus the Unreal import report.
- **Defects:** severity S1–S4, each assigned to the layer that owns it. The verdict is PASS, PASS WITH DEFECTS or FAIL.

Send each defect back to the agent that owns the layer, then re-run the stack on the nodes, re-import and re-review. Stop when no S1/S2 defects remain and the S3s are fixed or accepted by the user.

### Playable integration checks

Apply these checks to an authorized game candidate with the [greybox lock](GREYBOX_LOCK.md#lock-checklist) as the acceptance record. A scratch import verifies the export and naming. A rendered game run verifies the actual collision, camera and route.

- **One owner per surface.** Compare the new mesh with inherited foundations, road strips, wall caps, shop interiors and gameplay meshes. Trace a visible duplicate or hidden blocker back to its source. Mask the replaced visual span and its old collision together. Preserve adjacent returns and mapped breaks. For building shells that touch gameplay space, clip at the actual footprint and validate retained façades and both detail tiers. Audit collision with its own actor-height clearance. [Facade clipping repair](evidence/hill-road/greybox-map/layers/GAME_AREA_BUILD.md#building-visibility-repair) · [Legacy wall replacement](evidence/hill-road/greybox-map/layers/GAME_AREA_BUILD.md#bandstand-and-hill-road-frontage-refinement)
- **Road and curb continuity.** Overlay both carriageways, sidewalks, junction flares, curb cuts and divider ends. Sample continuous paving at the real surface height and check raised faces along and across the route. Keep medians between the travel lanes and taper them at turns and access points. Patch flat seam gaps at the existing road height. Inventory intentional raised pedestrian areas separately from intrusions into the road. [Ranwar road audit](evidence/hill-road/greybox-map/layers/GAME_AREA_BUILD.md#bandra-reference-views-and-district-street-surfaces-29-november-2026)
- **Continuous traversal.** Walk sidewalk and gate approaches and drive the public route in the permitted directions at player height. Check ground support, turns, seams, narrow approaches and boundary transitions using the active player and vehicle collision. Save start, middle and finish frames with a movement log that records distance and any resets before claiming whole-route coverage. Test mission triggers, parking and blocking at retained private or closed continuations. [Bandra route surveys](evidence/hill-road/greybox-map/layers/GAME_AREA_BUILD.md#build-and-verify-the-extension)
- **Maps and package identity.** Check that the district map shows the supplied playable outline and relevant public links, and that the minimap projects the player, street segments and mission target at a new endpoint. Use the same shared manifest that feeds the engine boundary and route registration. Record the exported bundle, foundation and packaged map hashes with the platform and tests actually run so later art and gameplay results identify the same build.

## Running it with Codex

- Open Codex at the game checkout so it reads `AGENTS.md`. The skill entry is `.agents/skills/amg-area-recreation/SKILL.md`, which points here.
- **One role per session.** The Copilot run used parallel background subagents, one per layer file. In Codex:
  - start one session per role with the matching prompt from [PROMPTS.md](area-recreation/PROMPTS.md), either in an interactive session or with `codex exec "<prompt>"`;
  - or run the roles one after another in a single session.

  Layer files are disjoint, so separate sessions for L1–L5 may run at the same time. Give each one its own remote `-Name`.
- Paste the agent contract into the prompt (`.github/agents/amg-*.agent.md`), as the prompts do. Codex does not load those files by itself.
- Never use cloud image or voice tools. Generate textures with `gen_texture()` or copy CC0 files.
- Remote renders: start with `remote_layer.ps1`, then poll with `-Collect`. Codex command time-outs make blocking waits fail.
- A session can die partway through a turn; this happened here because of network loss. The layer file keeps its work, so a fresh session can **read the file and its docstring first**, list what is done and finish the rest. The takeover prompts in PROMPTS.md say exactly that.
- At the end of every session run `git status --porcelain` and check that the line count matches the start.

## Done means

- `AREA.md` gates are all ticked.
- The full stack L5 and the `--night` preset are rendered and viewed.
- The Unreal report is clean, and a Godot load check has passed or is listed as open.
- `LAYER_REVIEW.md` has no open S1/S2 defects.
- `layers/LAYERS.md` records the stats, timings and licences.
- The porcelain count is unchanged.
- The art is still a preview until the greybox lock is signed.
