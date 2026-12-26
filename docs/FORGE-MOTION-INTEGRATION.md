# Forge motion integration review

Review branch [dot/forge-motion-integration](https://github.com/Moggeth/branns-forge-vr/tree/dot/forge-motion-integration). The implementation merge is 02b48eada03fa4cb8c6f16016368f24f7b30d475. Its Git tree 0d998ab4d424ba23bd9c2fae7342919090a22c8c matches the locally tested merge 38f5d1c. The follow-up adds this guide and the browser arrival check.

The worktree began at verified main eb34be9007e3ce13e095fe4faab73e9cc5424e59. It fast-forwarded to 58dc33d, which already contains cd85c74. The other two merge parents are 1b3149a (includes eec8d3a) and 4593464 (includes f815c85). All three lines descend from that same main. No conflicting implementation files or repeated cherry-picks. README and VERIFICATION stayed at main. The environment guide lives at docs/ENVIRONMENT-APPROACH.md.

The combined changes preserve the skeleton and rigid golem motion, grip attachment, holster and wrist fixes, mine and meadow geometry, and settlement continuity. The sole shared simulation file changed is resources.js, for worker floor height, supplies and reward accounting. Combat logic, timings, damage and movement rules are unchanged.

## Local browser review

Node 24.22.3 and Chromium 156 with SwiftShader. Run from multiplayer with the lockfile dependencies installed. Bash commands follow.

    node --test --test-concurrency=2 tests/{enemy-motion,golem-presentation,vr-adventure-panel,environment-approach,meadow-cover,settlement-view,settlement-continuity,underways,wilds-underways,waygate,patch-notes,held-sway,weapon-swap,pick-wall-motion,emberwing-motion}.mjs
    node --test tests/solo-settlement.mjs
    node tests/settlement-budget.mjs
    node tests/patch-notes-required.mjs eb34be9
    node --test --test-concurrency=1 tests/{hero-view,hero-equipment,terrain-presentation,terrain-geometry,terrain-ray,emergence-polish,weapon-motion}.mjs

The first batch passed 42/42 in 7.85 s including real mesh motion and mock-controller grip checks. Golem mid-stance drift peaked at 10.91 mm. Solo settlement passed 9/9 in 28.86 s. The 1,200-tick budget with four workers, 64 enemies and 64 edits measured 4.62 ms p95, 27.90 ms maximum. Four patch entries passed the gate.

In separate terminals from multiplayer, start the local source server and run the integration check with Playwright available via NODE_PATH or PW_CORE.

    node_modules/.bin/vite --host 127.0.0.1 --port 5196 --strictPort
    ACCEPT_BASE=http://127.0.0.1:5196 PW_CHROME=/usr/bin/chromium node tests/browser-mine-arrival.mjs

The real renderer runs a local seeded simulation. The fixture stages a Hero near Glimmerdelve and a helper summons a worker. It positions the Hero at each trigger and lets simulation ticks perform the transitions. Check the surface approach and underground arrival in logs/browser-acceptance/captures. The two views use different motion preferences and locations. They are not a visual comparison of motion amplitude.

## Local native review

Godot 4.7.2, disposable project copy and isolated user directory. Import once, run the following in the copy, and check for script errors as well as exit codes.

    godot --headless --xr-mode off --import --log-file /tmp/forge-import.log
    for t in desktop_locomotion enemy_motion guardian_motion foot_contact foot_contact_scene held_pose_runtime holster_trim gate_projection portal_walkthrough portal_visual presence_scene; do
      args=()
      case $t in
        held_pose_runtime) args=(--held-pose-check) ;;
        foot_contact_scene) args=(--world-builder-preview --experimental-fuel-combat) ;;
        presence_scene) args=(--world-builder-preview --experimental-fuel-combat --orchard-planet-preview) ;;
      esac
      godot --headless --xr-mode off --audio-driver Dummy --log-file "/tmp/$t.log" --script "res://${t}_checks.gd" -- "${args[@]}"
    done

All eleven exited zero without script errors. Checks covered 28 actors across eight zones, 40 held-pose assertions including lantern stow and re-grab after stepping, both 1.5 mm holster overlaps and 22 walkable portal interaction areas.

With a display, render the fixed-rate side view and encode its 120 frames without sound.

    godot --rendering-method gl_compatibility --audio-driver Dummy --xr-mode off --fixed-fps 24 --log-file /tmp/forge-side.log --script res://foot_contact_review.gd -- --basic-only
    ffmpeg -framerate 24 -i ../outputs/footwork/basic_skeleton-%03d.png -an -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart Footwork.mp4

Knee excursion measured 1.417 radians and peak body yaw measured 0.100 radians. The clip uses the authored skeleton on the diagnostic slope. All evidence is local. No physical tracking, headset comfort, hosted multiplayer or production performance was tested.

## Results and remaining timing risk

Both ordinary and reduced-motion runs entered Muddle Shaft No. 19, hid the surface worker, returned to the exact expected XZ (0 m error) and restored the worker. The two-mode test took 136.833 s. The rendered approach shows a sharp rail-grade change at the mouth, and the foreground tool covers part of the cart. No physical walking or comfort inference follows from these scripted placements.

Six of seven supplementary suites passed in both batches. The terrain-presentation 64-edit p99 budget is strictly below 3 ms. It measured 16.60 ms during software rendering and 3.45 ms with the supplementary batch alone. Three paired standalone runs of node tests/terrain-presentation.mjs measured 1.80, 1.59, 1.57 ms on main and 3.02, 1.56, 1.82 ms on the integration. The test, deformation field and Orchard presentation sources are unchanged. This remains a variable timing failure. No threshold was relaxed.
