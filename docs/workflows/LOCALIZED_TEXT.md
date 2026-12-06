# Hindi and Marathi text for games

Apply this workflow to world signs, storefronts, painted lettering, vehicle markings, map labels, dialogue UI, and menus. Check the words, the shaped letters, and the delivered view separately.

## Confirm the wording

1. Record the locale, the exact text, the dated source, and the intended line breaks. Use `mr` for Marathi and `hi` for Hindi. For a real storefront, transcribe the physical sign and compare it with the operator’s name and address. Mark unclear strokes and use a second angle or obtain a fluent review before treating them as verified.
2. Save the approved string as UTF-8 in Unicode NFC. Compare code points when a mark looks wrong. The short `ि` (U+093F) follows its consonant or conjunct in logical text and appears before it after shaping. The long `ी` (U+0940) stays after its owner and the long `ू` (U+0942) sits below its owner. Check the short and long vowels, anusvara, chandrabindu, nukta, virama, conjuncts, and Marathi forms such as `ळ`. [Unicode Devanagari](https://www.unicode.org/versions/Unicode17.0.0/core-spec/chapter-12/) · [Unicode normalization](https://www.unicode.org/reports/tr15/)
3. Approve Hindi and Marathi strings independently. Preserve a photographed trade-name spelling when the asset depicts that board. For new copy, check the locale’s idiom and the region’s use of numbers, punctuation, and bilingual order.

## Shape and place the text

- Use the engine’s shaping-aware text path for menus, HUD, map labels, dialogue text, and other dynamic strings. Bundle a permitted font with complete glyph coverage, verify the actual fallback on the target platform, and wrap at word or shaping-cluster boundaries. Exercise mixed Devanagari, English and numerals as complete layout runs. [Devanagari layout requirements](https://www.w3.org/TR/deva-lreq/)
- For painted or lit static lettering, shape complete runs with HarfBuzz using script `Deva`, direction `ltr`, and locale `mr` or `hi`. Pillow can bake a flat or alpha texture when RAQM is available. Use `ImageFont.Layout.RAQM` and pass `direction="ltr"` and `language=locale` for both measurement and drawing. Make missing complex-layout support a preflight failure. [HarfBuzz shaping](https://harfbuzz.github.io/a-simple-shaping-example.html) · [Pillow text layout](https://pillow.readthedocs.io/en/stable/reference/ImageDraw.html#PIL.ImageDraw.ImageDraw.text)
- For raised letters or emissive geometry, use the shaped glyph positions and preserve the font outline’s nonzero fill through tessellation. Compare the baked mesh silhouette against an independent shaped raster at high resolution. For texture signs, check the UV direction, true panel aspect, margins for marks above and below, and legibility after mips and compression.
- Keep the editable text, locale, font file and license, shaping engine version, font variation settings, regeneration command, and asset hash together. If a design tool cannot demonstrate correct placement, use it to place the shaped art in the scene.

## Choose a style for the location

| Style | Reproducible treatment |
| --- | --- |
| Public wayfinding, UI, and dense notices | Begin with Noto Sans Devanagari Medium or Semibold. Use strong contrast, straight lines, and enough height for upper and lower marks. Match the optical size of adjacent English. |
| Painted shop board or wall mural | Build the correct shaped word first. Use the reference’s weight, proportions, color, line spacing, and wear. Add handmade contours or wear after review of the unweathered word. Keep thin marks legible at the amount of wear the player sees. |
| Lit acrylic or metal lettering | Separate letter faces, mounting depth, and backlighting. Keep the mātrā physically supported and visible from street height. Inspect the pale letter face in daylight and the lit silhouette at night. |
| Heritage, enamel or engraved plaque | Match the dated photo’s lettering and contrast. Try a bolder shaped sans or Noto Serif Devanagari where the reference supports it. Check against the relief, edge highlights and the plaque’s actual viewing distance. |

A font weight can change the silhouette and contour intersections. Record the exact version and weight used, and keep the license with any distributed font source. [Noto Devanagari font sources](https://github.com/notofonts/devanagari) · [SIL Open Font License](https://openfontlicense.org/)

## Regression words

| Locale | Test text | Visible check |
| --- | --- | --- |
| Marathi | तिकीट · आणि · किल्ला | The short ि comes before its owning consonant or cluster, the long ी follows its owner, and ल्ल forms a conjunct. The vowel mark in आणि attaches to ण. |
| Marathi | शाळा · सहकारी बँक | Marathi ळ and the chandrabindu are legible at the intended size. |
| Hindi | सूचना · प्रवेश निषिद्ध | ू sits below its owner. प्र and द्ध render as conjuncts. |
| Hindi | क़िला · क़िला | The decomposed and precomposed input normalize to the same NFC value and render alike with the same font and settings. |
| Script-level | त्रि | ि appears before the entire त्र cluster. |

## Review what the player sees

1. Save the source view or reference link and date, the approved Unicode, a close-up of the shaped art, and a matching gameplay capture. Use the real camera approach or target UI resolution to check reading order, detail, and clipping.
2. For a world sign, view it at a normal walk or drive distance and close up. Check both sides if each is meant to be readable. Test the light state used in production, and test the packaged asset after texture import, LODs and compression.
3. For dynamic text, run the fixtures on each target renderer and sample a long mixed-language label, a number and a font-fallback case. Keep the screenshot, locale, input text, font settings, and build identifier with the result. [Playtest evidence](PLAYTEST.md) · [Environment asset pipeline](ENVIRONMENT_ASSET_PIPELINE.md) · [UI design](UI_DESIGN.md)

## Aamchi Mumbai example

Ranwar’s storefronts use the existing [Noto Sans Devanagari font](../../prototype/startup/art/NotoSansDevanagari.ttf). The [HarfBuzz outline generator](evidence/hill-road/greybox-map/layers/ranwar_east_retail_signs.py) provides a repeatable mesh bake. The [Marathi sign art generator](evidence/hill-road/greybox-map/layers/marathi_sign_art.py) demonstrates shaped fascia art. The game’s packaged environment imports the generated meshes and textures. The Blender import can use the baked sign files without installing a separate text shaper.

- Mr MISU uses `मि. मिसू`. The short ि appears before each म and ू attaches to the final स.
- Wanton House uses the photographed `वोंटन हाउस` and `चायनीज आणि थाई`. Check that the short ि appears with ण in आणि and the top line retains the o-matra and anusvara.
- Old Street’s `ओल्ड स्ट्रीट कॅफे अँड बार` exercises the candra vowel signs, conjuncts, and uppercase English alongside Devanagari.

Capture the authored board in Unreal using the relevant close street camera. Revisit the same location at normal walking distance when the lettering or material changes. For dynamic text, use the actual game font on the target device.
