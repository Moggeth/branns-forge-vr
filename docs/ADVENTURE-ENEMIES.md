# Enemies in motion

Watch the Warden's weight shift before the slam. The shoulders lift out of step, the body folds over planted fists and one arm releases before the other. The golem beside it keeps its short, solid stone legs and pushes off with a much smaller stride.

![Cinder Warden and quarry golem above a spore wisp and lamplighter ghost](enemy-motion/slams-and-spirits.webp)

The second loop shows Mossward, Prismwatch, Cinderkeep and a kitchen rat. Look for the scout's listening tilt, the crystal guardian's quick changes of focus, the heavy guard's slow settling breath and the delayed motion through the rat's six tail joints.

![Mossward and Prismwatch above Cinderkeep and a kitchen rat](enemy-motion/guardians-and-rat.webp)

These are five-second, 24 fps desktop Godot captures of the assembled actors. The fixture supplies travel distance, attack progress and a late hit so motions can be compared in place. Timings are compressed in the review. Play speed, damage, collision volumes, rewards and respawn rules stay with the game.

## What changed

| Enemy | Rig and performance |
| --- | --- |
| Cinder Warden | The enlarged stone proxy becomes a 27-joint kiln keeper. Its crown, jaw, copper shutters, hands and knees move independently. The core heats up as the ground mark counts down. |
| Quarry golem | The imported stone model keeps its armour. Forearm plates and hands now follow elbow pivots. Both arms solve toward the floor at contact. |
| Spore wisp | A 22-joint flower-like flier folds its petals before diving. Eyelids, feelers, translucent fins and root tendrils follow through. Gloamfen has a slower hover than Mushroom Glade. |
| Ghost | The stiff sheet becomes a hooded lamplighter. It reaches as it closes, shields its face near fire, then unravels from the hem when defeated. Planet ghosts follow the planet attack clock. |
| Rats | Three coats, ears, eye highlights, a sniffing muzzle, alternating planted paws and a jointed tail. Distant swarms bake the same rest geometry into a shared MultiMesh. Only respawning rats retain restoration copies. |
| Skeleton guardians | Three distinct head and torso performances sit on top of the imported clips. New Jaw bones move the lower teeth, chin and hinge struts. The existing feet, recoil and dismemberment systems still run. |
| Orchard Ent | An awakened tree looks around, taps its branches and coils into a sweeping strike. Its face points along the local +Z pursuit direction. |

## Compare the poses

Read each row from left to right. The first view is the previous model at rest, followed by the current model at rest, gathering and making contact. The rat's last two frames show the start and peak of its quick nip.

![Five rows comparing the original, updated, gathering and contact poses](enemy-motion/comparison.jpg)

The guardian faces below use the same geometry at rest and during a call. The three skins now have 14 joints each. The original animation channels are unchanged.

![Close-ups of the listening and calling poses of the three guardians](enemy-motion/guardian-faces.jpg)

The zone review travelled to 15 enemy and location combinations on the ten maps with these fixed encounters. It used two camera angles per encounter. Here are eight of those views. The Ent is created on demand and tested separately in the Orchard.

![Eight Adventure encounters in their own lighting](enemy-motion/encounters.jpg)

## Run the checks

Use Godot 4.7.2 with local imports ready. From the repository root, substitute the console executable for `godot` if needed.

```sh
godot --headless --xr-mode off --audio-driver Dummy --path godot --script res://enemy_motion_checks.gd
godot --headless --xr-mode off --audio-driver Dummy --path godot --script res://guardian_personality_checks.gd
godot --headless --xr-mode off --audio-driver Dummy --path godot --script res://world_builder_ents_checks.gd -- --world-builder-check
godot --xr-mode off --audio-driver Dummy --fixed-fps 24 --path godot --script res://enemy_motion_review.gd -- --world-builder-preview --experimental-fuel-combat --enemy-reel
```

The last command needs a GPU. Replace `--enemy-reel` with `--enemy-habitats` for the travel pass. Omit both to capture only the studio poses. PNGs go under `outputs/enemy/`. The review exits on completion. Use `--log-file` with an absolute path to keep a console run's engine log. The existing Animation Lab also cycles through the Warden and wisp.

The flat-floor check samples both hands and feet at 12 idle offsets. At progress 0.725, the measured Warden knuckles ranged from 7 mm below to 11 mm above the floor. The golem stayed within 3 mm. Over 480 headless samples per actor, mean pose cost on the development PC was 40.5 µs for the Warden, 8.3 µs for the golem, 11.2 µs for the wisp and 12.7 µs for a rat. These measurements cover the CPU pose function only. Slopes, stereo rendering cost and headset comfort still need a device pass.

## Editing the rigs

- The four distance-driven rigs live in `godot/enemy_motion/`. Sample absolute local transforms. Keep detachable mesh leaves below persistent pivots. A restored character must be able to seek straight to any pose.
- The two stone rigs use local ground at y = 0. Their arm targets were calibrated against rendered mesh vertices. Keep the contact and sole assertions when changing proportions.
- The guardian GLBs already contain the new skin bindings. Only for rebuilding from the exact source assets at `a0e1452`, run `python scripts/bind_guardian_jaws.py godot/guardians/rigged` and reimport the three GLBs. The script checks source hashes and skips already bound files. A different head topology needs its own verified lower-jaw vertex groups.
- For the art and motion pass, Claude Opus 5.5 authored the meshes, character performances and jaw binding tool. Codex integrated them with Adventure, calibrated contact, checked the rigs and captured the results.
