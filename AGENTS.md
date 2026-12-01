# Brann's Forge VR — working agreements
The active shipped game is multiplayer/ (Three.js, Vite, shared JavaScript simulation and WebXR). Start with docs/CLAUDE-HANDOFF-20261003.md. godot/ is the separate, actively maintained local Adventure (Godot 4.7.2 + SteamVR OpenXR), launched from the Windows taskbar. Scope local Adventure work to its native installation and the service/audio helper it uses. service/ is its isolated Node forge/voice/bounty bridge. native/ preserves an unbuilt Unity draft; it is not the runnable project and is not on the critical path. Unity 6000.0.33f1 failed licensing on this machine. Do not retry Unity builds until that external state changes.

Preserve C:/Users/mog/OneDrive/Documents/BomberWLAN unchanged. This child project is its own Git repository, with `Moggeth/branns-forge-vr` as `origin`; follow the user's current Git/auth/publishing instructions and never push the unrelated BomberWLAN checkout. Global agreements from the task apply, including measured timings, small scoped commits, account/visibility checks before remote work, durable logging and README handoff.

**Patch notes:** every PR that changes the browser game adds one player-facing entry file in multiplayer/patch-notes/ (see its README for format and tone; CI enforces it on pull requests).

Read README.md and docs/VERIFICATION.md before recurring costly work. For browser work use the focused checks in the current handoff; native service checks are service/test.cjs then service/integration.cjs. The integration test uses port 8788 and a generated disposable fixture under the OS temp directory (or BRANN_TEST_ROOT); keep it outside OneDrive because atomic player.json replacement intermittently fails with EPERM there. Never copy historical runtime jobs or spend on live API/generation merely to test UI. Normal service is loopback 8787. Source game uses separate ports and is not modified or restarted.

For **new 3D assets**, read docs/ASSET-LAB-RD.md. Fast repeatable path: `python scripts/asset_lab.py build assets/asset-lab/pilot/asset.json` or `inspect <spec> <glb>`, followed by the asset's own gameplay check and visual review before installing it in the target runtime (`multiplayer/public/assets/` for the browser; `godot/` for native-only work). Run `scripts/Setup-AssetLab.ps1 -SmokeTest` on a fresh machine. This authors with Blender 4.5.13 and imports in disposable Godot; the player-generated forge worker still has its separate Blender 2.93-compatible contract. Do not accidentally rewrite that worker contract while improving authored assets.

For **weapon grip/orientation review**, use `python scripts/weapon_review.py --weapons <catalogue IDs>`; omit the selection for the complete registered set. This cached, single-process actual-Godot batch produces cardinal model views, real gloves/calibrated sockets, FPS projection, supported holsters and two-hand evidence. See `docs/WEAPON-INSPECTION.md`. Declare working/up axes independently of the attachment implementation, register the actual runtime adapter, inspect the images and run mechanical checks. Do not substitute another model for a missing historical version, or invent holster poses for managed gadgets. Use `grip_runtime.pose_for()` for attachment; keep authored defaults separate from user adjustments and preserve the pose-signature calibration key. Offline diagrams establish geometry/alignment, not HMD comfort.

Windows discovery fast path: use `rg --files godot -g '*checks.gd'` before guessing a filename, and `rg -n '<pattern>' godot -g '*.gd'` for content. Positional wildcard paths are not expanded by this shell. Avoid re-running nonexistent guessed filenames or dumping thousands of search lines.

Weapon capture lessons (2026-09-30): hide the game, not the root Window; use the off-screen no-focus renderer window for GPU readback. After shield theft, call the authored shield visibility sync before capturing; call the bow's actual draw-visual update before reading its string bounds. Disable processing on the diagnostic stage, seed fixtures, freeze shader clocks on copies and settle imported materials before the first view. `--verify-repeat` reports exact source/pose identity and PNG byte identity separately from its disclosed GPU rounding budget; keep the difference images on failure. Do not spend repeated full batches debugging one asset: use `--weapons <id>` and inspect pixel/pose differences first. No substitute historical meshes and no fabricated managed-gadget holster poses. Headless Godot cannot produce GPU screenshots.

