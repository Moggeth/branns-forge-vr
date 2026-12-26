# Meadow and mine approaches

Review against eb34be9007e3ce13e095fe4faab73e9cc5424e59. Browser presentation only. Native code changes are confined to a headless sizing check.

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

## Recheck

From multiplayer after npm ci, run

    node --test tests/{environment-approach,meadow-cover,settlement-view,underways,wilds-underways,patch-notes}.mjs

All seven top-level checks passed in 4.25 s. The separate solo-settlement.mjs simulation suite passed one and failed eight. The first two failures (worker deliveries and Hero recruitment) also reproduced against the base commit. No simulation rules were changed.

From the repository root after importing the Godot project, run

    godot --headless --xr-mode off --path godot --script res://gate_projection_checks.gd
    godot --headless --xr-mode off --path godot --script res://portal_visual_checks.gd

Both passed, including 22 portals and 22 walkable interaction areas. An unimported checkout lacked the global script class cache. A disposable Godot import resolved it. No live browser, headset or GPU capture was used.
