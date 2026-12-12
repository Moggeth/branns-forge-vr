# Brann's Forge smithy kit: handoff

## Rebuild

Run from this directory with Blender 4.5 on PATH. The builder writes the outputs alongside the script.
```
blender --background --factory-startup --python build_smithy.py
```
The seeded base builder writes the original architecture kit, textures and a layout preview. Set `SMITHY_NO_PREVIEW=1` to skip rendering. The furnace, anvil and sign in that preview are legacy layout references. Their current exports come from `build_hearth.py`.

## Copperpot station

Use Blender 4.5.13 with the bundled NumPy. These commands stage outputs under the repository's ignored `logs/` directory. Review the GLBs before copying them to `godot/assets/smithy/`. Preserve each installed model's matching `.glb.import`.

| Blender script | Staging folder | Runtime assets below `godot/assets/smithy/` |
| --- | --- | --- |
| `build_hearth.py` | `logs/hero-hearth` | `smithy/anvil.glb`, `smithy/furnace.glb`, `smithy/sign.glb` |
| `build_forge_reredos.py` | `logs/forge-reredos` | `smithy/forge_reredos.glb` |
| `build_foundry_door.py` | `logs/forge-reredos` | `fixtures/foundry_door.glb` |
| `build_smith_tools.py` | `logs/smith-tools` | `brann/hammer.glb`, `fixtures/workpiece.glb` |

Run a builder with `blender -b --factory-startup --python-exit-code 1 -P build_hearth.py`, substituting the script name as needed. The hearth reuses the primitives and material setup before `ASSETS = []` in `build_smithy.py`. Set `HEARTH_PREVIEW=anvil` for a close-up or `HEARTH_PREVIEW=1` for a wide view. `SMITH_NO_RENDER=1` skips the tool contact sheet. The fixture jobs are documented [separately](../fixtures/HANDOFF.md).

Run `blender -b --factory-startup --python-exit-code 1 -P verify_station.py -- --station-only` after installing these GLBs with the matching main hall. Omit the final two arguments to check the character's mouth as well. The station check casts rays at the hammer face, both sides of the hot steel and the support plane across ten combinations of `Drawn` and `Struck`. It checks the rear hall, fitted door, arch and chimney socket independently.

### Fit and review notes

The hall and the door move independently. At tier four, the moving door group disappears but both the reredos and the hall remain. A crossbar at y = 1.25 m once blocked the doorway, and the old door showed sky through the jambs and centre. Test the actual hall with the closed and open gate. The two recessed backing boards now close the gaps. The flue collar seats 10 mm inside the hall socket at y = 3.25 m.

Use a disposable Godot project to inspect the installed surfaces with the real sky and filmic tone mapping. Without sky reflections the polished anvil looks black. If editor imports contend with simultaneous Blender jobs, preview GLBs through `GLTFDocument.append_from_file` and `generate_scene` in that disposable project. In the December 2026 pass, an isolated editor reimport took 250.715 s while a direct Mobile-renderer scene review took 4.487 s. A preview still needs a final game import check. Godot generates tangent space for normal-mapped meshes. Keep `meshes/ensure_tangents=true` in the import settings.

After rebuilding the main hall or modular bays, run `python align_timber.py PATH/TO/main_hall.glb PATH/TO/hall_bay.glb` on the exports before installing them. This writes metre-scaled UVs along the length of individual plain timber members. The same oak texture follows the long axes of posts, horizontal plates and diagonal braces. End caps and carved panels keep their original mapping. A version tag makes the finishing pass safe to repeat.

Run `blender -b --factory-startup --python-exit-code 1 -P build_forge_reredos.py` for the Foundry doorway surround. Outputs under `logs/forge-reredos/` include the textured GLB and two studio views. The fitted asset sits at (0, 0, −7.32) with its front toward +Z. Its bronze flues, caged coals and anvil crest frame the playable doorway. The clear opening is 3.04 m wide by 2.84 m high. The game keeps the arch in place when the Foundry doors open.

