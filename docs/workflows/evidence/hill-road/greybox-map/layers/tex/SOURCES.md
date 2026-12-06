# Layer-pass textures

These are authoring inputs for the layer pass in `../`. The compact export embeds the textures assigned to rendered game geometry.

## Copied game textures (CC0)

Each file is a format conversion (WebP to JPG, or a PNG copy) of the game's own derivative in `prototype/world/textures/`. Provenance, archive hashes and processing notes are recorded in [prototype/world/textures/SOURCES.md](../../../../../../../prototype/world/textures/SOURCES.md) and [docs/THIRD_PARTY.md](../../../../../../THIRD_PARTY.md).

| File(s) | Original source | Licence |
| --- | --- | --- |
| `asphalt.jpg`, `asphalt_normal.png` | [Poly Haven Asphalt 02](https://polyhaven.com/a/asphalt_02), Rob Tuytel | CC0 1.0 |
| `concrete.jpg`, `concrete_normal.png` | [Poly Haven Concrete Floor Worn 02](https://polyhaven.com/a/concrete_floor_worn_02), Dimitrios Savva | CC0 1.0 |
| `plaster.jpg`, `plaster_normal.png` | [Poly Haven Concrete Wall 003](https://polyhaven.com/a/concrete_wall_003), Dimitrios Savva and Rico Cilliers | CC0 1.0 |
| `clay_tile.jpg` | [Poly Haven Roof 09](https://polyhaven.com/a/roof_09), Rob Tuytel | CC0 1.0 |
| `timber.jpg` | [Poly Haven Weathered Brown Planks](https://polyhaven.com/a/weathered_brown_planks), Dimitrios Savva and Rico Cilliers | CC0 1.0 |
| `gravel.jpg` | [Poly Haven Sandy Gravel](https://polyhaven.com/a/sandy_gravel), Charlotte Baglioni | CC0 1.0 |
| `rainwear_asphalt.jpg`, `rainwear_asphalt_normal.png` | [ambientCG Asphalt 033](https://ambientcg.com/a/Asphalt033), blended with Poly Haven Asphalt 02 | CC0 1.0 |
| `hill_road_pavers.jpg`, `hill_road_pavers_normal.png` | [ambientCG Paving Stones 152](https://ambientcg.com/a/PavingStones152) | CC0 1.0 |
| `weathered_paint.jpg`, `weathered_paint_normal.png` | [ambientCG Painted Plaster 006](https://ambientcg.com/a/PaintedPlaster006) | CC0 1.0 |

## Ranwar street-tree bark (CC0)

| Files | Original scan | Licence |
| --- | --- | --- |
| `ranwar_palm_bark_color.jpg` and `ranwar_palm_bark_normal.png` | [Poly Haven Palm Tree Bark](https://polyhaven.com/a/palm_tree_bark), photography by Dimitrios Savva and processing by Rico Cilliers | CC0 1.0 |
| `ranwar_broadleaf_bark_color.jpg` and `ranwar_broadleaf_bark_normal.png` | [Poly Haven Tree Bark 03](https://polyhaven.com/a/tree_bark_03), Rob Tuytel | CC0 1.0 |

The 512 × 512 files are resized from Poly Haven's 1K diffuse and OpenGL normal maps. The normal vectors are renormalized after resizing. The broadleaf scan gives the game a furrowed bark finish across its street tree forms. It is a surface reference shared by several trees.

## Generated textures (ours)

Every `gen_L<n>_*.png` comes from `gen_texture()` in `../common.py`, seeded from the base seed 20261127 plus the texture name. They are procedural noise and patterns written on this machine, with no external input. Each layer script that calls `gen_texture()` owns its files. Rerunning the layer regenerates identical images.

`ranwar_village_mural.png` is an original painted figure, colour study and village scene made for the Chapel Road frontage. `ranwar_village_mural_face.png` is an ImageGen edit of that original art, used only for the face region by `storefront_paint.py` when it creates `chapel_mural_wrapped.png`. The game uses its own geometry and painting. The video references informed approximate palette, scale and weathering. `ranwar_village_square.py` generates and packs the original fan-laid stone texture for the square.

The shared `Ranwar_Tree_Leaves_and_Fronds_1024` atlas is generated directly in Blender by `ranwar_v1_trees.py`. Its compound, oval and elongated foliage cards and pinnate coconut fronds use original leaf shapes and veins. The reference images informed canopy patterns and proportions. [BMC rain-tree study](https://crmapp.mcgm.gov.in/irj/go/km/docs/documents/MCGM%20Department%20List/Gardens%20and%20Tree%20Authority/Docs/Rain%20Tree%20Attack%20in%20Melybug%20in%20Mumbai.pdf#page=2) · [NParks coconut field description](https://www.nparks.gov.sg/florafaunaweb/flora/5/6/5618)

## Not used

Google Maps and Street View captures in `../../reference/` are study references only. They were never sampled, traced into textures or projected onto geometry.
