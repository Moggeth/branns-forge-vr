# Copperpot's Promise in the local Adventure

| Previous design | Updated design |
| --- | --- |
| ![Original Godot render](copperpot/before.webp) | ![Enamel, sunburst and turquoise inlay](copperpot/after.webp) |

The brass sunrise over the anvil comes from Forge Yard's banners. It shows up in the player's view, while the sunburst and fireglass catch the light when you see the item on the bench. Both renders above use the same camera and studio lighting.

![The new design seen from the Hero camera in Forge Yard](copperpot/forge-yard.webp)

## Keyboard and mouse

Open **Adventure** from the Windows launcher and choose **Monitor / projector**. If the game was already open, stop that session in the launcher and start a new one. Click in the game to take control of the camera.

| Standard | Action |
| --- | --- |
| WASD, Shift, Space | Move, hold to sprint, jump |
| E | Interact or pick up. Looking at a switch with a full hand keeps your item. |
| G, X | Put something down or throw it. Check the item ribbon for special actions. |
| F | Use the basket when available. |
| M | Open the atlas. Pick a destination and press Enter or click Travel. Use F or the arrows to browse. Enter in search picks the first match. |
| I, J, P, Tab | Supplies, journal, pouch, toolbelt |
| F1 | Read the handbook for the selected layout. |
| Esc | Close the top panel or open controls. Solo play pauses in the controls menu. A shared world can stay live. |

![The desktop controls menu with a picture of the current region](copperpot/controls.webp)

Choose **Classic** to keep E for both take and drop, F to browse destinations and G to travel straight from the world. In Classic, Esc first releases a captured mouse. Press it again to open controls. Both layouts support adjustable mouse sensitivity and inverted vertical look. **Restore defaults** selects Standard at 100% with inversion off.

Closing controls saves the preferences in Godot's `user://hero-controls.cfg` separately from progression. For a reset outside the game, close Adventure and rename that file under `%APPDATA%\Godot\app_userdata\Brann's Forge VR`. Check **Open logs** in the launcher for read or write warnings. Offline previews do not read or overwrite this file. VR bindings are unchanged.

## Verification

The bench and inventory keep their own game IDs and sizes. They share the artwork in `apprentice_refined.gd` and `copperpot_finish.gdshader`. Both versions render in eight meshes with 2,852 triangles. Item stats and authored animations are unchanged.

Use the engine and project import described in [Adventure interface checks](ADVENTURE-INTERFACE.md#maintenance-and-checks). Run these commands from the repository root.

```powershell
& $engine --headless --xr-mode off --path godot --script res://apprentice_refined_checks.gd
& $engine --headless --xr-mode off --path godot --script res://playtest_input_checks.gd
python scripts/check_adventure_presence.py --godot $engine desktop_focus travel_navigation supplies_toolbelt desktop_hero
& $engine --no-focus --xr-mode off --audio-driver Dummy --path godot --script res://atelier_capture.gd -- --copperpot-review "--capture-output=$PWD/outputs/copperpot"
```

Inspect both sets of five studio views and the Hero camera capture from `interface_review.gd`. The latter also checks the pause panel and toolbelt click. The pictures are from Godot with XR off. They cannot establish headset comfort.
