# Ranwar playable building footprint inventory

The 25 December 2026 baseline compares 611 mapped OpenStreetMap building footprints that overlap the installed Ranwar playable outline by at least 1 m². It uses the actual baked Ranwar exchange with SHA-256 `59390efa29e4f4d9e5fb46390470f3c7a073cb475c13465add24af11a33ec2fc`. A footprint can intersect this outline and still sit inside a closed residential or institutional compound. The inventory excludes purely authored masonry, bridges, monuments, and fenced out-of-bounds scenery. [Pinned OSM source](../../../../../../assets/maps/reference/bandra-ranwar-modern-osm-2026-11-20/ATTRIBUTION.md)

## Baseline results

| Check | Buildings |
| --- | ---: |
| Strong visible and collision wall alignment | 443 |
| Partial alignment requiring a spot check | 29 |
| Shape or missing-shell inspection needed | 139 |
| Corroborating Microsoft outline with intersection over union of at least 0.75 | 59 |
| Microsoft outline requiring manual comparison | 494 |
| No overlapping Microsoft outline | 58 |

The wall check samples each mapped perimeter at roughly 1.5 m spacing and compares it to near-parallel slices of both visible architecture and collision at 0.83 m and 1.43 m. Strong alignment means at least 80% of the weighted perimeter matches within 45 cm on each layer. It also measures the fraction of each footprint interior covered by raised visible geometry. An unmatched outline can reflect an omitted building, a corrected building setting, a merged neighboring complex, a setback, an overhang, or an intentional gameplay trim. In particular, named exceptions such as Tony Stores and Libra Tower already have separately authored playable frontage, and the Deja Vu footprint was clipped to keep Nagrana Lane open. [Repeatable footprint checks](check_building_footprints.py)

