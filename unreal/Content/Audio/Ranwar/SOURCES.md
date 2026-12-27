# Ranwar vehicle audio sources

The engine loops use short edits of real vehicle recordings. Each edit is band-filtered, converted to 24 kHz mono signed 16-bit PCM, level-matched, and joined with a phase-matched overlap at the loop seam. The archived edits below use the creators' public Freesound previews under [Creative Commons Zero 1.0](https://creativecommons.org/publicdomain/zero/1.0/).

| Game files | Recording and source range | Creator and source |
| --- | --- | --- |
| `hatchback-idle.wav` | Citroën C4 stationary engine, 1.00–4.08 s | [lattes3, Citroen C4 Engine](https://freesound.org/people/lattes3/sounds/767500/) |
| `hatchback-loaded.wav` | Unspecified car holding an elevated engine speed, 0.07–1.55 s | [FreeCarSoundsGaming, Revving_2.ogg](https://freesound.org/people/FreeCarSoundsGaming/sounds/535040/) |
| `rickshaw-idle.wav`, `rickshaw-loaded.wav` | Mumbai auto-rickshaw interior, 20.00–21.55 s and 211.25–213.65 s | [ambar das, Inside an Auto Rickshaw in Mumbai](https://freesound.org/people/ambar%20das/sounds/203177/) |
| `motorcycle-idle.wav` | Unspecified motorcycle at idle, 4.25–7.45 s | [lmbubec, Motorbike Idling.wav](https://freesound.org/people/lmbubec/sounds/119455/) |
| `motorcycle-loaded.wav` | Honda CRM 250 onboard engine, 24.65–26.36 s | [martian, motorbike crm 250 cc onboard ride pullaway.wav](https://freesound.org/people/martian/sounds/148868/) |
| `scooter-idle.wav`, `scooter-loaded.wav` | Automatic scooter recorded in Jakarta, 36.64–39.19 s and 103.83–105.62 s | [Kang_Alpin, Automatic Scooter Engine](https://freesound.org/people/Kang_Alpin/sounds/676835/) |

### Model and powertrain recordings

The standalone WAV edits retain the license listed for their source. The times identify the source sections before loop overlap. The generator is `tools/modeling/build_ranwar_drive_recordings.py`.

| Game files | Recorded vehicle and source ranges | Creator and license |
| --- | --- | --- |
| `activa-{idle,loaded,high}.wav` | Honda Activa, exact generation unspecified. 5.58–7.16, 30.02–31.46, 36.90–39.10 s. | [Aash Gates, Activa Sound](https://commons.wikimedia.org/wiki/File:Activa_Sound.ogg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `rx100-{idle,loaded,high}.wav` | Yamaha RX100 from near idle through acceleration. 0.34–1.27, 2.97–3.75, 9.40–10.61 s. | [Marianoberna, Yamaha RX-100 accelerates to top speed](https://commons.wikimedia.org/wiki/File:Yamaha_RX-100_accelerates_to_top_speed.ogg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `enfield-{idle,loaded}.wav` | 2015 Royal Enfield Classic 350 recording. The related Bullet uses its own RPM, pulse shape and blend. 11.83–12.83 and 14.91–15.91 s. | [rsn267, 350cc bike firing](https://freesound.org/people/rsn267/sounds/274962/), [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `chetak-{idle,loaded}.wav` | Vespa two-stroke scooter donor. 2.53–3.28 and 3.46–4.39 s. | [derjuli, Vespa](https://freesound.org/people/derjuli/sounds/448131/), [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `bajaj-{idle,loaded}.wav` | Bajaj auto-rickshaw, exact fuel and trim unspecified. Idle 4.68–7.12 s and pull-away 9.06–10.02 s. | [kalhan, start and idle](https://freesound.org/people/kalhan/sounds/261051/) and [pull away](https://freesound.org/people/kalhan/sounds/261065/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `pulsar-{idle,loaded}.wav` | Retained four-stroke scooter idle texture (0.14–2.03 s of the edited file) and a Bajaj Pulsar 180 UG-3 load proxy (8.08–10.62 s) for the 135 LS. | [Kang_Alpin, Automatic Scooter Engine](https://freesound.org/people/Kang_Alpin/sounds/676835/), [CC0](https://creativecommons.org/publicdomain/zero/1.0/), and [Ashish j29, Pulsar2](https://commons.wikimedia.org/wiki/File:Pulsar2.ogg), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| `thar-{idle,loaded,high}.wav` | BMW 120d 2.0 L turbo-diesel four-cylinder donor, adapted for the Thar's 2.2 L mHawk. 0.10–2.89, 0.11–1.98, 0.10–1.94 s. | [GiocoSound, idle](https://freesound.org/people/GiocoSound/sounds/401552/), [low RPM](https://freesound.org/people/GiocoSound/sounds/401556/), [high RPM](https://freesound.org/people/GiocoSound/sounds/401551/), [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `light-diesel-{idle,loaded}.wav` | Light diesel donor, with separate modeled firing patterns for the Ambassador and Tata Ace. 3.68–6.35 and 26.47–28.56 s. | [BeeProductive, Car engine](https://freesound.org/people/BeeProductive/sounds/395586/), [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `diesel-bus-{idle,loaded}.wav` | Thermal bus field recordings. Underbody idle 1.47–4.45 s and rolling low-frequency section 461.08–463.09 s. | [bikesnbassboi, Bus Engine Idling](https://freesound.org/people/bikesnbassboi/sounds/540398/) and [ValentinPetiteau, Travel by city bus](https://freesound.org/people/ValentinPetiteau/sounds/608206/), [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `best-electric-{idle,loaded}.wav` | Lyon electric city-bus texture, exact bus model unspecified. Low-pass sections 259.65–263.35 and 350.75–353.10 s. The low layer plays during travel. | [ValentinPetiteau, Travel by electric bus](https://freesound.org/people/ValentinPetiteau/sounds/608204/), [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |

The BEST EV voice combines the recorded bed with two speed-linked traction-motor orders and a changing tonal balance on load and deceleration. The combustion voices crossfade recordings at measured firing rates with a model-specific cylinder pulse. Geared vehicles use estimated shift points, and CVT voices change continuously. Sources for calibration include the [Mahindra Thar BS6 owner’s manual](https://mvault-cloudfront.mahindra.com/2025/08/26/Owners-Manuals/Thar-BS6/thar-BS6-owner-manual.html) and the [BYD K7 platform cut sheet](https://en.byd.com/wp-content/uploads/2019/07/4504-byd-transit-cut-sheets_k7-30-lr.pdf#page=2). The North American cut sheet establishes the K7 traction architecture. The Mumbai motor orders and the other modeled profiles are gameplay approximations.

Engine synthesis and sample-loop references reviewed on GitHub include [engine-sim](https://github.com/ange-yaghi/engine-sim), [VehicleNoiseSynthesizer](https://github.com/ATG-Simulator/VehicleNoiseSynthesizer), and the [openmcm2 source credits](https://github.com/crspytopgn/openmcm2/blob/main/freepack/CREDITS.md). Ranwar uses its own runtime implementation and the recordings credited above.
