# Meadow and mine approaches

Review against eb34be9007e3ce13e095fe4faab73e9cc5424e59. Browser presentation and settlement continuity. The only native change is a headless sizing check.

## Chromium comparison

| Main | Grounded approach |
| --- | --- |
| ![Separated rails and fractured mine rocks](environment-approach/before.png) | ![Connected rails and closed rock faces](environment-approach/after.png) |

These are local Chromium WebGL captures at 960 × 540 using SwiftShader. Both use the arena Glimmerdelve site, the actual portal generator and prop material, and the same 10 cm terrain grid sampled from baseHeight. The camera is offset (4.6, 2.6, 9.8) metres from the mouth and aims at (0, 1.4, 1.6), with 49° vertical field of view. Each frame submitted three draws including the ground. The harness uses a plain ground material, a hemisphere light and a directional light. It excludes distant scenery, weather, UI and gameplay. The revised image shows a sharp change of rail grade at the foot of the hill. A full game transition, live terrain changes under portal props, GPU hardware and headset comfort remain unverified.

## Geometry evidence

The test reads the baked Three.js vertex buffer after applying the gate's world matrix. It compares the lowest vertices of the actual kit parts to the terrain at their own XZ. Negative values are below ground. For the baseline run, the test imported the original portal module beside the revised one.

| Probe | Original | Revised |
| --- | ---: | ---: |
| Glimmerdelve, three sleeper sets on arena baseHeight | −561 to +243 mm | −10 to −10 mm |
| Glimmerdelve, both lantern feet | −207 to −5 mm | −10 to −10 mm |
| Cart wheel bottoms, 90° yaw on y = 0.14x − 0.09z | −607 to −411 mm | −10 to −10 mm |
| Rock edges without exactly two adjoining faces, 10 µm rounding | 5,616 | 0 |
| Solid triangles per entrance | 3,664 | 3,628 |
| Meshes per entrance including tunnel | 2 | 2 |

The other synthetic yaw angles were −0.7 radians and 180°. The one-centimetre overlap hides thin seams. Rail ends share samples. The cart uses a four-wheel plane, so sharply uneven terrain between wheels can still leave gaps. These measurements cover creation time, without later terrain edits. The rock warp now respects shared corners and uses the full site identifier.

Meadow grass previously used one tuft per quality tier and independent ±14% brightness jitter. Shared clump shading now carries most of the small-scale variation, with ±5% jitter. Blade tips spread according to tuft height. Grass, wildflowers and daisies now fade wind and trampling along with the geometry, using ordered smoothstep edges. The existing four-draw meadow budget passed. Surface workers hide inside Underways and resume at their current snapshot on return. The portal itself still switches immediately on teleport. Lighting timing, travel rules and collision were outside this change.

## Reading distance

At 720 vertical pixels and 70° vertical field of view, centred square-on, the glowing entrance marks span **76 / 38 / 23 px** vertically at **3 / 6 / 10 m** respectively, up from 38 / 19 / 11 px. The inward chevrons are a direction cue. The arrival card supplies the destination name.

In Godot 4.7.2 the actual Forge Yard, Enchanted Kitchen and Orchard Highlands labels fit the 1.4 m plaque. Nominal em heights under the same projection are **18.85 / 9.43 / 5.66 px**. Expect the longest titles to need a close approach. These are geometry estimates. Glyph outlines, contrast, occlusion, motion, mobile image quality and stereo comfort still need rendered review.

## Settlement diagnosis

The original nine tests ran on untouched main eb34be9 and the review tree f815c85. In both runs only the empty-room pause passed. All eight failures matched line for line after stripping timings and checkout paths. The two normalized TAP reports share SHA-256 1c51067b22157297302329f843d585cc80b327b9104d906fa0a8034fad7fec15.

| Original case | What failed and what changed |
| --- | --- |
| 1. Gather and resume | Workers delivered into party storage. The assertion read the cleared staging buffer. Check the party store and retain the deterministic resume comparison. |
| 2. Hero supply | The Hero starts at the keep beyond the 9 m management radius. Verify the refusal before staging a near-forge fixture. |
| 3. Victory and resume | A three-key reward added undefined to ten other materials. Update only awarded keys. Check the full party inventory, no duplicate payment and a clean staging buffer. |
| 4. Unanswered raid | The permanent central forge no longer takes damage. Check the configured 7,200-tick timeout, removal of the specific raid actors, no damage and no reward. |
| 6. Expedition | Contributions read the empty buffer. Debit pending deliveries first, then the party store. Check the party balance and rejection of replays. |
| 7. Legacy save | Old saves restore all 13 material keys. Check the complete zero inventory and retain hostile-input assertions. |
| 8. God progression | Upgrades could no longer spend transferred goods. The original progression test passed after the stock fix. |
| 9. Hero progression | The test ignored two out-of-range recruitment attempts. Recruit as the existing movement script enters range and verify both workers joined. |

Before fixture updates the runtime fixes alone passed cases 5 and 8. No changes to combat, player movement, spawn location, travel rules, costs or raid timing. Existing staging and party stores remain separate in saves. The settlement view shows their combined spendable balance. Worker feet now follow the floor even while standing still with full stores. The new JSON regression checks newly awarded stock. Previously corrupted saves are not repaired.

## Recheck

From multiplayer after npm ci, run

    node --test tests/{environment-approach,meadow-cover,settlement-view,settlement-continuity,underways,wilds-underways,patch-notes}.mjs

    node --test tests/solo-settlement.mjs
    node tests/settlement-budget.mjs

The focused checks passed 11/11 and the revised solo suite passed 9/9 in 60.37 s. In a concurrent run the budget test missed its 16.67 ms p95 target at 17.78 ms. In serial runs of 1,200 ticks with four workers, 64 enemies and 64 ground edits, p95 measured 8.62 ms on f815c85 and 8.52 ms with the fix. This is a simulation check, not a rendering benchmark.

From the repository root after importing the Godot project, run

    godot --headless --xr-mode off --path godot --script res://gate_projection_checks.gd
    godot --headless --xr-mode off --path godot --script res://portal_visual_checks.gd

Both passed, including 22 portals and 22 walkable interaction areas. An unimported checkout lacked the global script class cache. A disposable Godot import resolved it. The native checks ran headlessly.
