# Siegebird in the local Adventure

| Original | Kingfisher |
| --- | --- |
| ![Original studio portrait](siegebird-art/before.webp) | ![Gilded kingfisher plumage](siegebird-art/after.webp) |

These are Godot renders with the same lighting and camera. The walnut now carries a wave of gold and blue enamel. The raised kingfisher portrait has an amber eye on each side. Light travels through the folded feathers, and the tail tips move gently.

![Siegebird from the Hero camera in Forge Yard](siegebird-art/forge-yard.webp)

On desktop the HUD carries status, leaving the artwork free of floating controller text. For layout and camera options see [Standard and Classic controls](COPPERPOT.md#keyboard-and-mouse).

![Plumage in the studio](siegebird-art/plumage.webp)

## Art review

The original GLB, textures and authored animation data remain intact. Both runtime and showroom call `kingfisher_art.gd` after loading the source. Surface overrides retain the original animated geometry. A single additional mesh adds 1,776 triangles to the original 68,252. The total goes from 72 to 73 surfaces. These are geometry counts. They do not measure frame time or headset performance.

Use Godot 4.7.2 as in the [Adventure interface checks](ADVENTURE-INTERFACE.md#maintenance-and-checks). The following offline checks do not need a player save or a live service.

```powershell
& $engine --no-focus --xr-mode off --audio-driver Dummy --path godot --script res://atelier_capture.gd -- --siegebird-review "--capture-output=$PWD/outputs/king-gallery"
& $engine --no-focus --resolution 1280x800 --fixed-fps 30 --xr-mode off --audio-driver Dummy --path godot --script res://interface_review.gd -- --world-builder-preview --experimental-fuel-combat --orchard-planet-preview --siegebird-review
```

Compare the four matched pairs in `outputs/king-gallery`, the counts in `geometry.json` and the Hero camera in `outputs/adventure-interface/siegebird.png`. The studio guards against missing source materials and limits new trim to one surface and 2,000 triangles. The camera check requires the new art to be present in the game. Inspect logs for errors even if a PNG exists.
