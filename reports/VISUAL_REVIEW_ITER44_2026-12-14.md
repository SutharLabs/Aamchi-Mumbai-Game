# Iteration 44 — independent visual and architectural review

**VERDICT: REVISE. Overall: 7.4/12.**

Scope: Bandra West / ranwar_v1; Unreal Engine 5.8.4 as identified in the request. Reviewed 14 December 2026.

## Evidence and comparison limits

- Directly opened **all 22** PNGs in `builds\local\reference-captures\ue_iter44_9pt`, including every specifically requested key screenshot. All files were independently confirmed as **1280 x 720**.
- Examined enlarged details from M05, M16, M19 and M21. Enlargement does not supply detail missing from the originals.
- No Iteration 43 review, scores or capture set was available in the inspected project records or searched session history. The capture parent contains Iteration 40 and Iteration 44, not Iteration 43. **Numerical score deltas and a categorical zero-regression claim are therefore not supportable.** The qualitative comparisons below use the Iteration 43 defects described in the request.
- These are screenshot judgments, not verification of material-node wiring, normal-map assignment, mesh topology, spotlight angles, measured road width, collision or vehicle drivability.
- **Zero deduction for either original non-celebrity mural character.**

## Scores

Fresh reviewer rubric, not reconstructed Iteration 43 scores. Higher scores require convincing construction, material response and scene integration, not just the presence of an asset. Overall is the equally weighted mean, rounded to one decimal.

| Dimension | /12 | Main evidence |
|---|---:|---|
| Bandra/Mumbai identity and place cues | 8.0 | BEST stops, taxis, shrine, shopfronts, murals and coastal context communicate the locality. |
| Roads, sidewalks and street-furniture integration | 8.5 | M01/M20 read straight and continuous; ramp endpoints remain unproven. |
| Roof construction and architectural detail | 6.0 | M21 shows surface improvement but insufficient gable coverage and weak tile-depth/moss readability. |
| Facades and balcony construction | 6.5 | Projecting balconies exist, but repeated opaque panels, blank glazing and smooth walls remain schematic. |
| Material response and weathering | 6.5 | Local grain/staining is present; aging and construction detail remain inconsistent between adjacent surfaces. |
| Murals and their architectural integration | 8.0 | Strong identifiable mural compositions; shutter material and coat/porch treatment need refinement. |
| Shopfronts, signage and sign lighting | 8.0 | Recognizable shop depths and directly illuminated names; hotspots reduce letter contrast. |
| Vehicle models and curbside integration | 8.5 | Requested vehicle families are represented and generally read as grounded; fidelity is uneven. |
| Day/night/monsoon environmental presentation | 7.0 | Distinct weather/time states; faceted shore assets, patterned puddles and crushed night detail limit realism. |
| **Overall** | **7.4** | **Recognizable stylized scene; not complete AAA visual closure of the requested fixes.** |

**Iteration 43 delta for every score: unavailable, rather than an invented numeric increase.**

## Verification of each requested fix

### 1. M21 — gables, teak trim and Mangalore tiles: PARTIAL / EVIDENCE INCOMPLETE

- **Plaster:** the visible left gable has granular, mottled weathering rather than a uniformly smooth finish. Positive visual evidence. Normal-map presence cannot be established from this image.
- **Bargeboards:** the sloping trim shows wood-like grain and a relatively narrow face. Its visible tone is muted tan/brown rather than a strongly convincing warm teak finish. The dark projecting eave block remains visually chunky.
- **Miter, plumb-cut ends and apex keystone:** the camera mainly shows the long roof slope; the gable apex is outside the left edge. The complete joint/end-cut construction cannot be signed off. This is missing evidence, not proof that the geometry is absent.
- **Rafter tails:** a projecting timber-like element is visible at the near eave, but repeated exposed rafter construction cannot be inspected along the roof.
- **Terracotta tiles:** orange-red coloration, small-scale pattern and tonal variation are visible. At this camera distance the surface still reads predominantly as a regular fine grid; convincing overlapping clay profiles and distinct monsoon-moss accumulation are weak. Tile normal-map assignment is unverified.

**Qualitative delta against the supplied defect description:** visible plaster/roof texture progress; insufficient evidence to close the full construction/material claim.

### 2. M20 and M01 — Hill Road and St. Peter's sidewalk: VISIBLE CLEANUP PASSES; RAMPS UNVERIFIED

- Road edges read straight, without an obvious width step or abrupt pinch in these views. Exact uniform width requires measurements, not perspective inference.
- No obvious orphan pole is visible. Visible poles serve lighting or overhead cables; this does not establish a map-wide zero count.
- In M20 the church-side sidewalk/curb continues beside the double-decker into the foreground. **The reported abrupt transverse termination is not visible.**
- The redundant church-side shelter beside the double-decker is not visible. **The authentic St. Peter's shelter in M01 is intentionally retained and is not a defect.**
- Feathered transition ramps are not sufficiently exposed at their endpoints to verify slope and seamless road contact.

**Qualitative delta:** the supplied curb-termination and redundant-shelter complaints appear addressed in the visible area. Retain this repair; supply endpoint views rather than redesigning the whole road.

### 3. M05 — Chapel mural windows and damp: CLEANUP PASSES; TIMBER/RECESS READ PARTIAL

