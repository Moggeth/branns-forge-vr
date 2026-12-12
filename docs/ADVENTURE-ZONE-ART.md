# Adventure world art

The early props stood out at arm’s length. Cups still showed tea after a sip, carts slid on stationary wheels and the Prism Vault closed with a blue rectangle. In two night rooms, most of the scenery disappeared into the dark.

[Watch the 3.6 second gameplay loop](adventure-zone-motion.webp) for the ore cart, drum, chimes and molten channel. The four panels were captured in Godot at a fixed 20 frames per second.

## Before and after

The left column shows the previous game and the right shows this pass. The cameras use matching local coordinates. The first sheet shows the Quarry, Kitchen, Glade and Hollow.

![Ore cart, tea, mushrooms and bridge before and after](adventure-zone-props.jpg)

The second sheet shows the Foundry, Highlands, Archive and Creek.

![Molten channel, ruined gate, Archive and Creek pump before and after](adventure-zone-light.jpg)

## What to look for

| Destination | Changes |
|---|---|
| Forge Yard | Gold motes rise at the hall entrance. The common goods bench has a patterned matchbox sleeve around the sliding tray. |
| Sandstone Quarry | Wheels roll along sleepers. Metal seams cross the ore and dust curls past the stone breach. |
| Enchanted Kitchen | Herbs hang overhead. Steam curls above the hearth and leaves the cup until it refills. |
| Pinewood Ruins | Sunbeams catch pollen over the mist. Look for a broken fence, ivy and timber barricade. |
| Mushroom Glade | Harvestable clusters have varied caps and stems. The drum flexes on touch. Spray at the waterfall meets the pool lilies. |
| Crystal Hollow | A rope bridge crosses the glowing chasm. Chimes swing separately. Each seal brightens when solved and the lattice clears when both wake. |
| Sky Garden | A pennant, seeds and cloud streaks show the wind. Touch the control to turn its wheel and toggle the mill. |
| Ember Foundry | Cooling crust moves over molten channels. Sparks rise past chains while ash falls. |
| Orchard Highlands | Individual stones line the broken arch. The wall crumbles at the ends. Blossom drifts across the apple walk. |
| Gloamfen | Pale spore clusters stand above the mist. Wisps wander beyond the boardwalk. |
| Starfall Ridge | Ring anchors, exposed crystal deposits and drifting glints mark the ridge below shooting stars. |
| Cloudbreak Keep | Flowers with layered petals and new anchor fittings stand above moving cloud banks. |
| Orchard Planet | Tapered rain and tumbling six-armed flakes fall towards the globe. Cold regions still turn rain into snow. |
| Glowroot Grotto | Lanterns pick out the vaulted room and fern beds. Caps expand and brighten near a fairy. |
| Starlace Archive | Bookcases, a lit carpet edge and jewelled seals lead to the opening gate. |
| Moonwater Causeway | Moonlight, rippled water, lilies and inset runes make the stepping route visible. |
| Ember Gallery | Liquid vessels have distinct bodies and fittings. The room stays dark for the lamplighting puzzle. |
| Ember Creek | A turning flywheel sits beside the copper pump. Lanterns mark the gate and the carved shrine beyond it. |

## Run the checks

Use Godot 4.7.2 from the repository root. These PowerShell examples assume the console executable is on PATH as `godot`. Import once on a fresh checkout. The diagnostics run offline and exit automatically. Ctrl+C stops a foreground run.

```powershell
New-Item -ItemType Directory -Force logs | Out-Null
godot --headless --xr-mode off --path godot --import --log-file "$PWD/logs/zone-import.log"
$preview = @('--world-builder-preview', '--orchard-planet-preview', '--experimental-fuel-combat')
godot --headless --xr-mode off --audio-driver Dummy --path godot --log-file "$PWD/logs/zone-craft.log" --script res://zone_craft_checks.gd -- @preview
godot --position -2800,-1800 --resolution 800x500 --xr-mode off --audio-driver Dummy --path godot --log-file "$PWD/logs/zone-render.log" --script res://environment_art_review.gd -- @preview --review-craft
```

Look for `ZONE_CRAFT_RESULT` with 52 checks and `ENVIRONMENT_ART_REVIEW` with 18 destinations, 69 images and no failures. Inspect both logs for script and shader errors. The render needs a GPU. Check the PNGs and `outputs/environment-art-review-craft/result.json` for camera positions and active effects. The fuel flag enables the field required by the Creek puzzle. In fairy mode M opens the map and N opens discoveries.

## Rendering and interaction notes

These captures compare `6618c08` with `a1e405b` on Godot’s Mobile renderer at 1200 × 750. Across the original twelve destinations the median frame draw count at identical eye-level cameras went from 574.5 to 416. The Quarry went from 631 to 446 and the Foundry from 353 to 220. The counters include the shared world view. Culling and animation vary between frames. They do not measure GPU time, headset frame rate or comfort.

The Grotto’s sampled mean luminance went from 0.031 to 0.147 and the Archive’s from 0.029 to 0.134 on the same 0–1 scale. Their cameras moved with the rooms. The three fairy walks and Ember Creek now sit at world Z 260 beyond hidden Orchard terrain. The planet camera follows local gravity.

Procedural meshes and shaders live in `godot/zone_craft/`. Keep resource health, targets and puzzle state on the existing gameplay nodes. Arch collision uses the rendered stone corners. Atmospheric meshes opt out of weather overlays. The weather cycle blends towards the authored outdoor palettes. Reduced motion suppresses touch bursts, chime swings and drum deformation. Check a physical headset separately for stereo depth, legibility, reach and performance.
