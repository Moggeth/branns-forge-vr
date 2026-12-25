Current takeover guide: [Claude handoff](../docs/CLAUDE-HANDOFF-20261003.md). This supersedes older proof/scope notes.

Touch fullscreen controls, browser capability limits and verification: [fullscreen acceptance](../docs/TOUCH-FULLSCREEN-20261004.md).

# Browser multiplayer proof

## Public worlds and optional Battle mode — 2026-10-04

Choose **Browse public worlds** at the welcome screen to see hosts, participant
names and available seats, then join directly. All multiplayer worlds are public;
there is no private-game switch. Solo stays local. The browser refreshes while open
and visible, cancels requests on close and keeps the last list if a refresh fails.

In **Menu → Battle** on a phone (the Battle mode section on desktop), the host can
enable the optional mode. Choose Dawn or Dusk, defend your sanctuary, and advance
with your soldiers to destroy the other sanctuary. Four soldiers per side spawn
every 15 seconds, capped at 16 per side, separately from the 32 human seats. This is
team-objective combat against bots and bases; direct human-versus-human attacks are
not enabled. Expedition and Battle cannot run together. Disabling Battle removes
its soldiers and objectives without clearing the ordinary world. Deposit carried
materials and finish your side's refining jobs before changing sides.

Heroes use their existing attacks; Gods support allied soldiers and strike enemy
soldiers/objectives. Existing neutral creatures and environmental fire remain
dangerous. Host migration and recovery saves retain battle progress. Desktop menu,
phone controls and the VR quest panel use the same shared state; physical headset
acceptance is still outstanding.

For release and measurements, read
[the performance handoff](../docs/PUBLIC-ROOMS-PERFORMANCE-20261004.md).
Deploy the matching [cloud service](cloud/README.md) before publishing this client.
Capacity is a supported limit, not a guarantee of 60 FPS on every host or phone.

## Cloud multiplayer is live - 2026-10-03

[Play Brann's Forge](https://branns-forge-multiplayer.vercel.app). Vercel serves the
game/assets; Cloudflare Workers Free hosts room codes and a relay fallback. Your
development PC can be off. A player still hosts each world's simulation; another
eligible desktop player can accept continuation when that host leaves. Solo needs no
room service. Saves are local/exportable, not an always-running cloud world.
Refresh older tabs before making a new room. [Cloud setup, free limits and checks](cloud/README.md).

## Physical inventions — 2026-10-03

Walk up to the forge and press **E** or tap **Open workshop**. **B** opens quick build; **T** directly places Timberline for Heroes (God T remains Frost); **Shift+B** places a bridge. Menu also retains Manage the forge. **Build** shows costs and missing materials; tap/click clear ground to place. **Stores** deposits everything and refines ore into physical metal at the forge. **Built** operates, repairs, turns and aims machines. The central forge and its work apron are permanent. Keep Wood as one resource; Iron/Mithril/Star ore refine 1:1 in 2–3 seconds. Shared stores belong to your side and pay recipes automatically (Heroes near forge/storehouses, Gods anywhere).

All twelve core structure jobs are implemented. Timberline uses 2 Wood + 1 Iron per shot, cuts trees in a cascade and severs golem arms. Heavy Launcher costs 3 Stone + 1 Iron per shot and deforms ground. Wards, traps, gate, logging yard, prospecting, sanctuary rally, tower ramp and barracks defenders have distinct actions. Machines can turn 45° per action, with a short turning delay plus firing reload. Opponents can attack Influence sources to disable nearby destructive God spells. Quiet-interval incursions and distant patrols provide ongoing salvage.

Heroes can E/tap nearby owned structures. VR uses the wrist workshop with controller-ray placement/aiming; grip ore and release over the hopper, or use the convenient Refine action. Worker assignments include ore and scrap, so solo Gods can advance the same economy. Physical phone/HMD acceptance remains unverified.

Checks: `node tests/inventions-review.mjs`, `node tests/material-economy.mjs`, `node tests/forge-protection.mjs`; browser `tests/browser-inventions.mjs` imports an explicitly stocked QA save and uses actual touch controls. `tests/invention-gallery.html` renders the actual authored models. See [source, measured timings and limitations](../docs/PHYSICAL-INVENTIONS-20261003.md).


## Quiet phone HUD — 2026-10-03

Tap the current spell/weapon to open its palette. **More (⋯)** holds invitations,
role switching, help and party. Quest expands on tap; **Actions** includes Heal,
Deliver and Drop. Quick cast stays directly accessible. See [mobile HUD handoff](../docs/MOBILE-QUIET-HUD-20261003.md).

## Golem emergence polish — 2026-10-03

Duplicate block-based spawn effects are removed; the authored stone assembly
now advances every rendered frame independently of snapshot delivery. All spell
previews recede after a confirmed cast. See [verification and timing](../docs/GOLEM-EMERGENCE-POLISH-20261003.md).

## Mining, ranged weapons and performance - 2026-10-03

F9 or the Hero/God button switches perspective. Distinct ranged reticles, a curved
bow guide, embedded cracks, liquid slosh, StarShard light and restored pick/crossbow
details are integrated. Long UI text wraps; trees use shared material/wind upgrades.
Fire and terrain targeting avoid repeated mesh/height work.

See [the polish handoff](../docs/MINING-WEAPONS-POLISH-20261003.md) for exact
provenance, tests, cost evidence, commands and remaining limits. Permanent terrain
storage still caps at 64 edits; the error explains that waiting will not clear it.

## Equipment and terrain mastery — 2026-10-03

Hold **F1** for the current tool's basic attack, special and interactions. Hold
**Tab** for party K/D/damage, the current objective and expedition/menu actions;
releasing restores prior mouse capture. Phone players have matching help/party
icons. The small bottom-right build tag identifies the exact source revision.

Orchard's Edge special (**Q/right click**, or **Special** on touch) winds back
and bowls a sundering strike forward, leaving shallow permanent scars and
mineable stone. Stonewhisper raises a curved, persistent crystal wall; mining
each section breaks its crystals and removes that section of raised earth.
Both share a four-second special cooldown. In VR, trigger activates the special
and ordinary strikes remain physical swings.

**E** directly collects nearby lumber (one wood); a subtle ground highlight
marks the eligible target. VR right grip can physically take a log, then release
it into the visible right waist pouch for **two wood**. Ordinary drops/throws
remain available. This bonus is pose-validated and cannot be collected twice.
Boulders and meteors lose real chunks with exposed interiors as they are mined.
Left-hand Emberwing is mirrored outward in FPS/VR and remote-player presentation.

Mountains now form the visible world boundary. Collision and deformation use
the exact triangles rendered by the ground, including saved/reloaded edits.
All friends should refresh to this version before starting or continuing a room.
See [../docs/EQUIPMENT-TERRAIN-20261003.md](../docs/EQUIPMENT-TERRAIN-20261003.md)
for tests, artist provenance, measured timings and physical-device limitations.

## Live eight-player peer preview — 2026-10-02

Open https://branns-forge-multiplayer.vercel.app . Choose Hero (FPS, or Enter VR
on a supported headset) or God (RTS) using the icon cards, then Create a world.
Copy the eight-digit room code or invite link for a friend; they select their
role and Join. No account needed. The Opus-designed fantasy lobby replaces the
engineering toolbar. Connection endpoints are configured at build time, never
shown as a player input. Menu releases controls and exposes role switching,
backup download, host-only confirmed reset and leaving. The shared world keeps
running while a menu is open. Save/resume/import live in secondary sections.