- The lower openings are now coherent rectangular shutter/grille forms, not jagged lower-window patchwork.
- The lower-left opening reads as brown timber slats. **The lower-right still reads as grey panels behind a dark orthogonal grille**, not clearly as recessed weathered timber louvers. Neither opening strongly demonstrates a deep masonry reveal from this view.
- No stray white/black balcony railing fragments are apparent at the upper-right mural window. Legitimate window shutters and the adjacent balcony/laundry remain; these are not mistakes.
- The base damp boundary is visibly irregular and stippled, particularly on the exposed yellow plaster. The specific uniform-edge problem is substantially addressed, although the darker base remains broadly continuous.

**Qualitative delta:** cleaner openings, removed fragments and a broken-up damp edge; the material/recess claim is only partially convincing.

### 4. M19 — Waroda/Manoville mural and runoff: TEXT REMOVAL PASSES; PAINT/AGING PARTIAL

- Neither **“Painted for the people of Ranwar”** nor **“AAMCHI RANWAR”** is visible.
- The coat contains brown/sienna/umber modulation and shoulder highlights. Broad planar lapels and conspicuous vertical greyish marks on the right sleeve still weaken the intended curved oil-painted cloth effect.
- A light shoulder region is visible, but a controlled cream rim tracing the form is not strongly resolved.
- The parapet shows a dark irregular moisture band and vertical runoff. **The cream porch surround and columns remain comparatively clean**, so the claim of heavier porch-wall runoff is not convincingly fulfilled.

**Qualitative delta:** disclaimer cleanup is visibly complete; coat dimensionality and parapet aging have supporting visual cues, but the full folds/rim-light/porch-weathering target remains open.

### 5. M16 — gooseneck sign lights: AIM EFFECT PASSES; LEGIBILITY PARTIAL

- Three-dimensional fixtures visibly illuminate the vertical pharmacy, Frankie and kitchen fasciae, not just the pavement.
- All three business names can be identified, but the pharmacy's white lettering loses contrast in pale hotspots. Similar hotspots wash parts of the Frankie and kitchen boards; a foreground pole also masks the Frankie center in this verification composition.
- **Being brighter is not the same as being clearly legible.** Balance illumination across the letters and retain the signs' colored backgrounds. Move the verification camera enough to avoid the pole; do not remove a legitimate streetlight solely for this shot.
- The exact **-14-degree aim / 68-degree cone** cannot be measured from a screenshot.

**Qualitative delta:** direct fascia illumination is demonstrated; completely clear, controlled lettering illumination is not yet a full pass.

### 6. Vehicles and balconies: PRESENT; NO OBVIOUS GEOMETRIC BREAK IN THE VIEWS

**Vehicles**

- M01: rickshaw, motorcycle and buses are present; the intentional shelter remains.
- M02: scooter and electric bus are present. The scooter occupies pedestrian paving, so usable pedestrian clearance deserves checking; this is not a missing-vehicle failure.
- M06: motorcycle and bicycle are present beside the shrine.
- M08: curbside taxi and bus are present.
- M22: taxis, rickshaw, two-wheeler and buses provide a coherent curbside fleet.
- No gross floating or intersection is obvious in these static views. Ground contact under every wheel, curb traversal and drivability are not proven.

**Balconies**

- M10 and M18 show projecting balconies with front panels and side returns; no conspicuous detached railing fragments are apparent.
- M04 and M09 expose shopfront upper windows, facade depth and sidewalls rather than detailed balcony construction. They do not independently prove every balcony fix.
- Repeated slab/panel arrangements, blank glazing and limited weathering still constrain architectural realism. This is a current quality observation, not an asserted new regression.

## Remaining regression captures

All requested views below were directly inspected. No obvious catastrophic missing-scene or broken-layout condition was found. **“Zero regressions versus Iteration 43” remains unverified without that baseline.**

| Capture | Current-view finding |
|---|---|
| M03 | Divider, lanes, crossing, streetlights and church vista are readable and aligned. |
| M07 | Promenade, benches, seawall and bridge are present; angular rocks and flat-looking water limit realism. |
| M11 | Night sky, lit windows and promenade lights are present; much of the roadway is very dark. |
| M12 | Overcast atmosphere and wet-road reflections are present; puddle boundaries remain noticeably patterned/geometric. |
| M13 | St. Peter's shelter and nearby pavement receive useful light; the foreground bus is largely a dark silhouette. |
| M14 | Shelter, benches, shopfronts, balcony frontage and curbside goods vehicle remain visually coherent. |
| M15 | Promenade approach/path and planted boundary remain open and legible; foliage/material repetition is evident. |
| M17 | Compound lights and taxi row are visible; the broad smooth facade and deep vehicle shadows remain stylized. |

## Minimum work for the next sign-off

1. **M21:** capture the entire gable, apex, both bargeboard terminations and exposed eaves at useful scale. Make overlapping tile depth and localized moss read in-engine, not merely in asset settings.
2. **M05:** make the grey lower-right opening convincingly match the requested weathered timber-louver construction; provide enough reveal/shadow to communicate recess.
3. **M19:** improve coherent curved coat shading/cream edge light and water-path-driven staining around the porch. Avoid substituting generic dark bands for runoff.
4. **M16:** reduce washed-out lettering while preserving direct fascia illumination; capture all three names unobstructed.
5. Supply curb-ramp endpoint views and the actual Iteration 43 scorecard/captures for defensible A/B deltas and regression closure.

Preserve the visibly successful continuous sidewalk, intentional M01 shelter, removed disclaimer text, cleaned upper-right Chapel window and curbside fleet. No code, source asset or original capture was modified during this review.