For visible production 3D modelling, assets, environment art, materials, rigging, animation and VFX, use **Claude Opus 5.5** by default (user update 2026-10-03). Engineering owns mechanics, integration and verification; Opus owns authored visual quality. Verify personal `fauxgrady@gmail.com` Claude.ai subscription in the cleaned child environment, explicit `claude-opus-5-5` and actual session metadata before accepting a commission. Use isolated owned folders, bounded outputs, visual review, no API billing, paid extra usage or automatic model/account fallback. A blocked commission does not permit replacing authored assets with production placeholders.

Environment commission lesson (2026-09-30): a broad Orchard vocabulary prompt spent 280.5 s without a first export. A narrow four-prop brief with an explicit "build and render one textured GLB first" milestone delivered the complete kit in 208.947 s. Commission the smallest runnable art slice first, inspect it, then expand. See `docs/ORCHARD-BANK-ART-20260930.md`.

Blender-to-Godot colour lesson (2026-09-30): Forge Yard GLBs looked textured in Blender but nearly white in Godot because Blender exported white `COLOR_0` and authored vertex tint in `COLOR_1`. The deterministic Forge builder promotes the authored colour set; the zone manifest opts into material vertex-colour multiplication; `scripts/validate_zone_art.py` rejects white-only `COLOR_0` for that mode. Inspect actual Godot ground/RTS captures before accepting a source render. See `docs/FORGE-YARD-ART-20260930.md`.

Secrets: reuse authorized OPENAI_API_KEY in memory or source .env.local if present. Never print or commit keys; worker child environments exclude API keys. Paid voice begins only on game workshop visit or Talk. Do not launch a paid voice test without a task need.

Use logs/work-timing.csv for measured work and docs/VERIFICATION.md for failed-strategy evidence and recovery. The desktop **Brann's Forge** shortcut opens `Brann's Forge Launcher.cmd`; older batch shortcuts live in `launcher/legacy/`. The launcher's Stop button calls stop.ps1, which checks process identity and start time before stopping this project's processes. Never stop all node/Godot/SteamVR processes.

Delegation checkout lesson: the calling task may have a different current directory containing a staging copy of this project. Before assigning edits, identify this real Git checkout by absolute path and give that path explicitly to each worker. During the 2026-09-27 environment run two workers first edited a staging directory; their changes had to be reapplied into this repository before testing and committing. Do not assume inherited `cwd` is the target repo.

WorkCodex: wrapper fails in a new non-Git directory without --skip-git-repo-check. Project work/workcodex is a copy with only that CLI flag added. It preserves the configured Azure provider, sandbox and metadata-only logging. Do not initialize Git to work around this. Unity draft delegation returned useful ideas but was not runtime-verified; always independently check generated code against service schemas and real engine behavior.

### Little Orchard / God role verification (2026-10-02)

- Planet is a separate native destination at (6000,0,0). World/context and workshop positions share the session contract's +/-10000 limit. Audit validators when adding distant maps; node service/planet-coordinate-test.cjs checks this. A stale +/-1000 cap invalidated context and misleadingly broke Forge/cache recovery.
- Actual-main offline tests need --orchard-planet-check or --script res://god_role_live_checks.gd -- --orchard-planet-preview. Existing quick-cast checks need -- --world-builder-check; without it they intentionally fail to protect saves.
- Terrain updates are incremental. Wait for dirty/preparing/morphing work to settle; fixed frame counts can inspect unbuilt colliders. Exterior ray normals must face outward (clockwise winding here). Inspect SCRIPT ERROR even with exit 0; terminate only owned diagnostics on failure.
- Give --log-file an absolute path. Strongly retain RefCounted runners across awaits/deferred calls. Use explicit UTF-8 when writing text on Windows. Logs/captures/timings go in ignored logs/. See docs/ORCHARD-PLANET.md and docs/GOD-ROLE.md for acceptance and limitations.

Player-facing art and interaction rule (2026-10-03): Do not leave visible placeholder spheres, cubes, capsules or default primitives where a real object, creature, pickup, structure or magical entity is intended. Commission explicit Claude Opus 5.5 through the verified personal subscription for these replacements and visual/UI design. Primitives may be modelling building blocks inside finished authored assets; debug proxies belong only in developer modes. Frequent gameplay actions need direct world interactions, hotkeys or a compact quick-access tray; do not require nested menus for known build/equip/cast actions.

Every player-facing failure must explain why and how to recover. Prefer authoritative structured reason/recourse and matching preview validation over generic Invalid placement or Failed messages.


## Standing approval for fixes and releases (2026-10-15)

The user authorizes routine fixes and improvements in this project to be pushed,
merged and deployed as work is completed, without asking for approval each time.
This approval explicitly includes the public `Moggeth/branns-forge-vr` repository
and the existing production site `https://branns-forge-multiplayer.vercel.app`.
Do not change repository visibility as a prerequisite. This project-specific
approval overrides the global requirement to ask before publishing to a public
repository for this project.

