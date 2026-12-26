# Grounded walking and local graphics review

Review branch `dot/grounded-browser-checks` starts from Mitch O'Grady’s
`dot/footplant-animation` at cd85c74. At review time that included main
eb34be9 and ten footplant commits. The first review commit b6acae4 has
the same tree as local d056fd1. No asset replacements or simulation changes.

## 26 · Rigid golem

Run from multiplayer with Node 24 after npm ci.

    node tests/enemy-motion.mjs
    node tests/golem-presentation.mjs
    node tests/patch-notes.mjs
    node tests/patch-notes-required.mjs cd85c74

All 20 motion checks passed. The new straight, level walk test follows
one real underside vertex per slab along the travel axis in mid-stance
and scans every leg vertex for the lowest point each frame. For 1,259
mid-stance observations at 30/60/90 Hz and 0.8/1/1.35 scale, worst drift
fell from 520.3 to 10.9 mm and worst penetration from 323.7 to 13.6 mm.
The largest gap beneath both feet was 10.8 mm. The presentation test
retained 52 steps and one slam. The rigid leg still rolls with the slab.
This is not an ankle lock or proof for lateral movement, turns or steps.
Recheck the handful of local bevel coordinates if the GLB changes.

## 27 · Side views

Run Vite from multiplayer and open /tests/walker-side.html. The page loads
the actual GLBs and presents four phases against a 25 cm grid. During
the sampled interval the torso turned 4.3 degrees from its reference,
and the left and right knee rotations changed by 63.4 and 18.6 degrees.
The stone pieces remained connected. Look for a toe below the grid or
a leg separated from its hip. The browser skeleton suite independently
measured at most 3.30 mm of support drift over 38 routes.

Use an imported disposable copy of godot with a display for the captures.
Run these commands in that directory with absolute log paths.

    godot --headless --xr-mode off --import --log-file /tmp/import4.log
    godot --headless --xr-mode off --audio-driver Dummy --log-file /tmp/actual.log --script res://foot_contact_checks.gd
    godot --rendering-method gl_compatibility --audio-driver Dummy --xr-mode off --fixed-fps 24 --log-file /tmp/foot3.log --script res://foot_contact_review.gd -- --basic-only

Godot 4.7.2 returned FOOT_CONTACT_RESULT [] in 10.844 s. The first
sparse import missed a crystal texture. After restoring it the 120-frame
basic skeleton review took 16.607 s with no script errors. Inspect
../outputs/footwork/basic_skeleton-*.png. Knee excursion was 1.417 rad,
peak torso yaw 0.100 rad. The test fails on loss of either movement.

## 28 · Baked occlusion

Open /tests/ao-review.html under Vite. The same 384×384 river stones
render alternates authored AO and the no-map shader variant over six
rounds with 24 post-warmup synchronous readbacks per variant. Both
rendered one draw and 692 triangles. 166 pixels differed by more than
two red levels. Initial Chromium SwiftShader medians were 3.9/3.6 ms
including readback. Under CPU contention they reached 18.3/14.9 ms.
Keep existing authored AO and avoid adding a full-screen pass based
on this result. The test demonstrates a fallback, with no automatic
graphics setting change or claim about headset frame time.

## 29 · Black frames

Run the following in the imported native copy under a display.

    godot --rendering-method mobile --audio-driver Dummy --xr-mode off --log-file /tmp/bvk.log --script res://brann_frame_checks.gd
    godot --rendering-method gl_compatibility --audio-driver Dummy --xr-mode off --log-file /tmp/b.log --script res://brann_frame_checks.gd

A fixed offline Brann portrait used the real skin, finish and idle pose,
six settling frames and twelve readbacks. On Mesa llvmpipe, Vulkan Mobile
and OpenGL Compatibility had at least 80.9% and 75.8% lit opaque pixels
respectively and zero pixels over the RGB change threshold of 30.
The isolated fixed camera cannot establish workshop or moving-view stability.

## 30 · Two local browsers

From multiplayer, supply Playwright via PW_CORE or NODE_PATH, Chromium
via PW_CHROME and Python OpenCV on the Python path. Install Miniflare
4.20260730.0 in a disposable directory and add its node_modules to
NODE_PATH. Run `node tests/local-qr-room.mjs` on ports 5194 and 8793.
The wrapper starts Vite and a temporary Worker copy. It clears public STUN
discovery, uses an in-memory room store and runs browser-room-qr.mjs.
The local Workers runtime supports 2026-08-06 rather than the hosted
2026-09-01 configuration. No hosted worker or external TURN was used.

The wrapper startup smoke returned HTTP 200 from the lobby and room health.
The browser run used those services separately on 5192 and 8791 with
VITE_PEER_WS_URL=ws://127.0.0.1:8791/peer/cloud and
`ACCEPT_BASE=http://127.0.0.1:5192 node tests/browser-room-qr.mjs`.
The separate local peer/server.mjs WebRTC-only attempt timed out and
quick play opened a different room. Matching both room identifiers and
two players prevents that path from passing. The original test also used
a hidden Join button. The guest now uses the visible Play action.

OpenCV decoded the host QR. Desktop 960×600 and touch emulation 390×844
reported the same room, two players, active controls, ready startup,
null startup errors and XR off. The host's central scene had 263/10800
near-black samples and the guest 0/6254. Reviewed both HUDs and scene
captures. Menu, jump and chop were visible on the phone. The held tool
occupies a large portion of the right side and the small labels warrant
a real-device check. This covers local browser clients only.

The two-browser test passed in 266.376 s on software rendering including
the final responsive guest QR bounds check. The shared browser harness
suppressed the turn prompt and disabled WebXR. No headset, hosted room,
physical camera scan or device performance claim. The room and graphics
checks are in ac2ee44 and 23d151e respectively. Review commits were
compared to local Git trees before publication.

## Browser frame sampling

From multiplayer, serve Vite on loopback port 5188. Use Chromium with
the same Playwright environment as above. The startup harness stubs room
unavailability to enter offline solo. It checks for caught preparation
errors and samples the central 60% by 50% every four pixels. A sample
is near-black if all channels are below 8. The limit is 20% per capture.

    STARTUP_COMPACT=1 ACCEPT_BASE=http://127.0.0.1:5188 PW_CHROME=/usr/bin/chromium node tests/browser-startup-render.mjs

The original 1504×1590 desktop run hit the 30-second screenshot timeout
under SwiftShader before a pixel assertion. The optional compact run uses
800×520, resizes to 864×540, and allows longer screenshot waits. It does
not replace the full desktop and mobile matrix.

Compact run passed in 226.710 s. Near-black coverage was 2.71%, 2.54%,
2.69%, 2.68% and 2.96% after resize. No startup error or black frame
was reproduced, so this review adds diagnostics without a speculative
renderer change. Screenshots are spaced samples and can miss short flicker.