The current browser-hosted route uses **8 players, fixed 60 Hz simulation and
20 Hz snapshots**, with rendering at the device's refresh rate. It reuses the
native corrected axe/pick motion and authored tree, skeleton, geology, ground,
cutting and bridge assets. Heroes chop trees, collect wood, build bridges, mine
stone/Starfall meteorites and collect healing apples. The second wave adds native Siegebird, Emberwing curved arrows, Sunfall Sledge, golem armour, precise bone contacts, embedded arrows and usable detached bones. Gods now have fourteen spells with authored effects and quick-cast line gestures. See [IMPORT-WAVE-2.md](IMPORT-WAVE-2.md) for controls, evidence, artist provenance and remaining limitations; [IMPORT-WAVE-1.md](IMPORT-WAVE-1.md) preserves the earlier harvest/build wave. Heroes can interrupt God spells by damaging the shrine.

The current host can reset (confirmation + pre-reset recovery save). If they
leave, the world pauses for a reconnect grace period, then an eligible desktop
peer with the latest checkpoint gets an explicit Continue world offer. This
transfers room authority; it does not measure which device has the best network.
No acceptance means a paused world and a downloadable recovery checkpoint.
Local autosaves retain up to eight worlds; Resume/import creates a fresh room
from that saved state. Browser storage is not cloud backup; download important
saves. Continuations are independent copies, with no account-based ownership or
automatic conflict merging yet.

Vercel hosts public compiled assets. Cloudflare Workers and SQLite Durable Objects
host signaling independently of this PC. WebRTC carries game state directly where
possible; a bounded secure WebSocket relay covers blocked direct connections. The
personal Workers Free plan was verified and no paid TURN service was enabled. Free
daily capacity limits apply; this is a friends playtest, not unlimited hosting.

Public room listings advertise the negotiated room size, up to 32 humans. During a
mixed-version rollout, rooms with any retained older eight-player client stay at
eight until those players refresh or leave. Older tabs joining a new 32-capable
room receive a refresh instruction; existing members are never evicted for an
upgrade. Bots do not consume player seats. See the mixed-version checks in the
peer README for release verification.

See [peer/README.md](peer/README.md) for lifecycle/configuration and
[PEER-PLAYTEST.md](PEER-PLAYTEST.md) for deployment and verification.

The Opus 5.5 lobby commission completed on the verified personal Pro subscription
in 348.176 seconds; Codex integrated and verified the real network behavior.
Physical headset and separate-household acceptance are still pending.

## Mobile controls

Phones/tablets automatically show two thumb sticks. Hero: Move / Look, Attack,
Jump. God: Pan / Orbit-and-tilt, zoom buttons or pinch, Centre, tap the ground to
aim, then Cast; Cancel returns to centre aim. All fourteen spells stay in the scrolling tray. Hero equipment, Collect/Eat and Bridge buttons remain accessible above the sticks.
Portrait and landscape are supported, including swapped sticks for left-handed
play. Menu → Display & controls changes sensitivity and Automatic/Always on/Off.
The same menu retains role switching, invites, backups, host reset and leaving;
world import/resume/create/join remain on the lobby.

Full screen is in the touch toolbar and the menu. It uses the actual browser API,
shows an exit state and respects permission denial. Unsupported browsers explain
Add to Home Screen; the manifest and iOS standalone metadata enable an app-like
launch where supported. There is no offline multiplayer promise or forced
orientation lock. Browser API support varies; physical phone testing is pending.

