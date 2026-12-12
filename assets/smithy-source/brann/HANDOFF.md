# Brann Copperpot character source

`brann.blend` is the packed editable model. It contains the armature, the body and hand weights, the facial shapes, the hammer bound to the hand, and the authored actions. `build_brann.py` and `textures_brann.py` rebuild it from geometry and seeded PBR textures. The existing `godot/assets/smithy/brann/hammer.glb` supplies the hammer mesh. `brann-concept.jpg` is the art direction reference. The gameplay renders are linked from the [native character guide](../../../docs/BRANN-CHARACTER.md).

## Rebuild and inspect

From this directory with Blender 4.5 on PATH:

```powershell
blender --background --factory-startup --python build_brann.py
blender --background --factory-startup --python verify_brann.py
```

The builder writes `brann.glb` and the packed `brann.blend` under the repository’s `logs/brann-rebuild/`. The verifier re-imports the GLB and emits a manifest and studio renders there. Set `BRANN_BUILD_DIR` to an absolute directory to put the outputs elsewhere. Review the export before replacing the runtime GLB.

## Rig contract

`grip_hand.py` measures the leather cross-section from the hammer mesh. It fits the authored closed hand to the existing socket, placing each phalanx tangent to the leather and preserving the opposing thumb and its web. The free hand uses the mirrored open pose with the animated finger curl. `wrist_seam.py` cuts matching wrist sections and stitches the arm and hand borders with smooth, weighted triangles. During Forge and Inspect the arm solver preserves the arm lengths, chooses the elbow side explicitly and distributes axial rotation into the forearm.

The builder writes per-frame angles and contact landmarks to `grip_metrics.json`. The GLB verifier samples the actual exported hand in four cross-sections at impact, with 24 sectors per finger lane and 5 mm of surface tolerance. At least half of each ring must be seated. The palm and all five pads must lie on one connected skin surface within 2 mm of their exported landmarks. The Godot smithy check samples all seven clips and measures wrist bend and handle drift. Use the close-up film linked from the character guide to judge the finger silhouettes.

- Godot uses +Y up and +Z toward visitors, with the origin between planted boots. The player collision volume stays in the game scene.
- `Idle`, `Listen` and `Talk` are loops. `Greet`, `Inspect` and `Present` are one-shots. `Forge` uses baked arm and wrist IK. The one-second clip is sampled against Godot’s forge clock at 25 fps. At frame 18, `HammerFace` marks the contact at (-0.43, 1.29, 1.10) relative to Brann.
- Eighteen facial shape keys carry eyelids, cheeks, brows, jaw compensation and speech. HoldTongs is a separate hand control. The mouth uses `MouthOpen`, `MouthWide`, `MouthRound`, `MouthTeeth`, `TongueTip` and `LipPress`. F/V exposes the upper incisors above the lower lip. L lifts a visible tongue inside the open mouth. M/B/P presses both lips together. The Talk clip animates the upper body and head, leaving the jaw and speech controls to the voice timeline.
- `PresenceIndicator` is the clasp’s gem. The game overrides its albedo and emission for conversation status. Keep it on the chest, with a single material and an overall width under 0.12 m.

## Portrait materials in Adventure

Fit the cheeks and nose once in `face_sculpt.py` before placing the moustache. Two additive nose passes once spread the nostrils into a flat ledge. Check the profile as well as the front. Keep the lashes on the first moving lid row. The beard needs a continuous underlayer at the lip. Repeating tiny tapered strokes at the root left a visible sawtooth edge. The strand pattern uses several scales of copper and gold. At 610 fibres per wrap the fine detail disappeared in the game’s mipmaps. Judge the result in motion from both the counter and the close camera. `hand_paint.py` grades the scanned skin to the forearm around the wrist before adding soot and knuckle detail.

`bake_occlusion.py` writes short-range visibility on the assembled meshes. Export the layer explicitly by name as `Visibility`. Blender’s default material-driven export can omit an unconnected colour set. Leave eyes and freely moving tools out of this bake and reduce the contribution inside the mouth. Otherwise teeth can look black during dialogue. `brann_finish.gd` supplies imported textures to the two Godot shaders and keeps the presence light independent. Reconstruct the normal’s Z component from RG since RGTC can discard B. Reading the blue channel directly caused sparkling highlights. Use `texture != null` to inspect a Texture2D in GDScript.