Continue to verify the project-appropriate GitHub identity, preserve unrelated
local work, create scoped commits, report commit hashes and pushed branches, and
run appropriate checks before merging and releasing. Prefer a review PR and the
existing CI/deployment workflow. Verify the actual live revision after release.
The approval does not authorize unrelated projects, new publishing destinations,
paid services, credential changes, or destructive actions.


### Cold loading / browser cache verification (2026-10-15)

Read docs/COLD-START-20261015.md before startup/performance work. Test packed assets
against a production build; development intentionally loads original GLBs. Cache
benchmarks must not use Playwright HTTP routes or stubUnavailableRooms, which
disable caching. Stay on the welcome screen to avoid creating public rooms.
Check startup.error is null as well as startup.ready; a caught preparation error
can otherwise produce a misleading success and an expensive first draw. Preserve
the actual HDR/direct render target and original object references during shader
preparation; runtime userData may be circular. The handoff records exact fallback,
variant, rotation, payload and cache checks plus measured limits.


### Progressive startup (2026-10-15)

Read docs/PROGRESSIVE-START-20261015.md alongside the cold-start handoff before loading changes. Keep initial world geometry complete; promote selected/restored/remote equipment without sending equip early. Background renderer target state must restore synchronously before awaiting. Never rebuild all scenery for one arriving decoration; prepare final and fading instanced variants before attaching. Use bounded observed-request waits in delayed-asset tests, not fixed 150 ms assumptions. Write JavaScript explicitly as UTF-8 on Windows.


### WorkCodex review access observation (2026-10-15)

The read-only progressive-loading review failed in 9 s before producing findings: Azure HTTP 401, principal lacks API/operation access. Do not repeat that review attempt unchanged; verify repaired access/configuration first. Local review and required tests remain available. See docs/PROGRESSIVE-START-20261015.md for the release evidence.

### Fixed lighting and held effects (2026-10-15)

Read docs/COLD-START-PICK-20261015.md before further startup/pick work. Prepare actual held readiness variants before publishing equipment and retain fixed effects across swaps; transient bones still release. Lighting is exact half-float CubeUV data with the original generator as fallback. Re-bake after fingerprint/parameter changes and verify both pixel hashes and rendered metallic/matte equality. Profile Vite routes by pathname and assert instrumentation exists. Use structured patches and separate execution/publishing commands rather than large grouped shell requests.

### Lossless download packaging (2026-10-15)

Read docs/LOSSLESS-DOWNLOADS-20261015.md before changing model/texture delivery. Source art stays unchanged; optimized containers must preserve scene semantics, exact geometry bytes, texture dimensions and decoded RGBA including transparent RGB. Keep build-time pixel guards and actual-browser GPU equality checks. Preserve original GLB/PNG fallbacks, self-contained model loading and all 39 initial models. Keep unhashed inventories outside immutable cache routes. JPEG-to-lossless-WebP trials grew payloads; do not repeat or substitute lossy conversions without a different approved art contract.