The Overture crop provided 2,601 shapes. Each mapped footprint’s best Overture match came from OpenStreetMap, so that result is a cross-edition comparison rather than independent geography. The separate Microsoft India partition, quadkey `123300311`, provided 2,211 independent satellite-derived outlines in the working crop. The partition was uploaded on 23 February 2026, which gives the dataset date rather than the date of each image. Distinct roofprints can cover a single mapped parcel and eave outlines can differ from ground-wall outlines. No Microsoft polygons are used for production geometry. [Overture building sources](https://docs.overturemaps.org/guides/buildings/) · [Microsoft Global ML Building Footprints](https://github.com/microsoft/GlobalMLBuildingFootprints)

## Reviewed infill

Eleven open-looking parcels with negligible baked wall and raised-roof coverage were selected for infill. The selected footprints each have at least 0.60 independent intersection over union, sit inside the active district outline, and clear the protected pavement, mapped alleys, drive lanes, adjoining plots, and registered thresholds. The generated bodies follow their pinned OSM rings and use closed solid shells. No new entrances are authored. [Reviewed source IDs and build recipe](ranwar_footprint_infill.json) · [Geometry and placement guards](ranwar_footprint_infill.py)

| Street | Added shells |
| --- | --- |
| Chapel Road | KGN Palace |
| Rebello Road | Escada |
| St Paul Road | Archlyn and Rachael |
| Mount Carmel Road | Amelia and Le Fonz |
| 10th Road and Ice Factory Lane | Palm Springs and one mapped apartment shell |
| Nearby residential and service frontages | Sealite and two mapped shells |

The OSM floor count governs Archlyn. Escada’s published listing refers to a seventh-floor apartment, so the model reserves ground plus seven. Le Fonz uses the six visible storeys, including ground level. The building’s registered address supports the image identification. The four public street views below inform specific modeled exterior features. The seven other shells have inferred exterior finishes and opening layouts. [Escada listing](https://www.ghar.tv/listing/2-bhk-flat-for-sale-of-1050-sqft-in-escada-apartment-bandra-west-mumbai-by-roshan-sdhp88394737) · [Le Fonz address evidence](https://www.novartis.com/in-en/sites/novartis_in/files/appointment-letters-independent-directors.pdf#page=15) · [Existing Street View comparison notes](../../reference/street-view/STREET_VIEW_NOTES.md)

| Site | Public view | Source-guided features |
| --- | --- | --- |
| Le Fonz | [November 2024](https://www.google.com/maps/@?api=1&map_action=pano&pano=yscyHSZazB4QaXxnI0QwXw&heading=18&pitch=25) | Cream and buff walls, paired balconies, dark rails, narrow center pier, and a flat cap. |
| Amelia | [February 2026](https://www.google.com/maps/@?api=1&map_action=pano&pano=cDncZduHjgPNYAdwva1qKw&heading=180&pitch=25) | Pale-yellow bays, pale stairwell panels with repeated openings, and a low flat parapet. |
| KGN Palace | [February 2026](https://www.google.com/maps/@?api=1&map_action=pano&pano=aS3OfWRHQJ6Xl7MVW3rjxA&heading=277&pitch=20) | Neutral horizontal bands, dark upper balcony cages, and a flat cap with a smaller upper tier. The camera partly obscures the lower façade. |
| Escada | [February 2026](https://www.google.com/maps/@?api=1&map_action=pano&pano=bFHr9U8_Aqs8eL27y8eUHA&heading=312&pitch=25) | Off-white walls, muted green bands, circular trim, and a taller center cap. |

## Olpers frontage correction

The OSM footprint for Olpers, way 357472126, measures 119.62 m². The replacement keeps the registered threshold and uses this ring with the existing road-side trim for Waroda clearance. Its upper wall is recessed 0.50 m to fit the raised timber verandah, pale ornamental rail and projecting porch gable inside the mapped parcel. The deck starts 3.12 m above local grade and the main ridge is estimated at 7.66 m. The dark weathered timber and grey-brown pitched roof follow the dated public view. Street trees obscure the lower wall. [February 2026 street view](https://www.google.com/maps/@?api=1&map_action=pano&pano=-xGRDLQyzLx6t-SGyUKyZw&heading=218) · [Olpers frontage source](olpers_frontage.py)

## Rebuilt district results

The repeated wall audit found 454 strong alignments, up from 443. It flags 29 irregular alignments and 128 for shape or missing-wall inspection. The 11 new shells and the Olpers and I Gonsalves rebuilds passed the separate baked geometry review. Google Maps links, Street View search origins, and dated panoramas where available are included in the geographic register. A search origin does not establish that a panorama exists or can see the building. [Audit map](../../../../../../builds/local/unreal-work/district-survey/district-audit-rebuilt.png) · [Geographic register](../../../../../../builds/local/unreal-work/district-survey/district-building-footprints.geojson) · [Per-building measurements](../../../../../../builds/local/unreal-work/district-survey/rebuilt-footprints/footprints.csv) · [Thirteen-site geometry review](../../../../../../builds/local/unreal-work/district-survey/building-reference/FOCUSED-SHELL-REVIEW.md)

## Reproduce the baseline

Run from the repository root. Keep the two reference layers and the CSV under the district survey workspace. The Overture command follows the current public catalog. Keep the resulting per-feature provenance and record the release before comparing later coverage.

```powershell
$audit = 'builds/local/unreal-work/district-survey/building-reference'
uvx overturemaps download --bbox=72.813,19.046,72.834,19.061 -f geojson --type=building -o "$audit/overture-bandra.geojson"
uv run --no-project --with numpy --with shapely python -B `
    docs/workflows/evidence/hill-road/greybox-map/layers/check_building_footprints.py `
    prototype/world/areas/ranwar_v1/ranwar-v1.glb $audit `
    --alternate "$audit/overture-bandra.geojson" --independent "$audit/microsoft-bandra.geojson"
```

For the independent layer, stream the [published Microsoft partition](https://minedbuildings.z5.web.core.windows.net/global-buildings/2026-02-03/global-buildings.geojsonl/RegionName=India/quadkey=123300311/part-00055-4feead82-d499-422b-94cb-c036c212127a.c000.csv.gz), crop its line-delimited GeoJSON to the same bounds, and annotate each output feature with the source and its row number. The optional `--omissions` argument takes the source-face accounting from the exact Blender bake when available. Keep candidate and baseline folders separate when comparing results.
