# Iteration 45 — independent A/B visual and architectural review

**VERDICT: REVISE. Overall: 7.6/12 versus 7.4/12 in Iteration 44; displayed delta: +0.2.**

**Zero-regression certification: NOT GRANTED.** M13 has a directly observable night-lighting regression. M16 still contains the specifically prohibited verification-camera obstruction.

Scope: Aamchi Mumbai Game, Bandra West / ranwar_v1; Unreal Engine 5.8.4 as identified in the request. Reviewed 14 December 2026.

## Evidence and limits

- Directly opened all **25 Iteration 45 PNGs and all 22 Iteration 44 PNGs**, pairing M01–M22. M23–M25 are supplementary views without same-ID baseline images.
- Read `VISUAL_REVIEW_ITER44_2026-12-14.md` and retained its nine-dimension, equally weighted /12 rubric.
- Independently checked all 47 image dimensions: **1280 × 720**. M16 and M21 have changed camera compositions; their comparisons are visual judgments, not registered pixel-difference measurements.
- Pedestrian poses, clouds and multiple tree placements differ. Differences alone are not classified as regressions. Static geometry, legibility, construction and scene readability were compared.
- **Zero deduction for either original mural character.**
- Screenshots do not independently verify light intensity in candela, material-node wiring, hidden topology, collision, exact ramp gradients or the whole unseen campus perimeter. The reported passing `CollisionContainment` result is acknowledged as user-supplied evidence, not a test rerun during this review.
- Only this final report was written. No scratch files, captures, source code or assets were created or modified.

## Exact A/B scorecard

| Dimension | Iteration 44 /12 | Iteration 45 /12 | Delta | Reason |
|---|---:|---:|---:|---|
| Bandra/Mumbai identity and place cues | 8.0 | 8.0 | 0.0 | Local signage, BEST infrastructure, shrine, murals and coastal setting retained. |
| Roads, sidewalks and street-furniture integration | 8.5 | 9.0 | +0.5 | M23 now supplies credible visual ramp-end evidence; continuous sidewalk and intended shelter remain. |
| Roof construction and architectural detail | 6.0 | 6.5 | +0.5 | Gable extents and apex are now framed; tile/moss and eave-construction verification remain incomplete. |
| Facades and balcony construction | 6.5 | 7.0 | +0.5 | M14/M25 better demonstrate balustrade returns and corner continuity. |
| Material response and weathering | 6.5 | 6.5 | 0.0 | Local changes do not yet resolve inconsistent wood, plaster, roof and porch material readability. |
| Murals and their architectural integration | 8.0 | 8.5 | +0.5 | Grey window insert and conspicuous sleeve streaks are removed; cloth shading improves. |
| Shopfronts, signage and sign lighting | 8.0 | 8.0 | 0.0 | Some color/contrast improvement, but M16 remains obstructed and unevenly illuminated. |
| Vehicle models and curbside integration | 8.5 | 8.5 | 0.0 | Fleet preserved; no newly obvious gross floating or intersection in comparison views. |
| Day/night/monsoon environmental presentation | 7.0 | 6.5 | -0.5 | M13 loses substantial wall and bus readability beyond the shelter. |
| **Overall, rounded** | **7.4** | **7.6** | **+0.2** | **Incremental improvement; requested closure is incomplete.** |

Arithmetic: baseline sum **67.0**, new sum **68.5**. Unrounded means are **7.444444… → 7.611111…**, an exact mean increase of **1/6 point**. The displayed overall increase is **+0.2**, not +0.2 per dimension.

## Requested verification

### 1. M21 — full gable, teak, eaves and Mangalore tiles: PARTIAL

**A/B improvement:** Iteration 44 cropped the gable apex off the left edge. Iteration 45 shows the triangular gable extents, weathered granular plaster, a small apex cap/keystone and both warm-brown sloping trim runs.

**Still open:**

- A foreground palm trunk crosses the gable and the right-hand sloping trim. This is not a fully unobstructed construction view.
- The nearly frontal camera exposes very little roof surface. It cannot establish the requested bolder overlapping tile profiles or distinct moss patches. This is an evidence failure, not proof that the new material is absent.
- Plumb-cut eave ends and repeated exposed rafter tails are not sufficiently resolved. Small dark projections are visible, but not enough to certify the whole detail.

