# Brann’s Atlas and the adventurer’s handbook

Start **Adventure** from the existing Windows taskbar launcher. A running game picks up changes on its next start. Stop the session from the launcher and use **Open logs** for game and bridge output. The browser game is separate.

![Forge Yard with the Hero HUD](adventure-interface/hero.webp)

The red gauge tracks health. The bar below it shows progress through the current level when the forge has supplied an XP balance. The compass points north. The text next to it names the current area and the chosen destination. The item ribbon changes as you pick things up. Esc opens [controls](COPPERPOT.md#keyboard-and-mouse) in Standard. In Classic it releases the mouse first.

| Control | Action |
| --- | --- |
| M | Open the atlas. Pick a pin or use **Find a place**. Enter selects the first search match. |
| F and G | Cycle and confirm inside the atlas or use these shortcuts from the world in Classic. F keeps priority for the basket. |
| I | Read materials, equipment or recipes. M and I switch between the atlas and ledger. |
| J | Browse the field journal. Pick Forge Yard for the next workshop goal. |
| P | Unfold the physical pouch book. |
| F1 | Read the handbook. Esc or F1 closes it. |
| Tab | Open the toolbelt. Point and click a key or drag a slider. Tab or Esc closes it. |
| Left B in VR | Open the hand menu and point with your other controller. The travel and supplies tabs use the same game data as the desktop guide. |
| N in Little Wing | Open the companion journal. Browsing preserves cargo. |

![Map with Forge Yard and Crystal Hollow selected](adventure-interface/atlas.webp)

The atlas is an illustrated travel guide. The line shows the link between two places. Use terrain landmarks when walking. Only places registered for this session are selectable. The green marker shows where you are. Use **Travel** or Enter to confirm. G also works inside the atlas. **Reset world** has a separate confirmation. Little Wing’s companion-specific guidance appears in the journal.

![Field journal at Moonwater Causeway](adventure-interface/journal.webp)

The ledger separates Hero supplies from settlement stock. A dash stands for an unavailable balance during offline review. These images come from the running game on a desktop with experimental locations enabled.

![Material marks and chapter navigation](adventure-interface/supplies.webp)
![Hand toolbelt and quick settings](adventure-interface/belt-quick.webp)
![Handbook and controls](adventure-interface/controls.webp)

## Maintenance and checks

The shared palette, fonts and trim live in `godot/interface/forge.gd`. The HUD, wrist slate, material icons and atlas each own their drawing. `travel_navigation.gd` owns the active destination. For a new place, add its illustrated point to `interface/atlas.gd` and its description to `travel_navigation.gd`. Search still lists registered places without a pin. The field journal uses the same picture crops.

From an imported checkout with Godot 4.7.2, run the following in PowerShell. Set $engine to the full console path when the engine lives in a different checkout. On a fresh machine run the ordinary Godot project import first.

```powershell
$engine = (Resolve-Path 'tools/godot/Godot_v4.7.2-stable_win64_console.exe').Path
python scripts/check_adventure_presence.py --godot $engine supplies_toolbelt desktop_hero desktop_focus world_builder_panel travel_navigation discoveries dual_view world_reset fairy_trails folio workshop
& $engine --xr-mode off --audio-driver Dummy --path godot --script res://travel_map_visual_checks.gd
& $engine --resolution 1280x800 --fixed-fps 30 --xr-mode off --audio-driver Dummy --path godot --script res://interface_review.gd -- --world-builder-preview --experimental-fuel-combat --orchard-planet-preview
```

Inspect `logs/presence-*/results.json`, `outputs/travel-guide-review/` and `outputs/adventure-interface/`. The GPU checks require a renderer. Keep screenshots made with personal saves out of source control. A desktop projection test checks off-centre picking. Headset fit, angular text size, tracking comfort and real controller reach still require a physical headset.