Desktop mappings remain; right-drag now tilts the God camera too. On standard
WebXR controllers, primary A/X jumps and secondary B/Y exits VR into the menu;
left stick moves and trigger strikes. Controllers without those buttons retain
the browser/system exit path. Physical headset verification is still pending.

See [MOBILE-CONTROLS.md](MOBILE-CONTROLS.md) for the complete mapping and acceptance.

## Earlier dedicated-server proof (separate, not deployed)

The original dedicated-server route below remains available for local verification.
Vercel is now authenticated; an empty Fly app exists but no machine/volume was
deployed or paid hosting started. The production index now targets peer rooms;
the dedicated-server engineering harness remains under tests/. Do not deploy
the old container configuration assuming the new lobby uses its protocol.

This is a small independent shared clearing, not a port of the full native game.
It does not connect to native saves, the native running game, voice services or
local Codex/Claude tools. Existing tree, skeleton and axe assets are reused.

## Implemented

- Up to 32 guests per room, any combination of Hero and God, up to 8 rooms.
- Hero desktop movement, jump and simple melee; WebXR session/controller/head
  integration and immersive rendering. Physical headset acceptance is pending.
- God camera and skeleton, raise-earth, grove and starfall commands.
- Authoritative 30 Hz simulation and 10 Hz shared snapshots; health, mana,
  movement, spell limits and damage are server-owned.
- Reconnect grace, duplicate-command rejection, session takeover protection,
  exact browser-origin restrictions, message/queue limits and bounded world state.
- Structural edits/groves persist; guest identities and combat reset on restart.
  Expired reconnect credentials stop retrying and require a fresh guest join.

The proof's combat uses range/cone checks, not the native bone/surface collision
system. There is no full inventory, ecology, resource economy, native avatar,
voice, account login or distributed multi-server room routing. Trees are shared
decorative placement points and do not block locomotion. The 32-client measurement
is local network/server validation, not 32 rendered headset clients or a WAN SLA.

## Local development and tests

Use Node 22.12+ and Godot 4.7.2. From this folder:

```powershell
npm ci
npm start
# In a separate terminal:
npm run dev
```

Gateway 8090 starts only its own Godot child on loopback 8081. It uses the repo's
installed Windows engine or `GODOT_BIN`. The Vite engineering page is
`http://127.0.0.1:5178/tests/browser-harness.html`. These are local diagnostics,
not remotely accessible links. Create a room in one tab; open its room link in a
second, choose either role, and join. Hero: WASD, Space, click to capture/strike,
Escape releases the cursor. God: WASD pan, right-drag orbit, wheel zoom, select a
spell and click terrain. Role changes are authoritative and briefly rate-limited.

```powershell
npm run test:network
npm test
npm run test:gateway
npm run test:load
npm run build:check
```

Tests make disposable rooms; use a dedicated instance/state directory, not a
populated deployment. `TEST_WS_URL` chooses the server and `TEST_ORIGIN` supplies
the exact permitted origin. Production-origin coverage adds
`TEST_REQUIRE_ORIGIN=1`. `build:check` compiles the diagnostic page to ignored
`dist-check/`; `npm run build` separately compiles the current peer lobby.

Stop the specific foreground gateway/Vite with Ctrl+C. The gateway stops only its
owned Godot process. Never stop all Godot/Node processes. Metadata logs are in
`logs/gateway.jsonl`, `logs/simulation.log` and `state/server.jsonl`; isolated world
state is `state/worlds.json` (or `WORLD_DATA_DIR`). Source, dependency caches, state
and logs remain separate. Do not clear state to troubleshoot startup.

## Hosting handoff