When testing a greeting, advance the welcome envelope before sampling the grin. A single large step used to delay it by one frame. Timed consonants and pauses take priority. The original full tilt at maximum yaw and downward pitch put the beard through the shirt. Ease it out over 0.17 to 0.43 radians of head yaw, after smoothing. The clearance sweep checks the boundaries and midpoint of that curve. The exported jaw seam lies at V 0.765 to 0.806. The face shader eases into the body colour along that edge because the original paint fade ended below it. The fixture also checks each eye in global space and checks that the shader sees the exported colour variation. Compare GPU timings on an idle desktop. Competing graphics work can inflate even a short viewport sample.

## Texture export check

Set the Blender generated image’s color space before filling its pixels. Changing an existing image to Non-Color after the write resets the buffer. The first pass produced black normal textures and zero roughness, which caused white and black patches in the studio render. Check the packed bitmaps after an export. The tangent-space RGB normals should be centered around (128, 128, 255). The green roughness channel should be nonzero and vary across each cloth or leather map.

## Checking the mouth and station

The mouth opening is cut through the body mesh. A deforming band of skin joins the cut edge to the lip rim, with matching smooth normals around the seam. Behind it are two short dental arches, the tongue and a closed, dark lining. An early export left the head skin behind an open jaw, where it broke up the cavity into flesh-coloured triangles.

Run `blender -b --factory-startup --python-exit-code 1 -P ../smithy/verify_station.py` from this folder after installing the models. It samples 299 rays each across the open and rounded apertures, measures all six mouth deformations, checks the physical hammer and workpiece surfaces in both billet shapes, and clips every triangle of the arch against the playable rear doorway.

## Hand source and materials

Miodrag Sejic (DigitalN8m4r3) released the Godot XR Tools hand under CC0. Brann uses its five fingernail shells, continuous skin, original UVs and finger weights. The source revision is pinned. [Original models and textures](https://github.com/GodotVR/godot-xr-tools/tree/6c6189bdfcdf855052ef1aeb9f3e0ec4c7a7eb60/addons/godot-xr-tools/hands) · [Included license](hand-material/SOURCE-LICENSE.md)

The regular character build reads the included `hand-source.json.gz` and three graded maps in `hand-material/`. To regenerate the source data, open upstream `blend/hand_r.blend` in background Blender and run `--python-exit-code 1 -P prepare_hand_source.py -- <absolute-path-to-animations_hand_r.blend>`. The extractor evaluates **Grip** and **Default pose** on the original armature. The exported glTF has different bone rest axes, and the source action **Grip Shaft** leaves the index substantially straighter.

To regrade the textures, run the following from this directory. Replace `$textures` with the upstream texture directory. The script requires Pillow and NumPy. It uses the hand UVs to fade pore detail into the forearm at each wrist.

```powershell
python hand-material/grade_hands.py "$textures/caucasian_realistic_baseColor.png" "$textures/hands_normal.png" "$textures/hands_occlusionRoughnessMetallic.png" hand-material
```


## Portrait and garment construction

The compressed head source contains the head and upper neck from the MakeHuman team's HM08 base mesh and bundled CC0 targets. The extractor applies the pinned older and younger male macro targets and left/right eye-opening targets, fits the eyes and lip parting line in Brann's coordinates, and crops away the body. The normal build works offline. To regenerate the compact input, put `base.obj` and the four target files named in `extract_mh_head.py` together and run `python extract_mh_head.py <source-directory>`. [Pinned source assets](https://github.com/makehumancommunity/makehuman/tree/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/makehuman/data) · [Asset license](MAKEHUMAN-LICENSE.md)

`head_fit.py` bridges the two neck loops with a contoured nape. `mouth_opening.py` cuts the perioral border, and the keyed lip patch meets it along its full circumference. Calibrate facial depth against the intact skin above and below the lip parting. A ray directly through parted native lips can land in the throat. Preserve the groom UVs on brow and moustache when assigning the portrait skin projection.

`groom_brann.py` builds the beard undercoat, swept locks, tied braids and goggle hardware. `shirt_tailoring.py` cuts the seams and rolls in the skinned shirt. `garment_fit.py` follows surface paths between the sleeve and torso when blending shoulder weights. Nearest-bone weighting can pull belly vertices toward the elbow during a strike. Belt and harness attachments interpolate the weights of the clothed surface underneath. Keep the inner arm spaces open before generating weights.

From the character source folder, run the following against the rebuilt export. The scan covers all seven clips at every authored frame, then exercises the corners of the game's head-tracking range with four different mouth shapes. The regular GLB verifier checks visible open eyes and full closure at three viewing angles per eye.

```powershell
blender -b --python-exit-code 1 -P verify_clearance.py -- ../../../logs/brann-rebuild/brann.glb ../../../logs/brann-rebuild/clearance.json
```