Run `blender -b --factory-startup --python-exit-code 1 -P build_smith_tools.py` for Brann’s cross-peen and hot workpiece. The builder writes both GLBs, geometric measurements and a contact sheet in `logs/smith-tools/`. Brann and the starter tool use the same hammer. Its polished face is centred at (−0.2285, 0.48, 0) in Godot metres. The billet's `Drawn` key lengthens and thins the tip while its worked patch stays at (0, 0.035, 0). Rebuild the [packed character](../brann/HANDOFF.md) after installing a new hammer.

For packed metal and roughness maps, set the Blender image to Non-Color **before** writing generated pixels. An early tool export reset all four hammer roughness maps to black when the colour space changed after the write. Inspect the embedded green roughness channel and polished highlights in the re-imported GLB.

Keep `gltf/embedded_image_handling=2` in the Godot import settings for both tools, the character and the arch. A fresh editor import otherwise extracts embedded textures next to the models, and transferring the imported scene cache alone can then leave the arch without its material textures. A clean verification project needs only the four GLBs and their matching import settings in its asset directory.

## Axes / origin (all assets)
- Godot: Y up, **+Z faces the viewer/player**, origin on the floor (y=0) at the footprint centre. `sign.glb` is the one exception: it is centred on its own origin.
- Geometry is authored in Godot coordinates. The helper `g2b(x,y,z) -> Blender (x,-z,y)` converts them, and the exporter uses `export_yup`, so no rotation is needed after import.
- Scale is 1 unit = 1 m. Every asset has a root node, then mesh children joined per part, with `material_index` per material.

| File | Root node | Mesh nodes | Key measurements (m) |
|---|---|---|---|
| cradle.glb | Cradle | Cradle_Body, Cradle_Drawer (slides +Z), Cradle_Nameplate | W 1.55 (x ±0.775), D 0.72 (z ±0.36), top slab 0.84–0.89, oxblood bed top 0.91, low saddle rims ≤0.955, nameplate face z=0.38, y=0.80 |
| hall_bay.glb | HallBay | HallBay_Body, HallBay_Lamp (+ empty HallBay_LampLight_Socket at y 3.47) | x −3..3, z −3..3; posts 0.26 sq at (±2.85, ±2.85); tie/eave beam underside 3.30; ridge 5.45; lantern top ≈6.6; lamp bottom 3.18 |
| furnace.glb | Furnace | Furnace_Body, Furnace_Fire | Width 1.90 m and depth 1.25 m. Coal bed pivot at (0, 0.95, 0.40), mouth centre y = 1.15, chimney collar top y = 3.26 |
| anvil.glb | Anvil | Anvil_Body, Anvil_Stump | Stump top y = 0.70, metal face y = 1.22, horn tip x = 0.76. The billet strikes 0.08 m left of the local centre |
| dummy.glb | Dummy | Dummy_Body, Dummy_Target | 2.05 tall, base cross 1.1; chest 0.62 W, target disc r 0.20 at y 1.32, z 0.205 |
| bench.glb | Bench | Bench_Body | 1.55 × 0.85 × 0.95; shelf at 0.25; peg-joined legs |
| sign.glb | Sign | Sign_Body, Sign_LetterField | Frame 1 m square with hanging eyes and drop finial. Leave space for 1.18 m total height. Label surface z = 0.035 |
| court_tile.glb | CourtTile | CourtTile_Body | 2 × 2, slabs top at y ≈0.03, mortar bed 0–0.01. Sink it 0.02 into the ground or snap it to a 2 m grid |

## Materials (shared names across files; Godot dedups on import)
`M_Oak_Worn`, `M_Oak_Carved` (darker carved and stained oak), `M_Iron_BlueBlack`, `M_Steel_Trim`, `M_Copper_Worked` (hammered, with patina in the hollows), `M_Bronze_Lamp`, `M_Oxblood_Lining`, `M_Slate_Roof` / `M_Slate_Roof_Band` (one darker course), `M_Stone_Blackened`, `M_Soot`, `M_Flagstone`, `M_Mortar`, `M_Straw_Stitched`, `M_Rope`, `M_Canvas_Target`, `M_Fire_Luminous` (emissive heat gradient: white-gold root to deep red tip, along U), `M_Coal_Embers` (emissive cracks), `M_Glass_Hearthlight`, `M_Slate_Field`.

