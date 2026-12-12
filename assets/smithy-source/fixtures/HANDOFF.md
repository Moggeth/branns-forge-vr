# Brann's Smithy: fixtures handoff

From this directory run the following with Blender 4.5.13. It uses the bundled NumPy and writes self-contained GLBs next to the script.

```
blender -b --factory-startup --python-exit-code 1 -P build_fixtures.py -- build_bucket build_lever build_pouch build_gloves build_plaque build_billet build_mini1 build_mini2 build_mini3 build_mini4
```

The foundry door now has its own [fitted builder](../smithy/HANDOFF.md). The small coal ingot and the animated hot workpiece are separate. Review the ten named exports before copying them to `godot/assets/smithy/fixtures`. The armory lamp and ground path have separate yard finishing passes.

Run `preview.py` after building the fixtures to assemble the scaled contact sheet. The preview uses the installed Foundry door and falls back to the installed lamp when there is no local export. Unknown fixture job names and failed exports now cause a nonzero exit with `--python-exit-code 1`.

A repeat build of all ten props using two Blender threads matched the commissioned geometry, normals, materials and embedded texture bytes. Raw GLB hashes differed. Comparing the buffers showed triangle order changes in eleven primitives and UV deltas up to 0.000000239. For repeatability checks compare oriented triangles modulo cyclic rotation and face order, and use a UV tolerance of 0.000001. Retain exact texture checks.

## Conventions
- Units are meters, Y is up, and the front faces +Z. In Blender I modeled with the front facing -Y; the glTF exporter converts it.
- All textures are made by code (FFT noise, Voronoi, wood grain, etched-copper knotwork, patina, rust, leather grain). They are 256 px colour maps plus normal maps, saved as JPEG inside each GLB. The working PNGs are in `_tex/`.
- Shared materials: `oak`, `oak_carved`, `walnut`, `copper` (etched and patinated), `copper_plain`, `iron`, `steel`, `brass`, `leather`, `rope`, `thread`, `enamel`, `text`, `stone`, and the glowing materials `teal_glow`, `bomb_glow`, `lamp_glass`, `fire`, `hot`.
- Small repeated parts (rivets, stitches, studs, coins, rings, straps, text) are merged into one mesh each. Each asset uses about 3–6 materials.
- The upgraded fixtures carry packed roughness and metal maps plus normal maps. The materials named by the v2 remap apply only to the ten workshop pieces.

## Assets
| File | Origin | Notes |
|---|---|---|
| bucket.glb | floor centre | Turned-stave oak pail (open). Radius .23 at the bottom and .29 at the top, height .30. Two iron hoops, copper ears. The iron bail handle with its walnut grip rests against the front side. Copper medallion on the front, coins inside. |
| lever.glb | bottom pivot (axle at y≈.03) | Iron base and arms. Copper grip .22 wide, centred at y=.5, with iron wraps and brass rivets. |
| pouch.glb | belt point | Leather body .30 wide, base −.23, gathered neck top .08. Rope drawstring with brass toggles, flap with stitches, buckle, belt loop and belt stub on the back (−Z). |
| gloves.glb | stand | Empties `gauntlet_L` and `gauntlet_R` sit at x=∓.14 / ±.14, y=.035 (wrist). The knuckle bar is at y=.30. Etched copper cuff with glowing teal bands and scrollwork. Glowing bomb core in a bezel with a fuse, brass canisters. Walnut and iron stand with copper cradles. |
| foundry_door.glb | floor centre | Ebonized vertical leaves, riveted iron, copper botanical hinges and recessed light stops. See the [station handoff](../smithy/HANDOFF.md) for measurements. |
| furniture_plaque.glb | panel centre | Writing face at x and y ±.5, flush at z=0. Total depth .075 (frame lip +.015 forward, back −.06). Charcoal enamel, copper corner bands, brass fasteners. The runtime supplies the active ledger, controls and item names on the clean face. |
| coal_billet.glb | centre | Uneven ingot .23 × .07 × .14 with glowing cracks (emission texture, strength 5). |
| armory_lamp.glb | chain anchor (top) | Chain, copper cap and 3 copper louvers, pear-shaped glass with a soft warm glow (strength 2), 6-bar iron cage, copper finial at −.55. |
| ground_path_{color,normal,roughness}.png | — | 512 px tiling flagstones with grass in the gaps. The normal map is OpenGL-style (+Y up). |
| mini_1…4.glb | plinth floor centre | All are .78 × .55 and no taller than .6. 1: basic hearth (stone, fire, copper hood, logs, kettle). 2: tinker workbench (gears, vise, shelf of jars, rope coil). 3: enchanted anvil on a stump with a teal rune circle and floating crystals. 4: active foundry (furnace, tilted crucible pouring molten metal, glowing ingot mould, gantry, anvil). |
