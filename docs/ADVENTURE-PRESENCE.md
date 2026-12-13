# Adventure · hands, boots and the field folio

This is the single-player Godot game opened by Brann’s Forge Launcher. The multiplayer client, saved inventory format and service are unchanged.

![Adventurer and Orchard worker walking, crouching and carrying on a measurement grid](adventure-presence/motion.webp)

This six-second rehearsal uses the game rigs in a Godot test scene. The grid and footprints make it easier to see when a boot takes weight. The player turns, leans and bends at the hips and knees. Soles follow the support under them, including sloping ground, moving platforms and Little Orchard’s local gravity. The leather cuffs follow the shins. Stitches, brass fittings and a swinging belt charm move with the body.

## Try it

- Walk slowly, stop halfway through a stride, turn in place and crouch. Look down at the boot that stays planted. Try crossing a bridge and stepping onto a bank.
- Pick up a small flower, an apple and a piece of lumber. The glove curls differently for each. The game uses tracked finger data when available and five grip shapes otherwise.
- Watch a worker finish a job, look around and set off with a log. Their boots have separate ankle joints. The log rides the shoulder and the hand follows its curved surface. Show Brann a material while he listens.
- Listen for the difference between a landing on sand and a step on timber. Loose pieces settle against the ground, and confirmed collections move towards you. Reduced motion suppresses the extra bursts and pickup flights.

## Open the folio

In VR, lift the belt pouch, use the two selector buttons and grip a sample from the tray with your free hand. Lower or release it to close. On desktop use **P** to open and close, **comma** and **period** to turn pages and **E** to take one. **I** still opens the guide.

![In-game field folio showing a haunted bone, next upgrade and ready stamp](adventure-presence/folio.webp)

The left page shows how many pieces you can take. The right compares what you own and what you’ve already offered with each recipe. A **READY** stamp means you have enough to complete that offering. Finish the donation at the workshop. An existing donation counts only for the matching tier and recipe.

![Ten inventory materials, a star gem, star iron and a magical seed](adventure-presence/goods.webp)

## Run and inspect

For normal play, start the Windows launcher and exit through the game menu. For a repeatable offline check, use an imported Godot 4.7.2 project. Run the following from the repository root. Supply `--godot <console executable>` for a custom engine location or `--project <path to godot folder>` to exercise another installed copy.

```powershell
python scripts/check_adventure_presence.py
python scripts/check_adventure_presence.py stride presence worker_boot reward folio presence_scene
```

The first command runs 27 checks, two at a time. Each timestamped folder in `logs/` holds per-case engine logs, captured output and a combined `results.json`. A timeout, missing completion message, script error or failing process fails the run. Investigate the first error in that case’s log before rerunning its name. The scene check visits 18 arrivals and compares consecutive planted positions at the actual boot. It fails above 2 mm of movement per sample. This covers a short walk at each spawn. Longer routes still need playtesting.

For the review sequence and model stills, use a desktop renderer. These scripts exit after capture and write to `outputs/presence/`.

```powershell
$godot = "tools/godot/Godot_v4.7.2-stable_win64_console.exe"
& $godot --xr-mode off --audio-driver Dummy --fixed-fps 24 --path godot --script res://presence_review.gd
& $godot --xr-mode off --audio-driver Dummy --fixed-fps 24 --path godot --script res://folio_review.gd
& $godot --xr-mode off --audio-driver Dummy --resolution 1280x900 --path godot -- --capture-workshop-tier=2 --capture-desktop-folio "--capture=$PWD/outputs/presence/desktop.png"
```

The offline checks use simulated poses. Verify hand reach, quick turns, audio balance, controller vibration and comfort on a headset. The checks do not measure headset frame rate.

## Editing the rigs

The final GLBs ship with the game. To reproduce the surgery, obtain the original player and worker GLBs from commit `b758b74`. Run `python scripts/split_boot_cuffs.py original-player.glb new-player.glb` and `python scripts/bind_worker_boots.py original-worker.glb new-worker.glb` with separate input and output paths. Keep the original textures with the model, refresh the Godot imports and run the checks above. Do not run the conversions twice on a finished rig.
