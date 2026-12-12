# Adventure gateways

The fourteen native gateway designs share an aperture and a rig evaluator. Their silhouettes, surfaces, moving parts, scores, window scenes and spatial cues are specific to each destination. The in-game travel graph, arrival placement and interaction areas are separate from the artwork.

| Destination | Look for |
| --- | --- |
| Pinewood Ruins | A watchful stag and turning antlers among the leaves |
| Sandstone Quarry | A winged scarab, lapis and sandstone, a procession of golden beetles |
| Enchanted Kitchen | A pouring teapot, tiny orbiting utensils and steam |
| Mushroom Glade | A breathing canopy, glowing gills and spores |
| Crystal Hollow | A split agate geode, a double-ended star and unfolding wings |
| Sky Garden | Winged porcelain, hanging islands and a blue-white storm |
| Ember Foundry | A horned furnace above cracked volcanic rock and rolling heat |
| Forge Yard | A miniature timber smithy, copper and sparks |
| Orchard Highlands | Moving mill sails, orchard branches and blossom |
| Gloamfen | A great owl opening its wings over ghost lights |
| Starfall Ridge | Nested astronomical instruments and shooting stars |
| Cloudbreak Keep | Gargoyles, a lifting portcullis and a floating spire |
| Hall of Inventions | A fossil automaton, an ammonite wheel and specimen drawers |
| Bellworks Fair | A turning fairground wheel, bells and chasing marquee bulbs |

## Regeneration

Use Blender 4.5 LTS with its bundled NumPy. Each standalone build_<id>.py generates a binary glTF and a JSON motion score. To rebuild one, copy its script into a fresh scratch folder under src/ and run this command from that scratch folder.

    blender -b -t 2 --factory-startup --python-exit-code 1 -P src/build_sky_garden.py

Inspect output/ and copy only the intended GLB and score. The GLBs go to godot/assets/smithy/portals/ except museum and bellworks which replace grounds/museum_gate.glb and grounds/fair_gate.glb under godot/assets/smithy/. The exhibit and fairfront models belong to their playable rooms. Scores go to godot/portal_kit/motion/ by destination ID, including the two room models. The older single-frame builder predates this kit. Run chimes.py in place with Python and NumPy to generate the 14 mono WAVs. Reimport changed assets with the Godot 4.7.2 editor before running the game. Preserve the checked-in import settings.

In Godot, +Z faces the viewer and Y is up. The arch springs at 1.94 m with an inner radius of 0.84 m. Keep the 1.52 × 0.19 m writing area centred at (0, 2.995, 0.54) clear. The kit supplies the veil, name and effects. Keep the opening empty. Author pivots in parent space with unique names. Tracks for one node compose in file order from its imported transform. Speeds use radians per second and boost scales the accumulated approach time. Swing, turn, pulse and bob run continuously. Open and slide are proportional to eased proximity. Glow targets an emissive material by name and uses a separate copy for each instance.

## Verification and troubleshooting

Run from the repository root with a fresh log path and the offline flag. The two graphical commands require a GPU.

    godot --headless --xr-mode off --path godot --script res://portal_kit/check_motion.gd -- --world-builder-preview
    godot --headless --xr-mode off --path godot --script res://portal_kit/check_thresholds.gd -- --world-builder-preview
    godot --xr-mode off --audio-driver Dummy --path godot --script res://portal_kit/check_storm.gd -- --world-builder-preview
    godot --xr-mode off --audio-driver Dummy --fixed-fps 30 --path godot --script res://portal_kit/walk.gd -- --world-builder-preview --output=ABSOLUTE_EMPTY_DIRECTORY --proof

Append --gates=museum,bellworks to the motion check or walk to focus on individual gates. Proof mode tests the capsule along the full route and captures six frames per gate. Omit --proof to record 174 frames per walk in 1600 × 900. The PORTAL_TOUR log lists frame offsets for gate cuts and cues. The camera visits each actual approach in a separate shot. The script exits automatically. Stop the capture process to cancel and choose an empty output directory when retrying.

- A missing pivot ending in _Wheel can mean the vehicle importer consumed its suffix. Disable both node suffix flags on that GLB and reimport. Verify the wheel and pinion independently. Inspect the error log even if Godot exits with code zero.
- The dark wedge across Cloudbreak was a concave face triangulated through the arch. Use strips along that edge. Vertex checks alone missed the spanning triangle. The live mesh checks sample face centres as well as the rectangular clearance and writing surface.
- The original museum approach ran into practice equipment and the Pinewood route crossed a trail board. Test the capsule at each frame. In the orchard, check foreground branches visually too. Keep the placement source and runtime manifest together.
- Keep a large art build separate from its final review. The original Bellworks job reached its deadline after export. A short isolated review of that one script completed verification and the final rebuild without starting the model over.