**Action:** retain the full-gable frame and add a close, unobstructed elevated three-quarter view showing a useful roof area, both terminations and repeated rafter tails. Move the verification camera around the palm; do not remove legitimate street vegetation merely for a screenshot.

### 2. M05 — lower timber louvers and fragment cleanup: PARTIAL

**Passes:** the pale grey lower-right insert is gone. Horizontal slat structure and deeper dark gaps are visible. The mural and cleaned upper-right window remain intact, with no obvious stray balcony fragments.

**Still open:** the left opening reads as warm brown, while the right reads as almost black. At this exposure and scale, the right opening does not convincingly match the left's weathered timber appearance. Darkening the backing alone does not demonstrate warm wood grain or a deep masonry reveal.

**Action:** make the right-hand slat faces retain a readable warm-brown material under their actual lighting, while preserving dark recesses. Supply an oblique detail exposing reveal thickness. Do not flatten the opening or remove legitimate grilles.

The new tree at the far right masks part of the neighboring facade, not the mural repair itself.

### 3. M19 — disclaimer, coat and porch runoff: PARTIAL

**Passes:**

- No disclaimer is visible; Iteration 44's successful text removal is preserved.
- The isolated vertical grey streaks on the lower right sleeve are removed.
- Coat shading is smoother, particularly around the left sleeve/body transition.
- Runoff beneath the upper overhang and on the wall beside the porch is more conspicuous.

**Still open:** the right shoulder reads as a broad grey highlight rather than a controlled cream contour rim. The cream porch lintel/jamb remain much cleaner than the adjacent stained wall. The full requested water-path weathering of the porch surround is not convincingly closed.

**Action:** refine the shoulder highlight to follow the curved silhouette and connect localized staining to exposed caps, joints and runoff origins on the porch itself. Preserve the improved sleeve and disclaimer cleanup.

### 4. M16 — unobstructed, glare-controlled shopboards: FAIL

The new camera is different, **but a foreground pole still crosses the Frankie fascia and lettering**, approximately at image x=585–600. A pedestrian also covers part of the lower menu.

The red and brown boards retain somewhat more color than before, but broad pale pools remain on the pharmacy and Frankie fasciae. All business names are identifiable; that is weaker than the requested crisp, unobstructed sign-off.

**The claimed 980 → 460 cd change cannot be measured from these PNGs.** This review neither confirms the setting nor assumes it was omitted.

**Action:** move the camera far enough laterally to clear the pole from all three names, wait for the lower-menu pedestrian to clear, and balance sign illumination/material response so white letters remain distinct from their lit backgrounds. Retain legitimate streetlights.

### 5. M23/M24/M20 — curb endpoint and single compound boundary

**Curb endpoint: VISIBLE PASS.** M23 exposes the transition: the raised curb edge diminishes into a sloping/pale strip meeting the road, rather than ending as the previously questioned abrupt transverse face. M20 retains the straight road and continuous church-side sidewalk. Exact slope, flushness under traversal and accessibility compliance are not screenshot measurements.

**Compound: VISIBLE IMPROVEMENT; FULL-PERIMETER CERTIFICATION INCOMPLETE.**

- M24 shows open campus ground through the entrance, without an obvious second gate blocking that central opening.
- M20 shows a more coherent red-trimmed frontage/return than the previous plain setback-wall composition.
- Several rail-bearing wall runs overlap in perspective to the right of the M24 opening. These may be legitimate connected returns; perspective overlap alone is not evidence of a duplicate.
- These frames do not expose the entire route from church frontage through the gate and closed return to the north wall. Consequently, **“zero duplicate inner wall anywhere behind it” is not independently established**.

**Action:** provide one elevated wide/oblique view tracing the complete outer boundary and open campus interior. Do not delete a legitimate return merely because two rail lines overlap in this view.

### 6. M25/M14 — Sham's Palace upper railing returns: VISIBLE PASS

M14 retains the bus stop, goods vehicle and shopfronts while showing more coherent balcony ends. M25 exposes continuous white balustrade corner wraps/end closures and perpendicular black safety-rail return pieces meeting the facade/pier zones.

