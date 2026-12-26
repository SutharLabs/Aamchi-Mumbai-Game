extends RefCounted

const SECTIONS: Array[Dictionary] = [
	{
		"title": "Aamchi Mumbai Game",
		"body": "A SutharLabs playtest set in a stylized, present-day Ranwar, Bandra West, Mumbai.",
		"links": [
			{"label": "Project repository", "url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game"},
		],
	},
	{
		"title": "Map data",
		"body": "© OpenStreetMap contributors. The Ranwar routes, Bandra landmark locations and Sea Link alignment are available under the Open Database License 1.0.",
		"links": [
			{"label": "OpenStreetMap copyright", "url": "https://www.openstreetmap.org/copyright"},
			{"label": "ODbL 1.0", "url": "https://opendatacommons.org/licenses/odbl/1-0/"},
			{"label": "Source extract and preprocessing", "url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game/tree/main/assets/maps/reference/bandra-ranwar-modern-osm-2026-11-20"},
			{"label": "Derived route layout", "url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game/blob/main/prototype/world/layout.json"},
			{"label": "Bandra district facility sources", "url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game/blob/main/docs/BANDRA_FACILITIES.md"},
			{"label": "Bandra landmark and Sea Link map sources", "url": "https://github.com/SutharLabs/Aamchi-Mumbai-Game/blob/main/docs/BANDRA_LANDMARKS.md"},
		],
	},
	{
		"title": "Chapel Road photo reference",
		"body": "Bandra old house.jpg by Chandan Nandrajog, 28 October 2006, CC BY 2.0. Aamchi Mumbai Game adapted the gallery and stair forms into a simplified 3D streetscape study.",
		"links": [
			{"label": "Chapel Road photograph", "url": "https://commons.wikimedia.org/wiki/File:Bandra_old_house.jpg"},
			{"label": "CC BY 2.0", "url": "https://creativecommons.org/licenses/by/2.0/"},
		],
	},
	{
		"title": "Motion capture",
		"body": "The 100STYLE Dataset by Ian Mason, Sebastian Starke and Taku Komura (2022), licensed under CC BY 4.0. Aamchi Mumbai Game trimmed, normalized, resampled and retargeted clips for idle, walking, jogging and jumping.",
		"links": [
			{"label": "100STYLE dataset", "url": "https://www.ianxmason.com/100style/"},
			{"label": "Dataset archive", "url": "https://doi.org/10.5281/zenodo.8127870"},
			{"label": "CC BY 4.0", "url": "https://creativecommons.org/licenses/by/4.0/"},
		],
	},
	{
		"title": "Motion capture · running and impact falls",
		"body": "The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217. Aamchi Mumbai Game cropped and retargeted Subject 35 trial 18 and Subject 90 trials 16 and 17. The publisher permits commercial product use and restricts direct data resale.",
		"links": [
			{"label": "CMU Motion Capture Database and terms", "url": "https://mocap.cs.cmu.edu/"},
			{"label": "Subject 35 recordings", "url": "https://mocap.cs.cmu.edu/search.php?subjectnumber=35"},
			{"label": "Subject 90 recordings", "url": "https://mocap.cs.cmu.edu/search.php?subjectnumber=90"},
		],
	},
	{
		"title": "Drivable roadside vehicles (CC BY 4.0)",
		"body": "Hindustan Ambassador by rSquare, Tata Nano by BumpkinCZ, Mahindra Thar 4x4 by MB_Mahesh, Vintage Bicycle by VladNeko, and Mumbai Auto-Rickshaw by Bhushan. Adapted for scale, wheel and fork pivots, collision, and driving under CC BY 4.0.",
		"links": [
			{"label": "Hindustan Ambassador (rSquare)", "url": "https://sketchfab.com/3d-models/hindustan-ambassador-a84ef7126b2b43adb7b4b28a4d42e5fb"},
			{"label": "Tata Nano (BumpkinCZ)", "url": "https://sketchfab.com/3d-models/tata-nano-b40695a12723449dbdc5976700c8f1b6"},
			{"label": "Mahindra Thar 4x4 (MB_Mahesh)", "url": "https://sketchfab.com/3d-models/thar-4x4-66ee970b18014c98a1750064b65657b0"},
			{"label": "Vintage Bicycle (VladNeko)", "url": "https://sketchfab.com/3d-models/vintage-bicycle-1795f6e907634afda88fdaf45f67b279"},
			{"label": "Auto-Rickshaw (Bhushan)", "url": "https://sketchfab.com/3d-models/auto-rickshaw-3d-model-243d47a9453740fb9c2da8caa347267e"},
			{"label": "CC BY 4.0", "url": "https://creativecommons.org/licenses/by/4.0/"},
		],
	},
	{
		"title": "Street kiosk",
		"body": "Indian street shop by nayan pachori, CC BY 4.0. Aamchi Mumbai Game adapted its scale, placement and collision for a fictional Ranwar kiosk.",
		"links": [
			{"label": "Original Sketchfab model", "url": "https://sketchfab.com/3d-models/indian-street-shop-a7476a895cb841709ccbd5d9d8b96f36"},
			{"label": "CC BY 4.0", "url": "https://creativecommons.org/licenses/by/4.0/"},
		],
	},
	{
		"title": "Game engine",
		"body": "Godot Engine, licensed under MIT. The Windows package includes Godot-NOTICES.txt with the engine license and bundled third-party notices.",
		"links": [
			{"label": "Godot Engine license", "url": "https://godotengine.org/license/"},
		],
	},
	{
		"title": "Devanagari type",
		"body": "Noto Sans Devanagari. Copyright 2022 The Noto Project Authors. Licensed under the SIL Open Font License 1.1.",
		"links": [
			{"label": "Noto Devanagari project", "url": "https://github.com/notofonts/devanagari"},
			{"label": "SIL Open Font License 1.1", "url": "https://github.com/notofonts/devanagari/blob/main/OFL.txt"},
		],
	},
]

const VEHICLE_LICENSE_NOTICES := {
	"title": "Adapted vehicle licenses",
	"body": (
		"The following source models are used under CC BY 4.0. Aamchi Mumbai Game made these modifications.\n\n"
		+ "Bajaj Pulsar 135 LS by e-restrepo1114. Rebuilt the 2017 seat and grab rail, revised the clock faces, "
		+ "lamps and trim, and rigged the wheels and steering.\n\n"
		+ "Royal Enfield Classic 350 by Mansoor. Revised the wheels, chassis fit, exhaust, instruments, trim and "
		+ "controls for the Indian-market UCE model, and rigged the wheels and steering.\n\n"
		+ "Yamaha RX100 by Kamesh.Hamare. Revised the wheelbase, tires, fork and chassis fit, folded the stand, "
		+ "removed the crash guard, and rebuilt the instruments and lamp details."
	),
	"links": [
		{"label": "Bajaj Pulsar 135 LS (e-restrepo1114)", "url": "https://sketchfab.com/3d-models/pulsar-135-ls-2-accbf2048c9344718791588b70d2ebf8"},
		{"label": "Royal Enfield Classic 350 (Mansoor)", "url": "https://sketchfab.com/3d-models/royal-enfield-classic-350-f6495bfbffe443e89c499a2ba8766c88"},
		{"label": "Yamaha RX100 (Kamesh.Hamare)", "url": "https://sketchfab.com/3d-models/yamaha-rx100-7615fba3db6e4e1ebd0d11eac80a0050"},
		{"label": "CC BY 4.0", "url": "https://creativecommons.org/licenses/by/4.0/"},
	],
}
