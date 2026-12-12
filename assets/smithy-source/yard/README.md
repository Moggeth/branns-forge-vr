# Forge Yard finishing pass

The garden, display cases and buildings use the original models as measured blanks.
These builders add fitted detail and preserve the room, grip and collision anchors.
Their outputs belong to the native Godot project only.

## Rebuild

Use a fresh scratch directory outside Godot. Copy the four scripts in this folder and
`../landscape/build_valley.py` into it. Create `original/` and `finished/` there.
Use the pre-finish kit at commit `3a4f3fc` for the input models. Reapplying the
trim to a finished model will stack an entire extra set of fittings on top of it.

From the repository root, set `YARD_WORK` to the scratch directory and run this
with Python to extract the binary inputs without PowerShell encoding conversions.

```python
from pathlib import Path
import os, shutil, subprocess
work = Path(os.environ["YARD_WORK"])
assets = work / "original"
assets.mkdir(parents=True, exist_ok=True)
for group, names in {
    "smithy/grounds": "main_hall garden_wall medallion signpost yard_dressing",
    "smithy/smithy": "hall_bay bench cradle dummy court_tile",
    "smithy/fixtures": "armory_lamp",
    "zone_art/forge_yard": "garden_bed_a garden_planter_b cordwood_ore_rack path_edge_stones",
}.items():
    for name in names.split():
        path = f"godot/assets/{group}/{name}.glb"
        data = subprocess.check_output(["git", "show", f"3a4f3fc:{path}"])
        (assets / (name + ".glb")).write_bytes(data)
shutil.copy("godot/assets/ground-surface-kit/materials/stone_albedo.png", assets)
for folder in ("smithy", "fixtures"):
    (work / "materials" / folder).mkdir(parents=True, exist_ok=True)
shutil.copy(assets / "court_tile.glb", work / "materials/smithy")
```

In the scratch directory, use Blender 4.5.13 on PATH and Python with NumPy
and Pillow installed.

```powershell
foreach ($job in 'heritage_hall.py','garden_craft.py','beds.py','build_valley.py') {
    blender.exe --background --factory-startup --python-exit-code 1 --python $job -- --no-render *> "$job.log"
    if ($LASTEXITCODE) { throw "Inspect $job.log" }
}
python stonework.py materials
```

Inspect the models in `finished/`, the two landscape GLBs in the scratch root
and the tile and workshop maps under `materials/`. Promote the reviewed GLBs to
their original paths. Landscape GLBs go to `godot/assets/smithy/landscape/`.
The workshop floor maps replace the outputs of the earlier fixture generator.
Keep the current Godot sidecars for tangents, mipmaps and stable references.

## Checks and lessons

- Run `node assets/asset-lab/validate-gltf.cjs model.glb report.json` per file.
  The December pass validated all 17 self-contained GLBs. The only warnings
  requested tangent generation, enabled by their Godot import settings.
- An isolated Godot 4.7.2 mobile renderer preview should show the whole gable,
  then the foundry from spawn, bench, armory approach, case tops, compass,
  garden and an overhead layout. Include the ground kit's atlas textures and
  the ground palette class and shader when staging scripts. Missing either led
  to missing textures or a script parse error in the first reduced preview.
  Disabling LOD, lightmap and shadow mesh generation in that disposable preview
  reduced the 208 s full import cost. Preserve production import settings.
- A shoulder ray at x = 0.12 m hit the dummy's head, lifting both pads. Fit
  to the straw bundle. A bench ray at y = -0.15 m fell through the board joint.
  Probe the front board instead. Two shortened rear sills can still span the
  opening if the ends stay on the wrong side of zero. The builder asserts that
  the 3.04 m opening remains clear. Verify with the door leaves in the game.
- The case lining sits between the two original raised rests. The support and
  interaction anchors remain unchanged. The eastern planter is 36% of normal
  depth to clear the final armory bay. Keep the matching flower positions in
  `godot/smithy_art.gd` aligned with the forge yard placement manifest.
- Artistic lighting in the distant ridges is painted into vertex colours.
  The mobile-preview views do not establish headset performance or replace
  the full game's route and interaction checks.