No conspicuous detached front railing fragment is visible in these views. The visible return construction is accepted; hidden connections and engineering/collision safety are outside this screenshot review. Smooth blank glazing and highly repeated facade elements remain existing realism limitations, not new failures of this request.

### 7. Promenade benches and A/B regressions: BENCHES PASS VISUALLY; ZERO REGRESSIONS FAIL

M07 retains complete-looking bench seats, backs and supports, grounded on the promenade. No new missing bench section is apparent. `SM_Bench` collision is covered only by the separately reported `CollisionContainment` pass.

All sixteen requested regression comparisons were inspected:

| Pair | A/B finding |
|---|---|
| M01 | Intended St. Peter's shelter, motorcycle, rickshaw, buses and road layout retained. Compound/foliage changes are visible; no clear functional-layout regression. |
| M02 | Bandstand shelter, scooter and electric bus retained; no new visible defect. |
| M03 | Divider, lanes, crossing and church vista retained; foliage/pedestrian changes noted. |
| M04 | Daytime shopfront depth, names and fixtures retained; no new visible defect. |
| M06 | Shrine, bicycle and motorcycle retained. Added/repositioned broadleaf trees substantially change the backdrop and shadows, but no definite broken shrine geometry is established. |
| M07 | Benches, promenade, seawall, shore and bridge retained. |
| M08 | Taxi, bus, road curve and promenade boundary retained. |
| M09 | Gully and shop/facade construction retained; foreground tree location changes. |
| M10 | Balcony projections, shopfronts and open junction retained. |
| M11 | Night sky, windows, promenade lights and layout retained; existing dark road presentation persists. |
| M12 | Monsoon state, wet-road reflections, divider and crossing retained; existing geometric puddle patterns persist. |
| **M13** | **REGRESSION: wall and buses beyond the shelter become substantially darker and harder to distinguish.** |
| M15 | Promenade access opening and approach remain open; pedestrian pose/location changes. |
| M17 | Compound illumination and taxi row remain readable at broadly comparable levels. |
| M18 | Balcony sidewalls, street furniture and facade silhouettes retained. |
| M22 | Taxi/rickshaw/two-wheeler/bus fleet and street alignment retained; tree placement changes. |

This means **15 of the 16 listed pairs have no clear new defect observed**, not that every pixel or all unseen gameplay is certified unchanged.

#### M13 regression: corroborating measurement

Identical image-coordinate regions were sampled in memory, without writing derived images. Values below are mean encoded-RGB luma, `0.2126R + 0.7152G + 0.0722B`, on a 0–255 scale. They corroborate image readability, not physical luminance or light intensity.

| Region, zero-based x/y/width/height | Iteration 44 | Iteration 45 |
|---|---:|---:|
| Compound wall beyond shelter: 667/370/150/58 | 41.22 | 2.88 |
| Distant double-decker front: 1078/322/54/82 | 41.76 | 6.58 |
| Control — lit wall left of shelter: 278/424/47/58 | 54.50 | 55.39 |

The shelter-side control remains similarly bright while the farther wall and bus lose visibility. The precise cause could involve lighting, shadowing or changed geometry; screenshots cannot isolate it.

**Action:** restore useful wall and bus illumination beyond the shelter without overexposing the shelter sign. Recapture M13 with matched camera, exposure, time state and deterministic foliage/actors.

Additional comparison note: M14 contains a new flat dark rectangular road patch near the lower right, absent from its baseline. Its cause is not established; this is not evidence of a floating mesh. Confirm that it is an intentional road/material feature rather than an unintended render artifact.

## Minimum work for approval

1. **M16:** actually clear the pole and control remaining pale sign hotspots.
2. **M13:** restore the lost night readability; this is the confirmed A/B regression.
3. **M21:** provide unobstructed roof/eave evidence at useful scale, including tile overlap and moss.
4. **M05/M19:** finish the warm timber/readable reveal, controlled shoulder rim and porch-surround runoff targets.
5. **M24:** expose the whole boundary and north-wall tie-in to substantiate the global no-duplicate-wall claim.

Preserve the accepted ramp transition, visible railing returns, original mural characters, removed disclaimer/sleeve streaks, intended shelters, promenade benches and curbside fleet. The scene improves over Iteration 44, but neither full requested sign-off nor zero-regression certification is justified yet.