Textures are procedural, tileable PNGs in `textures/` at 512² (colour plus `_n` normal map). They are also embedded in each glb. UVs use box projection at 1 m per tile (2 m for slate and flagstone) with a random offset per part, so neighbouring timbers don't repeat the same grain. `T_Flagstone` is a repeatable 2 m ground material on its own.

## Modularity
- **HallBay** repeats along X at a 6 m pitch. There are no walls on any side, so both x ends and both ±Z aisles are open. Posts and trusses sit 0.15 m inside each x end, so adjacent bays form **paired twin posts and trusses** at the joins, with no coincident faces. The eave beams, slate courses, ridge roll, rafters (0.75 m pitch) and ridge cresting (0.5 m pitch) all line up across the seam. There is no floor and no collision mesh; add collision in Godot for the posts only.
- Arched knee braces come down to y 2.75 within 0.7 m of each post. The clear headroom everywhere else is ≥3.30, and the lamp bottom is at 3.18.

## Motions / FX
- `Cradle_Drawer`: slide +Z up to 0.25 m.
- `HallBay_Lamp`: sway pivot at the chain top (0, 5.17, 0), ±3° slow pendulum.
- `Furnace_Fire` carries fourteen tapered flames, a heat sheet and a coal bed. `forge_fire.gd` attaches to the GLB root and assigns `forge_flame.gdshader` to the luminous surface. Eight axial subdivisions let the tips flex independently. The script drives three emission levels, twenty soft cinders and a single shadow-free light. Check that material names survive import when rebuilding the mesh.
- `Dummy_Target`: a separate node so it can be swapped or "repaired", or given a hit wobble.

## Courtyard lighting, wayfinding, placement spec
- **Key**: a low warm sun (≈5600 K tinted to #FFCC99), 35–55° elevation, from the open aisle side. Ambient is a blue sky fill at about 0.5.
- **Hearth** uses one 4.5 m warm light at a base energy of 1.8 with flicker.
- **Bay lamps**: one per bay at the `HallBay_LampLight_Socket` marker. Use an OmniLight #FFA64D, range 5 m, energy 0.8, no shadows. Mobile budget: at most 4 lights reaching any surface, so lights in alternating bays can stay off when bays repeat.
- **Hierarchy**: stations read as copper and fire-lit; architecture as oak and slate; ground as neutral flag. Keep station props within 1–8 m sightlines, and keep display items on the cradle at 0.91 m with nothing above 0.955.
- **Wayfinding**: mount one `sign.glb` (scaled 0.5–0.6) per station on the eave beam (y ≈2.6–2.8, face +Z toward the aisle), or on a post at 1.7 m. The copper nameplate on the cradle and the hearth glow serve as secondary beacons.
- **Placement in one bay** (bay-local): furnace (−1.7, 0, −2.1) facing +Z; anvil (−0.9, 0, −0.3), 1.2–1.5 m in front of the mouth, horn +X; handoff bench (1.5, 0, −2.2); armoury cradle (1.4, 0, 0.9); dummy at an aisle edge (−2.2, 0, 1.6), with ≥1.5 m clear swing radius. Keep a 1.6 m walking aisle through x.

## Known limits
- **Open defect (hall_bay):** the common rafters (0.75 m pitch) sit about 0.1 m too high and show through the slate on the roof's top face, as `preview.png` shows. To fix, change the rafter centre offset `rise / 2 + 0.10` to `rise / 2 - 0.04` in `build_smithy.py` and rebuild. The underside view from the courtyard is correct.
- Geometry is generated, not hand-sculpted. Wear lives in the textures and bevels; there is no edge-mask AO bake or lightmap UV2. Set Godot import to generate UV2 for LightmapGI if you need it.
- File sizes are 0.4–4 MB, mostly embedded 512² PNGs that are duplicated per file. For production, import once and convert to a shared material library or ETC2/ASTC.
- The fire is opaque emissive, with no alpha flame shader; the flicker is driven from the script.
- The reference smithy's shell-trim and embellishment pack was not delivered because of the time limit. The `arc()`, `box()` and `rivet()` helpers in the builder are reusable for it.
- The preview's lighting comes from Blender EEVEE, not Godot Mobile, so expect lower contrast in-engine.
