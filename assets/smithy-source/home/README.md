# Forge Yard

The [native smithy](../../../docs/NATIVE-SMITHY.md) starts at the edge of the sun court. The seven bronze lines lead to the expedition gates. The stained-glass armory is east and the four garden trips are on the west side beside the practice lane. The mill is part of the scenery. It sits outside the walkable yard.

![The guild hall](hall.jpg)
![The seven paths](garden.jpg)
![The stained-glass gallery](gallery.jpg)

## Rebuild

Use Blender 4.5.13. Copy one builder to a scratch directory under `src/` and create sibling directories `input/` and `output/`. Run from scratch with `blender -b -t 3 --factory-startup --python-exit-code 1 -P src/build_courtyard.py` and substitute the builder as needed. Keep generated textures, intermediates and previews in scratch. Only the GLBs in the following table go into `godot/assets/smithy/`.

| Builder | Destinations |
| --- | --- |
| build_main_hall | grounds/main_hall |
| build_hearthroom | home/hearthroom |
| build_courtyard | home/courtyard |
| build_garden | home/bower, home/verge, home/orchard_tree |
| build_forge_valley | landscape/forge_valley |
| build_highmill | home/highmill |
| build_banners | home/garland, home/guild_banner |
| build_screen | home/apse, home/easel |
| build_vaulthouse | home/gallery_entry, smithy/hall_bay |
| build_fittings | fixtures/furniture_plaque, smithy/bench, smithy/cradle, smithy/sign |

Only the hall needs an input. It reuses structural joinery from the previous hall. Run the following from the repository root with an empty scratch directory and an existing input subdirectory. Use a binary write for the GLB.

```sh
python -c "import pathlib,subprocess; pathlib.Path('scratch/input/main_hall.glb').write_bytes(subprocess.check_output(['git','show','da30195:godot/assets/smithy/grounds/main_hall.glb']))"
```

Run `python assets/smithy-source/home/soundscape.py godot/home` with Python 3 and NumPy to regenerate the three 24-second loops. They play through the weather adapter and respect sound mute, visibility and zone travel. The canopy quiets at night and in rain.

## Import and review

Use Godot 4.7.2. Keep the tracked import settings. For new GLBs select embedded compressed textures (`gltf/embedded_image_handling=2`). The default extracted-image mode left missing PNG references when transferring the scratch import. Use a real editor import and check the log for resource errors even on exit code zero. Preserve UV2 pin weights on the cloth. Keep the garden's vertex alpha for wind and multiply the hearthroom's authored RGB into its albedo.

Run these commands from the checkout. For repeatable timings use separate absolute log paths in an existing ignored directory. Exit an interrupted diagnostic with Ctrl+C in its own terminal. No service, VR session or paid voice call is required.

```sh
godot --headless --xr-mode off --editor --import --path godot
godot --headless --xr-mode off --audio-driver Dummy --path godot --script res://smithy_checks.gd -- --world-builder-preview
godot --headless --xr-mode off --audio-driver Dummy --path godot -- --weather-game-check
godot --headless --xr-mode off --audio-driver Dummy --path godot -- --workshop-check
godot --xr-mode off --audio-driver Dummy --fixed-fps 30 --path godot --script res://forge_yard_art_review.gd -- --world-builder-preview
godot --xr-mode off --audio-driver Dummy --fixed-fps 30 --path godot --script res://home_review.gd -- --world-builder-preview --brann-review-output=C:/Temp/forge-film
```

The last command writes 786 numbered JPEGs at 1600 × 900. Add `--proof` for sparse frames. Encode at 30 fps. `HOME_TOUR` reports the three contact frames for sound editing. This is an offline camera path through the live scene. Quest data and voice stay offline, so the ledger can be blank.

The December rebuild passed 2,265 walking probes including both sides of the old arch, all nine bays, four travel buttons, three growing aisle ends and 127 test addresses. The 19-view desktop review on an RTX 3080 Ti measured 271 draws and 589,013 primitives at arrival, previously 295 and 426,660. Smaller garden batches increased arrival cost to 272 and 597,012. Retain the combined batches. These figures do not establish stereo frame time.

## Troubleshooting

- If slate covers the mosaic, check the radial cutout in `build_hearthroom.py`. Projecting entire stones from inside the circle made triangles across the centre. Skip inner stones and keep the grout just above the ground.
- If the ledger stripes as you move, check the 5 mm recess behind the painted field in `build_fittings.py`. The two original front faces were coplanar.
- If the review reports leaked WAV playback, allow its last strike players to stop before quitting. Inspect with `--verbose`. A test once printed a clean result after a script error. Reject any `SCRIPT ERROR`, `SHADER ERROR` or resource error.
- If a banner is rigid, check UV2 and the surface names before rebaking. Keep the short textile shader pass separate from lengthy preview renders. The first combined pass reached its time cap before the wind shader was complete.
