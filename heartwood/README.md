# Heartwood

A quiet season at the timberline. A standalone first-person browser game, separate from Brann's Forge: you are the valley's lumberer, with an axe, a creek, a lake boom and the old Timberline twin-bolt ballista.

## The loop

1. **Fell.** Walk up to a fir, cedar or birch and chop one notch until it goes. Girth sets the number of swings. The tree creaks, tips on its hinge and comes down away from you; the crown bursts on landing.
2. **Buck.** Hit the fallen trunk three times to limb it and buck it into 4.2 m logs.
3. **Haul.** Shoulder logs (two at first, four with the pack frame), roll them into the creek, and the current carries them down to the boom on the lake.
4. **Orders.** Lowwater Mill, the shingle-maker, the turner and the boatwright each want a species and a count. Logs that fill no order sell at the yard. When an order fills, the mill's tug takes the raft away down the lake.
5. **Workbench.** On the porch: honed bit (fewer swings), hand lantern, pack frame, long filament (wider Timberline spread that shears more trunks).
6. **Timberline.** Tow it on its skids (T), set it down facing a stand, man it (E), aim with your gaze along the chalked lane and loose. The filament shears every trunk between the bolts until the pair spends its energy. A bolt that strikes a trunk head-on buries itself.
7. **Replant and read.** Every felled tree gives seedlings; plant them (key 2) and they grow day by day. Stand at any stump and read its rings: every tree carries its own history, but all of them lived through the same droughts and fires, so the valley's past shows up across many stumps.
8. **Days.** About 16 minutes of daylight, a faster night. Rest at the cabin door in the evening to sleep and save. The game also saves itself every 45 s and when you leave.

## Controls

- Desktop: WASD and mouse (pointer lock, or drag to look where the page can't lock), click to swing or loose, E to interact, T to tow, 1 and 2 for axe and seedlings, J or Tab for the journal, Shift to hurry.
- Phone: left thumb walks, right thumb looks, the big button swings, the middle button interacts, the small top button tows. Play it sideways.

## How it's built

Plain ES modules, no build step. `three@0.186.1` loads from jsDelivr through the import map in `index.html`.

| File | What it does |
|---|---|
| `src/world.js` | Height field (valley, lake basin, creek channel, cabin pad), terrain and outer ranges, layered far silhouettes, water, sky, time-of-day palette |
| `src/trees.js` | Fir, cedar and birch built from code, two variants each with hi and lo LODs, instanced in 100 m chunks; notch decals, stumps, the falling-tree hinge simulation with a clip plane at the cut |
| `src/rings.js` | Per-tree ring histories on a shared valley climate, ring textures, and the stories shown when you read a stump |
| `src/logs.js` | Bucking, carrying, creek drift along the creek spline, the boom raft and the tug |
| `src/timberline.js` | Wraps the Timberline kit from `multiplayer/assets-source/timberline-twinbolt-20261003` (ballista, bolts, filament, fx): towing, manning, the shear sweep against trunks, the chalked aim lane |
| `src/cabin.js` | The log cabin, porch, workbench, chimney smoke, boom and landing |
| `src/player.js` | Input (keyboard, mouse, touch), walking and collision, the axe and shoulder-log viewmodels |
| `src/audio.js` | Recorded wood sounds from `multiplayer/public/assets/wood-audio` plus synthesised wind, creek, birds, crickets, owl, creaks, the Timberline twang and ratchet, and a sparse generative melody |
| `src/main.js` | Game state, orders, workbench, interactions, journal, save and load, the frame loop and adaptive resolution |

Assets: `assets/timberline_ballista.glb` and `assets/timberline_bolts.glb` are the Timberline kit's GLBs; everything else is generated at load.

## Run it locally

Serve the folder with any static server, for example `npx serve heartwood`, and open it. It needs network access to jsDelivr for three.js and Google Fonts.

## Visual fidelity

Level 2 target for the environment and felling: art-directed, painterly low-poly forest, golden-hour palette, flat-shaded crowns with wind. Captures so far are from headless Chromium (software GL). Not yet checked on a real phone or a Quest.