See [DEPLOYMENT.md](DEPLOYMENT.md). One persistent Linux container can serve both
the game and WSS, independently of this PC. Vercel may instead serve the static
frontend. Its Functions now support WebSockets, but connections have maximum
duration and may reconnect to different instances; this single-owner Godot
simulation still needs a persistent process. See
[Vercel WebSockets](https://vercel.com/docs/functions/websockets).

Remote immersive VR requires HTTPS and a browser/headset combination exposing
`immersive-vr`. Support is feature-detected; desktop fallback remains available.
The user's Vive Pro 2/browser combination has not yet been tested.
See [WebXR](https://developer.mozilla.org/en-US/docs/Web/API/WebXR_Device_API).

The dedicated-server container is not deployed. Its older 32-client checks do
not describe the current eight-player peer preview. Docker/container runtime,
separate-household connectivity and physical headset acceptance remain unverified.
The peer lobby commission and integration are complete; see the current status above.

## Evidence

[tests/README.md](tests/README.md) records measured protocol/load/regression
results, limits and harness lessons. [server/README.md](server/README.md)
documents persistence and lifecycle. Local browser checks verified two tabs,
both roles, shared raised terrain and an attacking skeleton without browser
console errors. The test browser correctly reported immersive VR unavailable.
These earlier checks used the engineering harness. Physical VR acceptance remains pending.

Browser automation lessons: target this canvas by its `aria-label`, not its
snapshot's generic role. The browser evaluate surface uses an isolated world;
page module globals are unavailable there. Read the visible diagnostics instead
of repeatedly trying to inspect `window.brannHarness`. A diagnostic Vite bundle
build completed in 0.739 s (141 ms compiler time); Three.js makes the single bundle
about 650 kB / 166 kB gzip. The current lobby still statically imports the renderer; a future loading pass
should split it so room selection does not wait for the renderer/assets. Do not hide the warning by only
raising the chunk-size threshold.

Browser import orientation and review: [ORIENTATION.md](ORIENTATION.md).

Selective native migration decisions: [curation report](../docs/browser-migration/README.md) and complete file/catalogue register.

### Wayfarer’s Forge landmark
The shared world power anchor now uses Opus 5.5’s portable forge kit. Walk toward the forge from spawn; its open working face points toward you. Its existing shared health still interrupts God casting for eight seconds when depleted. This is not a crafting menu. Artist-authored character collision boxes, a walkable low plinth, and a 24 m visual LOD are shared across host simulation and client prediction. Diagnostic `game.diagnostics().forge` reports asset count, active LOD and power.

Source/axes/sockets/rebuild: `../assets/asset-lab/wayfarer-forge/HANDOFF.md`. Rebuild via `python scripts/asset_lab.py build assets/asset-lab/wayfarer-forge/asset.json` from repository root. Both GLBs embed textures and import into Godot; native scene placement is not changed. Collision metadata is mirrored in `shared/forge-layout.json`; `node tests/forge.mjs` checks source parity, accessibility, overlapping-box escape and sustained movement. `npm run dev`, then `/tests/forge-playtest.html` opens the actual game renderer for ground/RTS/LOD, surface strikes, and power-off review. Browser failures appear in the fixture’s error field. The fixture is local QA and is not shipped in production.

Limitations: coarse character boxes, no new crafting, no hearth particle simulation yet, no physical headset acceptance. Enemy collision is respected, but this pass does not add obstacle-routing AI.

2026-10-03 browser milestone: tree cut-height falls and collectible physical logs, optional Forge Expedition, eight equipment slots including Wyrmspout/Emberdew, fourteen God spells, authored ground/fire/wood audio, touch layout fixes and Hero VR wrist objectives. See IMPORT-TREES-EXPEDITION.md, IMPORT-PRESENTATION-20261003.md and IMPORT-VR-EXPEDITION-20261003.md for verification and limits. Deployment script -StageOnly builds and verifies nested asset hashes without publishing.

Keyboard/quick-cast acceptance: from the repository root run `node multiplayer/tests/browser-keyboard.mjs` with `ACCEPT_BASE` pointing to a local QA server (default http://127.0.0.1:5188) or the hosted preview. `PW_CORE` and `PW_CHROME` optionally select installed playwright-core and Chromium. This creates its own test room and uses real input plus the read-only acceptance probe. It checks quick point casting, repeats after the server cooldown, UI-hover suppression, toggle-off selection, menu Tab containment, controls-guide focus restoration and Escape. Results are saved to ignored `logs/browser-keyboard.json`; nonzero exit means failure. Same-machine Chromium evidence does not establish physical phone, headset or cross-network acceptance.
## The Living Siege in Brann's Valley

On a protected playtest build with session reports enabled, open `/?living-siege` and choose **Play solo · Living Siege**. This starts an ordinary local Valley. Normal Golden Arrow odds apply. The default link still opens the regular lobby. To try it locally run `npm run dev`, open `http://127.0.0.1:5178/?solo` and play. Stop Vite with Ctrl+C. The experimental runs, generated worlds and old host-started skirmishes keep their own rules.

Big Beryl rolls out with the first squad after 20 seconds. The arrows point relative to your view. In a solo game the other keep attacks. With both sides represented the engine changes starting side each round.

* **Steal her.** Within four metres, outnumber the marshal and opposing Heroes and Forgelings for two uninterrupted seconds. Heroes and commanded Forgelings can board. Kill the plumed marshal to gain eight seconds, or turn Beryl instantly with a Golden Arrow. Escorting her speeds up the return. Her first change of command adds one toll, up to six.
* **Scrap her.** Before anyone steals the bell, take a defending Hero or Forgeling to the star. Your side banks two Star Ore, the raid ends and the next launch waits 55 seconds. Watch where the next star lands.
* **Stall her.** Three arrow or bolt hits on the wheels buy 15 seconds, the barracks bell buys 12, and a standing wall across the road stops her until the way is clear. Mend a pylon with your hammer to restore the shield.
* **Win the siege.** Each seven-second toll breaks one live pylon or takes 200 HP from the unshielded heart. Beryl starts with two tolls, then four, then six. A spent bell returns after 32 seconds. A fallen keep pays the existing siege reward, rebuilds after three minutes and resets the assault cycle.

`shared/living-siege.js` owns the route, timing and branching outcomes. Only the host resolves projectiles against the carriage. Checkpoints carry `battle.siege`, and older Valley saves start with a muster. Run `node tests/living-siege.mjs`, `node tests/beryl.mjs` and `node tests/battle-renderer-contact.mjs` for fast checks. Run `node tests/living-siege-outcomes.mjs` to compare idle, gate and star strategies over five minutes each. It prints one JSON line per route including timing, pylon minima, changes of command and winners. See [verification](../docs/VERIFICATION.md#living-siege-25-december-2026) for integrated results and recovery notes.

## Phone rendering and repeatable turns (25 December 2026)

**Auto** is the starting point for a Galaxy S24 Ultra playtest. In Auto and Battery, distant idle gate ballistas and the Armoury display use grouped meshes. Zoom, approach, aim and reload bring back the live rigs. Small decorative ground clumps in the hero view taper from 22 to 34 metres. Zoom moves that range out. Off-camera props and townsfolk skip drawing while their movement continues. Clarity retains full distant detail. Stereo views restore all instances.

Auto can resize the phone drawing buffer in a single step after two slow windows. With sustained severe load it can go from 1.25 to 1 first. CPU pressure limits further reductions. Shared skeleton and forgeling templates measure their standing bounds once during loading. The resulting boxes and spheres are copied for each actor. This also applies to desktop.

For a repeatable comparison, run `npm run build` and `node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 5193 --strictPort` from `multiplayer`. With the browser harness variables in [the cold-start guide](../docs/COLD-START-20261015.md), set `ACCEPT_BASE=http://127.0.0.1:5193` and run `node tests/browser-mobile-turn.mjs` in another shell. Stop the server with Ctrl+C. It isolates solo play, equips Siegebird and captures two turns and two fixed views. The default `TURN_CPU=2` is a desktop stress test. Run once per browser process with no other builds or tests active. The JSON and town screenshot are under `BROWSER_QA_DIR` or `logs/browser-acceptance` at the repository root.

For real phone acceptance, keep the phone's display settings unchanged across comparisons. Play through a wave, sweep the right stick past the gate several times, aim and shoot. Compare the first minute with a later warm-device interval. Check **Menu > World > Performance** for turning and steady frame times. A 60 FPS frame budget is 16.7 ms. The private summaries identify the build and touch input. They do not identify a particular handset.

### High-refresh phones

On mobile, Automatic graphics uses the fastest detected browser cadence up to 120 Hz. Twelve short browser frames identify 90 or 120 Hz operation. If the browser never delivers frames this quickly, the game retains the 60 Hz budget. Loading samples can establish the display cadence. Only sustained gameplay pressure changes the drawing buffer. Sharper image and Lower rendering cost keep their manual resolution settings.

On compatible phones, Automatic and Lower rendering cost group rigid meshes that share materials using WebGL multi-draw. Original objects still handle animation and contacts. Stereo, shadow passes, Sharper image and browsers without the extension use individual draws. Compare with `&singleDraw` added to a test URL to isolate this feature. The diagnostic field `multiDraw` shows batch and source counts when supported. The meadow separately omits faded and off-camera plants on phones.

The performance log records `within9` for all, turning and steady frames. This counts intervals up to 9 ms, allowing for a little timestamp jitter around an 8.33 ms refresh. The private session reader shows `turnWithin9Pct` when a session has both the counter and some turning frames. Older reports leave that column empty. Check mean FPS, missed frames and the worst intervals together. The percentage measures browser animation intervals. It cannot confirm physical display presentation.

For a 120 Hz desktop comparison, set `$env:TURN_CPU='1'` for the benchmark above. Repeat with `$env:TURN_CPU='2'` for the CPU stress case. Keep both runs separate and retain their output before starting the next. For handset verification, select Automatic and turn past the gate with Siegebird through the first enemy wave, then repeat after several minutes. With sharing enabled the protected preview submits compact summaries on its usual schedule.

## Phone frame times and logs (24 December 2026)

Play for a few seconds facing one direction, then use the right stick to look around. In **Menu → World → Performance**, choose **Copy stats** for a chat message or **Save log** for the full JSON. On a wide screen expand **Technical details** in the menu. If clipboard access is blocked, select and copy the text shown. A fresh install has no data until you play.

The recorder runs automatically during active foreground play, including XR. Loading, menus and tab changes break the sampling sequence. It pairs each draw with the following frame interval and splits session averages by actual camera rotation. The report includes up to 60 recent windows (about two seconds each), 16 worst intervals over 50 ms and 24 browser or WebGL events. Compare frame gaps with CPU time, renderer submission, snapshot work, draw calls, triangles, visible detail counts and drawing-buffer size. Render submission measures CPU elapsed time and can include driver stalls. GPU execution time is unavailable. Scene and graphics fields describe the end of each window.

The latest session is saved locally under `branns-forge.performance.v1` on pause, hide or exit and during idle time where supported. A new page keeps the previous session for export. With storage disabled, save before closing the page. The full local export stays on the device unless shared. Protected playtests can send the smaller report described below. To clear history, close the game and remove just that key from the site's local storage. Clearing all site data also removes local worlds.

From `multiplayer`, run `node tests/performance-log.mjs`, `node tests/detail-filter.mjs` and `node tests/mobile-render-budget.mjs`. Use `npm run dev` and `?solo` for local play, then stop with Ctrl+C. Coarse-pointer devices filter the courtyard's instanced ground cover by camera visibility. Full transforms remain available for terrain edits and stereo views. Desktop rendering and simulation rules are unchanged.

### Automatic playtest reports

The protected playtest builds, including `4641d28`, send private performance summaries when **Share performance with the developer** is checked. The switch is on by default for this test build. Turn it off before Play or in **Menu → World → Performance**. This stops uploads and clears pending reports in that browser. Already received reports expire automatically. Turning sharing back on during play starts it on the next visit. Each deployment origin keeps its own preference and retry queue. Old builds cannot backfill earlier sessions.

Each new world visit gets a fresh random identifier, including re-entry from the same tab. Reconnection retains the same identifier. The first scheduled checkpoint is eight seconds after welcome, then every two minutes. Menu, background, context loss and leave can also trigger checkpoints. The owner reader selects the highest frame count per visit. Reports include build, solo or multiplayer mode, touch and XR indicators, render resolution, aggregate frame timings, counts of errors and graphics work, worst frames and up to 60 recent windows. No name, peer ID, room code, location, voice, save, raw message or input history is submitted.

The private Sydney Vercel Blob store `branns-forge-performance` is connected to the personal project's Preview environment only. Uploads use a 30-day TTL with daily expiry. The current public build and ordinary development builds have no remote sender. Reports are best effort. Two active frames are needed for a timing sample. Abrupt closure before upload, storage restrictions, service quotas or staying offline can lose reports. Pending checkpoints cover up to 12 visits and retry for at most one day on that same preview. Local **Save log** remains available.

**Read the reports** from `multiplayer` in PowerShell with the linked personal project and verified `moggeth` account. Keep the separator quoted. The read command prints a table and replaces the ignored `multiplayer/logs/play-reports/latest.json` snapshot on each successful run. Its timestamps are receipt times. Keep this local file private. The store's expiry applies to hosted copies. The optional last argument accepts a visit count or `all` and defaults to 12.

```powershell
vercel env run --scope moggeths-projects --environment preview '--' node scripts/read-play-reports.mjs all
```

To prepare a fresh protected preview from the normal game on Windows, use the command below. It pairs the browser with the private receiver, checks assets and prints a temporary stage path. It does not deploy. Follow the protected preview checks in [verification notes](../docs/VERIFICATION.md) before publishing an authorized preview. The receiver assumes Vercel sign-in. Keep these stages off production.

```powershell
./scripts/deploy-peer-preview.ps1 -PeerUrl 'wss://branns-forge-rooms.fauxgrady.workers.dev/peer/cloud' -SessionReports -StageOnly
node tests/session-sender.mjs
node tests/play-reports.mjs
```

## Multiplayer sound (24 December 2026)

After a gesture, the game loads the edited Sound masters in public/assets. There are 28 material and contact sounds, 14 wood sounds, the Wyrmspout loop and forge-foley.wav. This last file holds 41 recordings shared by effects, UI and ambience. Keep it paired with client/foley-index.js. Each pair is a start frame and frame count at 22,050 Hz. Use seconds for playback even on devices decoding at 48 kHz. The existing pitches and layers still give gameplay feedback during loading. Voice chat has a separate path.

From multiplayer, run `npm ci` for a new checkout, then `npm run dev`. Open /tests/sound-lab.html on that server, tap any cue, and use Ctrl+C to stop Vite. Check `canvas.brannDiagnostics().audio.foley` on the running game canvas for readiness, error, loop, play and drop counts. On a failed bank request, check the HTTP response and asset path, then reload and tap again. The first phone or touch context allows ten extra one-shots, desktop eighteen. Material and wood retain their separate pools.

Run `node tests/sound-pass.mjs`, `node tests/material-audio.mjs`, `node tests/wood-audio.mjs` and the two test_*_audio_assets.py scripts in assets-source with NumPy. The old generators write comparison files under ignored legacy directories. Keep the reviewed WAVs and matching metrics together. See [verification and recovery](../docs/VERIFICATION.md#multiplayer-sound).

### Siegebird’s Golden Arrow

Equip Siegebird with **4** or the touch weapon tray. When the golden courier arrives, listen for two peeps, let the brass swell if you like, then shoot. The first pierce, embed or apple skewer gets a reply. These local cues use the normal effects volume. Players looking at another Hero can see the bird tilt. Reload timing, luck and damage use the existing simulation.

The trailer edits live in `public/assets/siegebird-gold.wav` (24 kHz stereo, four clips in seconds in `client/siegebird-gold.js`). The game requests the bank on audio unlock. Check `canvas.brannDiagnostics().audio.goldenArrow` for readiness, errors and counts. If unavailable, the bird uses two synthesized notes until you reload and tap again. Run `node tests/siegebird-gold.mjs`, `node tests/siegebird-songbird.mjs`, `node tests/siegebird-flock.mjs` and `node tests/siegebird-wind.mjs`. See [verification notes](../docs/VERIFICATION.md#golden-arrow).

## Expedition world presentation (2026-10-03)

client/expedition-presentation.js consumes snapshot.adventure and the same terrain height as gameplay. Delivered supplies visibly accumulate beside the forge; rune progress, star-site beacon and encounter countdown rings follow authoritative state. Optional Expedition actions are unchanged. Idle costs zero visible draws; hard limits are10renderables,64sparks,8warnings. All nodes ignore contact/raycast. Materials are precompiled with startup spell shaders; disposal is owned by the module. Regression: node tests/expedition-presentation.test.mjs. Desktop actual tree-to-forge delivery captured in the sprint record; physical headset comfort remains to be assessed.

## Compact objectives and VR input ownership (2026-10-03)

The Expedition card starts collapsed in a corner; open its heading for the full objective list and secondary actions. Progress, the next role-specific step, and incoming encounter warnings remain visible. Leave requires confirmation. Expansion preference is stored locally; updates preserve focused controls. Hero delivery shows carried resources; God aid shows actual mana requirements. Short landscape touch mode uses a 47px row. Mobile objective drawers intentionally take pointer priority over thumb pads when expanded, and the menu stays above both.

Opus design is integrated in client/adventure-view.js and expedition-hud.css. Legacy mobile banner rules explicitly exclude this new card. Test node tests/expedition-hud.mjs and node tests/vr-adventure-panel.mjs. Root browser evidence covers 27 stage/viewport fixtures, real Hero/God controls, 320/360/640/960/1280 layouts, Leave/Stay, and Tithe. A fixture is not an end-to-end campaign victory test.

VR hand mapping and trigger ownership are centralized in client/vr-input-policy.js; full mapping and single-controller limits are in ../docs/VR-CONTROLS.md. Left-stick click now interacts/stows. Controller disconnection, menu and equipment changes cancel pending inputs rather than firing a late release. Test node tests/vr-input-policy.mjs. Physical headset, phone and cross-network acceptance remain outstanding.

### Contextual harvesting hints
Heroes receive a small read-only aim cue for trees, ore and loose logs, plus held-log, nearby pickup and forge-delivery guidance. Labels follow desktop/touch controls; menus, God view and XR hide the DOM cue. Probing is capped at 10 Hz with terrain occlusion and short target hysteresis. Tests: `node tests/interaction-cue.test.mjs` and `node tests/interaction-cue-view.test.mjs`. Physical headset cues remain separate from this DOM feature.

Tree art uses the canopy-20261003 kit (`assets-source/trees/canopy-20261003/`). Its builder and packed Blender source preserve exact shipped trunk/root topology, cut guides and fall tips; new lobed leaf shells, twig collars, bark and end grain retain existing instancing, LOD, wind and harvesting.

Meteor and boulder templates use the closed, opaque geology-20261003 kit. `assets-source/geology-20261003/` retains the deterministic builder, Blender source and verification contract; it can regenerate 17 variants/LODs/pickups. Only the two existing runtime templates are installed currently; worked-state models and additional resource kinds are not wired.

Remote Heroes use the rigged `hero.glb` through `client/hero-view.js`: deterministic two-palette selection, idle/walk/run blending, authoritative HP hit reaction, tracked-hand IK and 16m LOD. Materials are shared across players and shaders warm before replacing capsules. Source/portable gloves/standalone LOD live in `assets-source/hero-20261003/` and `public/assets/`. The local first-person body is intentionally not shown. Remote Heroes now carry all seven regular weapons using the same authored grip contracts as local VR hands; bow uses the left grip. VR head-look and bounded crouch preserve feet and tracked-hand IK. Attributed successful strikes and specials animate remote attacks; air swings and bow draw are not replicated by the current protocol. Held bones retain the existing physics presentation rather than a duplicate weapon. Tests: `node tests/hero-view.mjs` and `node tests/hero-equipment.mjs`. Physical HMD acceptance remains outstanding.

Terrain materials now consume a bounded presentation-only deformation field: exposed strata, wet cut floors, disturbed soil and slope transitions share the authoritative height and undeformed base. High/medium/low fields use 384/256/192 texels per side, updated through dirty rectangles under the existing frame budget. Two strata textures are retained with their generator in assets-source/terrain-strata. Existing terrain masks and gameplay geometry are unchanged. Tests: node tests/terrain-presentation.mjs. Actual high and coarse-pointer low browser shader checks passed without missing chunks or texture errors; physical mobile GPU/headset performance is still unverified.

### Touch casting and multi-finger controls
Quick cast on: tap ground to cast a point spell; Sunder/Wall drag from start to end and cast on release (two taps also work). Quick cast off: tap to aim, or drag a line, then press Cast. The Cast button hides in quick mode. Pinch zoom, cancelled pointers, gestures ending over UI, spell changes, menus and focus loss do not accidentally cast. Invalid line lengths show an explicit 0.5–18m hint and invalid targeting tint. God camera orbit remains on the right thumb stick; point-spell world drags also orbit.

Mobile utility buttons own their pointer through release so live HUD text updates cannot swallow a tap. Weapon/spell/action buttons explicitly route secondary fingers: hold Attack and press Special with the other thumb to curve Emberwing without releasing the arrow. Pointer cancellation stops held attacks. Regression: `node tests/touch-input.mjs`; browser touch evidence uses actual Chromium touch events on portrait/landscape views and is recorded in the sprint document. Physical phone testing is still outstanding.

### Staged magical tree growth
Newly planted trees now extend a sapling trunk, sprout branches, expand foliage, ripen fruit and settle with a small deterministic canopy jiggle inside the existing 1.4 seconds. Mature transforms are unchanged; no extra draw calls or geometry. Growth uses per-part instance matrices in client/tree-growth.js. Existing/saved/late-joined trees start mature. Cutting during growth safely completes the presentation before the existing notch/fall logic. Branches are grouped meshes, so they sprout as a family rather than twig by twig.

Checks: `node tests/tree-growth.mjs` and `node tests/tree-integration.mjs`. Reusable actual-browser checks from repository root: `node multiplayer/tests/browser-touch-casting.mjs` and `node multiplayer/tests/browser-tree-growth.mjs`. Set ACCEPT_BASE for local QA or hosted preview; PW_CORE/PW_CHROME optionally select installed Playwright/Chromium. These create isolated rooms and use real input plus read-only diagnostics. Results/screenshots go to ignored logs/browser-acceptance/. Local staged visual fixture: /tests/tree-growth-stages.html. Physical phone/headset acceptance remains outstanding.


Boulder refinement: the installed boulder now uses the angular fractured silhouette in `assets-source/geology-20261003/boulder-refinement/`, which supersedes the original builder for this one runtime asset. Same closed single shell, 5120 triangles and two materials; 663896 bytes. Other generated variants remain original and are not runtime swaps. The meteor is unchanged.

## Mobile, meteor and skeleton pass — 2026-10-03

Phone lobby and Menu fit portrait/landscape without scrolling. Menu has Play, Controls, World and Supplies tabs; expanded help/recovery lists remain secondary content. Collapsed quests occupy one row; fullscreen/menu share the top-right utility dock.

Tap visible loose gems, stone, apples, logs or bones within reach to collect. Raw deposits and trees still require tools. Quick cast uses taps for point spells and drag release for line spells. Bow draw survives releasing the movement finger and small browser-toolbar resizes.

Starfall deterministically awakens a meteor golem 25% of the time. It unfolds and fights; killing it pays six gems, triple the normal reward. Outcomes and overflow rewards survive saves.

Menu → Supplies: three wood bandages a Hero (+35 health) or mends the Forge for a God (+20); two stone repairs +35 Forge integrity (Heroes within five metres); one gem rekindles a Hero (+35 health, ready eligible special, cool weapon) or restores +40 God mana. No benefit means no consumption. Bridges and Expedition deposits remain available.

Skeleton broad-phase uses conservative bone bounds; exact animated triangles and embedded arrows remain intact. Nearby enemy shadow casters cap at four touch/eight desktop. See [performance evidence](../docs/SKELETON-CONTACT-PERFORMANCE.md) and [mobile/meteor handoff](../docs/MOBILE-METEOR-PASS-20261003.md).

## Starting meadow and friends expedition

Fresh worlds include a stone sanctuary, mining outcrop and ruined watch-arch, connected by stepping stones, with ore and hidden supplies to discover. Old saves retain their layout. Dead golem chunks take two pick swings to salvage stone.

On touch, tap a visible enemy to aim and swing; tap a tree with the axe or ore/golem chunk with the pick. Loose loot taps collect it. Heal, Deliver and Drop are directly accessible. Hold Draw to use Emberwing as before.

Press **Start Expedition**: gather and Deliver to the Forge, recover the fallen star, then defend and rekindle the Forge through three waves. Milestones restore the party; victory grants six wood/four stone/three gems each and full health/mana. Gods contribute through terrain/planting, bounded tithe and combat spells, including solo play.

[Implementation, tests and timings](../docs/FRIENDS-STARTING-WORLD-20261003.md).

## Combat and recovery

Enemy melee commits to a target and direction during the wind-up. Dodge aside or retreat before the strike; a stagger or solid cover interrupts damage. Crowds separate and steer around nearby trunks and structures. Death grants three seconds of protection, clears a held attack and resets the camera at the new spawn. These rules apply to existing saves after refreshing the host's game.

[Combat verification, limits and timings](../docs/COMBAT-QUALITY-20261003.md).

## Play without the room service
Choose **Play solo** in the lobby (or **Play solo instead** after a connection failure). This runs the same 60 Hz world, Hero/God roles, VR input route, equipment, Expedition and local saves on this device without opening signaling or WebRTC connections. The HUD says Solo; invite buttons are disabled. Solo saves resume locally. Closing the page stops the world; use Resume last saved world or export a recovery save to continue. Solo is not a replacement for friend rooms, which still require a reachable room service.

Regression: `node tests/solo-session.mjs` covers both roles, resource-preserving save/resume, reset and zero WebSockets. `node tests/browser-quality-solo.mjs` covers actual renderer startup, touch jump/attack, role switching, quick-cast skeleton spawn, diagnostics, disabled invites and a 390x650 lobby. Uses the existing PW_CORE/PW_CHROME/ACCEPT_BASE/BROWSER_QA_DIR harness settings.

Performance evidence and remaining cold-start/GPU limitations: [Performance and quality](../docs/PERFORMANCE-QUALITY-20261003.md). The browser's canvas.brannDiagnostics().cpuTimings provides bounded rolling CPU measurements; it is not GPU timing.

## Timber and stone foundations - 2026-10-03
Cut trees lower for more Wood. The trunk separates into matching physical logs at touchdown; the canopy disperses in a brief leaf burst. In Workshop > Build, place an 8-Stone Foundation, then build Timberline or another fitting structure on top. Its six-metre tile holds the ground against earth magic while intact; destroying it releases that protection. Repair restores it. Existing saves remain supported.
See [timber checks](../docs/CONTINUOUS-TIMBER-20261003.md) and [foundation checks](../docs/STONE-FOUNDATIONS-20261003.md).


## Construction and ranged polish - 2026-10-03

Hold right mouse to aim Siegebird or zoom Emberwing. Emberwing Q/Special locks the Phoenix curve; its stronger guide shows the predicted route, and Phoenix contacts ignite targets. Siegebird has an authored physical 30m sight with 50m/70m marks. On touch, use the Aim action. Escape deliberately releases capture; returning focus attempts capture only when browser rules permit it.

Stone foundations use worn Opus masonry, separated from rendered soil while maintaining the same walkable surface. Placement previews and failures share authority validation and explain the remedy. Enemy scorching follows exposed body regions and persists after extinguishing. Material contacts select varied stone, timber, bone, metal, shield or flesh audio. See ../docs/INTERACTION-COMBAT-PASS-20261003.md for verification and limitations.


Temporary testing supplies: every fresh world places one shared Timberline gift bundle on the forge approach (-1.2, 6.2), reachable from Hero spawn. Press E/Collect once for exactly 10 Wood, 6 Iron, 2 Mithril. Existing pickup art is reused at the user's request. The bundle is consumed atomically, saved normally, and never refilled by joining/loading. Older saves are not retroactively granted supplies; start/reset a world to receive it.
