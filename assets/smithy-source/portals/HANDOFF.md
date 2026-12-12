# Portal frames – handoff

## Rebuild
```
New-Item -ItemType Directory -Path output -Force
Copy-Item assets/smithy-source/portals/build_portals.py output/build_portals.py
& "<blender 4.5.13>/blender.exe" -b -t 2 --factory-startup --python-exit-code 13 --python output/build_portals.py
... -- --no-preview            # GLBs only (~20 s)
... -- --no-preview --only=gloamfen,forge_yard
```
Seeds are fixed. Each run writes `<zone_id>.glb`, `textures/*.png`, `apertures.json`, `build_report.json` and optional previews. The report covers only the requested IDs. Blender can reorder triangles, suffix internal mesh resources differently and round UVs or bevel vertices on different runs. Compare aperture metadata, embedded texture bytes, mesh counts and spatial vertices with a small tolerance. The 12 December rebuild had identical triangle counts and image bytes. Nine meshes had exactly matching vertex positions after reordering. Spot checks on the remaining three found submicrometre rounding differences. For a Python comparison on Windows use `python -X utf8`, and NumPy set differences followed by nearest-point distance for mismatches. Comparing raw buffer offsets gave misleading metre-scale differences and SciPy was unavailable.
Each theme is one `th_*` function in the builder. Edit it, then rerun.

## Orientation / scale
Units are metres and the files load at identity. Godot uses Y up, **+Z facing the player** (Blender −Y). The origin is at the centre of the threshold, at floor level. The travel frames fit within ±1.55 m sideways, ±0.62 m deep and 3.65 m high. Check `build_report.json` for zero passage intrusions before copying GLBs to `godot/assets/smithy/portals`. Keep the destination order and veil mesh names unchanged.

## Nodes (identical in every GLB)
| Node | Contents |
|---|---|
| `Frame` | Merged static frame, beveled (10 mm, angle-limited), multi-material |
| `Frame_Detail` | Rivets, chains, gills, mycelium, chime cords and cages. Small far detail you can hide by distance. |
| `Veil` | **Delivered approach: a Veil mesh in each GLB.** Arched fan mesh at z=0 that meets the frame opening exactly. UV 0..1 is laid out in the top-left convention (v=0 at the opening top). `COLOR.r` runs 0 at the rim to 1 at the centre (smoothstep). It carries a placeholder `M_Veil` material; assign `portal_surface.gdshader`. |

`apertures.json` also gives the opening bounds per ID (shape, center_x, bottom_y, top_y, half_width, spring_y, rise/radius) and the theme index, in case you want to build the surface at runtime.

## Materials
`M_Copper`, `M_Verdigris` (tarnished copper), `M_Oak`, `M_Iron` (blue-black, with rust flecks), `M_Sandstone`, `M_Stone`, `M_Leaf`, `M_Cap`, `M_Stem`, `M_Pale`, `M_Geode`, `M_Apple`, `M_Reed`. All are textured PBR (basecolor + roughness, constant metallic).
Emissive: `M_Hearth` (hearthlight orange), `M_Crystal`, `M_BogLight`, `M_StarLight`. These glow in-engine with no lights needed.

## Themes (shader `theme` int)
| Index | Landscape | Landmark |
|---|---|---|
| 0 | Pinewood Ruins | Bound roots and a pine cone above the broken lintel |
| 1 | Sandstone Quarry | Stepped obelisk and crane counterweights |
| 2 | Enchanted Kitchen | Stove hood with a curling copper steam plume |
| 3 | Mushroom Glade | Fiddlehead among the gilled caps |
| 4 | Crystal Hollow | Bound prism spires on a split geode |
| 5 | Sky Garden | Open crown with swept blue vanes, suspended chimes and wind ribbons |
| 6 | Ember Foundry | Ribbed clinker kiln, refractory channels and heat shimmer |
| 7 | Forge Yard | Scrolls and a flame finial over the smith's crest |
| 8 | Orchard Highlands | Bee skep and curling tendrils among the apple boughs |
| 9 | Gloamfen | Bent reeds, willow plume and caged bog lights |
| 10 | Starfall Ridge | Armillary cradled by a copper crescent |
| 11 | Cloudbreak Keep | Twin roof pennants above the battlements |
| 12 | Museum | Bound volumes, compass rose and swinging needle |
| 13 | Bellworks | Gear clock, enamel panels and cast bells |

The two pocket doors are built by `../grounds/build_all.py` using its `gates` step. Pass an input directory and a separate output directory before `gates`. Check both gate bounds and the final two triangle counts in the appended report. The script catches individual export errors, so check for `FAIL` even on exit zero. Keep the Museum step lip inside ±1.42 m. A 430 mm lip at 1.205 m rounded outside the envelope on export. The clock and compass need clearance from both faces of the book spines and arch. Verify front, oblique and rear views whenever changing the depth.

## Shader `portal_surface.gdshader`
- **Uniforms** include `theme` (0–13), `destination_view` (source_color, filter_linear_mipmap, repeat_disable), `view_strength`, `parallax_depth` and `refract_amount`. The runtime sets the same theme on the veil, particle process shader, mote draw pass and burst draw pass. Pocket doors retain their own motion on return.
- **Destination view:** shows clearly at the centre, under a soft veil. Bounded view parallax (≤0.06 UV) and field refraction (≤0.018 UV). The view is zoomed 6% so the parallax never shows the image edges.
- **Front vs rear:** the front shows the full destination. The rear shows it mirrored, at reduced strength, cooler and denser.
- **Rim:** sculpted, with a bright lip, a dark undercut and a soft halo.
- **Entrance and exit:** `swell` bulges the surface toward +Z and clears and brightens the centre. `release` sends one soft ring outward.
- **Distance detail:** `lod_detail` 0 turns off the noise and refraction and keeps only the analytic pattern.
- **Comfort:** no strobing; all motion is slow.

## Known limits (honest)
- The shader is compiled and reviewed in the native Godot 4.7.2 mobile renderer with fourteen baked destination views.
- The integrated builder keeps root strands and gill edges outside ±0.608 m below 2.05 m. The rebuilt Pinewood and Mooncap frames each report zero intruding vertices.
- The outer Starfall trail tapers to ±1.546 m, inside the 1.55 m envelope.
- Clinker and feather materials use generated height fields and tangent-space normal maps. The remaining surfaces rely on textures and bevels.
- The preview renders use flat emissive veils, not the game shader.

## Runtime checks

Run Godot against `godot` with `--xr-mode off --audio-driver Dummy`. Use `--headless --script res://portal_kit/check_thresholds.gd` to test all 16 directions and near, distant and dormant effects. Run `portal_walkthrough_checks.gd` and `portal_visual_checks.gd` for game routes and clearance. Use graphical `--script res://portal_kit/check_storm.gd` for the simultaneous lightning comparison. Scan the log for shader and script errors in every case. A redeclaration of Godot's built-in `TAU` broke the particle shader while the veil comparison still passed. Use the built-in constant.

For material iteration use a small copy containing the portal kit, views, 14 GLBs and their import files, timber finish script and oak maps. Drop the main-scene reference from the isolated project settings. Full import under concurrent editor and DCC load took 161 s even on this subset. Reimporting the two changed GLBs alone took 4.71 s. With time-limited art commissions split frame geometry, custom materials and final export into separate milestones.
